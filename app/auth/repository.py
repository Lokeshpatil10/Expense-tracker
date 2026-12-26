from sqlalchemy.orm import Session
from app.models.user import User
from app.models.auth_identity import AuthIdentity
from app.models.password_reset import PasswordResetToken
from app.auth.schemas import UserRegister
import uuid
from datetime import datetime, timezone
from typing import Optional

def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email).first()

def get_user_by_id(db: Session, user_id: uuid.UUID) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()

def create_user(db: Session, user_data: UserRegister, hashed_password: str) -> User:
    new_user = User(
        display_name=user_data.display_name,
        email=user_data.email,
        phone_number=user_data.phone_number,
        password_hash=hashed_password,
        preferred_currency=user_data.preferred_currency,
        theme=user_data.theme,
    )
    db.add(new_user)
    db.flush()  # Retrieve ID without committing
    return new_user


def create_oauth_user(db: Session, display_name: str, email: Optional[str], preferred_currency: str = "INR", theme: str = "system") -> User:
    """Create a user for an OAuth provider without a password."""
    new_user = User(
        display_name=display_name,
        email=email,
        phone_number=None,
        password_hash=None,
        preferred_currency=preferred_currency,
        theme=theme,
    )
    db.add(new_user)
    db.flush()  # Retrieve ID without committing
    return new_user

def get_auth_identity(db: Session, provider: str, provider_subject: str) -> Optional[AuthIdentity]:
    return db.query(AuthIdentity).filter(
        AuthIdentity.provider == provider,
        AuthIdentity.provider_subject == provider_subject
    ).first()

def create_auth_identity(db: Session, user_id: uuid.UUID, provider: str, provider_subject: str) -> AuthIdentity:
    identity = AuthIdentity(
        user_id=user_id,
        provider=provider,
        provider_subject=provider_subject,
        created_at=datetime.now(timezone.utc)
    )
    db.add(identity)
    db.flush()
    return identity

def invalidate_user_password_tokens(db: Session, user_id: uuid.UUID):
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user_id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": datetime.now()}, synchronize_session=False)

def save_password_reset_token(db: Session, reset_token: PasswordResetToken):
    db.add(reset_token)
    db.flush()

def get_valid_reset_token(db: Session, token_hash: str) -> Optional[PasswordResetToken]:
    return db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == token_hash,
        PasswordResetToken.used_at.is_(None),
    ).first()

def update_user_password(db: Session, user: User, password_hash: str):
    user.password_hash = password_hash
    db.flush()

def mark_token_used(db: Session, token: PasswordResetToken):
    token.used_at = datetime.now()
    db.flush()
