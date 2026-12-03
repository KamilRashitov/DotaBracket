"""one team per owner per tournament

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tournament_teams", sa.Column("owner_id", sa.Uuid(), nullable=True))
    # NULL у старых записей не мешает: Postgres считает NULL разными значениями
    op.create_unique_constraint(
        "uq_tournament_owner", "tournament_teams", ["tournament_id", "owner_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_tournament_owner", "tournament_teams", type_="unique")
    op.drop_column("tournament_teams", "owner_id")