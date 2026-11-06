from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db

router = APIRouter(prefix="/sessions", tags=["Experiment Sessions"])


@router.get("", response_model=list[schemas.ExperimentSessionRead])
def list_sessions(
    bench_id: int | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    try:
        return crud.get_sessions(db, bench_id=bench_id, skip=skip, limit=limit)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch experiment sessions",
        )


@router.post(
    "",
    response_model=schemas.ExperimentSessionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_session(
    payload: schemas.ExperimentSessionCreate, db: Session = Depends(get_db)
):
    if crud.get_bench(db, payload.bench_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Bench with id={payload.bench_id} does not exist",
        )
    if payload.user_id is not None and crud.get_user(db, payload.user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with id={payload.user_id} does not exist",
        )
    if payload.calibration_id is not None:
        calibration = crud.get_calibration(db, payload.calibration_id)
        if calibration is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Calibration with id={payload.calibration_id} does not exist",
            )
        if calibration.bench_id != payload.bench_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Calibration does not belong to the specified bench",
            )
    try:
        return crud.create_session(db, payload)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating session",
        )


@router.get("/{session_id}", response_model=schemas.ExperimentSessionRead)
def get_session(session_id: int, db: Session = Depends(get_db)):
    session_obj = crud.get_session(db, session_id)
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session with id={session_id} not found",
        )
    return session_obj


@router.put("/{session_id}", response_model=schemas.ExperimentSessionRead)
def update_session(
    session_id: int,
    payload: schemas.ExperimentSessionUpdate,
    db: Session = Depends(get_db),
):
    session_obj = crud.get_session(db, session_id)
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session with id={session_id} not found",
        )
    if payload.bench_id is not None and crud.get_bench(db, payload.bench_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Bench with id={payload.bench_id} does not exist",
        )
    if payload.user_id is not None and crud.get_user(db, payload.user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with id={payload.user_id} does not exist",
        )
    if (
        payload.calibration_id is not None
        and crud.get_calibration(db, payload.calibration_id) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Calibration with id={payload.calibration_id} does not exist",
        )
    try:
        return crud.update_session(db, session_obj, payload)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating session",
        )


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int, db: Session = Depends(get_db)):
    session_obj = crud.get_session(db, session_id)
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session with id={session_id} not found",
        )
    try:
        crud.delete_session(db, session_obj)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting session",
        )