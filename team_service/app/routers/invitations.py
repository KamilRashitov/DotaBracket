import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth_client import find_user_by_nickname
from app.db import get_db
from app.deps import CurrentUser, get_current_user
from app.errors import AppError
from app.models import REAL, Invitation, Member, Team
from app.schemas import InvitationOut, InviteCreate

router = APIRouter(tags=["invitations"])

MAX_PLAYERS = 5


def _get_team(db: Session, team_id: uuid.UUID, lock: bool = False) -> Team:
    stmt = select(Team).where(Team.id == team_id)
    if lock:
        stmt = stmt.with_for_update()
    team = db.scalar(stmt)
    if team is None:
        raise AppError(404, "not_found", "Team not found")
    return team


def _my_invitation(db: Session, invitation_id: uuid.UUID, user: CurrentUser) -> Invitation:
    inv = db.get(Invitation, invitation_id)
    # Чужое приглашение показываем как «не найдено»
    if inv is None or inv.user_id != user.id:
        raise AppError(404, "not_found", "Invitation not found")
    if inv.status != "pending":
        raise AppError(409, "not_pending", "Invitation is already answered")
    return inv


def _in_team(db: Session, user_id: uuid.UUID) -> bool:
    return db.scalar(select(Member.id).where(Member.user_id == user_id)) is not None


@router.post(
    "/teams/{team_id}/invitations", response_model=InvitationOut, status_code=201
)
def invite(
    team_id: uuid.UUID,
    data: InviteCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    team = _get_team(db, team_id)
    if team.owner_id != user.id:
        raise AppError(403, "forbidden", "Only the team owner can invite players")
    if team.mode != REAL:
        raise AppError(409, "not_real_team", "Invitations are only for real teams")

    # Единственный вызов в Auth Service: находим пользователя по нику
    target = find_user_by_nickname(data.nickname)
    target_id = uuid.UUID(target["id"])

    if _in_team(db, target_id):
        raise AppError(409, "already_in_team", "This player is already in a team")
    pending = db.scalar(
        select(Invitation.id).where(
            Invitation.team_id == team.id,
            Invitation.user_id == target_id,
            Invitation.status == "pending",
        )
    )
    if pending is not None:
        raise AppError(409, "already_invited", "This player is already invited")

    inv = Invitation(
        team_id=team.id,
        user_id=target_id,
        nickname=target["nickname"],
        role=data.role,
    )
    db.add(inv)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "already_invited", "This player is already invited")
    db.refresh(inv)
    return inv


@router.get("/teams/{team_id}/invitations", response_model=list[InvitationOut])
def list_team_invitations(
    team_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Активные приглашения команды (видит только владелец)."""
    team = _get_team(db, team_id)
    if team.owner_id != user.id:
        raise AppError(403, "forbidden", "Only the team owner can see invitations")
    return db.scalars(
        select(Invitation)
        .where(Invitation.team_id == team.id, Invitation.status == "pending")
        .order_by(Invitation.created_at)
    ).all()


@router.get("/invitations/mine", response_model=list[InvitationOut])
def my_invitations(
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
):
    return db.scalars(
        select(Invitation)
        .where(Invitation.user_id == user.id, Invitation.status == "pending")
        .order_by(Invitation.created_at.desc())
    ).all()


@router.post("/invitations/{invitation_id}/accept", response_model=InvitationOut)
def accept(
    invitation_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inv = _my_invitation(db, invitation_id, user)
    team = _get_team(db, inv.team_id, lock=True)

    if _in_team(db, user.id):
        raise AppError(409, "already_in_team", "You are already in a team")
    if inv.role == "coach":
        if any(m.role == "coach" for m in team.members):
            raise AppError(409, "coach_exists", "Team already has a coach")
    elif sum(1 for m in team.members if m.role == "player") >= MAX_PLAYERS:
        raise AppError(409, "team_full", "Team already has 5 players")

    db.add(
        Member(
            team_id=team.id,
            user_id=user.id,
            nickname=inv.nickname,
            role=inv.role,
        )
    )
    inv.status = "accepted"
    # Остальные приглашения этого игрока больше не нужны: он уже в команде
    db.execute(
        update(Invitation)
        .where(
            Invitation.user_id == user.id,
            Invitation.status == "pending",
            Invitation.id != inv.id,
        )
        .values(status="declined")
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "already_in_team", "You are already in a team")
    return inv


@router.post("/invitations/{invitation_id}/decline", response_model=InvitationOut)
def decline(
    invitation_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inv = _my_invitation(db, invitation_id, user)
    inv.status = "declined"
    db.commit()
    return inv