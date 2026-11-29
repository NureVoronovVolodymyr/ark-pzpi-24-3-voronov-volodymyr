"""Маршрути REST API для завантаження телеметрії IMU, подій енкодера та аналізу дрейфу."""

from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import crud
import models
import schemas
from constants import Locale, RoleName, UnitSystem
from database import get_db
from services.drift import DriftCalculationError, calculate_drift_metrics
from utils.auth import get_current_user, require_roles
from utils.i18n import (
    InvalidTimezoneError,
    convert_length,
    format_timestamp,
    get_text_direction,
    length_unit_label,
)
from utils.messages import get_message, resolve_locale

router = APIRouter(
    prefix="/sessions/{session_id}",
    tags=["Telemetry & Drift Analysis"],
    dependencies=[Depends(get_current_user)],
)
DATA_WRITE_ROLES = (
    RoleName.RESEARCHER,
    RoleName.BUSINESS_ADMIN,
    RoleName.SYS_ADMIN,
)


def _ensure_session_exists(
    db: Session, session_id: int, request: Request
) -> None:
    """Перевіряє існування батьківської сесії перед операціями з телеметрією."""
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


def _validate_batch_payload(
    db: Session,
    payloads: Sequence[object],
    empty_message_key: str,
    request: Request,
) -> None:
    """Перевіряє, що пакет телеметрії непорожній і не перевищує системний ліміт."""
    if not payloads:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=get_message(
                empty_message_key, request.headers.get("accept-language")
            ),
        )
    max_batch_size = crud.get_system_settings(db).max_telemetry_batch_size
    if len(payloads) > max_batch_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=get_message(
                "batch_too_large",
                request.headers.get("accept-language"),
                max_size=max_batch_size,
            ),
        )


@router.get("/imu-samples", response_model=list[schemas.ImuSampleRead])
def list_imu_samples(
    session_id: int,
    request: Request,
    skip: int = 0,
    limit: int = 1000,
    db: Session = Depends(get_db),
):
    """Повертає часовий ряд відліків IMU для вибраної сесії."""
    _ensure_session_exists(db, session_id, request)
    return crud.get_imu_samples(db, session_id=session_id, skip=skip, limit=limit)


@router.post(
    "/imu-samples",
    response_model=schemas.ImuSampleRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def create_imu_sample(
    session_id: int,
    payload: schemas.ImuSampleCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Додає одиничний відлік акселерометра та гіроскопа до сесії."""
    _ensure_session_exists(db, session_id, request)
    return crud.create_imu_sample(db, session_id=session_id, payload=payload)


@router.post(
    "/imu-samples/batch",
    response_model=list[schemas.ImuSampleRead],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def create_imu_samples_batch(
    session_id: int,
    payloads: list[schemas.ImuSampleCreate],
    request: Request,
    db: Session = Depends(get_db),
):
    """Пакетно приймає буфер відліків IMU від контролера ESP32."""
    _ensure_session_exists(db, session_id, request)
    _validate_batch_payload(db, payloads, "batch_empty_imu", request)
    return crud.create_imu_samples_batch(db, session_id=session_id, payloads=payloads)


@router.delete(
    "/imu-samples/{sample_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def delete_imu_sample(
    session_id: int,
    sample_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """Видаляє окремий відлік IMU у межах сесії."""
    _ensure_session_exists(db, session_id, request)
    sample = crud.get_imu_sample(db, session_id=session_id, sample_id=sample_id)
    if sample is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "imu_sample_not_found",
                request.headers.get("accept-language"),
                id=sample_id,
                session_id=session_id,
            ),
        )
    crud.delete_imu_sample(db, sample)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/encoder-events", response_model=list[schemas.EncoderEventRead])
def list_encoder_events(
    session_id: int,
    request: Request,
    skip: int = 0,
    limit: int = 1000,
    db: Session = Depends(get_db),
):
    """Повертає список контрольних позначок лінійного енкодера для сесії."""
    _ensure_session_exists(db, session_id, request)
    return crud.get_encoder_events(db, session_id=session_id, skip=skip, limit=limit)


@router.post(
    "/encoder-events",
    response_model=schemas.EncoderEventRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def create_encoder_event(
    session_id: int,
    payload: schemas.EncoderEventCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Додає одиничну подію енкодера або кінцевого вимикача."""
    _ensure_session_exists(db, session_id, request)
    return crud.create_encoder_event(db, session_id=session_id, payload=payload)


@router.post(
    "/encoder-events/batch",
    response_model=list[schemas.EncoderEventRead],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def create_encoder_events_batch(
    session_id: int,
    payloads: list[schemas.EncoderEventCreate],
    request: Request,
    db: Session = Depends(get_db),
):
    """Пакетно зберігає масив подій енкодера для сесії."""
    _ensure_session_exists(db, session_id, request)
    _validate_batch_payload(db, payloads, "batch_empty_encoder", request)
    return crud.create_encoder_events_batch(
        db, session_id=session_id, payloads=payloads
    )


@router.delete(
    "/encoder-events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def delete_encoder_event(
    session_id: int,
    event_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """Видаляє окрему подію енкодера у межах сесії."""
    _ensure_session_exists(db, session_id, request)
    event_obj = crud.get_encoder_event(db, session_id=session_id, event_id=event_id)
    if event_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "encoder_event_not_found",
                request.headers.get("accept-language"),
                id=event_id,
                session_id=session_id,
            ),
        )
    crud.delete_encoder_event(db, event_obj)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/drift-analysis", response_model=schemas.DriftAnalysisRead)
def get_drift_analysis(
    session_id: int, request: Request, db: Session = Depends(get_db)
):
    """Повертає збережений результат аналізу дрейфу для сесії."""
    _ensure_session_exists(db, session_id, request)
    analysis = crud.get_drift_analysis(db, session_id=session_id)
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "drift_analysis_not_found",
                request.headers.get("accept-language"),
                session_id=session_id,
            ),
        )
    return analysis


