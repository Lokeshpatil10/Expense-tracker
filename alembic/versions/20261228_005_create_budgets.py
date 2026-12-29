"""create budgets table

Revision ID: 20261228_005
Revises: 20261228_004
Create Date: 2026-12-28 00:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "20261228_005"
down_revision = "20261228_004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "budgets",
        sa.Column(
            "id",
            sa.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "user_id",
            sa.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "category_id",
            sa.UUID(as_uuid=True),
            sa.ForeignKey("categories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("limit_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("limit_amount > 0", name="ck_budgets_limit_amount_positive"),
        sa.CheckConstraint(
            "period_end >= period_start", name="ck_budgets_period_valid"
        ),
        sa.UniqueConstraint(
            "user_id",
            "category_id",
            "period_start",
            "period_end",
            name="uq_budgets_user_category_period",
        ),
    )
    op.create_index(
        "ix_budgets_user_id_period_start",
        "budgets",
        ["user_id", "period_start"],
    )


def downgrade() -> None:
    op.drop_index("ix_budgets_user_id_period_start", table_name="budgets")
    op.drop_table("budgets")
