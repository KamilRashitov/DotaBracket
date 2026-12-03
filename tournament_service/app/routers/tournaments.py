import uuid
from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import false, or_, select
from sqlalchemy.orm import Session

from app.bracket import build_bracket
from app.db import get_db
from app.deps import CurrentUser, get_current_user, get_optional_user
from app.errors import AppError
from app.match_client import create_manual_match, create_match
from app.models import (
    FINISHED,
    IN_PROGRESS,
    REGISTRATION,
    BracketSlot,
    Tournament,
    TournamentTeam,
)
from app.schemas import (
    BracketOut,
    RegisterTeamRequest,
    ResultRequest,
    SlotOut,
    StandingOut,
    TournamentCreate,
    TournamentOut,
)
from app.team_client import get_power, get_team

router = APIRouter(prefix="/tournaments", tags=["tournaments"])


# ---------- вспомогательные функции ----------


def _get_tournament(db: Session, tournament_id: uuid.UUID) -> Tournament:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise AppError(404, "not_found", "Tournament not found")
    return tournament

def _get_visible_tournament(
    db: Session, tournament_id: uuid.UUID, viewer: CurrentUser | None
) -> Tournament:
    """Симуляционный турнир виден только создателю."""
    tournament = _get_tournament(db, tournament_id)
    if tournament.mode == "simulation" and (
        viewer is None or viewer.id != tournament.organizer_id
    ):
        raise AppError(404, "not_found", "Tournament not found")
    return tournament


def _get_running_tournament(
    db: Session, tournament_id: uuid.UUID, user: CurrentUser, mode: str
) -> Tournament:
    """Турнир, в котором создатель может играть матчи или вводить счёт."""
    tournament = _get_tournament(db, tournament_id)
    if tournament.organizer_id != user.id:
        raise AppError(403, "forbidden", "Only the tournament creator can do this")
    if tournament.mode != mode:
        raise AppError(
            409, "wrong_mode", f"This action is only for {mode} tournaments"
        )
    if tournament.status != IN_PROGRESS:
        raise AppError(409, "wrong_status", "Tournament is not in progress")
    return tournament


def _get_slot(db: Session, tournament: Tournament, slot_id: uuid.UUID) -> BracketSlot:
    slot = db.get(BracketSlot, slot_id)
    if slot is None or slot.tournament_id != tournament.id:
        raise AppError(404, "not_found", "Slot not found")
    return slot


def _ensure_ready(slot: BracketSlot) -> None:
    if slot.match_id is not None:
        raise AppError(409, "already_played", "This match is already played")
    if slot.team1_id is None or slot.team2_id is None:
        raise AppError(
            409, "slot_not_ready", "Both teams must be known before the match"
        )


def _all_slots(db: Session, tournament_id: uuid.UUID) -> list[BracketSlot]:
    return list(
        db.scalars(
            select(BracketSlot)
            .where(BracketSlot.tournament_id == tournament_id)
            .order_by(BracketSlot.round_number, BracketSlot.slot_number)
        ).all()
    )


def _bracket_out(db: Session, tournament: Tournament) -> BracketOut:
    names = {t.team_id: t.team_name for t in tournament.teams}
    return BracketOut(
        tournament_id=tournament.id,
        status=tournament.status,
        champion_id=tournament.champion_id,
        champion_name=names.get(tournament.champion_id),
        slots=[
            SlotOut(
                id=s.id,
                bracket=s.bracket,
                round_number=s.round_number,
                slot_number=s.slot_number,
                team1_id=s.team1_id,
                team1_name=names.get(s.team1_id),
                team2_id=s.team2_id,
                team2_name=names.get(s.team2_id),
                next_slot_id=s.next_slot_id,
                next_slot_side=s.next_slot_side,
                loser_next_slot_id=s.loser_next_slot_id,
                loser_next_slot_side=s.loser_next_slot_side,
                match_id=s.match_id,
                team1_score=s.team1_score,
                team2_score=s.team2_score,
                winner_id=s.winner_id,
                winner_name=names.get(s.winner_id),
            )
            for s in _all_slots(db, tournament.id)
        ],
    )

def _put_team(db: Session, slot_id: uuid.UUID, side: str, team_id: uuid.UUID) -> None:
    target = db.get(BracketSlot, slot_id)
    if side == "team1":
        target.team1_id = team_id
    else:
        target.team2_id = team_id


def _apply_result(
    db: Session, tournament: Tournament, slot: BracketSlot, match: dict
) -> None:
    """Записываем результат матча в слот и двигаем победителя и проигравшего.

    Общий код для симуляции и ручного ввода счёта.
    """
    winner_id = uuid.UUID(match["winner_id"])
    loser_id = slot.team2_id if winner_id == slot.team1_id else slot.team1_id

    slot.match_id = uuid.UUID(match["id"])
    slot.team1_score = match["team1_score"]
    slot.team2_score = match["team2_score"]
    slot.winner_id = winner_id

    if slot.next_slot_id is None:
        # Это финал (в single финал верхней сетки, в double гранд-финал)
        tournament.status = FINISHED
        tournament.champion_id = winner_id
    else:
        _put_team(db, slot.next_slot_id, slot.next_slot_side, winner_id)

    # Только double: проигравший верхней сетки падает в нижнюю
    if slot.loser_next_slot_id is not None:
        _put_team(db, slot.loser_next_slot_id, slot.loser_next_slot_side, loser_id)

    db.commit()

