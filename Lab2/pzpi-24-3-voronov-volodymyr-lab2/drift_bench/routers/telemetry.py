"""Маршрути REST API для завантаження телеметрії IMU, подій енкодера та аналізу дрейфу."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db

router = APIRouter(prefix="/sessions/{session_id}", tags=["Telemetry & Drift Analysis"])


def _ensure_session_exists(db: Session, session_id: int) -> None:
    """Перевіряє існування батьківської сесії перед операціями з телеметрією."""
    try:
        session_obj = crud.get_session(db, session_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while verifying session",
        )
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session with id={session_id} not found",
        )


@router.get("/imu-samples", response_model=list[schemas.ImuSampleRead])
def list_imu_samples(
    session_id: int,
    skip: int = 0,
    limit: int = 1000,
    db: Session = Depends(get_db),
):
    """Повертає часовий ряд відліків IMU для вибраної сесії."""
    _ensure_session_exists(db, session_id)
    try:
        return crud.get_imu_samples(db, session_id=session_id, skip=skip, limit=limit)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch IMU samples",
        )


@router.post(
    "/imu-samples",
    response_model=schemas.ImuSampleRead,
    status_code=status.HTTP_201_CREATED,
)
def create_imu_sample(
    session_id: int,
    payload: schemas.ImuSampleCreate,
    db: Session = Depends(get_db),
):
    """Додає одиничний відлік акселерометра та гіроскопа до сесії."""
    _ensure_session_exists(db, session_id)
    try:
        return crud.create_imu_sample(db, session_id=session_id, payload=payload)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving IMU sample",
        )


@router.post(
    "/imu-samples/batch",
    response_model=list[schemas.ImuSampleRead],
    status_code=status.HTTP_201_CREATED,
)
def create_imu_samples_batch(
    session_id: int,
    payloads: list[schemas.ImuSampleCreate],
    db: Session = Depends(get_db),
):
    """Пакетно приймає буфер відліків IMU від контролера ESP32."""
    _ensure_session_exists(db, session_id)
    if not payloads:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Batch payload must contain at least one IMU sample",
        )
    try:
        return crud.create_imu_samples_batch(
            db, session_id=session_id, payloads=payloads
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving IMU samples batch",
        )


@router.delete("/imu-samples/{sample_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_imu_sample(
    session_id: int, sample_id: int, db: Session = Depends(get_db)
):
    """Видаляє окремий відлік IMU у межах сесії."""
    _ensure_session_exists(db, session_id)
    try:
        sample = crud.get_imu_sample(db, session_id=session_id, sample_id=sample_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching IMU sample",
        )
    if sample is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"IMU sample with id={sample_id} not found in session {session_id}",
        )
    try:
        crud.delete_imu_sample(db, sample)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting IMU sample",
        )


@router.get("/encoder-events", response_model=list[schemas.EncoderEventRead])
def list_encoder_events(
    session_id: int,
    skip: int = 0,
    limit: int = 1000,
    db: Session = Depends(get_db),
):
    """Повертає список контрольних позначок лінійного енкодера для сесії."""
    _ensure_session_exists(db, session_id)
    try:
        return crud.get_encoder_events(
            db, session_id=session_id, skip=skip, limit=limit
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch encoder events",
        )


@router.post(
    "/encoder-events",
    response_model=schemas.EncoderEventRead,
    status_code=status.HTTP_201_CREATED,
)
def create_encoder_event(
    session_id: int,
    payload: schemas.EncoderEventCreate,
    db: Session = Depends(get_db),
):
    """Додає одиничну подію енкодера або кінцевого вимикача."""
    _ensure_session_exists(db, session_id)
    try:
        return crud.create_encoder_event(db, session_id=session_id, payload=payload)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving encoder event",
        )


@router.post(
    "/encoder-events/batch",
    response_model=list[schemas.EncoderEventRead],
    status_code=status.HTTP_201_CREATED,
)
def create_encoder_events_batch(
    session_id: int,
    payloads: list[schemas.EncoderEventCreate],
    db: Session = Depends(get_db),
):
    """Пакетно зберігає масив подій енкодера для сесії."""
    _ensure_session_exists(db, session_id)
    if not payloads:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Batch payload must contain at least one encoder event",
        )
    try:
        return crud.create_encoder_events_batch(
            db, session_id=session_id, payloads=payloads
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving encoder events batch",
        )


@router.delete("/encoder-events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_encoder_event(
    session_id: int, event_id: int, db: Session = Depends(get_db)
):
    """Видаляє окрему подію енкодера у межах сесії."""
    _ensure_session_exists(db, session_id)
    try:
        event_obj = crud.get_encoder_event(
            db, session_id=session_id, event_id=event_id
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching encoder event",
        )
    if event_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Encoder event with id={event_id} not found in session {session_id}",
        )
    try:
        crud.delete_encoder_event(db, event_obj)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting encoder event",
        )


@router.get("/drift-analysis", response_model=schemas.DriftAnalysisRead)
def get_drift_analysis(session_id: int, db: Session = Depends(get_db)):
    """Повертає збережений результат аналізу дрейфу для сесії."""
    _ensure_session_exists(db, session_id)
    try:
        analysis = crud.get_drift_analysis(db, session_id=session_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching drift analysis",
        )
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Drift analysis for session {session_id} not found",
        )
    return analysis


@router.post(
    "/drift-analysis",
    response_model=schemas.DriftAnalysisRead,
    status_code=status.HTTP_201_CREATED,
)
def create_drift_analysis(
    session_id: int,
    payload: schemas.DriftAnalysisCreate,
    db: Session = Depends(get_db),
):
    """Зберігає підсумковий аналіз дрейфу (допускається один запис на сесію)."""
    _ensure_session_exists(db, session_id)
    try:
        return crud.create_drift_analysis(db, session_id=session_id, payload=payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Drift analysis already exists for session {session_id}",
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving drift analysis",
        )


@router.delete("/drift-analysis", status_code=status.HTTP_204_NO_CONTENT)
def delete_drift_analysis(session_id: int, db: Session = Depends(get_db)):
    """Видаляє результат аналізу дрейфу для можливості повторного перерахунку."""
    _ensure_session_exists(db, session_id)
    try:
        analysis = crud.get_drift_analysis(db, session_id=session_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while fetching drift analysis",
        )
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Drift analysis for session {session_id} not found",
        )
    try:
        crud.delete_drift_analysis(db, analysis)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting drift analysis",
        )