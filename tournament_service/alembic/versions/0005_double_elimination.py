"""double elimination: format, bracket type, loser links

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-05
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Существующие турниры остаются single, их слоты считаются верхней сеткой
    op.add_column(
        "tournaments",
        sa.Column("format", sa.String(10), nullable=False, server_default="single"),
    )
    op.create_check_constraint(
        "ck_tournaments_format", "tournaments", "format IN ('single', 'double')"
    )
    op.add_column(
        "bracket_slots",
        sa.Column("bracket", sa.String(12), nullable=False, server_default="upper"),
    )
    op.add_column(
        "bracket_slots", sa.Column("loser_next_slot_id", sa.Uuid(), nullable=True)
    )
    op.add_column(
        "bracket_slots", sa.Column("loser_next_slot_side", sa.String(5), nullable=True)
    )
    # Номера раундов теперь считаются отдельно в каждой сетке
    op.drop_constraint("uq_bracket_slot", "bracket_slots", type_="unique")
    op.create_unique_constraint(
        "uq_bracket_slot",
        "bracket_slots",
        ["tournament_id", "bracket", "round_number", "slot_number"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_bracket_slot", "bracket_slots", type_="unique")
    op.create_unique_constraint(
        "uq_bracket_slot",
        "bracket_slots",
        ["tournament_id", "round_number", "slot_number"],
    )
    op.drop_column("bracket_slots", "loser_next_slot_side")
    op.drop_column("bracket_slots", "loser_next_slot_id")
    op.drop_column("bracket_slots", "bracket")
    op.drop_constraint("ck_tournaments_format", "tournaments", type_="check")
    op.drop_column("tournaments", "format")