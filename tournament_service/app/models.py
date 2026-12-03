import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

# Статусы турнира
REGISTRATION = "registration"
IN_PROGRESS = "in_progress"
FINISHED = "finished"
CANCELLED = "cancelled"


class Tournament(Base):
    __tablename__ = "tournaments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    # UUID пользователя из Auth Service (внешнего ключа нет: другая БД)
    organizer_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    team_count: Mapped[int] = mapped_column(Integer)  # 4 | 8 | 16
    best_of: Mapped[int] = mapped_column(Integer)  # 1 | 3
    status: Mapped[str] = mapped_column(String(20), default=REGISTRATION)
    mode: Mapped[str] = mapped_column(
        String(12), default="simulation", server_default="simulation"
    )
    format: Mapped[str] = mapped_column(
        String(10), default="single", server_default="single"
    )
    # Чемпион появляется после финала
    champion_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    teams: Mapped[list["TournamentTeam"]] = relationship(
        cascade="all, delete-orphan",
        order_by="TournamentTeam.created_at",
        lazy="selectin",
    )

class TournamentTeam(Base):
    __tablename__ = "tournament_teams"
    __table_args__ = (
        UniqueConstraint("tournament_id", "team_id", name="uq_tournament_team"),
        # Один пользователь = одна команда на турнир
        UniqueConstraint("tournament_id", "owner_id", name="uq_tournament_owner"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tournament_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tournaments.id", ondelete="CASCADE"), index=True
    )
    # UUID команды из Team Service (внешнего ключа нет: другая БД)
    team_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    # Владелец команды (UUID из Auth Service). У старых записей может быть NULL.
    owner_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    # Снимок названия на момент регистрации, чтобы сетка читалась без Team Service
    team_name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

class BracketSlot(Base):
    """Один слот сетки = один матч. Нумерация раундов и слотов с 1."""

    __tablename__ = "bracket_slots"
    __table_args__ = (
        UniqueConstraint(
            "tournament_id", "bracket", "round_number", "slot_number",
            name="uq_bracket_slot",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tournament_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tournaments.id", ondelete="CASCADE"), index=True
    )
    round_number: Mapped[int] = mapped_column(Integer)
    slot_number: Mapped[int] = mapped_column(Integer)
    # upper | lower | grand_final
    bracket: Mapped[str] = mapped_column(
        String(12), default="upper", server_default="upper"
    )
    team1_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    team2_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    # Куда попадёт победитель: id следующего слота и сторона (team1 | team2)
    next_slot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    next_slot_side: Mapped[str | None] = mapped_column(String(5), nullable=True)
    # Куда попадёт проигравший (только верхняя сетка в double)
    loser_next_slot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    loser_next_slot_side: Mapped[str | None] = mapped_column(String(5), nullable=True)
    # Результат матча (копия из Match Service, чтобы читать сетку без запроса)
    match_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    winner_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    team1_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team2_score: Mapped[int | None] = mapped_column(Integer, nullable=True)