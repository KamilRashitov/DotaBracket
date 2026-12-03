"""real mode: teams.mode, members.user_id, nullable stats, invitations

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-04
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

STATS = ("mechanics", "laning", "teamfight", "game_sense", "teamwork")


def upgrade() -> None:
    # Режим команды (у существующих команд будет simulation)
    op.add_column(
        "teams",
        sa.Column("mode", sa.String(12), nullable=False, server_default="simulation"),
    )
    op.create_check_constraint(
        "ck_teams_mode", "teams", "mode IN ('simulation', 'real')"
    )

    # Участник может быть реальным пользователем и не иметь характеристик
    op.add_column("members", sa.Column("user_id", sa.Uuid(), nullable=True))
    for stat in STATS:
        op.alter_column("members", stat, existing_type=sa.Integer(), nullable=True)

    # Ник уникален только среди «гостевых» участников
    op.drop_index("uq_members_nickname_lower", table_name="members")
    op.create_index(
        "uq_members_nickname_lower",
        "members",
        [sa.text("lower(nickname)")],
        unique=True,
        postgresql_where=sa.text("user_id IS NULL"),
    )
    # Один пользователь = одна команда
    op.create_index(
        "uq_members_user",
        "members",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )

    op.create_table(
        "invitations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "team_id",
            sa.Uuid(),
            sa.ForeignKey("teams.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("nickname", sa.String(30), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'declined')", name="ck_invitations_status"
        ),
        sa.CheckConstraint("role IN ('player', 'coach')", name="ck_invitations_role"),
    )
    op.create_index("ix_invitations_team_id", "invitations", ["team_id"])
    op.create_index("ix_invitations_user_id", "invitations", ["user_id"])
    op.create_index(
        "uq_invitations_pending",
        "invitations",
        ["team_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("uq_invitations_pending", table_name="invitations")
    op.drop_index("ix_invitations_user_id", table_name="invitations")
    op.drop_index("ix_invitations_team_id", table_name="invitations")
    op.drop_table("invitations")

    op.drop_index("uq_members_user", table_name="members")
    op.drop_index("uq_members_nickname_lower", table_name="members")
    op.create_index(
        "uq_members_nickname_lower", "members", [sa.text("lower(nickname)")], unique=True
    )
    # Вернуть NOT NULL получится, только если реальных участников уже нет
    for stat in STATS:
        op.alter_column("members", stat, existing_type=sa.Integer(), nullable=False)
    op.drop_column("members", "user_id")

    op.drop_constraint("ck_teams_mode", "teams", type_="check")
    op.drop_column("teams", "mode")