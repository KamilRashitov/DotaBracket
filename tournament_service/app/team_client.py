import httpx

from app.config import settings
from app.errors import AppError

INTERNAL = {"X-Internal-Key": settings.internal_key}
def get_team(team_id) -> dict:
    """Данные команды из Team Service. Если он недоступен, отвечаем 503."""
    try:
        response = httpx.get(
            f"{settings.team_service_url}/teams/{team_id}",
            timeout=settings.http_timeout,
            headers=INTERNAL
        )
    except httpx.HTTPError:
        raise AppError(503, "team_service_unavailable", "Team service is unavailable")

    if response.status_code == 404:
        raise AppError(404, "team_not_found", "Team not found")
    if response.status_code != 200:
        raise AppError(503, "team_service_unavailable", "Team service error")
    return response.json()


def get_power(team_id) -> float:
    """Сила команды из Team Service (GET /teams/{id}/power)."""
    try:
        response = httpx.get(
            f"{settings.team_service_url}/teams/{team_id}/power",
            timeout=settings.http_timeout,
            headers=INTERNAL
        )
    except httpx.HTTPError:
        raise AppError(503, "team_service_unavailable", "Team service is unavailable")

    if response.status_code == 404:
        raise AppError(404, "team_not_found", "Team not found")
    if response.status_code == 409:
        raise AppError(
            409, "team_incomplete", "Team is no longer complete (5 players and 1 coach)"
        )
    if response.status_code != 200:
        raise AppError(503, "team_service_unavailable", "Team service error")
    return response.json()["team_power"]