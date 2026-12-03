import httpx

from app.config import settings
from app.errors import AppError


def create_match(payload: dict) -> dict:
    """Просим Match Service сыграть матч. Если он недоступен, отвечаем 503."""
    try:
        response = httpx.post(
            f"{settings.match_service_url}/matches",
            json=payload,
            timeout=settings.http_timeout,
        )
    except httpx.HTTPError:
        raise AppError(503, "match_service_unavailable", "Match service is unavailable")

    if response.status_code != 201:
        raise AppError(503, "match_service_unavailable", "Match service error")
    return response.json()