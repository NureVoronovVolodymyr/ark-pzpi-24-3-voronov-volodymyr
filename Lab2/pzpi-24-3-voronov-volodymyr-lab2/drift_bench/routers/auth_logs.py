"""Маршрути REST API для перегляду та фіксації подій автентифікації."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

import crud
import schemas
from constants import RoleName
from database import get_db
from utils.auth import require_roles
from utils.messages import get_message

router = APIRouter(
    prefix="/auth-logs",
    tags=["Auth Logs"],
    dependencies=[
        Depends(require_roles(RoleName.SECURITY_ADMIN, RoleName.SYS_ADMIN))
    ],
)


@router.get("", response_model=list[schemas.AuthLogRead])
def list_auth_logs(
    user_id: int | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """Повертає журнал подій автентифікації з опціональною фільтрацією за користувачем."""
    return crud.get_auth_logs(db, user_id=user_id, skip=skip, limit=limit)


@router.post(
    "", response_model=schemas.AuthLogRead, status_code=status.HTTP_201_CREATED
)
def create_auth_log(
    payload: schemas.AuthLogCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Записує нову подію входу або безпеки до журналу аудиту."""
    if payload.user_id is not None:
        user = crud.get_user(db, payload.user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=get_message(
                    "user_does_not_exist",
                    request.headers.get("accept-language"),
                    id=payload.user_id,
                ),
            )
    return crud.create_auth_log(db, payload)