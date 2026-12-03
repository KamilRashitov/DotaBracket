import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

STATS = ("mechanics", "laning", "teamfight", "game_sense", "teamwork")

SIMULATION = "simulation"
REAL = "real"


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (
        CheckConstraint("mode IN ('simulation', 'real')", name="ck_teams_mode"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    # UUID пользователя из Auth Service. Внешнего ключа нет: это другая БД.
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    # simulation: участники вписаны вручную; real: приглашённые пользователи
    mode: Mapped[str] = mapped_column(
        String(12), default=SIMULATION, server_default=SIMULATION
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    members: Mapped[list["Member"]] = relationship(
        back_populates="team",
        cascade="all, delete-orphan",
        order_by="Member.created_at",
        lazy="selectin",
    )


class Member(Base):
    __tablename__ = "members"
    __table_args__ = (
        CheckConstraint("role IN ('player', 'coach')", name="ck_members_role"),
        *[
            CheckConstraint(f"{s} BETWEEN 1 AND 100", name=f"ck_members_{s}_range")
            for s in STATS
        ],
        # Не больше одного тренера на команду
        Index(
            "uq_members_one_coach",
            "team_id",
            unique=True,
            postgresql_where=text("role = 'coach'"),
        ),
        # Ник «гостевого» участника уникален, регистр не важен.
        # У реальных участников ник уникален в Auth Service.
        Index(
            "uq_members_nickname_lower",
            text("lower(nickname)"),
            unique=True,
            postgresql_where=text("user_id IS NULL"),
        ),
        # Один пользователь состоит не больше чем в одной команде
        Index(
            "uq_members_user",
            "user_id",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    # UUID пользователя из Auth Service (NULL у «гостевых» участников)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    nickname: Mapped[str] = mapped_column(String(50))
    role: Mapped[str] = mapped_column(String(10))  # player | coach
    # Характеристики есть только у участников симуляционных команд
    mechanics: Mapped[int | None] = mapped_column(Integer, nullable=True)
    laning: Mapped[int | None] = mapped_column(Integer, nullable=True)
    teamfight: Mapped[int | None] = mapped_column(Integer, nullable=True)
    game_sense: Mapped[int | None] = mapped_column(Integer, nullable=True)
    teamwork: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    team: Mapped[Team] = relationship(back_populates="members")


class Invitation(Base):
    __tablename__ = "invitations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'declined')", name="ck_invitations_status"
        ),
        CheckConstraint("role IN ('player', 'coach')", name="ck_invitations_role"),
        # Одному пользователю в одну команду одно активное приглашение
        Index(
            "uq_invitations_pending",
            "team_id",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    # Приглашённый пользователь (UUID из Auth Service) и снимок его ника
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    nickname: Mapped[str] = mapped_column(String(30))
    role: Mapped[str] = mapped_column(String(10))  # player | coach
    status: Mapped[str] = mapped_column(String(10), default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    team: Mapped[Team] = relationship(lazy="joined")

    @property
    def team_name(self) -> str:
        return self.team.name