def _play_slot(db: Session, tournament: Tournament, slot: BracketSlot) -> None:
    """Симуляция: силы -> Match Service -> результат -> следующий слот."""
    _ensure_ready(slot)

    power1 = get_power(slot.team1_id)
    power2 = get_power(slot.team2_id)

    match = create_match(
        {
            "tournament_id": str(tournament.id),
            "slot_id": str(slot.id),
            "team1_id": str(slot.team1_id),
            "team2_id": str(slot.team2_id),
            "team1_power": power1,
            "team2_power": power2,
            "best_of": tournament.best_of,
        }
    )
    _apply_result(db, tournament, slot, match)


# ---------- турниры и регистрация ----------


@router.post("", response_model=TournamentOut, status_code=201)
def create_tournament(
    data: TournamentCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),

):
    # Симуляция: песочница для любого пользователя. Реальный турнир: только организатор.
    if data.mode == "real" and user.role != "organizer":
        raise AppError(403, "forbidden", "Only organizers can create real tournaments")

    tournament = Tournament(
        name=data.name.strip(),
        organizer_id=user.id,
        mode=data.mode,
        format=data.format,
        team_count=data.team_count,
        best_of=data.best_of,
    )
    db.add(tournament)
    db.commit()
    db.refresh(tournament)
    return tournament


