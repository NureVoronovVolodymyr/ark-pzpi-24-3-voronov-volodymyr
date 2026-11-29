"""Authentication and role-based permission dependencies for API routes."""

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

import models
from constants import RoleName
from database import get_db
from utils.messages import get_message
from utils.tokens import TokenConfigurationError, decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    """Перевіряє Bearer-токен і повертає активного користувача з бази даних."""
    accept_language = request.headers.get("accept-language")
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=get_message("auth_token_required", accept_language),
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        user_id = decode_access_token(credentials.credentials)
    except TokenConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=get_message("auth_signing_unconfigured", accept_language),
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=get_message("auth_token_invalid", accept_language),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(models.User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=get_message("auth_account_inactive", accept_language),
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: RoleName):
    """Формує залежність FastAPI для перевірки належності користувача до дозволених ролей."""
    allowed_names = {role.value for role in allowed_roles}

    def check_role(
        request: Request,
        current_user: models.User = Depends(get_current_user),
    ) -> models.User:
        if current_user.role.name not in allowed_names:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=get_message(
                    "auth_insufficient_permissions",
                    request.headers.get("accept-language"),
                ),
            )
        return current_user

    return check_role
