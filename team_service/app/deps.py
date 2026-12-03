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
    """Достаёт пользователя из access-токена. В БД Auth Service не ходим."""
    if creds is None:
        raise AppError(401, "not_authenticated", "Missing bearer token")

    payload = decode_token(creds.credentials, "access")
    return CurrentUser(id=uuid.UUID(payload["sub"]), role=payload.get("role", "user"))