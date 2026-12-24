"""Logical export and safe restoration of Drift-Bench server data."""

from collections.abc import Hashable, Sequence
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

import models
import schemas

POSTGRES_SEQUENCE_TABLES = (
    "benches",
    "calibrations",
    "experiment_sessions",
    "imu_samples",
    "encoder_events",
    "drift_analyses",
    "tls_certificates",
)


class BackupConflictError(RuntimeError):
    """Raised when a backup cannot be restored into the current database state."""


class InvalidBackupError(ValueError):
    """Raised when backup records contain duplicate IDs or invalid references."""


def _ensure_unique(values: Sequence[Hashable], collection: str) -> None:
    if len(values) != len(set(values)):
        raise InvalidBackupError(f"Backup contains duplicate values in {collection}")


def _validate_unique_keys(backup: schemas.AdminBackup) -> None:
    """Ensure all primary and unique keys in the snapshot are positive and unique."""
    collections = (
        ("roles", [role.id for role in backup.roles]),
        ("users", [user.id for user in backup.users]),
        ("auth_logs", [log.id for log in backup.auth_logs]),
        ("benches", [bench.id for bench in backup.benches]),
        ("calibrations", [calibration.id for calibration in backup.calibrations]),
        ("sessions", [session.id for session in backup.sessions]),
        ("imu_samples", [sample.id for sample in backup.imu_samples]),
        ("encoder_events", [event.id for event in backup.encoder_events]),
        ("drift_analyses", [analysis.id for analysis in backup.drift_analyses]),
        ("tls_certificates", [cert.id for cert in backup.tls_certificates]),
    )
    for collection_name, ids in collections:
        _ensure_unique(ids, f"{collection_name}.id")
        if any(record_id <= 0 for record_id in ids):
            raise InvalidBackupError(f"Backup contains an invalid ID in {collection_name}")

    _ensure_unique([role.name.value for role in backup.roles], "roles.name")
    _ensure_unique([str(user.email).lower() for user in backup.users], "users.email")
    _ensure_unique(
        [bench.serial_number for bench in backup.benches], "benches.serial_number"
    )
    _ensure_unique(
        [analysis.session_id for analysis in backup.drift_analyses],
        "drift_analyses.session_id",
    )
    _ensure_unique(
        [cert.name for cert in backup.tls_certificates], "tls_certificates.name"
    )
    _ensure_unique(
        [cert.fingerprint_sha256 for cert in backup.tls_certificates],
        "tls_certificates.fingerprint_sha256",
    )


def _validate_references(backup: schemas.AdminBackup) -> None:
    """Verify foreign-key integrity and bench-calibration consistency inside the snapshot."""
    role_ids = {role.id for role in backup.roles}
    user_ids = {user.id for user in backup.users}
    bench_ids = {bench.id for bench in backup.benches}
    calibration_by_id = {calibration.id: calibration for calibration in backup.calibrations}
    session_ids = {session.id for session in backup.sessions}

    for user in backup.users:
        if user.role_id not in role_ids:
            raise InvalidBackupError("Backup user refers to a missing role")
    for auth_log in backup.auth_logs:
        if auth_log.user_id is not None and auth_log.user_id not in user_ids:
            raise InvalidBackupError("Backup auth log refers to a missing user")
    for bench in backup.benches:
        if bench.registered_by is not None and bench.registered_by not in user_ids:
            raise InvalidBackupError("Backup bench refers to a missing user")
    for calibration in backup.calibrations:
        if calibration.bench_id not in bench_ids:
            raise InvalidBackupError("Backup calibration refers to a missing bench")
        if calibration.created_by is not None and calibration.created_by not in user_ids:
            raise InvalidBackupError("Backup calibration refers to a missing user")
    for session in backup.sessions:
        if session.bench_id not in bench_ids:
            raise InvalidBackupError("Backup session refers to a missing bench")
        if session.user_id is not None and session.user_id not in user_ids:
            raise InvalidBackupError("Backup session refers to a missing user")
        if session.calibration_id is not None:
            calibration = calibration_by_id.get(session.calibration_id)
            if calibration is None:
                raise InvalidBackupError("Backup session refers to a missing calibration")
            if calibration.bench_id != session.bench_id:
                raise InvalidBackupError(
                    "Backup session calibration belongs to a different bench"
                )
    for sample in backup.imu_samples:
        if sample.session_id not in session_ids:
            raise InvalidBackupError("Backup IMU sample refers to a missing session")
    for event in backup.encoder_events:
        if event.session_id not in session_ids:
            raise InvalidBackupError("Backup encoder event refers to a missing session")
    for analysis in backup.drift_analyses:
        if analysis.session_id not in session_ids:
            raise InvalidBackupError("Backup drift analysis refers to a missing session")
    if (
        backup.system_settings is not None
        and backup.system_settings.updated_by_user_id is not None
        and backup.system_settings.updated_by_user_id not in user_ids
    ):
        raise InvalidBackupError("Backup settings refer to a missing user")
    for certificate in backup.tls_certificates:
        if (
            certificate.uploaded_by_user_id is not None
            and certificate.uploaded_by_user_id not in user_ids
        ):
            raise InvalidBackupError("Backup certificate refers to a missing user")


