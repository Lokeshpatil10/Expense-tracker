from typing import Any, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import user as user_model

UNSET = object()


def get_user_by_id(db: Session, user_id: UUID) -> Optional[user_model.User]:
    return db.query(user_model.User).filter(user_model.User.id == user_id).first()


def update_user(
    db: Session,
    user: user_model.User,
    *,
    display_name: Optional[str] = None,
    email: Optional[str] = None,
    phone_number: Optional[str] = None,
    preferred_currency: Optional[str] = None,
    theme: Optional[str] = None,
    opening_available_funds: Any = UNSET,
    opening_funds_currency: Any = UNSET,
) -> user_model.User:
    if display_name is not None:
        user.display_name = display_name
    if email is not None:
        user.email = email
    if phone_number is not None:
        user.phone_number = phone_number
    if preferred_currency is not None:
        user.preferred_currency = preferred_currency
    if theme is not None:
        user.theme = theme
    if opening_available_funds is not UNSET:
        user.opening_available_funds = opening_available_funds
    if opening_funds_currency is not UNSET:
        user.opening_funds_currency = opening_funds_currency
    db.flush()
    return user
