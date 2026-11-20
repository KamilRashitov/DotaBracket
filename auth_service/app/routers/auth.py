import secrets
import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import get_current_user
from app.errors import AppError
from app.models import RefreshToken, User
from app.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserOut,
)
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_tokens(db: Session, user: User) -> TokenPair:
    access = create_access_token(user.id, user.role)
    refresh, jti, expires_at = create_refresh_token(user.id)
    db.add(RefreshToken(jti=jti, user_id=user.id, expires_at=expires_at))
    db.commit()
    return TokenPair(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    email = data.email.lower()

    role = "user"
    if data.organizer_code is not None:
        # compare_digest защищает от подбора кода по времени ответа
        if not secrets.compare_digest(
            data.organizer_code.encode("utf-8"),
            settings.organizer_invite_code.encode("utf-8"),
        ):
            raise AppError(403, "invalid_organizer_code", "Invalid organizer code")
        role = "organizer"

    if db.scalar(select(User).where(User.email == email)) is not None:
        raise AppError(409, "email_taken", "Email is already registered")

    user = User(email=email, password_hash=hash_password(data.password), role=role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # гонка: два запроса с одним email одновременно
        db.rollback()
        raise AppError(409, "email_taken", "Email is already registered")
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenPair)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    # Одно и то же сообщение для "нет пользователя" и "неверный пароль",
    # чтобы нельзя было узнать, какие email зарегистрированы
    if user is None or not verify_password(data.password, user.password_hash):
        raise AppError(401, "invalid_credentials", "Invalid email or password")
    return _issue_tokens(db, user)


@router.post("/refresh", response_model=TokenPair)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    payload = decode_token(data.refresh_token, "refresh")
    stored = db.get(RefreshToken, uuid.UUID(payload["jti"]))
    if stored is None or stored.revoked:
        raise AppError(401, "invalid_token", "Refresh token is revoked")

    user = db.get(User, stored.user_id)
    if user is None:
        raise AppError(401, "invalid_token", "User not found")

    # Rotation: старый refresh-токен гасим, выдаём новую пару
    stored.revoked = True
    return _issue_tokens(db, user)


@router.post("/logout", status_code=204)
def logout(data: RefreshRequest, db: Session = Depends(get_db)) -> Response:
    payload = decode_token(data.refresh_token, "refresh")
    stored = db.get(RefreshToken, uuid.UUID(payload["jti"]))
    if stored is not None and not stored.revoked:
        stored.revoked = True
        db.commit()
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user