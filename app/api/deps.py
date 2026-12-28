from typing import Annotated

from fastapi import Depends, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app import database
from app.auth import exceptions, service
from app.core import errors
from app.models import user as user_model

OAUTH2_SCHEME = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_current_user(
    token: Annotated[str, Depends(OAUTH2_SCHEME)],
    db: Annotated[Session, Depends(database.get_db)],
) -> user_model.User:
    try:
        return service.get_current_user(db, token)
    except exceptions.AuthenticationError as exc:
        raise errors.APIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message=str(exc),
        ) from exc
