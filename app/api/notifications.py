from typing import Annotated, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app import database
from app.api import deps
from app.core import errors
from app.models import user as user_model
from app.notifications import exceptions, schemas, service

router = APIRouter(prefix="/notifications", tags=["notifications"])

ERROR_MAP = {
    exceptions.NotificationNotFoundError: (
        status.HTTP_404_NOT_FOUND,
        "NOTIFICATION_NOT_FOUND",
    ),
}


def _to_api_error(exc: exceptions.NotificationError) -> errors.APIError:
    status_code, code = ERROR_MAP[type(exc)]
    return errors.APIError(status_code=status_code, code=code, message=str(exc))


@router.get("", response_model=schemas.NotificationListResponse)
def list_notifications_endpoint(
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    is_read: Optional[bool] = None,
) -> schemas.NotificationListResponse:
    return service.list_notifications(
        db,
        current_user.id,
        page,
        limit,
        is_read=is_read,
    )


@router.patch("/{notification_id}/read", response_model=schemas.NotificationRead)
def mark_notification_read_endpoint(
    notification_id: UUID,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.NotificationRead:
    try:
        return service.mark_notification_read(db, current_user.id, notification_id)
    except exceptions.NotificationError as exc:
        raise _to_api_error(exc) from exc
