from uuid import UUID

from app import database
from app.background import outbox_service
from app.background.celery_app import celery_app
from app.core import logging
from app.integrations import email as email_integration
from app.models import outbox_event as outbox_event_model
from app.notifications import service as notification_service

logger = logging.get_logger("tasks")


def _enqueue_outbox_event(event: outbox_event_model.OutboxEvent) -> None:
    if event.event_type == notification_service.NOTIFICATION_EMAIL_EVENT_TYPE:
        notification_id = event.payload.get("notification_id")
        if not notification_id:
            raise ValueError("Outbox event is missing notification_id")
        deliver_notification_email.delay(notification_id)
        return
    raise ValueError(f"Unsupported outbox event type: {event.event_type}")


@celery_app.task(name="app.background.tasks.dispatch_outbox_events")
def dispatch_outbox_events() -> int:
    with database.SessionLocal() as db:
        return outbox_service.dispatch_pending_events(
            db,
            enqueue=_enqueue_outbox_event,
        )


@celery_app.task(
    bind=True,
    name="app.background.tasks.deliver_notification_email",
    max_retries=notification_service.MAX_EMAIL_ATTEMPTS,
)
def deliver_notification_email(self, notification_id: str) -> dict[str, object]:
    try:
        parsed_notification_id = UUID(str(notification_id))
    except ValueError:
        logger.warning("Skipping email delivery for invalid notification id")
        return {"outcome": "invalid_id", "attempt_count": 0}

    with database.SessionLocal() as db:
        result = notification_service.process_email_delivery(
            db,
            parsed_notification_id,
            email_integration.get_email_provider(),
        )

    if result.outcome == "retry":
        countdown = min(60 * (2 ** max(result.attempt_count - 1, 0)), 30)
        raise self.retry(countdown=countdown)

    return {"outcome": result.outcome, "attempt_count": result.attempt_count}
