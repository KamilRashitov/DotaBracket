import httpx

from app.config import settings
from app.errors import AppError


def get_team(team_id) -> dict:
    """Запрос в Team Service. Если он недоступен, отвечаем 503."""
    try:
        response = httpx.get(
            f"{settings.team_service_url}/teams/{team_id}",
            timeout=settings.http_timeout,
        )
    except httpx.HTTPError:
        raise AppError(503, "team_service_unavailable", "Team service is unavailable")

    if response.status_code == 404:
        raise AppError(404, "team_not_found", "Team not found")
    if response.status_code != 200:
        raise AppError(503, "team_service_unavailable", "Team service error")
    return response.json()