"""remove category archive flag

Revision ID: 20261228_004
Revises: 20261228_003
Create Date: 2026-12-28 00:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "20261228_004"
down_revision = "20261228_003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_categories_user_id_is_active", table_name="categories")
    op.drop_column("categories", "is_active")


def downgrade() -> None:
    op.add_column(
        "categories",
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
    )
    op.create_index(
        "ix_categories_user_id_is_active",
        "categories",
        ["user_id", "is_active"],
    )
