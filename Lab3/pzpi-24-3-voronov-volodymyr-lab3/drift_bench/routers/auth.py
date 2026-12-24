"""Маршрути автентифікації для видачі короткострокових JWT-токенів доступу."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db
from utils.messages import get_message
from utils.security import verify_password
from utils.tokens import (
    ACCESS_TOKEN_LIFETIME_SECONDS,
    TokenConfigurationError,
    create_access_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/token", response_model=schemas.AccessTokenRead)
def create_token(
    payload: schemas.LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> schemas.AccessTokenRead:
    """Автентифікує активний обліковий запис і повертає Bearer-токен."""
    accept_language = request.headers.get("accept-language")
    user = crud.get_user_by_email(db, str(payload.email))
    if user is None or not user.is_active or not verify_password(
        payload.password, user.password_hash
    ):
        crud.create_auth_log(
            db,
            schemas.AuthLogCreate(
                user_id=user.id if user is not None else None,
                event_type="login_failure",
                ip_address=request.client.host if request.client else None,
            ),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=get_message("auth_invalid_credentials", accept_language),
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        access_token = create_access_token(user.id)
    except TokenConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=get_message("auth_signing_unconfigured", accept_language),
        ) from exc

    crud.create_auth_log(
        db,
        schemas.AuthLogCreate(
            user_id=user.id,
            event_type="login_success",
            ip_address=request.client.host if request.client else None,
        ),
    )
    return schemas.AccessTokenRead(
        access_token=access_token,
        expires_in=ACCESS_TOKEN_LIFETIME_SECONDS,
    )
