"""create teams and members

Revision ID: 0001
Revises:
Create Date: 2026-11-20
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

STATS = ("mechanics", "laning", "teamfight", "game_sense", "teamwork")


def upgrade() -> None:
    op.create_table(
        "teams",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_teams_name", "teams", ["name"], unique=True)
    op.create_index("ix_teams_owner_id", "teams", ["owner_id"])

    op.create_table(
        "members",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "team_id",
            sa.Uuid(),
            sa.ForeignKey("teams.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("nickname", sa.String(50), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("mechanics", sa.Integer(), nullable=False),
        sa.Column("laning", sa.Integer(), nullable=False),
        sa.Column("teamfight", sa.Integer(), nullable=False),
        sa.Column("game_sense", sa.Integer(), nullable=False),
        sa.Column("teamwork", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('player', 'coach')", name="ck_members_role"),
        *[
            sa.CheckConstraint(f"{s} BETWEEN 1 AND 100", name=f"ck_members_{s}_range")
            for s in STATS
        ],
    )
    op.create_index("ix_members_team_id", "members", ["team_id"])
    op.create_index(
        "uq_members_one_coach",
        "members",
        ["team_id"],
        unique=True,
        postgresql_where=sa.text("role = 'coach'"),
    )


def downgrade() -> None:
    op.drop_index("uq_members_one_coach", table_name="members")
    op.drop_index("ix_members_team_id", table_name="members")
    op.drop_table("members")
    op.drop_index("ix_teams_owner_id", table_name="teams")
    op.drop_index("ix_teams_name", table_name="teams")
    op.drop_table("teams")