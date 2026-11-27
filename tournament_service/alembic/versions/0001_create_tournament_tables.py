"""create tournament tables

Revision ID: 0001
Revises:
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tournaments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("organizer_id", sa.Uuid(), nullable=False),
        sa.Column("team_count", sa.Integer(), nullable=False),
        sa.Column("best_of", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_tournaments_organizer_id", "tournaments", ["organizer_id"])

    op.create_table(
        "tournament_teams",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tournament_id",
            sa.Uuid(),
            sa.ForeignKey("tournaments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("team_name", sa.String(100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("tournament_id", "team_id", name="uq_tournament_team"),
    )
    op.create_index(
        "ix_tournament_teams_tournament_id", "tournament_teams", ["tournament_id"]
    )

    op.create_table(
        "bracket_slots",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tournament_id",
            sa.Uuid(),
            sa.ForeignKey("tournaments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("slot_number", sa.Integer(), nullable=False),
        sa.Column("team1_id", sa.Uuid(), nullable=True),
        sa.Column("team2_id", sa.Uuid(), nullable=True),
        sa.Column("next_slot_id", sa.Uuid(), nullable=True),
        sa.Column("next_slot_side", sa.String(5), nullable=True),
        sa.Column("match_id", sa.Uuid(), nullable=True),
        sa.UniqueConstraint(
            "tournament_id", "round_number", "slot_number", name="uq_bracket_slot"
        ),
    )
    op.create_index("ix_bracket_slots_tournament_id", "bracket_slots", ["tournament_id"])


def downgrade() -> None:
    op.drop_index("ix_bracket_slots_tournament_id", table_name="bracket_slots")
    op.drop_table("bracket_slots")
    op.drop_index("ix_tournament_teams_tournament_id", table_name="tournament_teams")
    op.drop_table("tournament_teams")
    op.drop_index("ix_tournaments_organizer_id", table_name="tournaments")
    op.drop_table("tournaments")