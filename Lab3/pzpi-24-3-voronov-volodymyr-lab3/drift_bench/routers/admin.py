"""Маршрути адміністрування: системні параметри, огляд, резервне копіювання і TLS-сертифікати."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

import crud
import models
import schemas
from constants import RoleName
from database import get_db
from services.backup import (
    BackupConflictError,
    InvalidBackupError,
    create_backup,
    restore_backup,
)
from services.certificates import (
    InvalidCertificateError,
    compute_certificate_status,
    parse_pem_certificate,
)
from utils.auth import get_current_user, require_roles
from utils.messages import get_message

router = APIRouter(prefix="/admin", tags=["Administration"])
ADMIN_ROLES = (
    RoleName.BUSINESS_ADMIN,
    RoleName.SECURITY_ADMIN,
    RoleName.SYS_ADMIN,
)
SECURITY_AND_SYS_ROLES = (RoleName.SECURITY_ADMIN, RoleName.SYS_ADMIN)


def _serialize_certificate(
    certificate: models.TlsCertificate,
    now: datetime | None = None,
) -> schemas.TlsCertificateRead:
    cert_status, days_remaining = compute_certificate_status(certificate, now=now)
    return schemas.TlsCertificateRead(
        id=certificate.id,
        name=certificate.name,
        subject=certificate.subject,
        issuer=certificate.issuer,
        serial_number=certificate.serial_number,
        fingerprint_sha256=certificate.fingerprint_sha256,
        not_before=certificate.not_before,
        not_after=certificate.not_after,
        is_active=certificate.is_active,
        uploaded_by_user_id=certificate.uploaded_by_user_id,
        created_at=certificate.created_at,
        status=cert_status,  # type: ignore[arg-type]
        days_remaining=days_remaining,
    )


@router.get(
    "/settings",
    response_model=schemas.SystemSettingsRead,
    dependencies=[Depends(require_roles(*SECURITY_AND_SYS_ROLES))],
)
def get_system_settings(db: Session = Depends(get_db)) -> models.SystemSettings:
    """Повертає поточні системні параметри серверної частини."""
    return crud.get_system_settings(db)


@router.patch(
    "/settings",
    response_model=schemas.SystemSettingsRead,
    dependencies=[Depends(require_roles(*SECURITY_AND_SYS_ROLES))],
)
def update_system_settings(
    payload: schemas.SystemSettingsUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> models.SystemSettings:
    """Оновлює системні параметри та фіксує адміністратора, який виконав зміну."""
    settings = crud.get_system_settings(db)
    return crud.update_system_settings(
        db, settings, payload, updated_by_user_id=current_user.id
    )


@router.get(
    "/overview",
    response_model=schemas.AdminOverview,
    dependencies=[Depends(require_roles(*ADMIN_ROLES))],
)
def get_admin_overview(
    db: Session = Depends(get_db),
) -> schemas.AdminOverview:
    """Формує агрегований знімок показників активності серверної частини."""
    now = datetime.now(timezone.utc)
    last_day = now - timedelta(days=1)

    def count_rows(
        model: type[Any], *criteria: ColumnElement[bool]
    ) -> int:
        statement = select(func.count()).select_from(model)
        if criteria:
            statement = statement.where(*criteria)
        return int(db.scalar(statement) or 0)

    certificates = crud.get_tls_certificates(db, skip=0, limit=1000)
    expiring_count = sum(
        1
        for cert in certificates
        if compute_certificate_status(cert, now=now)[0] in {"expiring_soon", "expired"}
    )

    return schemas.AdminOverview(
        generated_at=now,
        users_total=count_rows(models.User),
        users_active=count_rows(models.User, models.User.is_active.is_(True)),
        benches_total=count_rows(models.Bench),
        sessions_total=count_rows(models.ExperimentSession),
        sessions_running=count_rows(
            models.ExperimentSession,
            models.ExperimentSession.status == "running",
        ),
        imu_samples_total=count_rows(models.ImuSample),
        encoder_events_total=count_rows(models.EncoderEvent),
        auth_events_last_24h=count_rows(
            models.AuthLog, models.AuthLog.created_at >= last_day
        ),
        certificates_total=len(certificates),
        certificates_expiring_soon=expiring_count,
    )


@router.get(
    "/certificates",
    response_model=list[schemas.TlsCertificateRead],
    dependencies=[Depends(require_roles(*SECURITY_AND_SYS_ROLES))],
)
def list_certificates(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[schemas.TlsCertificateRead]:
    """Повертає перелік TLS-сертифікатів із розрахованим станом строку дії."""
    now = datetime.now(timezone.utc)
    return [
        _serialize_certificate(certificate, now=now)
        for certificate in crud.get_tls_certificates(db, skip=skip, limit=limit)
    ]


@router.post(
    "/certificates",
    response_model=schemas.TlsCertificateRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*SECURITY_AND_SYS_ROLES))],
)
def register_certificate(
    payload: schemas.TlsCertificateCreate,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.TlsCertificateRead:
    """Перевіряє X.509 PEM-сертифікат, зберігає його метадані та записує подію аудиту."""
    accept_language = request.headers.get("accept-language")
    try:
        parsed = parse_pem_certificate(payload.pem_certificate)
    except InvalidCertificateError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=get_message("certificate_invalid", accept_language),
        ) from exc

    try:
        certificate = crud.create_tls_certificate(
            db,
            name=payload.name,
            subject=parsed.subject,
            issuer=parsed.issuer,
            serial_number=parsed.serial_number,
            fingerprint_sha256=parsed.fingerprint_sha256,
            not_before=parsed.not_before,
            not_after=parsed.not_after,
            is_active=payload.is_active,
            uploaded_by_user_id=current_user.id,
        )
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message("certificate_already_exists", accept_language),
        ) from exc

    crud.create_auth_log(
        db,
        schemas.AuthLogCreate(
            user_id=current_user.id,
            event_type="certificate_added",
            ip_address=request.client.host if request.client else None,
        ),
    )
    return _serialize_certificate(certificate)


@router.patch(
    "/certificates/{certificate_id}",
    response_model=schemas.TlsCertificateRead,
    dependencies=[Depends(require_roles(*SECURITY_AND_SYS_ROLES))],
)
def update_certificate(
    certificate_id: int,
    payload: schemas.TlsCertificateUpdate,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.TlsCertificateRead:
    """Оновлює назву або стан активності зареєстрованого TLS-сертифіката."""
    accept_language = request.headers.get("accept-language")
    certificate = crud.get_tls_certificate(db, certificate_id)
    if certificate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "certificate_not_found", accept_language, id=certificate_id
            ),
        )
    try:
        updated = crud.update_tls_certificate(db, certificate, payload)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message("certificate_already_exists", accept_language),
        ) from exc

    crud.create_auth_log(
        db,
        schemas.AuthLogCreate(
            user_id=current_user.id,
            event_type="certificate_updated",
            ip_address=request.client.host if request.client else None,
        ),
    )
    return _serialize_certificate(updated)


@router.delete(
    "/certificates/{certificate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(*SECURITY_AND_SYS_ROLES))],
)
def delete_certificate(
    certificate_id: int,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Видаляє TLS-сертифікат із реєстру та фіксує подію в журналі аудиту."""
    accept_language = request.headers.get("accept-language")
    certificate = crud.get_tls_certificate(db, certificate_id)
    if certificate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=get_message(
                "certificate_not_found", accept_language, id=certificate_id
            ),
        )
    crud.delete_tls_certificate(db, certificate)
    crud.create_auth_log(
        db,
        schemas.AuthLogCreate(
            user_id=current_user.id,
            event_type="certificate_deleted",
            ip_address=request.client.host if request.client else None,
        ),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/backup",
    response_model=schemas.AdminBackup,
    dependencies=[Depends(require_roles(RoleName.SYS_ADMIN))],
)
def export_backup(
    request: Request,
    response: Response,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.AdminBackup:
    """Returns a downloadable logical snapshot of all server-side records."""
    crud.create_auth_log(
        db,
        schemas.AuthLogCreate(
            user_id=current_user.id,
            event_type="backup_export",
            ip_address=request.client.host if request.client else None,
        ),
    )
    response.headers["Content-Disposition"] = (
        'attachment; filename="drift-bench-backup.json"'
    )
    response.headers["Cache-Control"] = "no-store"
    return create_backup(db)


@router.post(
    "/backup/restore",
    response_model=schemas.AdminBackupImportResult,
    dependencies=[Depends(require_roles(RoleName.SYS_ADMIN))],
)
def import_backup(
    payload: schemas.AdminBackup,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.AdminBackupImportResult:
    """Restores a snapshot into a database containing only its bootstrap admin."""
    try:
        result = restore_backup(db, payload, current_user)
    except BackupConflictError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=get_message(
                "backup_import_not_empty", request.headers.get("accept-language")
            ),
        ) from exc
    except InvalidBackupError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=get_message(
                "backup_invalid", request.headers.get("accept-language")
            ),
        ) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=get_message(
                "backup_invalid", request.headers.get("accept-language")
            ),
        ) from exc

    crud.create_auth_log(
        db,
        schemas.AuthLogCreate(
            user_id=current_user.id,
            event_type="backup_import",
            ip_address=request.client.host if request.client else None,
        ),
    )
    return result
