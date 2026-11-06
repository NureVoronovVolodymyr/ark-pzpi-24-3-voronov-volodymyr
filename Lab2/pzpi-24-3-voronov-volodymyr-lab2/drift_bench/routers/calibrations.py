from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db

router = APIRouter(prefix="/calibrations", tags=["Calibrations"])


@router.get("", response_model=list[schemas.CalibrationRead])
def list_calibrations(
    bench_id: int | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    try:
        return crud.get_calibrations(db, bench_id=bench_id, skip=skip, limit=limit)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch calibrations",
        )


@router.post(
    "", response_model=schemas.CalibrationRead, status_code=status.HTTP_201_CREATED
)
def create_calibration(
    payload: schemas.CalibrationCreate, db: Session = Depends(get_db)
):
    if crud.get_bench(db, payload.bench_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Bench with id={payload.bench_id} does not exist",
        )
    if (
        payload.created_by is not None
        and crud.get_user(db, payload.created_by) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with id={payload.created_by} does not exist",
        )
    try:
        return crud.create_calibration(db, payload)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating calibration",
        )


@router.get("/{calibration_id}", response_model=schemas.CalibrationRead)
def get_calibration(calibration_id: int, db: Session = Depends(get_db)):
    calibration = crud.get_calibration(db, calibration_id)
    if calibration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Calibration with id={calibration_id} not found",
        )
    return calibration


@router.put("/{calibration_id}", response_model=schemas.CalibrationRead)
def update_calibration(
    calibration_id: int,
    payload: schemas.CalibrationUpdate,
    db: Session = Depends(get_db),
):
    calibration = crud.get_calibration(db, calibration_id)
    if calibration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Calibration with id={calibration_id} not found",
        )
    if (
        payload.created_by is not None
        and crud.get_user(db, payload.created_by) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with id={payload.created_by} does not exist",
        )
    try:
        return crud.update_calibration(db, calibration, payload)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating calibration",
        )


@router.delete("/{calibration_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_calibration(calibration_id: int, db: Session = Depends(get_db)):
    calibration = crud.get_calibration(db, calibration_id)
    if calibration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Calibration with id={calibration_id} not found",
        )
    try:
        crud.delete_calibration(db, calibration)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting calibration",
        )