from urllib.parse import urlparse

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.ctx import ApiError, Ctx, NotLoggedIn
from app.templating import BASE_DIR

app = FastAPI(title=settings.service_name)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


def get_ctx(request: Request) -> Ctx:
    ctx = Ctx(request)
    request.state.ctx = ctx
    return ctx


def _ctx_of(request: Request) -> Ctx:
    return getattr(request.state, "ctx", None) or Ctx(request)


def _safe_next(value: str, default: str) -> str:
    """Редирект только на путь внутри сайта."""
    return value if value.startswith("/") and not value.startswith("//") else default


# ---------- обработка ошибок ----------


@app.exception_handler(NotLoggedIn)
async def not_logged_in(request: Request, exc: NotLoggedIn):
    ctx = _ctx_of(request)
    ctx.clear_tokens()
    return ctx.redirect("/login")


@app.exception_handler(ApiError)
async def api_error(request: Request, exc: ApiError):
    ctx = _ctx_of(request)
    if request.method == "POST":
        # Возвращаем на страницу, с которой отправили форму, и показываем ошибку
        path = "/"
        referer = request.headers.get("referer")
        if referer:
            p = urlparse(referer)
            path = p.path + (f"?{p.query}" if p.query else "")
        return ctx.redirect(path, exc.message, "err")
    return ctx.render("error.html", status_code=exc.status, message=exc.message)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return await api_error(request, ApiError(422, "Проверьте введённые данные"))


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": settings.service_name}


# ---------- вход и выход ----------


@app.get("/", include_in_schema=False)
def index(ctx: Ctx = Depends(get_ctx)):
    return ctx.redirect("/sim/tournaments")


@app.get("/login", include_in_schema=False)
def login_page(ctx: Ctx = Depends(get_ctx)):
    return ctx.render("login.html")


def _login(ctx: Ctx, email: str, password: str) -> None:
    t = ctx.call("POST", "/auth/login", json={"email": email, "password": password})
    ctx.set_tokens(t["access_token"], t["refresh_token"])


@app.post("/login", include_in_schema=False)
def login(
    email: str = Form(...), password: str = Form(...), ctx: Ctx = Depends(get_ctx)
):
    _login(ctx, email, password)
    return ctx.redirect("/sim/tournaments")


@app.post("/register", include_in_schema=False)
def register(
    email: str = Form(...),
    password: str = Form(...),
    organizer_code: str = Form(""),
    ctx: Ctx = Depends(get_ctx),
):
    body = {"email": email, "password": password}
    if organizer_code.strip():
        body["organizer_code"] = organizer_code.strip()
    ctx.call("POST", "/auth/register", json=body)
    _login(ctx, email, password)
    return ctx.redirect("/sim/tournaments", "Регистрация прошла успешно")


@app.post("/logout", include_in_schema=False)
def logout(ctx: Ctx = Depends(get_ctx)):
    if ctx.refresh:
        try:
            ctx.call("POST", "/auth/logout", json={"refresh_token": ctx.refresh})
        except (ApiError, NotLoggedIn):
            pass  # токен мог уже протухнуть, это не важно
    ctx.clear_tokens()
    return ctx.redirect("/login")


# ---------- турниры ----------


def _tournaments(ctx: Ctx, nav_mode: str):
    user = ctx.user()
    api_mode = "simulation" if nav_mode == "sim" else "real"
    items = ctx.call("GET", f"/tournaments?mode={api_mode}")
    # Симуляция: любой пользователь. Реальные турниры: только организатор.
    can_create = nav_mode == "sim" or user["role"] == "organizer"
    return ctx.render(
        "tournaments.html",
        mode=nav_mode,
        api_mode=api_mode,
        tournaments=items,
        can_create=can_create,
    )


@app.get("/sim/tournaments", include_in_schema=False)
def sim_tournaments(ctx: Ctx = Depends(get_ctx)):
    return _tournaments(ctx, "sim")


@app.get("/real/tournaments", include_in_schema=False)
def real_tournaments(ctx: Ctx = Depends(get_ctx)):
    return _tournaments(ctx, "real")


@app.post("/tournaments", include_in_schema=False)
def create_tournament(
    name: str = Form(...),
    team_count: int = Form(...),
    best_of: int = Form(...),
    format: str = Form("single"),
    mode: str = Form("simulation"),
    ctx: Ctx = Depends(get_ctx),
):
    ctx.user()
    t = ctx.call(
        "POST",
        "/tournaments",
        json={
            "name": name,
            "team_count": team_count,
            "best_of": best_of,
            "format": format,
            "mode": mode,
        },
    )
    return ctx.redirect(f"/tournaments/{t['id']}")


