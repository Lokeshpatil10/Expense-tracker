from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models import notification as notification_model


def create_notification(
    db: Session,
    *,
    user_id: UUID,
    notification_type: str,
    title: str,
    message: str,
    dedupe_key: Optional[str],
    delivery_status: str,
    related_expense_id: Optional[UUID] = None,
) -> notification_model.Notification:
    notification = notification_model.Notification(
        user_id=user_id,
        type=notification_type,
        title=title,
        message=message,
        dedupe_key=dedupe_key,
        delivery_status=delivery_status,
        related_expense_id=related_expense_id,
    )
    db.add(notification)
    db.flush()
    return notification


def get_notification_by_id_for_user(
    db: Session, notification_id: UUID, user_id: UUID
) -> Optional[notification_model.Notification]:
    return (
        db.query(notification_model.Notification)
        .filter(
            notification_model.Notification.id == notification_id,
            notification_model.Notification.user_id == user_id,
        )
        .first()
    )


def get_notification_by_id(
    db: Session, notification_id: UUID
) -> Optional[notification_model.Notification]:
    return (
        db.query(notification_model.Notification)
        .filter(notification_model.Notification.id == notification_id)
        .first()
    )


def list_notifications_for_user(
    db: Session,
    user_id: UUID,
    offset: int,
    limit: int,
    *,
    is_read: Optional[bool] = None,
) -> tuple[list[notification_model.Notification], int]:
    query = db.query(notification_model.Notification).filter(
        notification_model.Notification.user_id == user_id
    )
    if is_read is not None:
        query = query.filter(notification_model.Notification.is_read == is_read)

    total = query.count()
    notifications = (
        query.order_by(
            notification_model.Notification.created_at.desc(),
            notification_model.Notification.id.desc(),
        )
        .offset(offset)
        .limit(limit)
        .all()
    )
    return notifications, total


def count_unread_for_user(db: Session, user_id: UUID) -> int:
    return (
        db.query(notification_model.Notification)
        .filter(
            notification_model.Notification.user_id == user_id,
            notification_model.Notification.is_read.is_(False),
        )
        .count()
    )


def claim_notification_for_delivery(
    db: Session,
    notification_id: UUID,
    *,
    now: datetime,
    lease_cutoff: datetime,
) -> Optional[notification_model.Notification]:
    claimable = or_(
        notification_model.Notification.delivery_status == "pending",
        and_(
            notification_model.Notification.delivery_status == "processing",
            notification_model.Notification.processing_started_at.isnot(None),
            notification_model.Notification.processing_started_at < lease_cutoff,
        ),
    )
    updated = (
        db.query(notification_model.Notification)
        .filter(
            notification_model.Notification.id == notification_id,
            claimable,
        )
        .update(
            {
                notification_model.Notification.delivery_status: "processing",
                notification_model.Notification.processing_started_at: now,
                notification_model.Notification.attempt_count: (
                    notification_model.Notification.attempt_count + 1
                ),
            },
            synchronize_session=False,
        )
    )
    if updated == 0:
        return None
    db.flush()
    return get_notification_by_id(db, notification_id)
