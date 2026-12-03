import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Response
from sqlalchemy import false, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser, Viewer, get_current_user, get_viewer
from app.errors import AppError
from app.models import REAL, SIMULATION, Member, Team
from app.power import team_power
from app.schemas import MemberCreate, MemberOut, PowerOut, TeamCreate, TeamOut

router = APIRouter(prefix="/teams", tags=["teams"])

MAX_PLAYERS = 5


def _get_team(db: Session, team_id: uuid.UUID, lock: bool = False) -> Team:
    stmt = select(Team).where(Team.id == team_id)
    if lock:
        # Блокируем строку команды, чтобы два параллельных запроса
        # не добавили шестого игрока
        stmt = stmt.with_for_update()
    team = db.scalar(stmt)
    if team is None:
        raise AppError(404, "not_found", "Team not found")
    return team


def _check_owner(team: Team, user: CurrentUser) -> None:
    if team.owner_id != user.id:
        raise AppError(403, "forbidden", "Only the team owner can modify the team")

def _get_visible_team(db: Session, team_id: uuid.UUID, viewer: Viewer) -> Team:
    """Симуляционную команду видит только владелец (и наши сервисы)."""
    team = _get_team(db, team_id)
    if team.mode == SIMULATION and not viewer.internal and viewer.user_id != team.owner_id:
        raise AppError(404, "not_found", "Team not found")
    return team

def _nickname_exists(db: Session, nickname: str) -> bool:
    stmt = select(Member.id).where(func.lower(Member.nickname) == nickname.lower())
    return db.scalar(stmt) is not None


@router.post("", response_model=TeamOut, status_code=201)
def create_team(
    data: TeamCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    name = data.name.strip()
    if db.scalar(select(Team).where(Team.name == name)) is not None:
        raise AppError(409, "name_taken", "Team name is already taken")

    team = Team(name=name, owner_id=user.id, mode=data.mode)
    db.add(team)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "name_taken", "Team name is already taken")
    db.refresh(team)
    return team


@router.get("", response_model=list[TeamOut])
def list_teams(
    owner_id: uuid.UUID | None = None,
    member_id: uuid.UUID | None = None,
    mode: Literal["simulation", "real"] | None = None,
    viewer: Viewer = Depends(get_viewer),
    db: Session = Depends(get_db),
):
    stmt = select(Team).order_by(Team.created_at.desc())
    if not viewer.internal:
        mine = Team.owner_id == viewer.user_id if viewer.user_id else false()
        stmt = stmt.where(or_(Team.mode == REAL, mine))
    if owner_id is not None:
        stmt = stmt.where(Team.owner_id == owner_id)
    if member_id is not None:
        stmt = stmt.where(Team.members.any(Member.user_id == member_id))
    if mode is not None:
        stmt = stmt.where(Team.mode == mode)
    return db.scalars(stmt).all()


@router.get("/{team_id}", response_model=TeamOut)
def get_team(
    team_id: uuid.UUID,
    viewer: Viewer = Depends(get_viewer),
    db: Session = Depends(get_db),
):
    return _get_visible_team(db, team_id, viewer)

@router.post("/{team_id}/members", response_model=MemberOut, status_code=201)
def add_member(
    team_id: uuid.UUID,
    data: MemberCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ручное добавление участника с характеристиками (только симуляция)."""
    team = _get_team(db, team_id, lock=True)
    _check_owner(team, user)

    if team.mode != SIMULATION:
        raise AppError(
            409, "invitations_only", "Players join a real team only by invitation"
        )
    if _nickname_exists(db, data.nickname):
        raise AppError(409, "nickname_taken", "Nickname is already taken")

    if data.role == "coach":
        if any(m.role == "coach" for m in team.members):
            raise AppError(409, "coach_exists", "Team already has a coach")
    else:
        players = [m for m in team.members if m.role == "player"]
        if len(players) >= MAX_PLAYERS:
            raise AppError(409, "team_full", "Team already has 5 players")

    member = Member(team_id=team.id, **data.model_dump())
    db.add(member)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Сработало ограничение БД: либо такой ник уже есть, либо второй тренер
        if _nickname_exists(db, data.nickname):
            raise AppError(409, "nickname_taken", "Nickname is already taken")
        raise AppError(409, "coach_exists", "Team already has a coach")
    db.refresh(member)
    return member


@router.delete("/{team_id}/members/{member_id}", status_code=204)
def remove_member(
    team_id: uuid.UUID,
    member_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Удалить участника: может владелец команды или сам участник (выйти)."""
    team = _get_team(db, team_id, lock=True)

    member = db.get(Member, member_id)
    if member is None or member.team_id != team.id:
        raise AppError(404, "not_found", "Member not found")
    if team.owner_id != user.id and member.user_id != user.id:
        raise AppError(403, "forbidden", "Only the owner or the member can do this")

    db.delete(member)
    db.commit()
    return Response(status_code=204)


@router.get("/{team_id}/power", response_model=PowerOut)
def get_power(
    team_id: uuid.UUID,
    viewer: Viewer = Depends(get_viewer),
    db: Session = Depends(get_db),
):
    team = _get_visible_team(db, team_id, viewer)

    players = [m for m in team.members if m.role == "player"]
    coach = next((m for m in team.members if m.role == "coach"), None)

    if len(players) != MAX_PLAYERS or coach is None:
        raise AppError(
            409,
            "team_incomplete",
            "Team must have 5 players and 1 coach",
            {"players": len(players), "has_coach": coach is not None},
        )

    avg, mult, power = team_power(players, coach)
    return PowerOut(
        team_id=team.id,
        players_avg=round(avg, 2),
        coach_multiplier=round(mult, 4),
        team_power=round(power, 2),
    )