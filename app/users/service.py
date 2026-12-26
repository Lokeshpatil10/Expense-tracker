from sqlalchemy.orm import Session
from uuid import UUID
from typing import Optional
from app.users.repository import get_user_by_id, update_user as update_user_repo
from app.users.schemas import UserResponse, UserUpdate

def get_user_profile(db: Session, user_id: UUID) -> Optional[UserResponse]:
    user = get_user_by_id(db, user_id)
    if not user:
        return None
    return UserResponse(
        id=str(user.id),
        display_name=user.display_name,
        email=user.email,
        phone_number=user.phone_number,
        preferred_currency=user.preferred_currency,
        theme=user.theme,
        is_active=user.is_active,
        created_at=user.created_at
    )

def update_user_profile(db: Session, user_id: UUID, update_data: UserUpdate, hashed_password: str = None) -> UserResponse:
    user = get_user_by_id(db, user_id)
    updated_user = update_user_repo(db, user, update_data, hashed_password)
    db.commit()
    db.refresh(updated_user)
    return UserResponse(
        id=str(updated_user.id),
        display_name=updated_user.display_name,
        email=updated_user.email,
        phone_number=updated_user.phone_number,
        preferred_currency=updated_user.preferred_currency,
        theme=updated_user.theme,
        is_active=updated_user.is_active,
        created_at=updated_user.created_at
    )