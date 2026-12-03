import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    organizer_code: str | None = None

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, v: str) -> str:
        # bcrypt умеет хешировать не больше 72 байт
        if len(v.encode("utf-8")) > 72:
            raise ValueError("password must be at most 72 bytes")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # 3-30 символов: латиница, цифры, _ . -
    nickname: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,30}$")


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # секунд до истечения access-токена


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    role: str
    nickname: str | None
    has_avatar: bool
    created_at: datetime

class PublicUser(BaseModel):
    """Публичные данные пользователя (без email)."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nickname: str
    has_avatar: bool