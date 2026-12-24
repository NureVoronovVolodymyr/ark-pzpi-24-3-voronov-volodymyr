"""Операції доступу до даних (CRUD) через SQLAlchemy 2.0 ORM."""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

import models
import schemas
from utils.security import hash_password


def get_roles(db: Session, skip: int = 0, limit: int = 100) -> list[models.Role]:
    """Повертає список ролей із підтримкою пагінації."""
    stmt = select(models.Role).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def get_role(db: Session, role_id: int) -> models.Role | None:
    """Шукає роль за ідентифікатором."""
    return db.get(models.Role, role_id)


def create_role(db: Session, payload: schemas.RoleCreate) -> models.Role:
    """Створює новий запис ролі у БД."""
    role = models.Role(**payload.model_dump())
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


def update_role(
    db: Session, role: models.Role, payload: schemas.RoleUpdate
) -> models.Role:
    """Оновлює передані поля ролі."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(role, field, value)
    db.commit()
    db.refresh(role)
    return role


def delete_role(db: Session, role: models.Role) -> None:
    """Видаляє роль; СУБД забороняє видалення ролі, на яку посилаються користувачі."""
    db.delete(role)
    db.commit()


def get_users(db: Session, skip: int = 0, limit: int = 100) -> list[models.User]:
    """Повертає список користувачів із пагінацією."""
    stmt = select(models.User).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def get_user(db: Session, user_id: int) -> models.User | None:
    """Шукає користувача за ідентифікатором."""
    return db.get(models.User, user_id)


def get_user_by_email(db: Session, email: str) -> models.User | None:
    """Шукає обліковий запис за адресою електронної пошти."""
    stmt = select(models.User).where(models.User.email == email)
    return db.scalars(stmt).first()


def create_user(db: Session, payload: schemas.UserCreate) -> models.User:
    """Створює користувача, зберігаючи пароль виключно у вигляді хешу."""
    data = payload.model_dump(exclude={"password"})
    user = models.User(**data, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(
    db: Session, user: models.User, payload: schemas.UserUpdate
) -> models.User:
    """Оновлює передані поля користувача та перехешовує пароль за потреби."""
    update_data = payload.model_dump(exclude_unset=True)
    if "password" in update_data:
        raw_password = update_data.pop("password")
        if raw_password is not None:
            user.password_hash = hash_password(raw_password)
    for field, value in update_data.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


def count_active_users_with_role(db: Session, role_name: str) -> int:
    """Повертає кількість активних користувачів із заданою назвою ролі."""
    stmt = (
        select(func.count())
        .select_from(models.User)
        .join(models.Role, models.User.role_id == models.Role.id)
        .where(models.Role.name == role_name, models.User.is_active.is_(True))
    )
    return int(db.scalar(stmt) or 0)


def delete_user(db: Session, user: models.User) -> None:
    """Видаляє користувача та очищає IP у пов'язаних записах аудиту."""
    db.execute(
        update(models.AuthLog)
        .where(models.AuthLog.user_id == user.id)
        .values(ip_address=None)
    )
    db.delete(user)
    db.commit()


def get_system_settings(db: Session) -> models.SystemSettings:
    """Повертає єдиний запис налаштувань, створюючи значення за замовчуванням."""
    settings = db.get(models.SystemSettings, 1)
    if settings is None:
        settings = models.SystemSettings(id=1)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def update_system_settings(
    db: Session,
    settings: models.SystemSettings,
    payload: schemas.SystemSettingsUpdate,
    updated_by_user_id: int,
) -> models.SystemSettings:
    """Оновлює дозволені параметри системи та фіксує адміністратора-зміни."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(settings, field, value)
    settings.updated_by_user_id = updated_by_user_id
    db.commit()
    db.refresh(settings)
    return settings


def get_auth_logs(
    db: Session, user_id: int | None = None, skip: int = 0, limit: int = 100
) -> list[models.AuthLog]:
    """Повертає записи журналу автентифікації у зворотному хронологічному порядку."""
    stmt = select(models.AuthLog).order_by(models.AuthLog.created_at.desc())
    if user_id is not None:
        stmt = stmt.where(models.AuthLog.user_id == user_id)
    stmt = stmt.offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def create_auth_log(db: Session, payload: schemas.AuthLogCreate) -> models.AuthLog:
    """Додає подію безпеки до журналу автентифікації."""
    log_entry = models.AuthLog(**payload.model_dump())
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry


def get_benches(
    db: Session, skip: int = 0, limit: int | None = 100
) -> list[models.Bench]:
    """Повертає перелік зареєстрованих стендів."""
    stmt = select(models.Bench).offset(skip)
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt).all())


def get_bench(db: Session, bench_id: int) -> models.Bench | None:
    """Шукає випробувальний стенд за ідентифікатором."""
    return db.get(models.Bench, bench_id)


def create_bench(db: Session, payload: schemas.BenchCreate) -> models.Bench:
    """Реєструє новий стенд у базі даних."""
    bench = models.Bench(**payload.model_dump())
    db.add(bench)
    db.commit()
    db.refresh(bench)
    return bench


def update_bench(
    db: Session, bench: models.Bench, payload: schemas.BenchUpdate
) -> models.Bench:
    """Оновлює метадані або стан стенда."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(bench, field, value)
    db.commit()
    db.refresh(bench)
    return bench


