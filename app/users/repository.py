from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import user as user_model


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
    db.flush()
    return user
