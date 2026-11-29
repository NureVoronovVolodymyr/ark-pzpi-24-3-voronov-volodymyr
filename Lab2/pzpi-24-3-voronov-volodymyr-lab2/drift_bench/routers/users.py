"""Маршрути REST API для CRUD-операцій над користувачами та GDPR-самообслуговування."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import crud
import models
import schemas
from constants import RoleName
from database import get_db
from utils.auth import get_current_user, require_roles
from utils.messages import get_message

router = APIRouter(prefix="/users", tags=["Users"])
USER_ADMIN_ROLES = (RoleName.SECURITY_ADMIN, RoleName.SYS_ADMIN)


def _ensure_not_last_sys_admin(
    db: Session, user: models.User, request: Request
) -> None:
    """Блокує видалення останнього активного системного адміністратора."""
    if (
        user.is_active
        and user.role.name == RoleName.SYS_ADMIN.value
        and crud.count_active_users_with_role(db, RoleName.SYS_ADMIN.value) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "user_cannot_delete_last_sys_admin",
                request.headers.get("accept-language"),
            ),
        )


@router.get("/me", response_model=schemas.UserRead)
def get_current_user_profile(
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    """Повертає профіль поточного автентифікованого користувача."""
    return current_user


@router.get("/me/export", response_model=schemas.UserPersonalDataExport)
def export_current_user_data(
    request: Request,
    response: Response,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.UserPersonalDataExport:
    """Експортує персональні дані поточного користувача згідно з принципами GDPR."""
    crud.create_auth_log(
        db,
        schemas.AuthLogCreate(
            user_id=current_user.id,
            event_type="gdpr_data_export",
            ip_address=request.client.host if request.client else None,
        ),
    )
    response.headers["Content-Disposition"] = (
        f'attachment; filename="drift-bench-user-{current_user.id}-data.json"'
    )
    response.headers["Cache-Control"] = "no-store"
    return schemas.UserPersonalDataExport(
        exported_at=datetime.now(timezone.utc),
        user=schemas.UserRead.model_validate(current_user),
        sessions=[
            schemas.ExperimentSessionRead.model_validate(session_obj)
            for session_obj in crud.get_sessions_by_user(db, current_user.id)
        ],
        auth_logs=[
            schemas.AuthLogRead.model_validate(log)
            for log in crud.get_auth_logs(db, user_id=current_user.id, limit=1000)
        ],
    )


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_current_user_account(
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Видаляє власний обліковий запис із анонімізацією IP та збереженням телеметрії."""
    _ensure_not_last_sys_admin(db, current_user, request)
    crud.delete_user(db, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "",
    response_model=list[schemas.UserRead],
    dependencies=[Depends(require_roles(*USER_ADMIN_ROLES))],
)
def list_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Повертає список користувачів без поля password_hash."""
    return crud.get_users(db, skip=skip, limit=limit)


@router.post(
    "",
    response_model=schemas.UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*USER_ADMIN_ROLES))],
)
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


@router.get(
    "/{user_id}",
    response_model=schemas.UserRead,
    dependencies=[Depends(require_roles(*USER_ADMIN_ROLES))],
)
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


@router.put(
    "/{user_id}",
    response_model=schemas.UserRead,
    dependencies=[Depends(require_roles(*USER_ADMIN_ROLES))],
)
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


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(*USER_ADMIN_ROLES))],
)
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
    _ensure_not_last_sys_admin(db, user, request)
    crud.delete_user(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
