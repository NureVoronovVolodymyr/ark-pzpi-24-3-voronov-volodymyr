"""Маршрути REST API для управління ролями користувачів."""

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
    prefix="/roles",
    tags=["Roles"],
    dependencies=[
        Depends(require_roles(RoleName.SECURITY_ADMIN, RoleName.SYS_ADMIN))
    ],
)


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


@router.get("/{role_id}", response_model=schemas.RoleRead)
def get_role(role_id: int, request: Request, db: Session = Depends(get_db)):
    """Повертає роль за ідентифікатором."""
    role = crud.get_role(db, role_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "role_not_found",
                request.headers.get("accept-language"),
                id=role_id,
            ),
        )
    return role


@router.put("/{role_id}", response_model=schemas.RoleRead)
def update_role(
    role_id: int,
    payload: schemas.RoleUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Оновлює передані поля ролі."""
    role = crud.get_role(db, role_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "role_not_found",
                request.headers.get("accept-language"),
                id=role_id,
            ),
        )
    try:
        return crud.update_role(db, role, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "role_already_exists",
                request.headers.get("accept-language"),
                name=payload.name.value if payload.name is not None else role.name,
            ),
        )


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(role_id: int, request: Request, db: Session = Depends(get_db)):
    """Видаляє роль, якщо вона не призначена жодному користувачу."""
    role = crud.get_role(db, role_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "role_not_found",
                request.headers.get("accept-language"),
                id=role_id,
            ),
        )
    try:
        crud.delete_role(db, role)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "role_cannot_delete", request.headers.get("accept-language")
            ),
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)