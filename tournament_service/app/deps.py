import uuid
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.errors import AppError
from app.security import decode_token

bearer = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    id: uuid.UUID
    role: str


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> CurrentUser:
    """Достаёт пользователя из access-токена. В Auth Service не ходим."""
    if creds is None:
        raise AppError(401, "not_authenticated", "Missing bearer token")

    payload = decode_token(creds.credentials, "access")
    return CurrentUser(id=uuid.UUID(payload["sub"]), role=payload.get("role", "user"))


def require_organizer(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != "organizer":
        raise AppError(403, "forbidden", "Only organizers can do this")
    return user

def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> CurrentUser | None:
    """Для публичного чтения: без токена вернёт None, с плохим токеном 401."""
    if creds is None:
        return None
    payload = decode_token(creds.credentials, "access")
    return CurrentUser(id=uuid.UUID(payload["sub"]), role=payload.get("role", "user"))