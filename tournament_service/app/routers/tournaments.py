import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bracket import build_bracket
from app.db import get_db
from app.deps import CurrentUser, get_current_user, require_organizer
from app.errors import AppError
from app.models import (
    IN_PROGRESS,
    REGISTRATION,
    BracketSlot,
    Tournament,
    TournamentTeam,
)
from app.schemas import (
    BracketOut,
    RegisterTeamRequest,
    SlotOut,
    TournamentCreate,
    TournamentOut,
)
from app.team_client import get_team

router = APIRouter(prefix="/tournaments", tags=["tournaments"])


def _get_tournament(db: Session, tournament_id: uuid.UUID) -> Tournament:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise AppError(404, "not_found", "Tournament not found")
    return tournament


@router.post("", response_model=TournamentOut, status_code=201)
def create_tournament(
    data: TournamentCreate,
    user: CurrentUser = Depends(require_organizer),
    db: Session = Depends(get_db),
):
    tournament = Tournament(
        name=data.name.strip(),
        organizer_id=user.id,
        team_count=data.team_count,
        best_of=data.best_of,
    )
    db.add(tournament)
    db.commit()
    db.refresh(tournament)
    return tournament


@router.get("", response_model=list[TournamentOut])
def list_tournaments(db: Session = Depends(get_db)):
    return db.scalars(select(Tournament).order_by(Tournament.created_at.desc())).all()


@router.get("/{tournament_id}", response_model=TournamentOut)
def get_tournament(tournament_id: uuid.UUID, db: Session = Depends(get_db)):
    return _get_tournament(db, tournament_id)


@router.post("/{tournament_id}/teams", response_model=TournamentOut, status_code=201)
def register_team(
    tournament_id: uuid.UUID,
    data: RegisterTeamRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tournament = _get_tournament(db, tournament_id)

    if tournament.status != REGISTRATION:
        raise AppError(409, "registration_closed", "Registration is closed")
    if len(tournament.teams) >= tournament.team_count:
        raise AppError(409, "tournament_full", "Tournament is full")
    if any(t.team_id == data.team_id for t in tournament.teams):
        raise AppError(409, "already_registered", "Team is already registered")

    # Единственный вызов в другой сервис: данные команды берём у Team Service
    team = get_team(data.team_id)

    if team["owner_id"] != str(user.id):
        raise AppError(403, "forbidden", "Only the team owner can register the team")

    players = sum(1 for m in team["members"] if m["role"] == "player")
    has_coach = any(m["role"] == "coach" for m in team["members"])
    if players != 5 or not has_coach:
        raise AppError(
            409,
            "team_incomplete",
            "Team must have 5 players and 1 coach",
            {"players": players, "has_coach": has_coach},
        )

    tournament.teams.append(TournamentTeam(team_id=data.team_id, team_name=team["name"]))
    db.commit()
    return tournament


@router.post("/{tournament_id}/start", response_model=TournamentOut)
def start_tournament(
    tournament_id: uuid.UUID,
    user: CurrentUser = Depends(require_organizer),
    db: Session = Depends(get_db),
):
    tournament = _get_tournament(db, tournament_id)

    if tournament.organizer_id != user.id:
        raise AppError(403, "forbidden", "Only the tournament organizer can start it")
    if tournament.status != REGISTRATION:
        raise AppError(409, "wrong_status", "Tournament is already started")
    if len(tournament.teams) != tournament.team_count:
        raise AppError(
            409,
            "tournament_not_full",
            "Not enough teams to start",
            {"registered": len(tournament.teams), "required": tournament.team_count},
        )

    slots = build_bracket(tournament.id, [t.team_id for t in tournament.teams])
    db.add_all(slots)
    tournament.status = IN_PROGRESS
    db.commit()
    return tournament


@router.get("/{tournament_id}/bracket", response_model=BracketOut)
def get_bracket(tournament_id: uuid.UUID, db: Session = Depends(get_db)):
    tournament = _get_tournament(db, tournament_id)
    if tournament.status == REGISTRATION:
        raise AppError(409, "bracket_not_created", "Tournament has not started yet")

    slots = db.scalars(
        select(BracketSlot)
        .where(BracketSlot.tournament_id == tournament.id)
        .order_by(BracketSlot.round_number, BracketSlot.slot_number)
    ).all()
    names = {t.team_id: t.team_name for t in tournament.teams}

    return BracketOut(
        tournament_id=tournament.id,
        status=tournament.status,
        slots=[
            SlotOut(
                id=s.id,
                round_number=s.round_number,
                slot_number=s.slot_number,
                team1_id=s.team1_id,
                team1_name=names.get(s.team1_id),
                team2_id=s.team2_id,
                team2_name=names.get(s.team2_id),
                next_slot_id=s.next_slot_id,
                next_slot_side=s.next_slot_side,
                match_id=s.match_id,
            )
            for s in slots
        ],
    )