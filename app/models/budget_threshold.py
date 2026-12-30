import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID

from app import database


class BudgetThreshold(database.Base):
    __tablename__ = "budget_thresholds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    budget_id = Column(
        UUID(as_uuid=True),
        ForeignKey("budgets.id", ondelete="CASCADE"),
        nullable=False,
    )
    threshold_percent = Column(Numeric(5, 2), nullable=False)
    is_enabled = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint(
            "threshold_percent > 0 AND threshold_percent <= 999.99",
            name="ck_budget_thresholds_percent_range",
        ),
        UniqueConstraint(
            "budget_id",
            "threshold_percent",
            name="uq_budget_thresholds_budget_percent",
        ),
    )
