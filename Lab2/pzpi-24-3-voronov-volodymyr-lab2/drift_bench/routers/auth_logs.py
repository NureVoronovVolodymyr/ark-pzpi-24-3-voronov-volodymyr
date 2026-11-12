"""Маршрути REST API для перегляду та фіксації подій автентифікації."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db

router = APIRouter(prefix="/auth-logs", tags=["Auth Logs"])


@router.get("", response_model=list[schemas.AuthLogRead])
def list_auth_logs(
    user_id: int | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """Повертає журнал подій автентифікації з опціональною фільтрацією за користувачем."""
    try:
        return crud.get_auth_logs(db, user_id=user_id, skip=skip, limit=limit)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch auth logs",
        )


@router.post(
    "", response_model=schemas.AuthLogRead, status_code=status.HTTP_201_CREATED
)
def create_auth_log(payload: schemas.AuthLogCreate, db: Session = Depends(get_db)):
    """Записує нову подію входу або безпеки до журналу аудиту."""
    if payload.user_id is not None:
        try:
            user = crud.get_user(db, payload.user_id)
        except SQLAlchemyError:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error while verifying user",
            )
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User with id={payload.user_id} does not exist",
            )
    try:
        return crud.create_auth_log(db, payload)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating auth log",
        )