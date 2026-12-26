import uuid
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import update
from app.models.user import User
from app.users.schemas import UserUpdate

def get_user_by_id(db: Session, user_id: uuid.UUID) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()

def update_user(db: Session, user: User, update_data: UserUpdate, hashed_password: str = None) -> User:
    if update_data.display_name is not None:
        user.display_name = update_data.display_name
    if update_data.preferred_currency is not None:
        user.preferred_currency = update_data.preferred_currency
    if update_data.theme is not None:
        user.theme = update_data.theme
    if hashed_password is not None:
        user.password_hash = hashed_password
    db.flush()
    return user