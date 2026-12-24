"""Маршрути REST API для управління випробувальними стендами."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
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
    prefix="/benches", tags=["Benches"], dependencies=[Depends(get_current_user)]
)
BENCH_ADMIN_ROLES = (RoleName.BUSINESS_ADMIN, RoleName.SYS_ADMIN)


@router.get("", response_model=list[schemas.BenchRead])
def list_benches(
    request: Request,
    sort_by: Literal["id", "name"] = "id",
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Повертає перелік зареєстрованих апаратних стендів із підтримкою локалізованого сортування."""
    if sort_by == "name":
        locale = resolve_locale(
            request.headers.get("accept-language"),
            fallback=current_user.preferred_locale,
        )
        all_benches = crud.get_benches(db, skip=0, limit=None)
        all_benches.sort(key=lambda item: locale_sort_key(item.name, locale))
        return all_benches[skip : skip + limit]
    return crud.get_benches(db, skip=skip, limit=limit)


@router.post(
    "",
    response_model=schemas.BenchRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*BENCH_ADMIN_ROLES))],
)
def create_bench(
    payload: schemas.BenchCreate,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Реєструє новий стенд із перевіркою унікальності серійного номера."""
    if "sampling_rate_hz" not in payload.model_fields_set:
        settings = crud.get_system_settings(db)
        payload = payload.model_copy(
            update={"sampling_rate_hz": settings.default_sampling_rate_hz}
        )
    if payload.registered_by is None:
        payload = payload.model_copy(update={"registered_by": current_user.id})
    if payload.registered_by is not None:
        owner = crud.get_user(db, payload.registered_by)
        if owner is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=get_message(
                    "user_does_not_exist",
                    request.headers.get("accept-language"),
                    id=payload.registered_by,
                ),
            )
    try:
        return crud.create_bench(db, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "bench_serial_exists", request.headers.get("accept-language")
            ),
        )


@router.get("/{bench_id}", response_model=schemas.BenchRead)
def get_bench(bench_id: int, request: Request, db: Session = Depends(get_db)):
    """Повертає характеристики стенда за ідентифікатором."""
    bench = crud.get_bench(db, bench_id)
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "bench_not_found",
                request.headers.get("accept-language"),
                id=bench_id,
            ),
        )
    return bench


@router.put(
    "/{bench_id}",
    response_model=schemas.BenchRead,
    dependencies=[Depends(require_roles(*BENCH_ADMIN_ROLES))],
)
def update_bench(
    bench_id: int,
    payload: schemas.BenchUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Оновлює інформацію про стенд та перевіряє існування пов'язаного користувача."""
    bench = crud.get_bench(db, bench_id)
    owner_exists = (
        True
        if payload.registered_by is None
        else crud.get_user(db, payload.registered_by) is not None
    )
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "bench_not_found",
                request.headers.get("accept-language"),
                id=bench_id,
            ),
        )
    if not owner_exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "user_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.registered_by,
            ),
        )
    try:
        return crud.update_bench(db, bench, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "bench_serial_in_use", request.headers.get("accept-language")
            ),
        )


@router.delete(
    "/{bench_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(*BENCH_ADMIN_ROLES))],
)
def delete_bench(bench_id: int, request: Request, db: Session = Depends(get_db)):
    """Видаляє стенд; повертає 409 Conflict, якщо на ньому є збережені експерименти."""
    bench = crud.get_bench(db, bench_id)
    if bench is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "bench_not_found",
                request.headers.get("accept-language"),
                id=bench_id,
            ),
        )
    try:
        crud.delete_bench(db, bench)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "bench_cannot_delete", request.headers.get("accept-language")
            ),
        )