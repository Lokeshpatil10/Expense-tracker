from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

import app.background.outbox_repository
import app.users.repository
from app.core import config, logging
from app.integrations import email as email_integration
from app.models import notification as notification_model
from app.notifications import exceptions, repository, schemas

logger = logging.get_logger("notifications")

BUDGET_THRESHOLD_NOTIFICATION_TYPE = "budget_threshold"
NOTIFICATION_EMAIL_EVENT_TYPE = "notification.email.requested"
MAX_EMAIL_ATTEMPTS = 5
PROCESSING_LEASE_MINUTES = 10


@dataclass(frozen=True)
class EmailDeliveryResult:
    outcome: str
    attempt_count: int = 0


def create_notification(
    db: Session,
    *,
    user_id: UUID,
    notification_type: str,
    title: str,
    message: str,
    dedupe_key: Optional[str] = None,
    related_expense_id: Optional[UUID] = None,
) -> notification_model.Notification:
    user = app.users.repository.get_user_by_id(db, user_id)
    has_email = bool(user and user.email and user.email.strip())
    should_email = has_email and config.is_email_enabled()
    delivery_status = "pending" if should_email else "skipped"

    notification = repository.create_notification(
        db,
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        message=message,
        dedupe_key=dedupe_key,
        delivery_status=delivery_status,
        related_expense_id=related_expense_id,
    )

    if should_email:
        app.background.outbox_repository.create_outbox_event(
            db,
            aggregate_type="notification",
            aggregate_id=notification.id,
            event_type=NOTIFICATION_EMAIL_EVENT_TYPE,
            payload={"notification_id": str(notification.id)},
        )

    return notification


def list_notifications(
    db: Session,
    user_id: UUID,
    page: int,
    limit: int,
    *,
    is_read: Optional[bool] = None,
) -> schemas.NotificationListResponse:
    offset = (page - 1) * limit
    notifications, total = repository.list_notifications_for_user(
        db,
        user_id,
        offset,
        limit,
        is_read=is_read,
    )
    total_pages = (total + limit - 1) // limit if total else 0
    return schemas.NotificationListResponse(
        items=[
            schemas.NotificationRead.model_validate(notification)
            for notification in notifications
        ],
        page=page,
        limit=limit,
        total=total,
        total_pages=total_pages,
        unread_count=repository.count_unread_for_user(db, user_id),
    )


def mark_notification_read(
    db: Session, user_id: UUID, notification_id: UUID
) -> schemas.NotificationRead:
    notification = repository.get_notification_by_id_for_user(
        db, notification_id, user_id
    )
    if not notification:
        raise exceptions.NotificationNotFoundError("Notification not found")

    if not notification.is_read:
        notification.is_read = True
        db.commit()
        db.refresh(notification)
    return schemas.NotificationRead.model_validate(notification)


def process_email_delivery(
    db: Session,
    notification_id: UUID,
    provider: email_integration.EmailProvider,
) -> EmailDeliveryResult:
    now = datetime.now(timezone.utc)
    lease_cutoff = now - timedelta(minutes=PROCESSING_LEASE_MINUTES)
    notification = repository.claim_notification_for_delivery(
        db,
        notification_id,
        now=now,
        lease_cutoff=lease_cutoff,
    )
    if not notification:
        return EmailDeliveryResult(outcome="not_claimed")

    db.commit()
    db.refresh(notification)

    user = app.users.repository.get_user_by_id(db, notification.user_id)
    recipient_email = user.email.strip() if user and user.email else None
    if not recipient_email:
        notification.delivery_status = "skipped"
        notification.processing_started_at = None
        db.commit()
        return EmailDeliveryResult(
            outcome="skipped", attempt_count=notification.attempt_count
        )

    try:
        provider.send_email(
            to_email=recipient_email,
            subject=notification.title,
            body=notification.message,
        )
    except email_integration.EmailTransientError as exc:
        logger.warning(
            "Temporary email delivery failure for notification %s: %s",
            notification.id,
            type(exc).__name__,
        )
        notification.processing_started_at = None
        if notification.attempt_count >= MAX_EMAIL_ATTEMPTS:
            notification.delivery_status = "failed"
            outcome = "failed"
        else:
            notification.delivery_status = "pending"
            outcome = "retry"
        db.commit()
        return EmailDeliveryResult(
            outcome=outcome, attempt_count=notification.attempt_count
        )
    except email_integration.EmailPermanentError as exc:
        logger.warning(
            "Permanent email delivery failure for notification %s: %s",
            notification.id,
            type(exc).__name__,
        )
        notification.delivery_status = "failed"
        notification.processing_started_at = None
        db.commit()
        return EmailDeliveryResult(
            outcome="failed", attempt_count=notification.attempt_count
        )

    notification.delivery_status = "sent"
    notification.processing_started_at = None
    notification.sent_at = datetime.now(timezone.utc)
    db.commit()
    return EmailDeliveryResult(outcome="sent", attempt_count=notification.attempt_count)