def _rounds(slots, bracket, title):
    part = [s for s in slots if s["bracket"] == bracket]
    if not part:
        return []
    total = max(s["round_number"] for s in part)
    return [
        {
            "title": title(r, total),
            "slots": [s for s in part if s["round_number"] == r],
        }
        for r in range(1, total + 1)
    ]


def _sections(slots, fmt):
    """Блоки сетки для страницы: одна сетка или верхняя, нижняя и гранд-финал."""
    if fmt == "double":
        return [
            {
                "title": "Верхняя сетка",
                "rounds": _rounds(
                    slots,
                    "upper",
                    lambda r, t: "Финал верхней сетки" if r == t else f"Раунд {r}",
                ),
            },
            {
                "title": "Нижняя сетка",
                "rounds": _rounds(slots, "lower", lambda r, t: f"Раунд {r}"),
            },
            {
                "title": "Гранд-финал",
                "rounds": _rounds(slots, "grand_final", lambda r, t: "Гранд-финал"),
            },
        ]

    def single(r, t):
        return "Финал" if r == t else "Полуфинал" if r == t - 1 else f"Раунд {r}"

    return [{"title": "Сетка", "rounds": _rounds(slots, "upper", single)}]


@app.get("/tournaments/{tournament_id}", include_in_schema=False)
def tournament_page(tournament_id: str, ctx: Ctx = Depends(get_ctx)):
    user = ctx.user()
    t = ctx.call("GET", f"/tournaments/{tournament_id}")
    is_real = t["mode"] == "real"
    is_owner = t["organizer_id"] == user["id"]
    base = {
        "t": t,
        "is_real": is_real,
        "is_owner": is_owner,
        "mode": "real" if is_real else "sim",
    }

    if t["status"] == "registration":
        mine = ctx.call("GET", f"/teams?owner_id={user['id']}&mode={t['mode']}")
        registered = {r["team_id"] for r in t["teams"]}
        # В реальном турнире одна команда на пользователя, в симуляции любое число
        already_in = is_real and any(x["id"] in registered for x in mine)
        free = [
            x for x in mine if len(x["members"]) == 6 and x["id"] not in registered
        ]
        return ctx.render(
            "tournament.html", bracket=False, already_in=already_in, free=free, **base
        )

    b = ctx.call("GET", f"/tournaments/{tournament_id}/bracket")
    standings = ctx.call("GET", f"/tournaments/{tournament_id}/standings")
    return ctx.render(
        "tournament.html",
        bracket=True,
        sections=_sections(b["slots"], t["format"]),
        champion=b["champion_name"],
        standings=standings,
        can_play=is_owner and t["status"] == "in_progress",
        **base,
    )


@app.post("/tournaments/{tournament_id}/register-team", include_in_schema=False)
def register_team(
    tournament_id: str, team_id: str = Form(...), ctx: Ctx = Depends(get_ctx)
):
    ctx.call("POST", f"/tournaments/{tournament_id}/teams", json={"team_id": team_id})
    return ctx.redirect(f"/tournaments/{tournament_id}", "Команда зарегистрирована")


@app.post("/tournaments/{tournament_id}/start", include_in_schema=False)
def start_tournament(tournament_id: str, ctx: Ctx = Depends(get_ctx)):
    ctx.call("POST", f"/tournaments/{tournament_id}/start")
    return ctx.redirect(f"/tournaments/{tournament_id}", "Турнир запущен")


@app.post("/tournaments/{tournament_id}/slots/{slot_id}/play", include_in_schema=False)
def play_slot(tournament_id: str, slot_id: str, ctx: Ctx = Depends(get_ctx)):
    ctx.call("POST", f"/tournaments/{tournament_id}/slots/{slot_id}/play")
    return ctx.redirect(f"/tournaments/{tournament_id}")


@app.post("/tournaments/{tournament_id}/play-round", include_in_schema=False)
def play_round(tournament_id: str, ctx: Ctx = Depends(get_ctx)):
    ctx.call("POST", f"/tournaments/{tournament_id}/play-round")
    return ctx.redirect(f"/tournaments/{tournament_id}")


@app.post(
    "/tournaments/{tournament_id}/slots/{slot_id}/result", include_in_schema=False
)
def submit_result(
    tournament_id: str,
    slot_id: str,
    team1_score: int = Form(...),
    team2_score: int = Form(...),
    ctx: Ctx = Depends(get_ctx),
):
    ctx.call(
        "POST",
        f"/tournaments/{tournament_id}/slots/{slot_id}/result",
        json={"team1_score": team1_score, "team2_score": team2_score},
    )
    return ctx.redirect(f"/tournaments/{tournament_id}")


# ---------- симуляция: команды ----------


@app.get("/sim/teams", include_in_schema=False)
def sim_teams(ctx: Ctx = Depends(get_ctx)):
    user = ctx.user()
    teams = ctx.call("GET", f"/teams?owner_id={user['id']}&mode=simulation")
    return ctx.render("teams.html", mode="sim", teams=teams)


