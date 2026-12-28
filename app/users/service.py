from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.users import exceptions, repository, schemas


def update_user_profile(
    db: Session, user_id: UUID, update_data: schemas.UserUpdate
) -> schemas.UserResponse:
    user = repository.get_user_by_id(db, user_id)
    if not user:
        raise exceptions.UserNotFoundError("User not found")
    try:
        updated_user = repository.update_user(
            db,
            user,
            display_name=update_data.display_name,
            email=update_data.email,
            phone_number=update_data.phone_number,
            preferred_currency=update_data.preferred_currency,
            theme=update_data.theme,
        )
    except IntegrityError as exc:
        db.rollback()
        raise exceptions.UserConflictError(
            "Email or phone number already in use"
        ) from exc
    db.commit()
    db.refresh(updated_user)
    return schemas.UserResponse.model_validate(updated_user)