@router.get("", response_model=list[TournamentOut])
def list_tournaments(
    mode: Literal["simulation", "real"] | None = None,
    viewer: CurrentUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    mine = Tournament.organizer_id == viewer.id if viewer else false()
    stmt = (
        select(Tournament)
        .where(or_(Tournament.mode == "real", mine))
        .order_by(Tournament.created_at.desc())
    )
    if mode is not None:
        stmt = stmt.where(Tournament.mode == mode)
    return db.scalars(stmt).all()


@router.get("/{tournament_id}", response_model=TournamentOut)
def get_tournament(
    tournament_id: uuid.UUID,
    viewer: CurrentUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return _get_visible_tournament(db, tournament_id, viewer)


@router.post("/{tournament_id}/teams", response_model=TournamentOut, status_code=201)
def register_team(
    tournament_id: uuid.UUID,
    data: RegisterTeamRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tournament = _get_visible_tournament(db, tournament_id, user)

    if tournament.status != REGISTRATION:
        raise AppError(409, "registration_closed", "Registration is closed")
    if len(tournament.teams) >= tournament.team_count:
        raise AppError(409, "tournament_full", "Tournament is full")
    if any(t.team_id == data.team_id for t in tournament.teams):
        raise AppError(409, "already_registered", "Team is already registered")
    # Одна команда от пользователя: только в реальных турнирах.
    # В симуляции (песочнице) создатель записывает сколько угодно своих команд.
    if tournament.mode == "real" and any(t.owner_id == user.id for t in tournament.teams):
        raise AppError(
            409,
            "owner_already_registered",
            "You have already registered a team in this tournament",
        )

    # Данные команды берём у Team Service
    team = get_team(data.team_id)

    if team["owner_id"] != str(user.id):
        raise AppError(403, "forbidden", "Only the team owner can register the team")
    # Режимы не смешиваются: симуляционная команда в симуляцию, реальная в реальный
    if team.get("mode") != tournament.mode:
        raise AppError(
            409,
            "wrong_mode",
            f"This is a {tournament.mode} tournament: only {tournament.mode} teams can join",
        )

    players = sum(1 for m in team["members"] if m["role"] == "player")
    has_coach = any(m["role"] == "coach" for m in team["members"])
    if players != 5 or not has_coach:
        raise AppError(
            409,
            "team_incomplete",
            "Team must have 5 players and 1 coach",
            {"players": players, "has_coach": has_coach},
        )

    tournament.teams.append(
        TournamentTeam(
            team_id=data.team_id,
            team_name=team["name"],
            # В симуляции NULL: ограничение «одна команда на владельца» не действует
            owner_id=user.id if tournament.mode == "real" else None,
        )
    )
    db.commit()
    return tournament


@router.post("/{tournament_id}/start", response_model=TournamentOut)
def start_tournament(
    tournament_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tournament = _get_tournament(db, tournament_id)

    if tournament.organizer_id != user.id:
        raise AppError(403, "forbidden", "Only the tournament creator can start it")
    if tournament.status != REGISTRATION:
        raise AppError(409, "wrong_status", "Tournament is already started")
    if len(tournament.teams) != tournament.team_count:
        raise AppError(
            409,
            "tournament_not_full",
            "Not enough teams to start",
            {"registered": len(tournament.teams), "required": tournament.team_count},
        )

    slots = build_bracket(
        tournament.id, [t.team_id for t in tournament.teams], tournament.format
    )
    db.add_all(slots)
    tournament.status = IN_PROGRESS
    db.commit()
    return tournament


# ---------- сетка, игра, ввод счёта, итоги ----------


@router.get("/{tournament_id}/bracket", response_model=BracketOut)
def get_bracket(
    tournament_id: uuid.UUID,
    viewer: CurrentUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    tournament = _get_visible_tournament(db, tournament_id, viewer)
    if tournament.status == REGISTRATION:
        raise AppError(409, "bracket_not_created", "Tournament has not started yet")
    return _bracket_out(db, tournament)


@router.post("/{tournament_id}/slots/{slot_id}/play", response_model=BracketOut)
def play_slot(
    tournament_id: uuid.UUID,
    slot_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Кнопка «Играть» (только симуляция): сыграть один матч."""
    tournament = _get_running_tournament(db, tournament_id, user, "simulation")
    slot = _get_slot(db, tournament, slot_id)
    _play_slot(db, tournament, slot)
    return _bracket_out(db, tournament)


@router.post("/{tournament_id}/play-round", response_model=BracketOut)
def play_round(
    tournament_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """«Сыграть раунд» (только симуляция): все матчи, готовые к игре.

    Матч готов, когда известны обе команды. В single это ровно текущий раунд,
    в double могут играться матчи верхней и нижней сеток вместе.
    """
    tournament = _get_running_tournament(db, tournament_id, user, "simulation")

    ready = [
        s
        for s in _all_slots(db, tournament.id)
        if s.match_id is None and s.team1_id and s.team2_id
    ]
    if not ready:
        raise AppError(409, "nothing_to_play", "No matches are ready to play")

    for slot in ready:
        _play_slot(db, tournament, slot)
    return _bracket_out(db, tournament)


@router.post("/{tournament_id}/slots/{slot_id}/result", response_model=BracketOut)
def submit_result(
    tournament_id: uuid.UUID,
    slot_id: uuid.UUID,
    data: ResultRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Реальный турнир: создатель вводит счёт сыгранного матча."""
    tournament = _get_running_tournament(db, tournament_id, user, "real")
    slot = _get_slot(db, tournament, slot_id)
    _ensure_ready(slot)

    wins_needed = tournament.best_of // 2 + 1
    high = max(data.team1_score, data.team2_score)
    low = min(data.team1_score, data.team2_score)
    if high != wins_needed or low >= wins_needed:
        raise AppError(
            422,
            "invalid_score",
            f"For BO{tournament.best_of} the winner must have exactly {wins_needed} win(s)",
        )

    match = create_manual_match(
        {
            "tournament_id": str(tournament.id),
            "slot_id": str(slot.id),
            "team1_id": str(slot.team1_id),
            "team2_id": str(slot.team2_id),
            "best_of": tournament.best_of,
            "team1_score": data.team1_score,
            "team2_score": data.team2_score,
        }
    )
    _apply_result(db, tournament, slot, match)
    return _bracket_out(db, tournament)


@router.get("/{tournament_id}/standings", response_model=list[StandingOut])
def get_standings(
    tournament_id: uuid.UUID,
    viewer: CurrentUser | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Итоговая таблица."""
    tournament = _get_visible_tournament(db, tournament_id, viewer)
    if tournament.status == REGISTRATION:
        raise AppError(409, "bracket_not_created", "Tournament has not started yet")

    rows = {
        t.team_id: {
            "team_id": t.team_id,
            "team_name": t.team_name,
            "reached_round": 1,
            "wins": 0,
            "losses": 0,
            "matches_played": 0,
            "is_champion": t.team_id == tournament.champion_id,
        }
        for t in tournament.teams
    }
    grand_final_loser = None
    lower_exit_round: dict[uuid.UUID, int] = {}

    for slot in _all_slots(db, tournament.id):
        for team_id in (slot.team1_id, slot.team2_id):
            if team_id is not None:
                rows[team_id]["reached_round"] = max(
                    rows[team_id]["reached_round"], slot.round_number
                )
        if slot.winner_id is not None:
            loser_id = slot.team2_id if slot.winner_id == slot.team1_id else slot.team1_id
            rows[slot.winner_id]["wins"] += 1
            rows[loser_id]["losses"] += 1
            rows[slot.winner_id]["matches_played"] += 1
            rows[loser_id]["matches_played"] += 1
            if slot.bracket == "grand_final":
                grand_final_loser = loser_id
            elif slot.bracket == "lower":
                lower_exit_round[loser_id] = slot.round_number

    if tournament.format == "double":
        # Не выбывшая команда получает 99: она выше всех выбывших
        def key(r):
            return (
                r["is_champion"],
                r["team_id"] == grand_final_loser,
                lower_exit_round.get(r["team_id"], 99),
                r["wins"],
            )
    else:
        def key(r):
            return (r["is_champion"], r["reached_round"], r["wins"])

    ordered = sorted(rows.values(), key=key, reverse=True)
    return [StandingOut(place=i, **r) for i, r in enumerate(ordered, start=1)]