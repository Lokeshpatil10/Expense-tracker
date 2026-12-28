from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.transactions.repository
from app.users import exceptions, repository, schemas


def _resolve_opening_funds(
    user, update_data: schemas.UserUpdate, new_preferred_currency: str
) -> tuple[object, object]:
    fields_set = update_data.model_fields_set
    has_amount = "opening_available_funds" in fields_set
    has_currency = "opening_funds_currency" in fields_set

    if has_amount and update_data.opening_available_funds is None:
        if has_currency and update_data.opening_funds_currency is not None:
            raise exceptions.UserValidationError(
                "opening_funds_currency must be null when "
                "opening_available_funds is null"
            )
        return None, None

    new_amount = (
        update_data.opening_available_funds
        if has_amount
        else user.opening_available_funds
    )
    if has_currency:
        new_currency = update_data.opening_funds_currency
        if new_currency is None:
            if new_amount is not None:
                raise exceptions.UserValidationError(
                    "opening_funds_currency must be set when "
                    "opening_available_funds is set"
                )
        elif new_amount is None:
            raise exceptions.UserValidationError(
                "opening_available_funds must be set when opening_funds_currency is set"
            )
        return new_amount, new_currency

    if new_amount is None:
        return None, None
    if user.opening_available_funds is None:
        return new_amount, new_preferred_currency.strip().upper()
    return new_amount, user.opening_funds_currency


def update_user_profile(
    db: Session, user_id: UUID, update_data: schemas.UserUpdate
) -> schemas.UserResponse:
    user = repository.get_user_by_id(db, user_id)
    if not user:
        raise exceptions.UserNotFoundError("User not found")

    new_preferred_currency = (
        update_data.preferred_currency
        if update_data.preferred_currency is not None
        else user.preferred_currency
    )
    opening_available_funds, opening_funds_currency = _resolve_opening_funds(
        user, update_data, new_preferred_currency
    )
    try:
        updated_user = repository.update_user(
            db,
            user,
            display_name=update_data.display_name,
            email=update_data.email,
            phone_number=update_data.phone_number,
            preferred_currency=update_data.preferred_currency,
            theme=update_data.theme,
            opening_available_funds=opening_available_funds,
            opening_funds_currency=opening_funds_currency,
        )
    except IntegrityError as exc:
        db.rollback()
        raise exceptions.UserConflictError(
            "Email or phone number already in use"
        ) from exc
    db.commit()
    db.refresh(updated_user)
    return schemas.UserResponse.model_validate(updated_user)


def get_available_funds_summary(
    db: Session, user_id: UUID
) -> schemas.AvailableFundsSummary:
    user = repository.get_user_by_id(db, user_id)
    if not user:
        raise exceptions.UserNotFoundError("User not found")

    opening_amount = user.opening_available_funds
    if opening_amount is not None:
        currency = (
            (user.opening_funds_currency or user.preferred_currency).strip().upper()
        )
    else:
        currency = user.preferred_currency.strip().upper()

    totals = app.transactions.repository.sum_amounts_by_type_for_currency(
        db, user_id, currency
    )
    income = totals["income"]
    expenses = totals["expense"]
    tracked_available_funds = (
        opening_amount + income - expenses if opening_amount is not None else None
    )
    return schemas.AvailableFundsSummary(
        currency=currency,
        has_opening_funds=opening_amount is not None,
        opening_available_funds=opening_amount,
        recorded_income=income,
        recorded_expenses=expenses,
        tracked_available_funds=tracked_available_funds,
        is_estimate=True,
    )
