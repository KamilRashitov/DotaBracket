import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

PENDING = "pending"
FINISHED = "finished"


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # UUID из Tournament Service (внешних ключей нет: другая БД)
    tournament_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    # Один слот сетки = один матч (на этом держится идемпотентность)
    slot_id: Mapped[uuid.UUID] = mapped_column(Uuid, unique=True)
    team1_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    team2_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    # Снимок силы команд на момент матча
    team1_power: Mapped[float | None] = mapped_column(Float, nullable=True)
    team2_power: Mapped[float | None] = mapped_column(Float, nullable=True)
    best_of: Mapped[int] = mapped_column(Integer)  # 1 | 3
    status: Mapped[str] = mapped_column(String(20), default=PENDING)
    team1_score: Mapped[int] = mapped_column(Integer, default=0)
    team2_score: Mapped[int] = mapped_column(Integer, default=0)
    winner_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    games: Mapped[list["MatchGame"]] = relationship(
        cascade="all, delete-orphan",
        order_by="MatchGame.game_number",
        lazy="selectin",
    )


class MatchGame(Base):
    """Одна карта внутри матча (в BO3 их 2 или 3)."""

    __tablename__ = "match_games"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("matches.id", ondelete="CASCADE"), index=True
    )
    game_number: Mapped[int] = mapped_column(Integer)
    team1_roll: Mapped[float] = mapped_column(Float)  # power * uniform(0.85, 1.15)
    team2_roll: Mapped[float] = mapped_column(Float)
    winner_id: Mapped[uuid.UUID] = mapped_column(Uuid)