@router.get("/drift-analysis/report", response_model=schemas.DriftReportRead)
def get_drift_analysis_report(
    session_id: int,
    request: Request,
    units: UnitSystem | None = None,
    tz: str = "UTC",
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.DriftReportRead:
    """Формує інтернаціоналізований підсумковий протокол прогону з переведенням одиниць і часу."""
    session_obj = crud.get_session(db, session_id)
    accept_language = request.headers.get("accept-language")
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message("session_not_found", accept_language, id=session_id),
        )
    analysis = crud.get_drift_analysis(db, session_id=session_id)
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "drift_analysis_not_found", accept_language, session_id=session_id
            ),
        )

    locale_code = resolve_locale(
        accept_language, fallback=current_user.preferred_locale
    )
    resolved_units = units or UnitSystem(current_user.preferred_units)

    try:
        utc_dt, local_dt, formatted_dt = format_timestamp(
            analysis.calculated_at, tz_name=tz, locale=locale_code
        )
    except InvalidTimezoneError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=get_message("invalid_timezone", accept_language, tz=tz),
        ) from exc

    imu_total, imu_valid, encoder_total = crud.get_session_telemetry_counts(
        db, session_id
    )
    return schemas.DriftReportRead(
        session_id=session_obj.id,
        session_title=session_obj.title,
        bench_id=session_obj.bench_id,
        locale=Locale(locale_code),
        text_direction=get_text_direction(locale_code),
        timezone=tz,
        unit_system=resolved_units,
        distance_unit=length_unit_label(resolved_units),
        calculated_at_utc=utc_dt,
        calculated_at_local=local_dt,
        calculated_at_formatted=formatted_dt,
        imu_samples_total=imu_total,
        imu_samples_valid=imu_valid,
        encoder_events_total=encoder_total,
        mean_abs_error=(
            convert_length(analysis.mean_abs_error_m, resolved_units)
            if analysis.mean_abs_error_m is not None
            else None
        ),
        max_drift=convert_length(analysis.max_drift_m, resolved_units),
        rms_error=convert_length(analysis.rms_error_m, resolved_units),
        total_distance=convert_length(analysis.total_distance_m, resolved_units),
        mean_abs_error_m=analysis.mean_abs_error_m,
        max_drift_m=analysis.max_drift_m,
        rms_error_m=analysis.rms_error_m,
        total_distance_m=analysis.total_distance_m,
    )


@router.post(
    "/drift-analysis",
    response_model=schemas.DriftAnalysisRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def create_drift_analysis(
    session_id: int,
    payload: schemas.DriftAnalysisCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Зберігає підсумковий аналіз дрейфу (допускається один запис на сесію)."""
    _ensure_session_exists(db, session_id, request)
    try:
        return crud.create_drift_analysis(db, session_id=session_id, payload=payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "drift_analysis_exists",
                request.headers.get("accept-language"),
                session_id=session_id,
            ),
        )


@router.post(
    "/drift-analysis/calculate",
    response_model=schemas.DriftAnalysisRead,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def calculate_session_drift(
    session_id: int,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Calculates and stores error metrics by comparing integrated IMU and encoder data."""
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
    if session_obj.calibration_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=get_message(
                "drift_calibration_required",
                request.headers.get("accept-language"),
            ),
        )
    calibration = crud.get_calibration(db, session_obj.calibration_id)
    if calibration is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=get_message(
                "drift_calibration_required",
                request.headers.get("accept-language"),
            ),
        )
    try:
        metrics = calculate_drift_metrics(
            crud.get_imu_samples_for_analysis(db, session_id),
            crud.get_encoder_events_for_analysis(db, session_id),
            calibration,
        )
    except DriftCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=get_message(
                "drift_calculation_invalid",
                request.headers.get("accept-language"),
            ),
        ) from exc

    existing_analysis = crud.get_drift_analysis(db, session_id)
    analysis = crud.save_drift_analysis(
        db,
        session_id,
        mean_abs_error_m=metrics.mean_abs_error_m,
        max_drift_m=metrics.max_drift_m,
        rms_error_m=metrics.rms_error_m,
        total_distance_m=metrics.total_distance_m,
    )
    if existing_analysis is None:
        response.status_code = status.HTTP_201_CREATED
    return analysis


@router.delete(
    "/drift-analysis",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(*DATA_WRITE_ROLES))],
)
def delete_drift_analysis(
    session_id: int, request: Request, db: Session = Depends(get_db)
):
    """Видаляє результат аналізу дрейфу для можливості повторного перерахунку."""
    _ensure_session_exists(db, session_id, request)
    analysis = crud.get_drift_analysis(db, session_id=session_id)
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "drift_analysis_not_found",
                request.headers.get("accept-language"),
                session_id=session_id,
            ),
        )
    crud.delete_drift_analysis(db, analysis)
    return Response(status_code=status.HTTP_204_NO_CONTENT)