import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

import app.categories.service
import app.users.repository
from app.auth import exceptions, repository, schemas, security
from app.integrations import google_oauth
from app.models import password_reset as password_reset_model
from app.models import user as user_model


def register_user(db: Session, user_data: schemas.UserRegister) -> user_model.User:
    existing = repository.get_user_by_email(db, user_data.email)
    if existing:
        raise exceptions.EmailAlreadyRegisteredError("Email already registered")

    user = repository.create_user(
        db,
        display_name=user_data.display_name,
        email=user_data.email,
        phone_number=user_data.phone_number,
        password_hash=security.get_password_hash(user_data.password),
        preferred_currency=user_data.preferred_currency,
        theme=user_data.theme,
    )
    app.categories.service.seed_default_categories(db, user.id)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, user_data: schemas.UserLogin) -> user_model.User:
    user = repository.get_user_by_email(db, user_data.email)
    if (
        not user
        or not user.password_hash
        or not security.verify_password(user_data.password, user.password_hash)
    ):
        raise exceptions.AuthenticationError("Incorrect email or password")
    return user


def authenticate_google_user(
    db: Session, google_request: schemas.GoogleAuthRequest
) -> user_model.User:
    """Validate a Google ID token and find or create the linked user."""
    decoded = google_oauth.verify_google_id_token(google_request.id_token)
    if not decoded:
        raise exceptions.AuthenticationError("Invalid Google ID token")

    provider = "google"
    provider_subject = decoded.get("sub")
    if not provider_subject:
        raise exceptions.AuthenticationError("Google token missing subject")

    identity = repository.get_auth_identity(db, provider, provider_subject)
    if identity:
        user = identity.user
        if not user.is_active:
            raise exceptions.AuthenticationError("User account is deactivated")
        return user

    email = decoded.get("email")
    display_name = decoded.get("name", "Google User")
    existing_user = repository.get_user_by_email(db, email) if email else None

    if existing_user:
        if not existing_user.is_active:
            raise exceptions.AuthenticationError("User account is deactivated")
        repository.create_auth_identity(
            db, existing_user.id, provider, provider_subject
        )
        db.commit()
        return existing_user

    new_user = repository.create_user(
        db,
        display_name=display_name,
        email=email,
        phone_number=None,
        password_hash=None,
        preferred_currency="INR",
        theme="system",
    )
    app.categories.service.seed_default_categories(db, new_user.id)
    repository.create_auth_identity(db, new_user.id, provider, provider_subject)
    db.commit()
    db.refresh(new_user)
    return new_user


def issue_access_token(user_id: UUID) -> str:
    return security.create_access_token({"sub": str(user_id)})


def get_current_user(db: Session, token: str) -> user_model.User:
    user_id = security.decode_access_token(token)
    if not user_id:
        raise exceptions.AuthenticationError("Invalid or expired token")

    try:
        parsed_user_id = UUID(user_id)
    except ValueError as exc:
        raise exceptions.AuthenticationError("Invalid or expired token") from exc

    user = app.users.repository.get_user_by_id(db, parsed_user_id)
    if not user:
        raise exceptions.AuthenticationError("User not found")
    if not user.is_active:
        raise exceptions.AuthenticationError("Inactive user")
    return user


def request_password_reset(db: Session, email: str) -> Optional[str]:
    user = repository.get_user_by_email(db, email)
    if not user:
        return None  # Avoid account enumeration

    repository.invalidate_user_password_tokens(db, user.id)

    raw_token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    reset_token = password_reset_model.PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    repository.save_password_reset_token(db, reset_token)
    db.commit()

    return raw_token


def confirm_password_reset(db: Session, token: str, new_password: str) -> bool:
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    reset_token = repository.get_valid_reset_token(db, token_hash)
    if not reset_token:
        return False

    expires_at = reset_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        return False

    user = app.users.repository.get_user_by_id(db, reset_token.user_id)
    if not user:
        return False

    repository.update_user_password(db, user, security.get_password_hash(new_password))
    repository.mark_token_used(db, reset_token)
    db.commit()
    return True
