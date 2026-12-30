import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID

from app import database


class BudgetAlertEvent(database.Base):
    __tablename__ = "budget_alert_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    budget_id = Column(
        UUID(as_uuid=True),
        ForeignKey("budgets.id", ondelete="CASCADE"),
        nullable=False,
    )
    threshold_percent = Column(Numeric(5, 2), nullable=False)
    crossed_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    notification_id = Column(
        UUID(as_uuid=True),
        ForeignKey("notifications.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "threshold_percent > 0 AND threshold_percent <= 999.99",
            name="ck_budget_alert_events_percent_range",
        ),
        UniqueConstraint(
            "budget_id",
            "threshold_percent",
            name="uq_budget_alert_events_budget_percent",
        ),
    )
