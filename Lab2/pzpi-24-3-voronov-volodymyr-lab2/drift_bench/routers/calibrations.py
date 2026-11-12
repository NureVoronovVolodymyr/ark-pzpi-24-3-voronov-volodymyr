from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db
from utils.messages import get_message

router = APIRouter(prefix="/calibrations", tags=["Calibrations"])


@router.get("", response_model=list[schemas.CalibrationRead])
def list_calibrations(
    bench_id: int | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    return crud.get_calibrations(db, bench_id=bench_id, skip=skip, limit=limit)


@router.post(
    "", response_model=schemas.CalibrationRead, status_code=status.HTTP_201_CREATED
)
def create_calibration(
    payload: schemas.CalibrationCreate,
    request: Request,
    db: Session = Depends(get_db),
):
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


@router.put("/{calibration_id}", response_model=schemas.CalibrationRead)
def update_calibration(
    calibration_id: int,
    payload: schemas.CalibrationUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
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


@router.delete("/{calibration_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_calibration(
    calibration_id: int, request: Request, db: Session = Depends(get_db)
):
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