def _validate_backup(backup: schemas.AdminBackup) -> None:
    _validate_unique_keys(backup)
    _validate_references(backup)


def create_backup(db: Session) -> schemas.AdminBackup:
    """Builds a versioned snapshot of all server-side records."""
    return schemas.AdminBackup(
        exported_at=datetime.now(timezone.utc),
        roles=[
            schemas.RoleRead.model_validate(role)
            for role in db.scalars(select(models.Role).order_by(models.Role.id)).all()
        ],
        users=[
            schemas.AdminBackupUser.model_validate(user)
            for user in db.scalars(select(models.User).order_by(models.User.id)).all()
        ],
        system_settings=(
            schemas.SystemSettingsRead.model_validate(settings)
            if (settings := db.get(models.SystemSettings, 1)) is not None
            else None
        ),
        auth_logs=[
            schemas.AuthLogRead.model_validate(log)
            for log in db.scalars(select(models.AuthLog).order_by(models.AuthLog.id)).all()
        ],
        benches=[
            schemas.BenchRead.model_validate(bench)
            for bench in db.scalars(select(models.Bench).order_by(models.Bench.id)).all()
        ],
        calibrations=[
            schemas.CalibrationRead.model_validate(calibration)
            for calibration in db.scalars(
                select(models.Calibration).order_by(models.Calibration.id)
            ).all()
        ],
        sessions=[
            schemas.ExperimentSessionRead.model_validate(session)
            for session in db.scalars(
                select(models.ExperimentSession).order_by(models.ExperimentSession.id)
            ).all()
        ],
        imu_samples=[
            schemas.ImuSampleRead.model_validate(sample)
            for sample in db.scalars(
                select(models.ImuSample).order_by(models.ImuSample.id)
            ).all()
        ],
        encoder_events=[
            schemas.EncoderEventRead.model_validate(event)
            for event in db.scalars(
                select(models.EncoderEvent).order_by(models.EncoderEvent.id)
            ).all()
        ],
        drift_analyses=[
            schemas.DriftAnalysisRead.model_validate(analysis)
            for analysis in db.scalars(
                select(models.DriftAnalysis).order_by(models.DriftAnalysis.id)
            ).all()
        ],
        tls_certificates=[
            schemas.TlsCertificateBackup.model_validate(certificate)
            for certificate in db.scalars(
                select(models.TlsCertificate).order_by(models.TlsCertificate.id)
            ).all()
        ],
    )


def _ensure_bootstrap_only(
    db: Session, current_user: models.User
) -> models.Role:
    """Confirm the target DB holds only the bootstrap sys_admin and no domain rows."""
    users = list(db.scalars(select(models.User)).all())
    roles = list(db.scalars(select(models.Role)).all())
    if (
        len(users) != 1
        or users[0].id != current_user.id
        or len(roles) != 1
        or roles[0].id != current_user.role_id
    ):
        raise BackupConflictError

    for model in (
        models.Bench,
        models.Calibration,
        models.ExperimentSession,
        models.ImuSample,
        models.EncoderEvent,
        models.DriftAnalysis,
        models.TlsCertificate,
    ):
        if db.scalar(select(model.id).limit(1)) is not None:
            raise BackupConflictError

    if db.scalar(
        select(models.AuthLog.id).where(
            models.AuthLog.user_id.is_not(None),
            models.AuthLog.user_id != current_user.id,
        ).limit(1)
    ) is not None:
        raise BackupConflictError

    return roles[0]


