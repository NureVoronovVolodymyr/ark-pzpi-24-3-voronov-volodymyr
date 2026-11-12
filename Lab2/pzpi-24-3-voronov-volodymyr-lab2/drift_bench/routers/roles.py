"""Маршрути REST API для управління ролями користувачів."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db
from utils.messages import get_message

router = APIRouter(prefix="/roles", tags=["Roles"])


@router.get("", response_model=list[schemas.RoleRead])
def list_roles(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Повертає перелік усіх ролей системи."""
    return crud.get_roles(db, skip=skip, limit=limit)


@router.post("", response_model=schemas.RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(
    payload: schemas.RoleCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Створює нову роль із перевіркою унікальності її назви."""
    try:
        return crud.create_role(db, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "role_already_exists",
                request.headers.get("accept-language"),
                name=payload.name.value,
            ),
        )