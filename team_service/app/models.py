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


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    # UUID пользователя из Auth Service. Внешнего ключа нет: это другая БД.
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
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
        # Ник уникален среди всех участников, регистр не важен
        Index("uq_members_nickname_lower", text("lower(nickname)"), unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    nickname: Mapped[str] = mapped_column(String(50))
    role: Mapped[str] = mapped_column(String(10))  # player | coach
    mechanics: Mapped[int] = mapped_column(Integer)
    laning: Mapped[int] = mapped_column(Integer)
    teamfight: Mapped[int] = mapped_column(Integer)
    game_sense: Mapped[int] = mapped_column(Integer)
    teamwork: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    team: Mapped[Team] = relationship(back_populates="members")