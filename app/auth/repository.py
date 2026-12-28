from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import auth_identity as auth_identity_model
from app.models import password_reset as password_reset_model
from app.models import user as user_model


def get_user_by_email(db: Session, email: str) -> Optional[user_model.User]:
    return db.query(user_model.User).filter(user_model.User.email == email).first()


def create_user(
    db: Session,
    *,
    display_name: str,
    email: Optional[str],
    phone_number: Optional[str],
    password_hash: Optional[str],
    preferred_currency: str,
    theme: str,
) -> user_model.User:
    new_user = user_model.User(
        display_name=display_name,
        email=email,
        phone_number=phone_number,
        password_hash=password_hash,
        preferred_currency=preferred_currency,
        theme=theme,
    )
    db.add(new_user)
    db.flush()  # Retrieve ID without committing
    return new_user


def get_auth_identity(
    db: Session, provider: str, provider_subject: str
) -> Optional[auth_identity_model.AuthIdentity]:
    return (
        db.query(auth_identity_model.AuthIdentity)
        .filter(
            auth_identity_model.AuthIdentity.provider == provider,
            auth_identity_model.AuthIdentity.provider_subject == provider_subject,
        )
        .first()
    )


def create_auth_identity(
    db: Session, user_id: UUID, provider: str, provider_subject: str
) -> auth_identity_model.AuthIdentity:
    identity = auth_identity_model.AuthIdentity(
        user_id=user_id,
        provider=provider,
        provider_subject=provider_subject,
    )
    db.add(identity)
    db.flush()
    return identity


def invalidate_user_password_tokens(db: Session, user_id: UUID) -> None:
    db.query(password_reset_model.PasswordResetToken).filter(
        password_reset_model.PasswordResetToken.user_id == user_id,
        password_reset_model.PasswordResetToken.used_at.is_(None),
    ).update(
        {"used_at": datetime.now(timezone.utc)},
        synchronize_session=False,
    )


def save_password_reset_token(
    db: Session, reset_token: password_reset_model.PasswordResetToken
) -> None:
    db.add(reset_token)
    db.flush()


def get_valid_reset_token(
    db: Session, token_hash: str
) -> Optional[password_reset_model.PasswordResetToken]:
    return (
        db.query(password_reset_model.PasswordResetToken)
        .filter(
            password_reset_model.PasswordResetToken.token_hash == token_hash,
            password_reset_model.PasswordResetToken.used_at.is_(None),
        )
        .first()
    )


def update_user_password(
    db: Session, user: user_model.User, password_hash: str
) -> None:
    user.password_hash = password_hash
    db.flush()


def mark_token_used(
    db: Session, reset_token: password_reset_model.PasswordResetToken
) -> None:
    reset_token.used_at = datetime.now(timezone.utc)
    db.flush()
