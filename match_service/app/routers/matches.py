import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import FINISHED, Match, MatchGame
from app.schemas import MatchCreate, MatchManualCreate, MatchOut
from app.simulation import simulate

router = APIRouter(prefix="/matches", tags=["matches"])


def _by_slot(db: Session, slot_id: uuid.UUID) -> Match | None:
    return db.scalar(select(Match).where(Match.slot_id == slot_id))


@router.post("", response_model=MatchOut, status_code=201)
def create_match(data: MatchCreate, db: Session = Depends(get_db)):
    if data.team1_id == data.team2_id:
        raise AppError(422, "same_team", "A team cannot play against itself")

    # Идемпотентность: на один слот один матч. Повторный вызов вернёт старый.
    existing = _by_slot(db, data.slot_id)
    if existing is not None:
        return existing

    result = simulate(
        data.team1_id, data.team2_id, data.team1_power, data.team2_power, data.best_of
    )
    match = Match(
        tournament_id=data.tournament_id,
        slot_id=data.slot_id,
        team1_id=data.team1_id,
        team2_id=data.team2_id,
        team1_power=data.team1_power,
        team2_power=data.team2_power,
        best_of=data.best_of,
        status=FINISHED,
        team1_score=result["team1_score"],
        team2_score=result["team2_score"],
        winner_id=result["winner_id"],
        finished_at=datetime.now(timezone.utc),
    )
    match.games = [MatchGame(**g) for g in result["games"]]
    db.add(match)
    try:
        db.commit()
    except IntegrityError:
        # Два одинаковых запроса пришли одновременно: берём тот, что успел
        db.rollback()
        existing = _by_slot(db, data.slot_id)
        if existing is None:
            raise
        return existing
    return match


@router.post("/manual", response_model=MatchOut, status_code=201)
def create_manual_match(data: MatchManualCreate, db: Session = Depends(get_db)):
    """Сохраняем счёт реального матча без симуляции."""
    if data.team1_id == data.team2_id:
        raise AppError(422, "same_team", "A team cannot play against itself")

    wins_needed = data.best_of // 2 + 1
    high = max(data.team1_score, data.team2_score)
    low = min(data.team1_score, data.team2_score)
    if high != wins_needed or low >= wins_needed:
        raise AppError(
            422, "invalid_score", f"Winner must have exactly {wins_needed} win(s)"
        )

    existing = _by_slot(db, data.slot_id)
    if existing is not None:
        return existing

    winner_id = data.team1_id if data.team1_score > data.team2_score else data.team2_id
    match = Match(
        tournament_id=data.tournament_id,
        slot_id=data.slot_id,
        team1_id=data.team1_id,
        team2_id=data.team2_id,
        best_of=data.best_of,
        status=FINISHED,
        team1_score=data.team1_score,
        team2_score=data.team2_score,
        winner_id=winner_id,
        finished_at=datetime.now(timezone.utc),
    )
    db.add(match)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = _by_slot(db, data.slot_id)
        if existing is None:
            raise
        return existing
    return match


@router.get("", response_model=list[MatchOut])
def list_matches(tournament_id: uuid.UUID | None = None, db: Session = Depends(get_db)):
    stmt = select(Match).order_by(Match.created_at)
    if tournament_id is not None:
        stmt = stmt.where(Match.tournament_id == tournament_id)
    return db.scalars(stmt).all()


@router.get("/{match_id}", response_model=MatchOut)
def get_match(match_id: uuid.UUID, db: Session = Depends(get_db)):
    match = db.get(Match, match_id)
    if match is None:
        raise AppError(404, "not_found", "Match not found")
    return match