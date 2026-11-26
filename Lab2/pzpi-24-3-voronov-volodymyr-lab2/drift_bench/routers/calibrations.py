"""Маршрути REST API для керування калібруваннями випробувальних стендів."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

import crud
import models
import schemas
from constants import RoleName
from database import get_db
from utils.auth import get_current_user, require_roles
from utils.messages import get_message

router = APIRouter(
    prefix="/calibrations",
    tags=["Calibrations"],
    dependencies=[Depends(get_current_user)],
)
CALIBRATION_ADMIN_ROLES = (RoleName.BUSINESS_ADMIN, RoleName.SYS_ADMIN)


@router.get("", response_model=list[schemas.CalibrationRead])
def list_calibrations(
    bench_id: int | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """Повертає список калібрувань із опціональним фільтром за стендом."""
    return crud.get_calibrations(db, bench_id=bench_id, skip=skip, limit=limit)


@router.post(
    "",
    response_model=schemas.CalibrationRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*CALIBRATION_ADMIN_ROLES))],
)
def create_calibration(
    payload: schemas.CalibrationCreate,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Зберігає новий набір калібрувальних коефіцієнтів для стенда."""
    if payload.created_by is None:
        payload = payload.model_copy(update={"created_by": current_user.id})
    if crud.get_bench(db, payload.bench_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "bench_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.bench_id,
            ),
        )
    if (
        payload.created_by is not None
        and crud.get_user(db, payload.created_by) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "user_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.created_by,
            ),
        )
    return crud.create_calibration(db, payload)


@router.get("/{calibration_id}", response_model=schemas.CalibrationRead)
def get_calibration(
    calibration_id: int, request: Request, db: Session = Depends(get_db)
):
    """Повертає параметри калібрування за ідентифікатором."""
    calibration = crud.get_calibration(db, calibration_id)
    if calibration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "calibration_not_found",
                request.headers.get("accept-language"),
                id=calibration_id,
            ),
        )
    return calibration


@router.put(
    "/{calibration_id}",
    response_model=schemas.CalibrationRead,
    dependencies=[Depends(require_roles(*CALIBRATION_ADMIN_ROLES))],
)
def update_calibration(
    calibration_id: int,
    payload: schemas.CalibrationUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Оновлює коефіцієнти наявного калібрування."""
    calibration = crud.get_calibration(db, calibration_id)
    if calibration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "calibration_not_found",
                request.headers.get("accept-language"),
                id=calibration_id,
            ),
        )
    if (
        payload.created_by is not None
        and crud.get_user(db, payload.created_by) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                "user_does_not_exist",
                request.headers.get("accept-language"),
                id=payload.created_by,
            ),
        )
    return crud.update_calibration(db, calibration, payload)


@router.delete(
    "/{calibration_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(*CALIBRATION_ADMIN_ROLES))],
)
def delete_calibration(
    calibration_id: int, request: Request, db: Session = Depends(get_db)
):
    """Видаляє калібрування з бази даних."""
    calibration = crud.get_calibration(db, calibration_id)
    if calibration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "calibration_not_found",
                request.headers.get("accept-language"),
                id=calibration_id,
            ),
        )
    crud.delete_calibration(db, calibration)
    return Response(status_code=status.HTTP_204_NO_CONTENT)