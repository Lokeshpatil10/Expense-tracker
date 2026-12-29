from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.categories.exceptions
import app.categories.service
from app.budgets import exceptions, repository, schemas
from app.models import budget as budget_model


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
    budget: budget_model.Budget, amount_spent: Decimal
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
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise exceptions.BudgetAlreadyExistsError(
            "Budget already exists for this category and month"
        ) from exc
    db.refresh(budget)
    spent = _spent_amounts_for_budgets(db, user_id, [budget])
    return _to_budget_read(budget, spent[budget.id])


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
    total_pages = (total + limit - 1) // limit if total else 0
    return schemas.BudgetListResponse(
        items=[_to_budget_read(budget, spent_amounts[budget.id]) for budget in budgets],
        page=page,
        limit=limit,
        total=total,
        total_pages=total_pages,
    )


def get_budget(db: Session, user_id: UUID, budget_id: UUID) -> schemas.BudgetRead:
    budget = _get_budget_for_user(db, budget_id, user_id)
    spent = _spent_amounts_for_budgets(db, user_id, [budget])
    return _to_budget_read(budget, spent[budget.id])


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
    db.commit()
    db.refresh(updated)
    spent = _spent_amounts_for_budgets(db, user_id, [updated])
    return _to_budget_read(updated, spent[updated.id])


def delete_budget(db: Session, user_id: UUID, budget_id: UUID) -> None:
    budget = _get_budget_for_user(db, budget_id, user_id)
    repository.delete_budget(db, budget)
    db.commit()
