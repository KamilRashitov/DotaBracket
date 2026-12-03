"""create matches and match_games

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
        "matches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tournament_id", sa.Uuid(), nullable=False),
        sa.Column("slot_id", sa.Uuid(), nullable=False),
        sa.Column("team1_id", sa.Uuid(), nullable=False),
        sa.Column("team2_id", sa.Uuid(), nullable=False),
        sa.Column("team1_power", sa.Float(), nullable=False),
        sa.Column("team2_power", sa.Float(), nullable=False),
        sa.Column("best_of", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("team1_score", sa.Integer(), nullable=False),
        sa.Column("team2_score", sa.Integer(), nullable=False),
        sa.Column("winner_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("slot_id", name="uq_matches_slot_id"),
    )
    op.create_index("ix_matches_tournament_id", "matches", ["tournament_id"])

    op.create_table(
        "match_games",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "match_id",
            sa.Uuid(),
            sa.ForeignKey("matches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("game_number", sa.Integer(), nullable=False),
        sa.Column("team1_roll", sa.Float(), nullable=False),
        sa.Column("team2_roll", sa.Float(), nullable=False),
        sa.Column("winner_id", sa.Uuid(), nullable=False),
    )
    op.create_index("ix_match_games_match_id", "match_games", ["match_id"])


def downgrade() -> None:
    op.drop_index("ix_match_games_match_id", table_name="match_games")
    op.drop_table("match_games")
    op.drop_index("ix_matches_tournament_id", table_name="matches")
    op.drop_table("matches")