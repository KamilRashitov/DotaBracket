"""tournaments.mode

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-04
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # У существующих турниров будет simulation
    op.add_column(
        "tournaments",
        sa.Column("mode", sa.String(12), nullable=False, server_default="simulation"),
    )
    op.create_check_constraint(
        "ck_tournaments_mode", "tournaments", "mode IN ('simulation', 'real')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_tournaments_mode", "tournaments", type_="check")
    op.drop_column("tournaments", "mode")