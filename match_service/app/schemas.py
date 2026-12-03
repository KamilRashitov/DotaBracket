import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MatchCreate(BaseModel):
    tournament_id: uuid.UUID
    slot_id: uuid.UUID
    team1_id: uuid.UUID
    team2_id: uuid.UUID
    team1_power: float = Field(gt=0)
    team2_power: float = Field(gt=0)
    best_of: Literal[1, 3]


class MatchManualCreate(BaseModel):
    """Матч сыгран в реальности, счёт ввёл организатор."""

    tournament_id: uuid.UUID
    slot_id: uuid.UUID
    team1_id: uuid.UUID
    team2_id: uuid.UUID
    best_of: Literal[1, 3]
    team1_score: int = Field(ge=0, le=2)
    team2_score: int = Field(ge=0, le=2)


class GameOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    game_number: int
    team1_roll: float
    team2_roll: float
    winner_id: uuid.UUID


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tournament_id: uuid.UUID
    slot_id: uuid.UUID
    team1_id: uuid.UUID
    team2_id: uuid.UUID
    team1_power: float | None
    team2_power: float | None
    best_of: int
    status: str
    team1_score: int
    team2_score: int
    winner_id: uuid.UUID | None
    created_at: datetime
    games: list[GameOut]