def _restore_roles_and_users(
    db: Session,
    backup: schemas.AdminBackup,
    bootstrap_role: models.Role,
) -> dict[int, int]:
    """Insert or reconcile roles and users, returning old-to-new user ID mapping."""
    roles_by_name = {bootstrap_role.name: bootstrap_role}
    role_id_map: dict[int, int] = {}
    for backup_role in backup.roles:
        role_name = backup_role.name.value
        role = roles_by_name.get(role_name)
        if role is None:
            role = models.Role(name=role_name, description=backup_role.description)
            db.add(role)
            db.flush()
            roles_by_name[role_name] = role
        else:
            role.description = backup_role.description
        role_id_map[backup_role.id] = role.id

    users_by_email = {
        user.email.lower(): user
        for user in db.scalars(select(models.User)).all()
    }
    user_id_map: dict[int, int] = {}
    for backup_user in backup.users:
        role_id = role_id_map[backup_user.role_id]
        email = str(backup_user.email).lower()
        user = users_by_email.get(email)
        if user is not None:
            if user.role_id != role_id:
                raise InvalidBackupError(
                    "Backup account conflicts with the bootstrap administrator"
                )
        else:
            user = models.User(
                role_id=role_id,
                email=email,
                password_hash=backup_user.password_hash,
                full_name=backup_user.full_name,
                preferred_locale=backup_user.preferred_locale.value,
                preferred_units=backup_user.preferred_units.value,
                is_active=backup_user.is_active,
                created_at=backup_user.created_at,
            )
            db.add(user)
            db.flush()
            users_by_email[email] = user
        user_id_map[backup_user.id] = user.id

    return user_id_map


def _restore_system_settings(
    db: Session,
    source_settings: schemas.SystemSettingsRead | None,
    user_id_map: dict[int, int],
) -> bool:
    """Restore singleton system settings if present in the snapshot."""
    if source_settings is None:
        return False

    settings = db.get(models.SystemSettings, 1)
    if settings is None:
        settings = models.SystemSettings(id=1)
        db.add(settings)
    settings.default_sampling_rate_hz = source_settings.default_sampling_rate_hz
    settings.max_telemetry_batch_size = source_settings.max_telemetry_batch_size
    settings.updated_at = source_settings.updated_at
    settings.updated_by_user_id = (
        user_id_map.get(source_settings.updated_by_user_id)
        if source_settings.updated_by_user_id is not None
        else None
    )
    return True


