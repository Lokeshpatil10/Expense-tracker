from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.categories.exceptions
import app.categories.repository
import app.categories.service
import app.notifications.service
from app.budgets import exceptions, repository, schemas
from app.models import budget as budget_model


@dataclass(frozen=True)
class TransactionBudgetContext:
    user_id: UUID
    category_id: Optional[UUID]
    transaction_type: str
    currency: str
    transaction_date: date


def _get_budget_for_user(
    db: Session, budget_id: UUID, user_id: UUID
) -> budget_model.Budget:
    budget = repository.get_budget_by_id_for_user(db, budget_id, user_id)
    if not budget:
        raise exceptions.BudgetNotFoundError("Budget not found")
    return budget


def _parse_month_filter(month: str) -> tuple[date, date]:
    try:
        return schemas.parse_budget_month(month)
    except ValueError as exc:
        raise exceptions.InvalidBudgetMonthError(str(exc)) from exc


def _to_decimal(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _to_budget_read(
    budget: budget_model.Budget,
    amount_spent: Decimal,
    thresholds: list[Decimal],
) -> schemas.BudgetRead:
    limit_amount = _to_decimal(budget.limit_amount)
    return schemas.BudgetRead(
        id=budget.id,
        category_id=budget.category_id,
        limit_amount=limit_amount,
        currency=budget.currency.strip().upper(),
        period_start=budget.period_start,
        period_end=budget.period_end,
        amount_spent=amount_spent,
        remaining_amount=limit_amount - amount_spent,
        thresholds=sorted(thresholds),
        created_at=budget.created_at,
        updated_at=budget.updated_at,
    )


def _spent_amounts_for_budgets(
    db: Session, user_id: UUID, budgets: list[budget_model.Budget]
) -> dict[UUID, Decimal]:
    totals = repository.get_spent_amounts_for_budgets(
        db, user_id, [budget.id for budget in budgets]
    )
    return {budget.id: totals.get(budget.id, Decimal("0.00")) for budget in budgets}


def _format_percent(value: Decimal) -> str:
    normalized = value.normalize()
    if normalized == normalized.to_integral():
        return str(normalized.quantize(Decimal("1")))
    return f"{normalized:f}"


def _evaluate_budgets(db: Session, budgets: list[budget_model.Budget]) -> None:
    if not budgets:
        return

    unique_budgets = {budget.id: budget for budget in budgets}
    budget_list = list(unique_budgets.values())
    spent_amounts = _spent_amounts_for_budgets(db, budget_list[0].user_id, budget_list)

    for budget in budget_list:
        limit_amount = _to_decimal(budget.limit_amount)
        if limit_amount <= 0:
            continue
        spent = spent_amounts[budget.id]
        percent_spent = (spent / limit_amount) * Decimal("100")
        thresholds = repository.list_enabled_thresholds_for_budget(db, budget.id)
        if not thresholds:
            continue

        category = app.categories.repository.get_category_by_id_for_user(
            db, budget.category_id, budget.user_id
        )
        category_name = category.name if category else "Unknown category"
        currency = budget.currency.strip().upper()
        period = budget.period_start.strftime("%Y-%m")
        remaining = limit_amount - spent

        for threshold in thresholds:
            threshold_percent = _to_decimal(threshold.threshold_percent)
            if percent_spent < threshold_percent:
                continue

            crossed_at = datetime.now(timezone.utc)
            event = repository.create_alert_event_if_absent(
                db,
                budget_id=budget.id,
                threshold_percent=threshold_percent,
                crossed_at=crossed_at,
            )
            if event is None:
                continue

            threshold_text = _format_percent(threshold_percent)
            title = f"Budget threshold reached: {category_name} ({period})"
            message = (
                f"You have spent {spent:.2f} {currency} of your "
                f"{limit_amount:.2f} {currency} {category_name} budget for "
                f"{period}. The {threshold_text}% threshold was reached "
                f"({percent_spent:.2f}% spent). Remaining budget: "
                f"{remaining:.2f} {currency}."
            )
            notification = app.notifications.service.create_notification(
                db,
                user_id=budget.user_id,
                notification_type=(
                    app.notifications.service.BUDGET_THRESHOLD_NOTIFICATION_TYPE
                ),
                title=title,
                message=message,
                dedupe_key=(f"budget_threshold:{budget.id}:{threshold_percent:.2f}"),
            )
            event.notification_id = notification.id
            db.flush()


def evaluate_budgets_for_transactions(
    db: Session, contexts: list[TransactionBudgetContext]
) -> None:
    affected_budgets: dict[UUID, budget_model.Budget] = {}
    for context in contexts:
        if context.transaction_type != "expense" or context.category_id is None:
            continue
        budgets = repository.list_budgets_for_transaction_scope(
            db,
            user_id=context.user_id,
            category_id=context.category_id,
            currency=context.currency,
            transaction_date=context.transaction_date,
        )
        for budget in budgets:
            affected_budgets[budget.id] = budget
    _evaluate_budgets(db, list(affected_budgets.values()))


def create_budget(
    db: Session,
    user_id: UUID,
    default_currency: str,
    budget_data: schemas.BudgetCreate,
) -> schemas.BudgetRead:
    try:
        category = app.categories.service.get_category_for_user(
            db, budget_data.category_id, user_id
        )
    except app.categories.exceptions.CategoryNotFoundError as exc:
        raise exceptions.BudgetCategoryNotFoundError("Category not found") from exc

    if category.type != "expense":
        raise exceptions.BudgetCategoryTypeMismatchError(
            "Budget category must be an expense category"
        )

    period_start, period_end = schemas.parse_budget_month(budget_data.month)
    existing = repository.get_budget_by_category_and_period(
        db,
        user_id,
        budget_data.category_id,
        period_start,
        period_end,
    )
    if existing:
        raise exceptions.BudgetAlreadyExistsError(
            "Budget already exists for this category and month"
        )

    currency = (
        budget_data.currency
        if budget_data.currency is not None
        else default_currency.strip().upper()
    )
    try:
        budget = repository.create_budget(
            db,
            user_id=user_id,
            category_id=budget_data.category_id,
            limit_amount=budget_data.limit_amount,
            currency=currency,
            period_start=period_start,
            period_end=period_end,
        )
    except IntegrityError as exc:
        db.rollback()
        raise exceptions.BudgetAlreadyExistsError(
            "Budget already exists for this category and month"
        ) from exc

    thresholds = sorted(budget_data.thresholds)
    repository.replace_thresholds(db, budget.id, thresholds)
    _evaluate_budgets(db, [budget])
    db.commit()
    db.refresh(budget)
    spent = _spent_amounts_for_budgets(db, user_id, [budget])
    return _to_budget_read(budget, spent[budget.id], thresholds)


def list_budgets(
    db: Session,
    user_id: UUID,
    page: int,
    limit: int,
    *,
    month: Optional[str] = None,
    category_id: Optional[UUID] = None,
) -> schemas.BudgetListResponse:
    period_start = None
    period_end = None
    if month is not None:
        period_start, period_end = _parse_month_filter(month)

    offset = (page - 1) * limit
    budgets, total = repository.list_budgets_for_user(
        db,
        user_id,
        offset,
        limit,
        period_start=period_start,
        period_end=period_end,
        category_id=category_id,
    )
    spent_amounts = _spent_amounts_for_budgets(db, user_id, budgets)
    thresholds_by_budget = repository.list_thresholds_for_budgets(
        db, [budget.id for budget in budgets]
    )
    total_pages = (total + limit - 1) // limit if total else 0
    return schemas.BudgetListResponse(
        items=[
            _to_budget_read(
                budget,
                spent_amounts[budget.id],
                thresholds_by_budget.get(budget.id, []),
            )
            for budget in budgets
        ],
        page=page,
        limit=limit,
        total=total,
        total_pages=total_pages,
    )


def get_budget(db: Session, user_id: UUID, budget_id: UUID) -> schemas.BudgetRead:
    budget = _get_budget_for_user(db, budget_id, user_id)
    spent = _spent_amounts_for_budgets(db, user_id, [budget])
    thresholds = repository.list_thresholds_for_budgets(db, [budget.id]).get(
        budget.id, []
    )
    return _to_budget_read(budget, spent[budget.id], thresholds)


def update_budget(
    db: Session,
    user_id: UUID,
    budget_id: UUID,
    update_data: schemas.BudgetUpdate,
) -> schemas.BudgetRead:
    budget = _get_budget_for_user(db, budget_id, user_id)
    changes: dict[str, object] = {}
    if "limit_amount" in update_data.model_fields_set:
        changes["limit_amount"] = update_data.limit_amount
    if "currency" in update_data.model_fields_set:
        changes["currency"] = update_data.currency
    updated = repository.update_budget(db, budget, changes)

    if "thresholds" in update_data.model_fields_set:
        thresholds = sorted(update_data.thresholds or [])
        repository.replace_thresholds(db, updated.id, thresholds)
    else:
        thresholds = repository.list_thresholds_for_budgets(db, [updated.id]).get(
            updated.id, []
        )

    _evaluate_budgets(db, [updated])
    db.commit()
    db.refresh(updated)
    spent = _spent_amounts_for_budgets(db, user_id, [updated])
    return _to_budget_read(updated, spent[updated.id], thresholds)


def delete_budget(db: Session, user_id: UUID, budget_id: UUID) -> None:
    budget = _get_budget_for_user(db, budget_id, user_id)
    repository.delete_budget(db, budget)
    db.commit()
