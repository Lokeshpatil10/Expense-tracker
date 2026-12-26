from sqlalchemy.orm import Session
from app.auth import repository as repo
from app.auth.schemas import UserRegister, UserLogin, GoogleAuthRequest
from app.auth.security import get_password_hash, verify_password, create_access_token
from app.users.repository import get_user_by_id
from app.models.password_reset import PasswordResetToken
from typing import Optional, Dict, Tuple, Any
import secrets
import hashlib
from datetime import datetime, timedelta, timezone


def register_user(db: Session, user_data: UserRegister):
    existing = repo.get_user_by_email(db, user_data.email)
    if existing:
        return None, "Email already registered"

    hashed_password = get_password_hash(user_data.password)
    user = repo.create_user(db, user_data, hashed_password)
    db.commit()
    db.refresh(user)
    return user, None

def authenticate_user(db: Session, user_data: UserLogin):
    user = repo.get_user_by_email(db, user_data.email)
    if not user or not user.password_hash or not verify_password(user_data.password, user.password_hash):
        return None, "Incorrect email or password"
    return user, None

def authenticate_google_user(db: Session, google_request: GoogleAuthRequest) -> Tuple:
    """
    Validates Google ID token, finds or creates user with linked auth identity.
    Returns (user, error_message) tuple.
    """
    decoded = verify_google_id_token(google_request.id_token)
    if not decoded:
        return None, "Invalid Google ID token"

    provider = "google"
    provider_subject = decoded.get("sub")

    if not provider_subject:
        return None, "Google token missing subject"

    identity = repo.get_auth_identity(db, provider, provider_subject)
    if identity:
        user = identity.user
        if not user.is_active:
            return None, "User account is deactivated"
        return user, None

    email = decoded.get("email")
    display_name = decoded.get("name", "Google User")

    existing_user = repo.get_user_by_email(db, email) if email else None

    if existing_user and existing_user.password_hash is not None:
        new_identity = repo.create_auth_identity(db, existing_user.id, provider, provider_subject)
        db.commit()
        db.refresh(new_identity)
        return existing_user, None

    if existing_user:
        repo.create_auth_identity(db, existing_user.id, provider, provider_subject)
        db.commit()
        return existing_user, None

    new_user = repo.create_oauth_user(
        db,
        display_name=display_name,
        email=email,
        preferred_currency="INR",
        theme="system"
    )
    repo.create_auth_identity(db, new_user.id, provider, provider_subject)
    db.commit()
    db.refresh(new_user)
    return new_user, None

def verify_google_id_token(id_token: str) -> Optional[Dict[str, Any]]:
    """Verify Google ID token and return decoded payload."""
    try:
        import httpx

        resp = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo?id_token=" + id_token,
            timeout=10.0
        )
        if resp.status_code != 200:
            return None
        return resp.json()
    except Exception:
        return None

def issue_access_token(user_id: str):
    return create_access_token(data={"sub": user_id})

def request_password_reset(db: Session, email: str):
    user = repo.get_user_by_email(db, email)
    if not user:
        return None  # Still return None to avoid enumeration

    repo.invalidate_user_password_tokens(db, user.id)

    raw_token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    reset = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    repo.save_password_reset_token(db, reset)
    db.commit()

    return raw_token

def confirm_password_reset(db: Session, token: str, new_password: str):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    reset = repo.get_valid_reset_token(db, token_hash)

    if not reset or reset.expires_at < datetime.now(timezone.utc):
        return False

    user = repo.get_user_by_id(db, reset.user_id)
    if not user:
        return False

    repo.update_user_password(db, user, get_password_hash(new_password))
    repo.mark_token_used(db, reset)
    db.commit()
    return True
