from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.background import outbox_repository
from app.core import logging
from app.models import outbox_event as outbox_event_model

logger = logging.get_logger("outbox")

MAX_ERROR_LENGTH = 500


def _sanitize_error(exc: Exception) -> str:
    message = f"{type(exc).__name__}: {exc}"
    return message[:MAX_ERROR_LENGTH]


def dispatch_pending_events(
    db: Session,
    *,
    enqueue: Callable[[outbox_event_model.OutboxEvent], None],
    limit: int = 100,
) -> int:
    events = outbox_repository.claim_pending_events(db, limit)
    dispatched = 0

    for event in events:
        event.attempt_count += 1
        try:
            enqueue(event)
        except Exception as exc:  # noqa: BLE001 - dispatcher records broker failures
            event.last_error = _sanitize_error(exc)
            logger.warning(
                "Failed to publish outbox event %s (%s)",
                event.id,
                type(exc).__name__,
            )
            continue

        event.status = "published"
        event.published_at = datetime.now(timezone.utc)
        event.last_error = None
        dispatched += 1

    db.commit()
    return dispatched
