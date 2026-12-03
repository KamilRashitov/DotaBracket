"""power is optional for manually entered matches

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("matches", "team1_power", existing_type=sa.Float(), nullable=True)
    op.alter_column("matches", "team2_power", existing_type=sa.Float(), nullable=True)


def downgrade() -> None:
    # Вернуть NOT NULL получится, только если ручных матчей ещё нет
    op.alter_column("matches", "team2_power", existing_type=sa.Float(), nullable=False)
    op.alter_column("matches", "team1_power", existing_type=sa.Float(), nullable=False)