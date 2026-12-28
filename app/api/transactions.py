from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app import database
from app.api import deps
from app.core import errors
from app.models import user as user_model
from app.transactions import exceptions, schemas, service

router = APIRouter(prefix="/transactions", tags=["transactions"])

ERROR_MAP = {
    exceptions.TransactionNotFoundError: (
        status.HTTP_404_NOT_FOUND,
        "TRANSACTION_NOT_FOUND",
    ),
    exceptions.TransactionCategoryNotFoundError: (
        status.HTTP_404_NOT_FOUND,
        "CATEGORY_NOT_FOUND",
    ),
    exceptions.TransactionCategoryTypeMismatchError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATEGORY_TYPE_MISMATCH",
    ),
    exceptions.InvalidTransactionDateRangeError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "VALIDATION_ERROR",
    ),
    exceptions.InvalidTransactionAmountRangeError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "VALIDATION_ERROR",
    ),
}


def _to_api_error(exc: exceptions.TransactionError) -> errors.APIError:
    status_code, code = ERROR_MAP[type(exc)]
    return errors.APIError(status_code=status_code, code=code, message=str(exc))


@router.post(
    "",
    response_model=schemas.TransactionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_transaction_endpoint(
    transaction_data: schemas.TransactionCreate,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.TransactionRead:
    try:
        return service.create_transaction(
            db,
            current_user.id,
            current_user.preferred_currency,
            transaction_data,
        )
    except exceptions.TransactionError as exc:
        raise _to_api_error(exc) from exc


@router.get("", response_model=schemas.TransactionListResponse)
def list_transactions_endpoint(
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    transaction_type: Annotated[
        Optional[Literal["income", "expense"]], Query(alias="type")
    ] = None,
    category_id: Optional[UUID] = None,
    q: Optional[str] = None,
    min_amount: Annotated[Optional[Decimal], Query(ge=0)] = None,
    max_amount: Annotated[Optional[Decimal], Query(ge=0)] = None,
) -> schemas.TransactionListResponse:
    try:
        return service.list_transactions(
            db,
            current_user.id,
            page,
            limit,
            date_from=date_from,
            date_to=date_to,
            transaction_type=transaction_type,
            category_id=category_id,
            q=q,
            min_amount=min_amount,
            max_amount=max_amount,
        )
    except exceptions.TransactionError as exc:
        raise _to_api_error(exc) from exc


@router.get("/{transaction_id}", response_model=schemas.TransactionRead)
def get_transaction_endpoint(
    transaction_id: UUID,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.TransactionRead:
    try:
        return service.get_transaction(db, current_user.id, transaction_id)
    except exceptions.TransactionError as exc:
        raise _to_api_error(exc) from exc


@router.patch("/{transaction_id}", response_model=schemas.TransactionRead)
def update_transaction_endpoint(
    transaction_id: UUID,
    update_data: schemas.TransactionUpdate,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.TransactionRead:
    try:
        return service.update_transaction(
            db, current_user.id, transaction_id, update_data
        )
    except exceptions.TransactionError as exc:
        raise _to_api_error(exc) from exc


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction_endpoint(
    transaction_id: UUID,
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
    db: Annotated[Session, Depends(database.get_db)],
) -> None:
    try:
        service.delete_transaction(db, current_user.id, transaction_id)
    except exceptions.TransactionError as exc:
        raise _to_api_error(exc) from exc