def _restore_domain_records(
    db: Session,
    backup: schemas.AdminBackup,
    user_id_map: dict[int, int],
) -> None:
    """Restore audit logs, benches, calibrations, sessions, telemetry, and drift metrics."""
    for log in backup.auth_logs:
        db.add(
            models.AuthLog(
                user_id=user_id_map.get(log.user_id) if log.user_id is not None else None,
                event_type=log.event_type,
                ip_address=log.ip_address,
                created_at=log.created_at,
            )
        )

    for bench in backup.benches:
        db.add(
            models.Bench(
                id=bench.id,
                serial_number=bench.serial_number,
                name=bench.name,
                firmware_version=bench.firmware_version,
                sampling_rate_hz=bench.sampling_rate_hz,
                status=bench.status.value,
                registered_by=(
                    user_id_map.get(bench.registered_by)
                    if bench.registered_by is not None
                    else None
                ),
                created_at=bench.created_at,
            )
        )
    db.flush()

    for calibration in backup.calibrations:
        db.add(
            models.Calibration(
                id=calibration.id,
                bench_id=calibration.bench_id,
                accel_bias_x=calibration.accel_bias_x,
                accel_bias_y=calibration.accel_bias_y,
                accel_bias_z=calibration.accel_bias_z,
                gyro_bias_x=calibration.gyro_bias_x,
                gyro_bias_y=calibration.gyro_bias_y,
                gyro_bias_z=calibration.gyro_bias_z,
                encoder_ticks_per_meter=calibration.encoder_ticks_per_meter,
                calibrated_at=calibration.calibrated_at,
                created_by=(
                    user_id_map.get(calibration.created_by)
                    if calibration.created_by is not None
                    else None
                ),
            )
        )
    db.flush()

    for session in backup.sessions:
        db.add(
            models.ExperimentSession(
                id=session.id,
                bench_id=session.bench_id,
                user_id=(
                    user_id_map.get(session.user_id)
                    if session.user_id is not None
                    else None
                ),
                calibration_id=session.calibration_id,
                title=session.title,
                notes=session.notes,
                started_at=session.started_at,
                ended_at=session.ended_at,
                status=session.status.value,
            )
        )
    db.flush()

    for sample in backup.imu_samples:
        db.add(
            models.ImuSample(
                id=sample.id,
                session_id=sample.session_id,
                timestamp_us=sample.timestamp_us,
                ax=sample.ax,
                ay=sample.ay,
                az=sample.az,
                gx=sample.gx,
                gy=sample.gy,
                gz=sample.gz,
                checksum_valid=sample.checksum_valid,
            )
        )
    for event in backup.encoder_events:
        db.add(
            models.EncoderEvent(
                id=event.id,
                session_id=event.session_id,
                timestamp_us=event.timestamp_us,
                position_m=event.position_m,
                event_type=event.event_type.value,
            )
        )
    for analysis in backup.drift_analyses:
        db.add(
            models.DriftAnalysis(
                id=analysis.id,
                session_id=analysis.session_id,
                mean_abs_error_m=analysis.mean_abs_error_m,
                max_drift_m=analysis.max_drift_m,
                rms_error_m=analysis.rms_error_m,
                total_distance_m=analysis.total_distance_m,
                calculated_at=analysis.calculated_at,
            )
        )
    for certificate in backup.tls_certificates:
        db.add(
            models.TlsCertificate(
                id=certificate.id,
                name=certificate.name,
                subject=certificate.subject,
                issuer=certificate.issuer,
                serial_number=certificate.serial_number,
                fingerprint_sha256=certificate.fingerprint_sha256,
                not_before=certificate.not_before,
                not_after=certificate.not_after,
                is_active=certificate.is_active,
                uploaded_by_user_id=(
                    user_id_map.get(certificate.uploaded_by_user_id)
                    if certificate.uploaded_by_user_id is not None
                    else None
                ),
                created_at=certificate.created_at,
            )
        )


def _sync_postgres_sequences(db: Session, tables: Sequence[str]) -> None:
    """Advance PostgreSQL serial sequences after explicit-ID inserts."""
    if db.get_bind().dialect.name != "postgresql":
        return

    for table_name in tables:
        db.execute(
            text(
                f"SELECT setval(pg_get_serial_sequence('{table_name}', 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {table_name}), 1), "
                f"EXISTS(SELECT 1 FROM {table_name}))"
            )
        )


def restore_backup(
    db: Session,
    backup: schemas.AdminBackup,
    current_user: models.User,
) -> schemas.AdminBackupImportResult:
    """Imports a snapshot only into a database holding the bootstrap admin."""
    _validate_backup(backup)
    bootstrap_role = _ensure_bootstrap_only(db, current_user)

    user_id_map = _restore_roles_and_users(db, backup, bootstrap_role)
    settings_imported = _restore_system_settings(db, backup.system_settings, user_id_map)
    _restore_domain_records(db, backup, user_id_map)
    _sync_postgres_sequences(db, POSTGRES_SEQUENCE_TABLES)

    db.commit()
    return schemas.AdminBackupImportResult(
        roles_imported=len(backup.roles),
        users_imported=len(backup.users),
        system_settings_imported=settings_imported,
        auth_logs_imported=len(backup.auth_logs),
        benches_imported=len(backup.benches),
        calibrations_imported=len(backup.calibrations),
        sessions_imported=len(backup.sessions),
        imu_samples_imported=len(backup.imu_samples),
        encoder_events_imported=len(backup.encoder_events),
        drift_analyses_imported=len(backup.drift_analyses),
        tls_certificates_imported=len(backup.tls_certificates),
    )
