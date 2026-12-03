import secrets
import uuid

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import get_current_user
from app.errors import AppError
from app.models import RefreshToken, User
from app.schemas import (
    LoginRequest,
    ProfileUpdate,
    PublicUser,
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

MAX_AVATAR_BYTES = 1_000_000  # 1 МБ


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


def _image_type(data: bytes) -> str | None:
    """Тип картинки по первым байтам файла (расширению и заголовку не верим)."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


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


@router.put("/me/profile", response_model=UserOut)
def update_profile(
    data: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    taken = db.scalar(
        select(User.id).where(
            func.lower(User.nickname) == data.nickname.lower(), User.id != user.id
        )
    )
    if taken is not None:
        raise AppError(409, "nickname_taken", "Nickname is already taken")

    user.nickname = data.nickname
    try:
        db.commit()
    except IntegrityError:  # гонка: ник заняли между проверкой и записью
        db.rollback()
        raise AppError(409, "nickname_taken", "Nickname is already taken")
    return user


@router.put("/me/avatar", response_model=UserOut)
def upload_avatar(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Читаем на 1 байт больше лимита, чтобы понять, что файл слишком большой
    data = file.file.read(MAX_AVATAR_BYTES + 1)
    if len(data) > MAX_AVATAR_BYTES:
        raise AppError(413, "file_too_large", "Avatar must be at most 1 MB")
    content_type = _image_type(data)
    if content_type is None:
        raise AppError(415, "unsupported_image", "Only JPEG and PNG are allowed")

    user.avatar = data
    user.avatar_type = content_type
    db.commit()
    return user


@router.get("/users/{user_id}/avatar")
def get_avatar(user_id: uuid.UUID, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None or user.avatar_type is None:
        raise AppError(404, "not_found", "Avatar not found")
    return Response(
        content=user.avatar,
        media_type=user.avatar_type,
        headers={"Cache-Control": "no-cache"},
    )

@router.get("/users/by-nickname/{nickname}", response_model=PublicUser)
def get_user_by_nickname(nickname: str, db: Session = Depends(get_db)):
    """Нужен Team Service, чтобы пригласить игрока по нику."""
    user = db.scalar(select(User).where(func.lower(User.nickname) == nickname.lower()))
    if user is None:
        raise AppError(404, "user_not_found", "User not found")
    return user