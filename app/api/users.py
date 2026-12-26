from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.users.schemas import UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: Annotated[User, Depends(get_current_user)]):
    return UserResponse(
        id=str(current_user.id),
        display_name=current_user.display_name,
        email=current_user.email,
        phone_number=current_user.phone_number,
        preferred_currency=current_user.preferred_currency,
        theme=current_user.theme,
        is_active=current_user.is_active,
        created_at=current_user.created_at
    )

@router.patch("/me", response_model=UserResponse)
def update_current_user(
    update_data: UserUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):
    from app.users import service as user_service
    return user_service.update_user_profile(db, current_user.id, update_data)