from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app import database
from app.api import deps
from app.auth import exceptions, schemas, service
from app.core import errors
from app.models import user as user_model

router = APIRouter(prefix="/auth", tags=["authentication"])


def _build_token_response(user: user_model.User) -> schemas.Token:
    return schemas.Token(access_token=service.issue_access_token(user.id))


@router.post(
    "/register", response_model=schemas.Token, status_code=status.HTTP_201_CREATED
)
def register_endpoint(
    user_data: schemas.UserRegister,
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.Token:
    try:
        user = service.register_user(db, user_data)
    except exceptions.EmailAlreadyRegisteredError as exc:
        raise errors.APIError(
            status_code=status.HTTP_409_CONFLICT,
            code="EMAIL_ALREADY_REGISTERED",
            message=str(exc),
        ) from exc
    return _build_token_response(user)


@router.post("/login", response_model=schemas.Token)
def login_endpoint(
    user_data: schemas.UserLogin,
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.Token:
    try:
        user = service.authenticate_user(db, user_data)
    except exceptions.AuthenticationError as exc:
        raise errors.APIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_CREDENTIALS",
            message=str(exc),
        ) from exc
    return _build_token_response(user)


@router.post("/google", response_model=schemas.Token)
def google_auth_endpoint(
    google_request: schemas.GoogleAuthRequest,
    db: Annotated[Session, Depends(database.get_db)],
) -> schemas.Token:
    try:
        user = service.authenticate_google_user(db, google_request)
    except exceptions.AuthenticationError as exc:
        raise errors.APIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="AUTHENTICATION_FAILED",
            message=str(exc),
        ) from exc
    return _build_token_response(user)


@router.post("/logout", response_model=schemas.LogoutResponse)
def logout_endpoint(
    current_user: Annotated[user_model.User, Depends(deps.get_current_user)],
) -> schemas.LogoutResponse:
    return schemas.LogoutResponse(message="Logged out successfully")
