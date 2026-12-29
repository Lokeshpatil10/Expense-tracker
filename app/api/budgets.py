from typing import Annotated, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app import database
from app.api import deps
from app.budgets import exceptions, schemas, service
from app.core import errors
from app.models import user as user_model

router = APIRouter(prefix="/budgets", tags=["budgets"])

ERROR_MAP = {
    exceptions.BudgetNotFoundError: (
        status.HTTP_404_NOT_FOUND,
        "BUDGET_NOT_FOUND",
    ),
    exceptions.BudgetAlreadyExistsError: (
        status.HTTP_409_CONFLICT,
        "BUDGET_ALREADY_EXISTS",
    ),
    exceptions.BudgetCategoryNotFoundError: (
        status.HTTP_404_NOT_FOUND,
        "CATEGORY_NOT_FOUND",
    ),
    exceptions.BudgetCategoryTypeMismatchError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATEGORY_TYPE_MISMATCH",
    ),
    exceptions.InvalidBudgetMonthError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "VALIDATION_ERROR",
    ),
}


def _to_api_error(exc: exceptions.BudgetError) -> errors.APIError:
    status_code, code = ERROR_MAP[type(exc)]
    return errors.APIError(status_code=status_code, code=code, message=str(exc))


@router.post(
    "",
    response_model=schemas.BudgetRead,
    status_code=status.HTTP_201_CREATED,
)
def create_budget_endpoint(
    budget_data: schemas.BudgetCreate,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.BudgetRead:
    try:
        return service.create_budget(
            db,
            current_user.id,
            current_user.preferred_currency,
            budget_data,
        )
    except exceptions.BudgetError as exc:
        raise _to_api_error(exc) from exc


@router.get("", response_model=schemas.BudgetListResponse)
def list_budgets_endpoint(
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    month: Optional[str] = None,
    category_id: Optional[UUID] = None,
) -> schemas.BudgetListResponse:
    try:
        return service.list_budgets(
            db,
            current_user.id,
            page,
            limit,
            month=month,
            category_id=category_id,
        )
    except exceptions.BudgetError as exc:
        raise _to_api_error(exc) from exc


@router.get("/{budget_id}", response_model=schemas.BudgetRead)
def get_budget_endpoint(
    budget_id: UUID,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.BudgetRead:
    try:
        return service.get_budget(db, current_user.id, budget_id)
    except exceptions.BudgetError as exc:
        raise _to_api_error(exc) from exc


@router.patch("/{budget_id}", response_model=schemas.BudgetRead)
def update_budget_endpoint(
    budget_id: UUID,
    update_data: schemas.BudgetUpdate,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.BudgetRead:
    try:
        return service.update_budget(db, current_user.id, budget_id, update_data)
    except exceptions.BudgetError as exc:
        raise _to_api_error(exc) from exc


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget_endpoint(
    budget_id: UUID,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> None:
    try:
        service.delete_budget(db, current_user.id, budget_id)
    except exceptions.BudgetError as exc:
        raise _to_api_error(exc) from exc
