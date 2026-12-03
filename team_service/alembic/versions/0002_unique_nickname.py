"""unique nickname (case-insensitive)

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
    op.create_index(
        "uq_members_nickname_lower",
        "members",
        [sa.text("lower(nickname)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_members_nickname_lower", table_name="members")