def delete_bench(db: Session, bench: models.Bench) -> None:
    """Видаляє стенд (блокується СУБД через ON DELETE RESTRICT за наявності сесій)."""
    db.delete(bench)
    db.commit()


def get_calibrations(
    db: Session, bench_id: int | None = None, skip: int = 0, limit: int = 100
) -> list[models.Calibration]:
    """Повертає калібрування (опціонально відфільтровані за стендом)."""
    stmt = select(models.Calibration).order_by(models.Calibration.calibrated_at.desc())
    if bench_id is not None:
        stmt = stmt.where(models.Calibration.bench_id == bench_id)
    stmt = stmt.offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def get_calibration(db: Session, calibration_id: int) -> models.Calibration | None:
    """Шукає калібрування за ідентифікатором."""
    return db.get(models.Calibration, calibration_id)


def create_calibration(
    db: Session, payload: schemas.CalibrationCreate
) -> models.Calibration:
    """Зберігає новий набір калібрувальних коефіцієнтів для стенда."""
    data = payload.model_dump(exclude_none=True)
    calibration = models.Calibration(**data)
    db.add(calibration)
    db.commit()
    db.refresh(calibration)
    return calibration


def update_calibration(
    db: Session, calibration: models.Calibration, payload: schemas.CalibrationUpdate
) -> models.Calibration:
    """Оновлює параметри існуючого калібрування."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(calibration, field, value)
    db.commit()
    db.refresh(calibration)
    return calibration


def delete_calibration(db: Session, calibration: models.Calibration) -> None:
    """Видаляє калібрування з БД."""
    db.delete(calibration)
    db.commit()


def get_sessions(
    db: Session,
    bench_id: int | None = None,
    skip: int = 0,
    limit: int | None = 100,
) -> list[models.ExperimentSession]:
    """Повертає список експериментальних сесій від новіших до старіших."""
    stmt = select(models.ExperimentSession).order_by(
        models.ExperimentSession.started_at.desc()
    )
    if bench_id is not None:
        stmt = stmt.where(models.ExperimentSession.bench_id == bench_id)
    stmt = stmt.offset(skip)
    if limit is not None:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt).all())


def get_sessions_by_user(
    db: Session, user_id: int
) -> list[models.ExperimentSession]:
    """Повертає всі експериментальні сесії, створені заданим користувачем."""
    stmt = (
        select(models.ExperimentSession)
        .where(models.ExperimentSession.user_id == user_id)
        .order_by(models.ExperimentSession.started_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_session_telemetry_counts(
    db: Session, session_id: int
) -> tuple[int, int, int]:
    """Повертає загальну та валідну кількість відліків IMU і кількість подій енкодера."""
    imu_total = int(
        db.scalar(
            select(func.count())
            .select_from(models.ImuSample)
            .where(models.ImuSample.session_id == session_id)
        )
        or 0
    )
    imu_valid = int(
        db.scalar(
            select(func.count())
            .select_from(models.ImuSample)
            .where(
                models.ImuSample.session_id == session_id,
                models.ImuSample.checksum_valid.is_(True),
            )
        )
        or 0
    )
    encoder_total = int(
        db.scalar(
            select(func.count())
            .select_from(models.EncoderEvent)
            .where(models.EncoderEvent.session_id == session_id)
        )
        or 0
    )
    return imu_total, imu_valid, encoder_total


def get_session(db: Session, session_id: int) -> models.ExperimentSession | None:
    """Шукає сесію експерименту за ідентифікатором."""
    return db.get(models.ExperimentSession, session_id)


def create_session(
    db: Session, payload: schemas.ExperimentSessionCreate
) -> models.ExperimentSession:
    """Створює нову експериментальну сесію."""
    data = payload.model_dump()
    if data.get("started_at") is None:
        data.pop("started_at", None)
    session_obj = models.ExperimentSession(**data)
    db.add(session_obj)
    db.commit()
    db.refresh(session_obj)
    return session_obj


def update_session(
    db: Session,
    session_obj: models.ExperimentSession,
    payload: schemas.ExperimentSessionUpdate,
) -> models.ExperimentSession:
    """Оновлює параметри або статус сесії експерименту."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(session_obj, field, value)
    db.commit()
    db.refresh(session_obj)
    return session_obj


