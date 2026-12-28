from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app import database
from app.api import deps
from app.core import errors
from app.models import user as user_model
from app.users import exceptions, schemas, service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=schemas.UserResponse)
def read_current_user_endpoint(
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
) -> schemas.UserResponse:
    return schemas.UserResponse.model_validate(current_user)


@router.patch("/me", response_model=schemas.UserResponse)
def update_current_user_endpoint(
    update_data: schemas.UserUpdate,
    db: Annotated[Session, Depends(database.get_db)],
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
) -> schemas.UserResponse:
    try:
        return service.update_user_profile(db, current_user.id, update_data)
    except exceptions.UserNotFoundError as exc:
        raise errors.APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="USER_NOT_FOUND",
            message=str(exc),
        ) from exc
    except exceptions.UserConflictError as exc:
        raise errors.APIError(
            status_code=status.HTTP_409_CONFLICT,
            code="USER_CONFLICT",
            message=str(exc),
        ) from exc
    except exceptions.UserValidationError as exc:
        raise errors.APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message=str(exc),
        ) from exc


@router.get("/me/available-funds", response_model=schemas.AvailableFundsSummary)
def read_available_funds_endpoint(
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.AvailableFundsSummary:
    try:
        return service.get_available_funds_summary(db, current_user.id)
    except exceptions.UserNotFoundError as exc:
        raise errors.APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="USER_NOT_FOUND",
            message=str(exc),
        ) from exc
