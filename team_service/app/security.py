import jwt

from app.config import settings
from app.errors import AppError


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