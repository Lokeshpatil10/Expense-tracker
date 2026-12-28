from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import database
from app.api import deps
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
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except exceptions.UserConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