def delete_session(db: Session, session_obj: models.ExperimentSession) -> None:
    """Видаляє сесію разом із залежною телеметрією (ON DELETE CASCADE)."""
    db.delete(session_obj)
    db.commit()


def get_imu_samples(
    db: Session, session_id: int, skip: int = 0, limit: int = 1000
) -> list[models.ImuSample]:
    """Повертає відліки IMU сесії, впорядковані за міткою часу timestamp_us."""
    stmt = (
        select(models.ImuSample)
        .where(models.ImuSample.session_id == session_id)
        .order_by(models.ImuSample.timestamp_us.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def get_imu_samples_for_analysis(
    db: Session, session_id: int
) -> list[models.ImuSample]:
    """Loads the full ordered IMU series required for drift integration."""
    stmt = (
        select(models.ImuSample)
        .where(models.ImuSample.session_id == session_id)
        .order_by(models.ImuSample.timestamp_us.asc())
    )
    return list(db.scalars(stmt).all())


def create_imu_sample(
    db: Session, session_id: int, payload: schemas.ImuSampleCreate
) -> models.ImuSample:
    """Зберігає одиничний відлік IMU для вказаної сесії."""
    sample = models.ImuSample(session_id=session_id, **payload.model_dump())
    db.add(sample)
    db.commit()
    db.refresh(sample)
    return sample


def create_imu_samples_batch(
    db: Session, session_id: int, payloads: list[schemas.ImuSampleCreate]
) -> list[models.ImuSample]:
    """Пакетно зберігає масив відліків IMU в межах однієї транзакції."""
    samples = [
        models.ImuSample(session_id=session_id, **item.model_dump())
        for item in payloads
    ]
    db.add_all(samples)
    db.commit()
    for sample in samples:
        db.refresh(sample)
    return samples


def get_imu_sample(
    db: Session, session_id: int, sample_id: int
) -> models.ImuSample | None:
    """Шукає конкретний відлік IMU у межах заданої сесії."""
    stmt = select(models.ImuSample).where(
        models.ImuSample.id == sample_id,
        models.ImuSample.session_id == session_id,
    )
    return db.scalars(stmt).first()


def delete_imu_sample(db: Session, sample: models.ImuSample) -> None:
    """Видаляє відлік IMU."""
    db.delete(sample)
    db.commit()


def get_encoder_events(
    db: Session, session_id: int, skip: int = 0, limit: int = 1000
) -> list[models.EncoderEvent]:
    """Повертає події лінійного енкодера сесії в хронологічному порядку."""
    stmt = (
        select(models.EncoderEvent)
        .where(models.EncoderEvent.session_id == session_id)
        .order_by(models.EncoderEvent.timestamp_us.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def get_encoder_events_for_analysis(
    db: Session, session_id: int
) -> list[models.EncoderEvent]:
    """Loads all ordered encoder references required for drift comparison."""
    stmt = (
        select(models.EncoderEvent)
        .where(models.EncoderEvent.session_id == session_id)
        .order_by(models.EncoderEvent.timestamp_us.asc())
    )
    return list(db.scalars(stmt).all())


def create_encoder_event(
    db: Session, session_id: int, payload: schemas.EncoderEventCreate
) -> models.EncoderEvent:
    """Зберігає одиничну подію енкодера для сесії."""
    event_obj = models.EncoderEvent(session_id=session_id, **payload.model_dump())
    db.add(event_obj)
    db.commit()
    db.refresh(event_obj)
    return event_obj


def create_encoder_events_batch(
    db: Session, session_id: int, payloads: list[schemas.EncoderEventCreate]
) -> list[models.EncoderEvent]:
    """Пакетно зберігає події енкодера в межах однієї транзакції."""
    events = [
        models.EncoderEvent(session_id=session_id, **item.model_dump())
        for item in payloads
    ]
    db.add_all(events)
    db.commit()
    for event_obj in events:
        db.refresh(event_obj)
    return events


def get_encoder_event(
    db: Session, session_id: int, event_id: int
) -> models.EncoderEvent | None:
    """Шукає подію енкодера у межах заданої сесії."""
    stmt = select(models.EncoderEvent).where(
        models.EncoderEvent.id == event_id,
        models.EncoderEvent.session_id == session_id,
    )
    return db.scalars(stmt).first()


def delete_encoder_event(db: Session, event_obj: models.EncoderEvent) -> None:
    """Видаляє подію енкодера."""
    db.delete(event_obj)
    db.commit()


def get_drift_analysis(db: Session, session_id: int) -> models.DriftAnalysis | None:
    """Отримує результат аналізу дрейфу для вказаної сесії."""
    stmt = select(models.DriftAnalysis).where(
        models.DriftAnalysis.session_id == session_id
    )
    return db.scalars(stmt).first()


def create_drift_analysis(
    db: Session, session_id: int, payload: schemas.DriftAnalysisCreate
) -> models.DriftAnalysis:
    """Зберігає обчислені показники дрейфу для сесії."""
    analysis = models.DriftAnalysis(session_id=session_id, **payload.model_dump())
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def save_drift_analysis(
    db: Session,
    session_id: int,
    *,
    mean_abs_error_m: float,
    max_drift_m: float,
    rms_error_m: float,
    total_distance_m: float,
) -> models.DriftAnalysis:
    """Creates or refreshes the calculated metrics for one experiment session."""
    analysis = get_drift_analysis(db, session_id)
    if analysis is None:
        analysis = models.DriftAnalysis(session_id=session_id)
        db.add(analysis)
    analysis.mean_abs_error_m = mean_abs_error_m
    analysis.max_drift_m = max_drift_m
    analysis.rms_error_m = rms_error_m
    analysis.total_distance_m = total_distance_m
    analysis.calculated_at = models.utc_now()
    db.commit()
    db.refresh(analysis)
    return analysis


def delete_drift_analysis(db: Session, analysis: models.DriftAnalysis) -> None:
    """Видаляє запис аналізу дрейфу."""
    db.delete(analysis)
    db.commit()


def get_tls_certificates(
    db: Session, skip: int = 0, limit: int = 100
) -> list[models.TlsCertificate]:
    """Повертає перелік зареєстрованих TLS-сертифікатів у порядку строку дії."""
    stmt = (
        select(models.TlsCertificate)
        .order_by(models.TlsCertificate.not_after.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def get_tls_certificate(
    db: Session, certificate_id: int
) -> models.TlsCertificate | None:
    """Шукає TLS-сертифікат за ідентифікатором."""
    return db.get(models.TlsCertificate, certificate_id)


def create_tls_certificate(
    db: Session,
    *,
    name: str,
    subject: str,
    issuer: str,
    serial_number: str,
    fingerprint_sha256: str,
    not_before,
    not_after,
    is_active: bool,
    uploaded_by_user_id: int | None,
) -> models.TlsCertificate:
    """Реєструє метадані X.509 TLS-сертифіката у базі даних."""
    certificate = models.TlsCertificate(
        name=name,
        subject=subject,
        issuer=issuer,
        serial_number=serial_number,
        fingerprint_sha256=fingerprint_sha256,
        not_before=not_before,
        not_after=not_after,
        is_active=is_active,
        uploaded_by_user_id=uploaded_by_user_id,
    )
    db.add(certificate)
    db.commit()
    db.refresh(certificate)
    return certificate


def update_tls_certificate(
    db: Session,
    certificate: models.TlsCertificate,
    payload: schemas.TlsCertificateUpdate,
) -> models.TlsCertificate:
    """Оновлює назву або статус активності TLS-сертифіката."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(certificate, field, value)
    db.commit()
    db.refresh(certificate)
    return certificate


def delete_tls_certificate(
    db: Session, certificate: models.TlsCertificate
) -> None:
    """Видаляє запис TLS-сертифіката з реєстру."""
    db.delete(certificate)
    db.commit()