import httpx
from fastapi import APIRouter, Request, Response

from app.config import settings
from app.errors import AppError
from app.security import decode_access_token

router = APIRouter()

# Первый сегмент пути -> адрес сервиса
SERVICES = {
    "auth": settings.auth_service_url,
    "teams": settings.team_service_url,
    "tournaments": settings.tournament_service_url,
    "matches": settings.match_service_url,
    "invitations": settings.team_service_url,
}

# Какие методы пропускаем наружу.
# /matches: только чтение. POST /matches вызывает Tournament Service
# внутри сети, снаружи он не нужен.
ALLOWED_METHODS = {
    "auth": {"GET", "POST","PUT"},
    "teams": {"GET", "POST", "DELETE"},
    "tournaments": {"GET", "POST"},
    "matches": {"GET"},
    "invitations": {"GET", "POST"},
}

# Эндпоинты, которым токен не нужен
PUBLIC_POST = {"/auth/register", "/auth/login", "/auth/refresh", "/auth/logout"}

# Заголовки, которые не пересылаем дальше
SKIP_HEADERS = {"host", "content-length", "connection", "x-internal-key"}


def is_public(method: str, path: str) -> bool:
    if method == "POST" and path in PUBLIC_POST:
        return True
    # Фото открыто: тег <img> не умеет отправлять заголовок Authorization
    if method == "GET" and path.startswith("/auth/users/") and path.endswith("/avatar"):
        return True
    # Чтение команд, турниров и матчей открыто (кроме остального /auth)
    return method == "GET" and not path.startswith("/auth")

def check_token(request: Request) -> None:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AppError(401, "not_authenticated", "Missing bearer token")
    decode_access_token(token)


@router.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
async def proxy(path: str, request: Request):
    prefix = path.split("/")[0]
    base_url = SERVICES.get(prefix)
    if base_url is None:
        raise AppError(404, "not_found", "Route not found")
    if request.method not in ALLOWED_METHODS[prefix]:
        raise AppError(405, "method_not_allowed", "Method not allowed")

    full_path = request.url.path
    if not is_public(request.method, full_path.rstrip("/")):
        check_token(request)

    headers = {
        k: v for k, v in request.headers.items() if k.lower() not in SKIP_HEADERS
    }
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout) as client:
            response = await client.request(
                request.method,
                base_url + full_path,
                params=request.query_params,
                content=await request.body(),
                headers=headers,
            )
    except httpx.HTTPError:  # недоступен, таймаут, обрыв соединения
        raise AppError(
            503, "service_unavailable", f"Service '{prefix}' is unavailable"
        )

    # Ответ сервиса (в том числе его ошибки) отдаём как есть
    return Response(
        content=response.content,
        status_code=response.status_code,
        media_type=response.headers.get("content-type"),
    )