from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app import database
from app.api import deps
from app.categories import exceptions, schemas, service
from app.core import errors
from app.models import user as user_model

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=schemas.CategoryListResponse)
def list_categories_endpoint(
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> schemas.CategoryListResponse:
    return service.list_categories(db, current_user.id, page, limit)


@router.post(
    "", response_model=schemas.CategoryRead, status_code=status.HTTP_201_CREATED
)
def create_category_endpoint(
    category_data: schemas.CategoryCreate,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.CategoryRead:
    try:
        return service.create_category(db, current_user.id, category_data)
    except exceptions.CategoryAlreadyExistsError as exc:
        raise errors.APIError(
            status_code=status.HTTP_409_CONFLICT,
            code="CATEGORY_ALREADY_EXISTS",
            message=str(exc),
        ) from exc


@router.patch("/{category_id}", response_model=schemas.CategoryRead)
def update_category_endpoint(
    category_id: UUID,
    update_data: schemas.CategoryUpdate,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.CategoryRead:
    try:
        return service.update_category(db, current_user.id, category_id, update_data)
    except exceptions.CategoryNotFoundError as exc:
        raise errors.APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="CATEGORY_NOT_FOUND",
            message=str(exc),
        ) from exc
    except exceptions.CategoryAlreadyExistsError as exc:
        raise errors.APIError(
            status_code=status.HTTP_409_CONFLICT,
            code="CATEGORY_ALREADY_EXISTS",
            message=str(exc),
        ) from exc
    except exceptions.CategoryTypeChangeNotAllowedError as exc:
        raise errors.APIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="CATEGORY_TYPE_CHANGE_NOT_ALLOWED",
            message=str(exc),
        ) from exc


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category_endpoint(
    category_id: UUID,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> None:
    try:
        service.delete_category(db, current_user.id, category_id)
    except exceptions.CategoryNotFoundError as exc:
        raise errors.APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="CATEGORY_NOT_FOUND",
            message=str(exc),
        ) from exc
