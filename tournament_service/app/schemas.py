import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TournamentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    team_count: Literal[4, 8, 16]
    best_of: Literal[1, 3]
    mode: Literal["simulation", "real"] = "simulation"
    format: Literal["single", "double"] = "single"


class RegisterTeamRequest(BaseModel):
    team_id: uuid.UUID


class ResultRequest(BaseModel):
    team1_score: int = Field(ge=0, le=2)
    team2_score: int = Field(ge=0, le=2)


class TournamentTeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    team_id: uuid.UUID
    team_name: str


class TournamentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    organizer_id: uuid.UUID
    mode: str
    team_count: int
    best_of: int
    status: str
    champion_id: uuid.UUID | None
    created_at: datetime
    teams: list[TournamentTeamOut]
    format: str


class SlotOut(BaseModel):
    id: uuid.UUID
    round_number: int
    bracket: str
    slot_number: int
    team1_id: uuid.UUID | None
    team1_name: str | None
    team2_id: uuid.UUID | None
    team2_name: str | None
    next_slot_id: uuid.UUID | None
    next_slot_side: str | None
    loser_next_slot_id: uuid.UUID | None
    loser_next_slot_side: str | None
    match_id: uuid.UUID | None
    team1_score: int | None
    team2_score: int | None
    winner_id: uuid.UUID | None
    winner_name: str | None


class BracketOut(BaseModel):
    tournament_id: uuid.UUID
    status: str
    champion_id: uuid.UUID | None
    champion_name: str | None
    slots: list[SlotOut]


class StandingOut(BaseModel):
    place: int
    team_id: uuid.UUID
    team_name: str
    reached_round: int  # последний раунд, в котором команда играла
    wins: int  # выигранные матчи
    losses: int  # проигранные матчи
    is_champion: bool
    matches_played: int