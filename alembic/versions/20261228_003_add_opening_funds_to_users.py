"""add optional opening funds to users

Revision ID: 20261228_003
Revises: 20261228_002
Create Date: 2026-12-28 00:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "20261228_003"
down_revision = "20261228_002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("opening_available_funds", sa.Numeric(14, 2), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("opening_funds_currency", sa.CHAR(3), nullable=True),
    )
    op.create_check_constraint(
        "ck_users_opening_funds_pair",
        "users",
        "(opening_available_funds IS NULL AND opening_funds_currency IS NULL) "
        "OR (opening_available_funds IS NOT NULL "
        "AND opening_funds_currency IS NOT NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_opening_funds_pair", "users", type_="check")
    op.drop_column("users", "opening_funds_currency")
    op.drop_column("users", "opening_available_funds")
