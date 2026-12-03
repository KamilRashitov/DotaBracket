"""add match results to slots and champion to tournaments

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tournaments", sa.Column("champion_id", sa.Uuid(), nullable=True))
    op.add_column("bracket_slots", sa.Column("winner_id", sa.Uuid(), nullable=True))
    op.add_column("bracket_slots", sa.Column("team1_score", sa.Integer(), nullable=True))
    op.add_column("bracket_slots", sa.Column("team2_score", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("bracket_slots", "team2_score")
    op.drop_column("bracket_slots", "team1_score")
    op.drop_column("bracket_slots", "winner_id")
    op.drop_column("tournaments", "champion_id")