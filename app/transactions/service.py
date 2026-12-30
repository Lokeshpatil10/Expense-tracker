from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

import app.budgets.service
import app.categories.exceptions
import app.categories.service
from app.transactions import exceptions, repository, schemas


def _budget_context(transaction) -> app.budgets.service.TransactionBudgetContext:
    return app.budgets.service.TransactionBudgetContext(
        user_id=transaction.user_id,
        category_id=transaction.category_id,
        transaction_type=transaction.type,
        currency=transaction.currency.strip().upper(),
        transaction_date=transaction.transaction_date,
    )


def _get_valid_category(
    db: Session,
    *,
    category_id: UUID,
    user_id: UUID,
    transaction_type: str,
) -> None:
    try:
        category = app.categories.service.get_category_for_user(
            db, category_id, user_id
        )
    except app.categories.exceptions.CategoryNotFoundError as exc:
        raise exceptions.TransactionCategoryNotFoundError("Category not found") from exc

    if category.type != transaction_type:
        raise exceptions.TransactionCategoryTypeMismatchError(
            "Category type does not match transaction type"
        )


def create_transaction(
    db: Session,
    user_id: UUID,
    default_currency: str,
    transaction_data: schemas.TransactionCreate,
) -> schemas.TransactionRead:
    if transaction_data.category_id is not None:
        _get_valid_category(
            db,
            category_id=transaction_data.category_id,
            user_id=user_id,
            transaction_type=transaction_data.type,
        )

    currency = (
        transaction_data.currency
        if transaction_data.currency is not None
        else default_currency.strip().upper()
    )
    transaction = repository.create_transaction(
        db,
        user_id=user_id,
        category_id=transaction_data.category_id,
        transaction_type=transaction_data.type,
        amount=transaction_data.amount,
        currency=currency,
        transaction_date=transaction_data.transaction_date,
        description=transaction_data.description,
        payment_method=transaction_data.payment_method,
    )
    app.budgets.service.evaluate_budgets_for_transactions(
        db, [_budget_context(transaction)]
    )
    db.commit()
    db.refresh(transaction)
    return schemas.TransactionRead.model_validate(transaction)


def list_transactions(
    db: Session,
    user_id: UUID,
    page: int,
    limit: int,
    *,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    transaction_type: Optional[str] = None,
    category_id: Optional[UUID] = None,
    q: Optional[str] = None,
    min_amount: Optional[Decimal] = None,
    max_amount: Optional[Decimal] = None,
) -> schemas.TransactionListResponse:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise exceptions.InvalidTransactionDateRangeError(
            "date_from must be before or equal to date_to"
        )
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise exceptions.InvalidTransactionAmountRangeError(
            "min_amount must be less than or equal to max_amount"
        )

    search_query = q.strip() if q is not None else None
    if not search_query:
        search_query = None

    offset = (page - 1) * limit
    transactions, total = repository.list_transactions_for_user(
        db,
        user_id,
        offset,
        limit,
        date_from=date_from,
        date_to=date_to,
        transaction_type=transaction_type,
        category_id=category_id,
        search_query=search_query,
        min_amount=min_amount,
        max_amount=max_amount,
    )
    total_pages = (total + limit - 1) // limit if total else 0
    return schemas.TransactionListResponse(
        items=[
            schemas.TransactionRead.model_validate(transaction)
            for transaction in transactions
        ],
        page=page,
        limit=limit,
        total=total,
        total_pages=total_pages,
    )


def get_transaction(
    db: Session, user_id: UUID, transaction_id: UUID
) -> schemas.TransactionRead:
    transaction = repository.get_transaction_by_id_for_user(db, transaction_id, user_id)
    if not transaction:
        raise exceptions.TransactionNotFoundError("Transaction not found")
    return schemas.TransactionRead.model_validate(transaction)


def update_transaction(
    db: Session,
    user_id: UUID,
    transaction_id: UUID,
    update_data: schemas.TransactionUpdate,
) -> schemas.TransactionRead:
    transaction = repository.get_transaction_by_id_for_user(db, transaction_id, user_id)
    if not transaction:
        raise exceptions.TransactionNotFoundError("Transaction not found")

    fields_set = update_data.model_fields_set
    new_type = update_data.type if "type" in fields_set else transaction.type
    category_id_was_supplied = "category_id" in fields_set
    new_category_id = (
        update_data.category_id if category_id_was_supplied else transaction.category_id
    )
    if new_category_id is not None:
        _get_valid_category(
            db,
            category_id=new_category_id,
            user_id=user_id,
            transaction_type=new_type,
        )

    changes: dict[str, object] = {
        field_name: getattr(update_data, field_name)
        for field_name in (
            "amount",
            "type",
            "currency",
            "transaction_date",
            "description",
            "payment_method",
        )
        if field_name in fields_set
    }
    if category_id_was_supplied:
        changes["category_id"] = new_category_id

    old_context = _budget_context(transaction)
    updated = repository.update_transaction(db, transaction, changes)
    app.budgets.service.evaluate_budgets_for_transactions(
        db, [old_context, _budget_context(updated)]
    )
    db.commit()
    db.refresh(updated)
    return schemas.TransactionRead.model_validate(updated)


def delete_transaction(db: Session, user_id: UUID, transaction_id: UUID) -> None:
    transaction = repository.get_transaction_by_id_for_user(db, transaction_id, user_id)
    if not transaction:
        raise exceptions.TransactionNotFoundError("Transaction not found")
    old_context = _budget_context(transaction)
    repository.delete_transaction(db, transaction)
    app.budgets.service.evaluate_budgets_for_transactions(db, [old_context])
    db.commit()
