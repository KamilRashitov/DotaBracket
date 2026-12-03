"""add profile fields to users

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("nickname", sa.String(30), nullable=True))
    op.add_column("users", sa.Column("avatar", sa.LargeBinary(), nullable=True))
    op.add_column("users", sa.Column("avatar_type", sa.String(20), nullable=True))
    op.create_index(
        "uq_users_nickname_lower",
        "users",
        [sa.text("lower(nickname)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_users_nickname_lower", table_name="users")
    op.drop_column("users", "avatar_type")
    op.drop_column("users", "avatar")
    op.drop_column("users", "nickname")