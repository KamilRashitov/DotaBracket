import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings
from app.errors import AppError


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _encode(payload: dict) -> str:
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: uuid.UUID, role: str) -> str:
    now = _now()
    return _encode(
        {
            "sub": str(user_id),
            "role": role,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=settings.access_token_minutes),
        }
    )


def create_refresh_token(user_id: uuid.UUID) -> tuple[str, uuid.UUID, datetime]:
    """Возвращает (токен, jti, время истечения). jti и срок сохраняем в БД."""
    now = _now()
    jti = uuid.uuid4()
    expires_at = now + timedelta(days=settings.refresh_token_days)
    token = _encode(
        {
            "sub": str(user_id),
            "type": "refresh",
            "jti": str(jti),
            "iat": now,
            "exp": expires_at,
        }
    )
    return token, jti, expires_at


def decode_token(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except jwt.ExpiredSignatureError:
        raise AppError(401, "token_expired", "Token has expired")
    except jwt.InvalidTokenError:
        raise AppError(401, "invalid_token", "Invalid token")

    if payload.get("type") != expected_type:
        raise AppError(401, "invalid_token", "Wrong token type")
    return payload