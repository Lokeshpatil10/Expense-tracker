from datetime import date
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import category as category_model
from app.models import transaction as transaction_model


def get_transaction_by_id_for_user(
    db: Session, transaction_id: UUID, user_id: UUID
) -> Optional[transaction_model.Transaction]:
    return (
        db.query(transaction_model.Transaction)
        .filter(
            transaction_model.Transaction.id == transaction_id,
            transaction_model.Transaction.user_id == user_id,
        )
        .first()
    )


def list_transactions_for_user(
    db: Session,
    user_id: UUID,
    offset: int,
    limit: int,
    *,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    transaction_type: Optional[str] = None,
    category_id: Optional[UUID] = None,
    search_query: Optional[str] = None,
    min_amount: Optional[Decimal] = None,
    max_amount: Optional[Decimal] = None,
) -> tuple[list[transaction_model.Transaction], int]:
    query = db.query(transaction_model.Transaction).filter(
        transaction_model.Transaction.user_id == user_id
    )
    if date_from is not None:
        query = query.filter(
            transaction_model.Transaction.transaction_date >= date_from
        )
    if date_to is not None:
        query = query.filter(transaction_model.Transaction.transaction_date <= date_to)
    if transaction_type is not None:
        query = query.filter(transaction_model.Transaction.type == transaction_type)
    if category_id is not None:
        query = query.filter(transaction_model.Transaction.category_id == category_id)
    if min_amount is not None:
        query = query.filter(transaction_model.Transaction.amount >= min_amount)
    if max_amount is not None:
        query = query.filter(transaction_model.Transaction.amount <= max_amount)
    if search_query is not None:
        search_term = search_query.lower()
        query = query.outerjoin(
            category_model.Category,
            transaction_model.Transaction.category_id == category_model.Category.id,
        ).filter(
            or_(
                func.lower(transaction_model.Transaction.description).contains(
                    search_term, autoescape=True
                ),
                func.lower(category_model.Category.name).contains(
                    search_term, autoescape=True
                ),
            )
        )

    total = query.count()
    transactions = (
        query.order_by(
            transaction_model.Transaction.transaction_date.desc(),
            transaction_model.Transaction.id.desc(),
        )
        .offset(offset)
        .limit(limit)
        .all()
    )
    return transactions, total


def create_transaction(
    db: Session,
    *,
    user_id: UUID,
    category_id: Optional[UUID],
    transaction_type: str,
    amount: Decimal,
    currency: str,
    transaction_date: date,
    description: Optional[str],
    payment_method: Optional[str],
) -> transaction_model.Transaction:
    transaction = transaction_model.Transaction(
        user_id=user_id,
        category_id=category_id,
        type=transaction_type,
        amount=amount,
        currency=currency,
        transaction_date=transaction_date,
        description=description,
        payment_method=payment_method,
    )
    db.add(transaction)
    db.flush()
    return transaction


def update_transaction(
    db: Session,
    transaction: transaction_model.Transaction,
    changes: dict[str, Any],
) -> transaction_model.Transaction:
    for field_name, value in changes.items():
        setattr(transaction, field_name, value)
    db.flush()
    return transaction


def delete_transaction(db: Session, transaction: transaction_model.Transaction) -> None:
    db.delete(transaction)
    db.flush()


def count_transactions_for_category(
    db: Session, user_id: UUID, category_id: UUID
) -> int:
    return (
        db.query(transaction_model.Transaction)
        .filter(
            transaction_model.Transaction.user_id == user_id,
            transaction_model.Transaction.category_id == category_id,
        )
        .count()
    )


def clear_category_from_transactions(
    db: Session, user_id: UUID, category_id: UUID
) -> None:
    (
        db.query(transaction_model.Transaction)
        .filter(
            transaction_model.Transaction.user_id == user_id,
            transaction_model.Transaction.category_id == category_id,
        )
        .update(
            {transaction_model.Transaction.category_id: None},
            synchronize_session=False,
        )
    )
    db.flush()


def sum_amounts_by_type_for_currency(
    db: Session, user_id: UUID, currency: str
) -> dict[str, Decimal]:
    rows = (
        db.query(
            transaction_model.Transaction.type,
            func.coalesce(func.sum(transaction_model.Transaction.amount), 0),
        )
        .filter(
            transaction_model.Transaction.user_id == user_id,
            transaction_model.Transaction.currency == currency,
        )
        .group_by(transaction_model.Transaction.type)
        .all()
    )
    totals = {"income": Decimal("0.00"), "expense": Decimal("0.00")}
    for transaction_type, total in rows:
        if transaction_type in totals:
            totals[transaction_type] = (
                total if isinstance(total, Decimal) else Decimal(str(total))
            )
    return totals
