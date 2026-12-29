from datetime import date
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.models import budget as budget_model
from app.models import transaction as transaction_model


def get_budget_by_id_for_user(
    db: Session, budget_id: UUID, user_id: UUID
) -> Optional[budget_model.Budget]:
    return (
        db.query(budget_model.Budget)
        .filter(
            budget_model.Budget.id == budget_id,
            budget_model.Budget.user_id == user_id,
        )
        .first()
    )


def get_budget_by_category_and_period(
    db: Session,
    user_id: UUID,
    category_id: UUID,
    period_start: date,
    period_end: date,
) -> Optional[budget_model.Budget]:
    return (
        db.query(budget_model.Budget)
        .filter(
            budget_model.Budget.user_id == user_id,
            budget_model.Budget.category_id == category_id,
            budget_model.Budget.period_start == period_start,
            budget_model.Budget.period_end == period_end,
        )
        .first()
    )


def list_budgets_for_user(
    db: Session,
    user_id: UUID,
    offset: int,
    limit: int,
    *,
    period_start: Optional[date] = None,
    period_end: Optional[date] = None,
    category_id: Optional[UUID] = None,
) -> tuple[list[budget_model.Budget], int]:
    query = db.query(budget_model.Budget).filter(budget_model.Budget.user_id == user_id)
    if period_start is not None and period_end is not None:
        query = query.filter(
            budget_model.Budget.period_start == period_start,
            budget_model.Budget.period_end == period_end,
        )
    if category_id is not None:
        query = query.filter(budget_model.Budget.category_id == category_id)

    total = query.count()
    budgets = (
        query.order_by(
            budget_model.Budget.period_start.desc(),
            budget_model.Budget.created_at.desc(),
            budget_model.Budget.id.desc(),
        )
        .offset(offset)
        .limit(limit)
        .all()
    )
    return budgets, total


def create_budget(
    db: Session,
    *,
    user_id: UUID,
    category_id: UUID,
    limit_amount: Decimal,
    currency: str,
    period_start: date,
    period_end: date,
) -> budget_model.Budget:
    budget = budget_model.Budget(
        user_id=user_id,
        category_id=category_id,
        limit_amount=limit_amount,
        currency=currency,
        period_start=period_start,
        period_end=period_end,
    )
    db.add(budget)
    db.flush()
    return budget


def update_budget(
    db: Session,
    budget: budget_model.Budget,
    changes: dict[str, Any],
) -> budget_model.Budget:
    for field_name, value in changes.items():
        setattr(budget, field_name, value)
    db.flush()
    return budget


def delete_budget(db: Session, budget: budget_model.Budget) -> None:
    db.delete(budget)
    db.flush()


def count_budgets_for_category(db: Session, user_id: UUID, category_id: UUID) -> int:
    return (
        db.query(budget_model.Budget)
        .filter(
            budget_model.Budget.user_id == user_id,
            budget_model.Budget.category_id == category_id,
        )
        .count()
    )


def delete_budgets_for_category(db: Session, user_id: UUID, category_id: UUID) -> None:
    (
        db.query(budget_model.Budget)
        .filter(
            budget_model.Budget.user_id == user_id,
            budget_model.Budget.category_id == category_id,
        )
        .delete(synchronize_session=False)
    )
    db.flush()


def get_spent_amounts_for_budgets(
    db: Session, user_id: UUID, budget_ids: list[UUID]
) -> dict[UUID, Decimal]:
    if not budget_ids:
        return {}
    rows = (
        db.query(
            budget_model.Budget.id,
            func.coalesce(func.sum(transaction_model.Transaction.amount), 0),
        )
        .select_from(budget_model.Budget)
        .outerjoin(
            transaction_model.Transaction,
            and_(
                transaction_model.Transaction.user_id == budget_model.Budget.user_id,
                transaction_model.Transaction.category_id
                == budget_model.Budget.category_id,
                transaction_model.Transaction.currency == budget_model.Budget.currency,
                transaction_model.Transaction.type == "expense",
                transaction_model.Transaction.transaction_date
                >= budget_model.Budget.period_start,
                transaction_model.Transaction.transaction_date
                <= budget_model.Budget.period_end,
            ),
        )
        .filter(
            budget_model.Budget.user_id == user_id,
            budget_model.Budget.id.in_(budget_ids),
        )
        .group_by(budget_model.Budget.id)
        .all()
    )
    totals: dict[UUID, Decimal] = {}
    for budget_id, total in rows:
        if isinstance(total, Decimal):
            totals[budget_id] = total
        else:
            totals[budget_id] = Decimal(str(total))
    return totals