@app.post("/sim/teams", include_in_schema=False)
def create_sim_team(name: str = Form(...), ctx: Ctx = Depends(get_ctx)):
    ctx.user()
    ctx.call("POST", "/teams", json={"name": name, "mode": "simulation"})
    return ctx.redirect("/sim/teams")


@app.post("/teams/{team_id}/members", include_in_schema=False)
def add_member(
    team_id: str,
    nickname: str = Form(...),
    role: str = Form(...),
    mechanics: int = Form(...),
    laning: int = Form(...),
    teamfight: int = Form(...),
    game_sense: int = Form(...),
    teamwork: int = Form(...),
    ctx: Ctx = Depends(get_ctx),
):
    ctx.call(
        "POST",
        f"/teams/{team_id}/members",
        json={
            "nickname": nickname,
            "role": role,
            "mechanics": mechanics,
            "laning": laning,
            "teamfight": teamfight,
            "game_sense": game_sense,
            "teamwork": teamwork,
        },
    )
    return ctx.redirect("/sim/teams")


@app.post("/teams/{team_id}/members/{member_id}/delete", include_in_schema=False)
def delete_member(
    team_id: str,
    member_id: str,
    next: str = Form("/sim/teams"),
    ctx: Ctx = Depends(get_ctx),
):
    ctx.call("DELETE", f"/teams/{team_id}/members/{member_id}")
    return ctx.redirect(_safe_next(next, "/sim/teams"))


@app.post("/teams/{team_id}/power", include_in_schema=False)
def team_power(team_id: str, ctx: Ctx = Depends(get_ctx)):
    p = ctx.call("GET", f"/teams/{team_id}/power")
    return ctx.redirect("/sim/teams", f"Сила команды: {p['team_power']}")


# ---------- реальные игроки: профиль и команда ----------


@app.get("/real/profile", include_in_schema=False)
def real_profile(ctx: Ctx = Depends(get_ctx)):
    user = ctx.user()
    teams = ctx.call("GET", f"/teams?member_id={user['id']}&mode=real")
    invites = ctx.call("GET", "/invitations/mine")
    return ctx.render("profile.html", mode="real", teams=teams, invites=invites)


@app.post("/profile/nickname", include_in_schema=False)
def save_nickname(nickname: str = Form(...), ctx: Ctx = Depends(get_ctx)):
    ctx.call("PUT", "/auth/me/profile", json={"nickname": nickname})
    return ctx.redirect("/real/profile", "Ник сохранён")


@app.post("/profile/avatar", include_in_schema=False)
def upload_avatar(file: UploadFile = File(...), ctx: Ctx = Depends(get_ctx)):
    # Читаем на 1 байт больше лимита: Auth Service ответит 413, если файл велик
    data = file.file.read(1_000_001)
    ctx.call(
        "PUT",
        "/auth/me/avatar",
        files={"file": (file.filename, data, file.content_type)},
    )
    return ctx.redirect("/real/profile", "Фото загружено")


@app.get("/real/team", include_in_schema=False)
def real_team(ctx: Ctx = Depends(get_ctx)):
    user = ctx.user()
    teams = ctx.call("GET", f"/teams?owner_id={user['id']}&mode=real")
    for t in teams:
        t["invitations"] = ctx.call("GET", f"/teams/{t['id']}/invitations")
    return ctx.render("real_team.html", mode="real", teams=teams)


@app.post("/real/team", include_in_schema=False)
def create_real_team(name: str = Form(...), ctx: Ctx = Depends(get_ctx)):
    ctx.user()
    ctx.call("POST", "/teams", json={"name": name, "mode": "real"})
    return ctx.redirect("/real/team")


@app.post("/teams/{team_id}/invite", include_in_schema=False)
def invite(
    team_id: str,
    nickname: str = Form(...),
    role: str = Form("player"),
    ctx: Ctx = Depends(get_ctx),
):
    ctx.call(
        "POST",
        f"/teams/{team_id}/invitations",
        json={"nickname": nickname, "role": role},
    )
    return ctx.redirect("/real/team", "Приглашение отправлено")


@app.post("/invitations/{invitation_id}/accept", include_in_schema=False)
def accept_invite(invitation_id: str, ctx: Ctx = Depends(get_ctx)):
    ctx.call("POST", f"/invitations/{invitation_id}/accept")
    return ctx.redirect("/real/profile", "Вы в команде")


@app.post("/invitations/{invitation_id}/decline", include_in_schema=False)
def decline_invite(invitation_id: str, ctx: Ctx = Depends(get_ctx)):
    ctx.call("POST", f"/invitations/{invitation_id}/decline")
    return ctx.redirect("/real/profile")