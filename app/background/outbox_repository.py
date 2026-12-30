from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import outbox_event as outbox_event_model


def create_outbox_event(
    db: Session,
    *,
    aggregate_type: str,
    aggregate_id: UUID,
    event_type: str,
    payload: dict[str, Any],
) -> outbox_event_model.OutboxEvent:
    event = outbox_event_model.OutboxEvent(
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        event_type=event_type,
        payload=payload,
        status="pending",
    )
    db.add(event)
    db.flush()
    return event


def claim_pending_events(
    db: Session, limit: int
) -> list[outbox_event_model.OutboxEvent]:
    query = (
        db.query(outbox_event_model.OutboxEvent)
        .filter(outbox_event_model.OutboxEvent.status == "pending")
        .order_by(
            outbox_event_model.OutboxEvent.created_at.asc(),
            outbox_event_model.OutboxEvent.id.asc(),
        )
        .limit(limit)
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        query = query.with_for_update(skip_locked=True)
    return query.all()
