import secrets
import uuid
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.errors import AppError
from app.security import decode_token

bearer = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    id: uuid.UUID
    role: str


@dataclass
class Viewer:
    """Кто смотрит: анонимный, пользователь или другой наш сервис."""

    user_id: uuid.UUID | None = None
    internal: bool = False


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> CurrentUser:
    """Достаёт пользователя из access-токена. В БД Auth Service не ходим."""
    if creds is None:
        raise AppError(401, "not_authenticated", "Missing bearer token")

    payload = decode_token(creds.credentials, "access")
    return CurrentUser(id=uuid.UUID(payload["sub"]), role=payload.get("role", "user"))


def get_viewer(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Viewer:
    key = request.headers.get("x-internal-key")
    if key and secrets.compare_digest(
        key.encode("utf-8"), settings.internal_key.encode("utf-8")
    ):
        return Viewer(internal=True)
    if creds is None:
        return Viewer()
    payload = decode_token(creds.credentials, "access")
    return Viewer(user_id=uuid.UUID(payload["sub"]))