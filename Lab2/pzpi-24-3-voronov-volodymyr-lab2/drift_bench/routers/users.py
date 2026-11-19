"""Маршрути REST API для CRUD-операцій над користувачами."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import crud
import schemas
from constants import RoleName
from database import get_db
from utils.auth import require_roles
from utils.messages import get_message

router = APIRouter(
    prefix="/users",
    tags=["Users"],
    dependencies=[
        Depends(require_roles(RoleName.SECURITY_ADMIN, RoleName.SYS_ADMIN))
    ],
)


@router.get("", response_model=list[schemas.UserRead])
def list_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Повертає список користувачів без поля password_hash."""
    return crud.get_users(db, skip=skip, limit=limit)


@router.post("", response_model=schemas.UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: schemas.UserCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Реєструє нового користувача після перевірки існування ролі."""
    role = crud.get_role(db, payload.role_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "role_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.role_id,
            ),
        )
    try:
        return crud.create_user(db, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "user_email_exists", request.headers.get("accept-language")
            ),
        )


@router.get("/{user_id}", response_model=schemas.UserRead)
def get_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    """Повертає дані користувача за ідентифікатором."""
    user = crud.get_user(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "user_not_found",
                request.headers.get("accept-language"),
                id=user_id,
            ),
        )
    return user


@router.put("/{user_id}", response_model=schemas.UserRead)
def update_user(
    user_id: int,
    payload: schemas.UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Оновлює профіль користувача та перевіряє коректність посилання на роль."""
    user = crud.get_user(db, user_id)
    role_exists = (
        True if payload.role_id is None else crud.get_role(db, payload.role_id) is not None
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "user_not_found",
                request.headers.get("accept-language"),
                id=user_id,
            ),
        )
    if not role_exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "role_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.role_id,
            ),
        )
    try:
        return crud.update_user(db, user, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "user_email_in_use", request.headers.get("accept-language")
            ),
        )


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    """Видаляє обліковий запис зі збереженням історичних даних без персонального зв'язку."""
    user = crud.get_user(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "user_not_found",
                request.headers.get("accept-language"),
                id=user_id,
            ),
        )
    crud.delete_user(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)