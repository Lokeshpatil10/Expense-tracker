from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import and_, func
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models import budget as budget_model
from app.models import budget_alert_event as budget_alert_event_model
from app.models import budget_threshold as budget_threshold_model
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
    (
        db.query(budget_alert_event_model.BudgetAlertEvent)
        .filter(budget_alert_event_model.BudgetAlertEvent.budget_id == budget.id)
        .delete(synchronize_session=False)
    )
    (
        db.query(budget_threshold_model.BudgetThreshold)
        .filter(budget_threshold_model.BudgetThreshold.budget_id == budget.id)
        .delete(synchronize_session=False)
    )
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
    budget_ids = [
        row[0]
        for row in (
            db.query(budget_model.Budget.id)
            .filter(
                budget_model.Budget.user_id == user_id,
                budget_model.Budget.category_id == category_id,
            )
            .all()
        )
    ]
    if budget_ids:
        (
            db.query(budget_alert_event_model.BudgetAlertEvent)
            .filter(budget_alert_event_model.BudgetAlertEvent.budget_id.in_(budget_ids))
            .delete(synchronize_session=False)
        )
        (
            db.query(budget_threshold_model.BudgetThreshold)
            .filter(budget_threshold_model.BudgetThreshold.budget_id.in_(budget_ids))
            .delete(synchronize_session=False)
        )
        (
            db.query(budget_model.Budget)
            .filter(budget_model.Budget.id.in_(budget_ids))
            .delete(synchronize_session=False)
        )
    db.flush()


def list_thresholds_for_budgets(
    db: Session, budget_ids: list[UUID]
) -> dict[UUID, list[Decimal]]:
    thresholds_by_budget: dict[UUID, list[Decimal]] = {
        budget_id: [] for budget_id in budget_ids
    }
    if not budget_ids:
        return thresholds_by_budget

    rows = (
        db.query(budget_threshold_model.BudgetThreshold)
        .filter(budget_threshold_model.BudgetThreshold.budget_id.in_(budget_ids))
        .order_by(
            budget_threshold_model.BudgetThreshold.budget_id.asc(),
            budget_threshold_model.BudgetThreshold.threshold_percent.asc(),
        )
        .all()
    )
    for row in rows:
        thresholds_by_budget.setdefault(row.budget_id, []).append(row.threshold_percent)
    return thresholds_by_budget


def replace_thresholds(db: Session, budget_id: UUID, thresholds: list[Decimal]) -> None:
    (
        db.query(budget_threshold_model.BudgetThreshold)
        .filter(budget_threshold_model.BudgetThreshold.budget_id == budget_id)
        .delete(synchronize_session=False)
    )
    db.flush()
    if thresholds:
        db.add_all(
            [
                budget_threshold_model.BudgetThreshold(
                    budget_id=budget_id,
                    threshold_percent=threshold,
                    is_enabled=True,
                )
                for threshold in thresholds
            ]
        )
        db.flush()


def list_enabled_thresholds_for_budget(
    db: Session, budget_id: UUID
) -> list[budget_threshold_model.BudgetThreshold]:
    return (
        db.query(budget_threshold_model.BudgetThreshold)
        .filter(
            budget_threshold_model.BudgetThreshold.budget_id == budget_id,
            budget_threshold_model.BudgetThreshold.is_enabled.is_(True),
        )
        .order_by(budget_threshold_model.BudgetThreshold.threshold_percent.asc())
        .all()
    )


def list_budgets_for_transaction_scope(
    db: Session,
    *,
    user_id: UUID,
    category_id: UUID,
    currency: str,
    transaction_date: date,
) -> list[budget_model.Budget]:
    return (
        db.query(budget_model.Budget)
        .filter(
            budget_model.Budget.user_id == user_id,
            budget_model.Budget.category_id == category_id,
            budget_model.Budget.currency == currency,
            budget_model.Budget.period_start <= transaction_date,
            budget_model.Budget.period_end >= transaction_date,
        )
        .all()
    )


def create_alert_event_if_absent(
    db: Session,
    *,
    budget_id: UUID,
    threshold_percent: Decimal,
    crossed_at: datetime,
) -> Optional[budget_alert_event_model.BudgetAlertEvent]:
    values = {
        "id": uuid4(),
        "budget_id": budget_id,
        "threshold_percent": threshold_percent,
        "crossed_at": crossed_at,
    }
    dialect_name = db.bind.dialect.name if db.bind is not None else ""
    insert_fn = postgresql_insert if dialect_name == "postgresql" else sqlite_insert
    statement = (
        insert_fn(budget_alert_event_model.BudgetAlertEvent)
        .values(**values)
        .on_conflict_do_nothing(index_elements=["budget_id", "threshold_percent"])
        .returning(budget_alert_event_model.BudgetAlertEvent.id)
    )
    inserted_id = db.execute(statement).scalar_one_or_none()
    if inserted_id is None:
        return None
    db.flush()
    return db.get(budget_alert_event_model.BudgetAlertEvent, inserted_id)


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
