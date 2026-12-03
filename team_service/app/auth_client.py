import httpx

from app.config import settings
from app.errors import AppError


def find_user_by_nickname(nickname: str) -> dict:
    """Ищем пользователя по нику в Auth Service. Если он недоступен, 503."""
    try:
        response = httpx.get(
            f"{settings.auth_service_url}/auth/users/by-nickname/{nickname}",
            timeout=settings.http_timeout,
        )
    except httpx.HTTPError:
        raise AppError(503, "auth_service_unavailable", "Auth service is unavailable")

    if response.status_code == 404:
        raise AppError(404, "user_not_found", "No user with this nickname")
    if response.status_code != 200:
        raise AppError(503, "auth_service_unavailable", "Auth service error")
    return response.json()