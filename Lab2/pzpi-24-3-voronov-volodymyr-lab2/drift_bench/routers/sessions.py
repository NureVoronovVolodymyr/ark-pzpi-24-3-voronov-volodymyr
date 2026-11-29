"""Маршрути REST API для управління експериментальними сесіями."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

import crud
import models
import schemas
from constants import RoleName
from database import get_db
from utils.auth import get_current_user, require_roles
from utils.i18n import locale_sort_key
from utils.messages import get_message, resolve_locale

router = APIRouter(
    prefix="/sessions",
    tags=["Experiment Sessions"],
    dependencies=[Depends(get_current_user)],
)
SESSION_WRITE_ROLES = (
    RoleName.RESEARCHER,
    RoleName.BUSINESS_ADMIN,
    RoleName.SYS_ADMIN,
)


@router.get("", response_model=list[schemas.ExperimentSessionRead])
def list_sessions(
    request: Request,
    bench_id: int | None = None,
    sort_by: Literal["started_at", "title"] = "started_at",
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повертає перелік експериментальних сесій із опціональним фільтром і локалізованим сортуванням."""
    if sort_by == "title":
        locale = resolve_locale(
            request.headers.get("accept-language"),
            fallback=current_user.preferred_locale,
        )
        all_sessions = crud.get_sessions(
            db, bench_id=bench_id, skip=0, limit=None
        )
        all_sessions.sort(key=lambda item: locale_sort_key(item.title, locale))
        return all_sessions[skip : skip + limit]
    return crud.get_sessions(db, bench_id=bench_id, skip=skip, limit=limit)


@router.post(
    "",
    response_model=schemas.ExperimentSessionRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*SESSION_WRITE_ROLES))],
)
def create_session(
    payload: schemas.ExperimentSessionCreate,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Створює експериментальну сесію з перевіркою узгодженості стенда та калібрування."""
    bench = crud.get_bench(db, payload.bench_id)
    user_exists = (
        True
        if payload.user_id is None
        else crud.get_user(db, payload.user_id) is not None
    )
    calibration = (
        crud.get_calibration(db, payload.calibration_id)
        if payload.calibration_id is not None
        else None
    )

    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "bench_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.bench_id,
            ),
        )
    if payload.user_id is None:
        payload = payload.model_copy(update={"user_id": current_user.id})
    elif (
        payload.user_id != current_user.id
        and current_user.role.name
        not in {RoleName.BUSINESS_ADMIN.value, RoleName.SYS_ADMIN.value}
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=get_message(
                "session_other_user_create",
                request.headers.get("accept-language"),
            ),
        )
    if not user_exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "user_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.user_id,
            ),
        )
    if payload.calibration_id is not None:
        if calibration is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=get_message(
                    "calibration_does_not_exist",
                    request.headers.get("accept-language"),
                    id=payload.calibration_id,
                ),
            )
        if calibration.bench_id != payload.bench_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=get_message(
                    "calibration_wrong_bench",
                    request.headers.get("accept-language"),
                ),
            )
    return crud.create_session(db, payload)


@router.get("/{session_id}", response_model=schemas.ExperimentSessionRead)
def get_session(
    session_id: int, request: Request, db: Session = Depends(get_db)
):
    """Повертає дані експериментальної сесії за ідентифікатором."""
    session_obj = crud.get_session(db, session_id)
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "session_not_found",
                request.headers.get("accept-language"),
                id=session_id,
            ),
        )
    return session_obj


@router.put(
    "/{session_id}",
    response_model=schemas.ExperimentSessionRead,
    dependencies=[Depends(require_roles(*SESSION_WRITE_ROLES))],
)
def update_session(
    session_id: int,
    payload: schemas.ExperimentSessionUpdate,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Оновлює сесію та гарантує, що результуюче калібрування належить результуючому стенду."""
    session_obj = crud.get_session(db, session_id)
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "session_not_found",
                request.headers.get("accept-language"),
                id=session_id,
            ),
        )
    if (
        payload.user_id is not None
        and payload.user_id != current_user.id
        and current_user.role.name
        not in {RoleName.BUSINESS_ADMIN.value, RoleName.SYS_ADMIN.value}
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=get_message(
                "session_other_user_assign",
                request.headers.get("accept-language"),
            ),
        )

    # Визначаємо результуючі bench_id та calibration_id з урахуванням явно переданих полів
    provided_fields = payload.model_fields_set
    target_bench_id = (
        payload.bench_id
        if "bench_id" in provided_fields and payload.bench_id is not None
        else session_obj.bench_id
    )
    target_calibration_id = (
        payload.calibration_id
        if "calibration_id" in provided_fields
        else session_obj.calibration_id
    )

    bench_exists = (
        True if payload.bench_id is None else crud.get_bench(db, payload.bench_id) is not None
    )
    user_exists = (
        True if payload.user_id is None else crud.get_user(db, payload.user_id) is not None
    )
    target_calibration = (
        crud.get_calibration(db, target_calibration_id)
        if target_calibration_id is not None
        else None
    )

    if not bench_exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "bench_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.bench_id,
            ),
        )
    if not user_exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "user_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.user_id,
            ),
        )
    if target_calibration_id is not None:
        if target_calibration is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=get_message(
                    "calibration_does_not_exist",
                    request.headers.get("accept-language"),
                    id=target_calibration_id,
                ),
            )
        if target_calibration.bench_id != target_bench_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=get_message(
                    "calibration_wrong_bench",
                    request.headers.get("accept-language"),
                ),
            )

    return crud.update_session(db, session_obj, payload)


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(*SESSION_WRITE_ROLES))],
)
def delete_session(
    session_id: int, request: Request, db: Session = Depends(get_db)
):
    """Видаляє сесію експерименту разом із її телеметрією та аналізом дрейфу."""
    session_obj = crud.get_session(db, session_id)
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "session_not_found",
                request.headers.get("accept-language"),
                id=session_id,
            ),
        )
    crud.delete_session(db, session_obj)
    return Response(status_code=status.HTTP_204_NO_CONTENT)