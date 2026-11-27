import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Stat = Field(ge=1, le=100)


class TeamCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)


class MemberCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    nickname: str = Field(min_length=1, max_length=50)
    role: Literal["player", "coach"]
    mechanics: int = Stat
    laning: int = Stat
    teamfight: int = Stat
    game_sense: int = Stat
    teamwork: int = Stat


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    team_id: uuid.UUID
    nickname: str
    role: str
    mechanics: int
    laning: int
    teamfight: int
    game_sense: int
    teamwork: int


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    owner_id: uuid.UUID
    created_at: datetime
    members: list[MemberOut]


class PowerOut(BaseModel):
    team_id: uuid.UUID
    players_avg: float
    coach_multiplier: float
    team_power: float