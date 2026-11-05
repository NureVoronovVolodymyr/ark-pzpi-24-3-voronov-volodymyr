from sqlalchemy import select
from sqlalchemy.orm import Session

import models
import schemas
from utils.security import hash_password


def get_roles(db: Session, skip: int = 0, limit: int = 100) -> list[models.Role]:
    stmt = select(models.Role).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def get_role(db: Session, role_id: int) -> models.Role | None:
    return db.get(models.Role, role_id)


def create_role(db: Session, payload: schemas.RoleCreate) -> models.Role:
    role = models.Role(**payload.model_dump())
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


def get_users(db: Session, skip: int = 0, limit: int = 100) -> list[models.User]:
    stmt = select(models.User).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def get_user(db: Session, user_id: int) -> models.User | None:
    return db.get(models.User, user_id)


def create_user(db: Session, payload: schemas.UserCreate) -> models.User:
    data = payload.model_dump(exclude={"password"})
    user = models.User(**data, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user: models.User, payload: schemas.UserUpdate) -> models.User:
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


def delete_user(db: Session, user: models.User) -> None:
    db.delete(user)
    db.commit()


def get_auth_logs(
    db: Session, user_id: int | None = None, skip: int = 0, limit: int = 100
) -> list[models.AuthLog]:
    stmt = select(models.AuthLog).order_by(models.AuthLog.created_at.desc())
    if user_id is not None:
        stmt = stmt.where(models.AuthLog.user_id == user_id)
    stmt = stmt.offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def create_auth_log(db: Session, payload: schemas.AuthLogCreate) -> models.AuthLog:
    log_entry = models.AuthLog(**payload.model_dump())
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry


def get_benches(db: Session, skip: int = 0, limit: int = 100) -> list[models.Bench]:
    stmt = select(models.Bench).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def get_bench(db: Session, bench_id: int) -> models.Bench | None:
    return db.get(models.Bench, bench_id)


def create_bench(db: Session, payload: schemas.BenchCreate) -> models.Bench:
    bench = models.Bench(**payload.model_dump())
    db.add(bench)
    db.commit()
    db.refresh(bench)
    return bench


def update_bench(
    db: Session, bench: models.Bench, payload: schemas.BenchUpdate
) -> models.Bench:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(bench, field, value)
    db.commit()
    db.refresh(bench)
    return bench


def delete_bench(db: Session, bench: models.Bench) -> None:
    db.delete(bench)
    db.commit()


def get_calibrations(
    db: Session, bench_id: int | None = None, skip: int = 0, limit: int = 100
) -> list[models.Calibration]:
    stmt = select(models.Calibration).order_by(models.Calibration.calibrated_at.desc())
    if bench_id is not None:
        stmt = stmt.where(models.Calibration.bench_id == bench_id)
    stmt = stmt.offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def get_calibration(db: Session, calibration_id: int) -> models.Calibration | None:
    return db.get(models.Calibration, calibration_id)


def create_calibration(
    db: Session, payload: schemas.CalibrationCreate
) -> models.Calibration:
    data = payload.model_dump(exclude_none=True)
    calibration = models.Calibration(**data)
    db.add(calibration)
    db.commit()
    db.refresh(calibration)
    return calibration


def update_calibration(
    db: Session, calibration: models.Calibration, payload: schemas.CalibrationUpdate
) -> models.Calibration:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(calibration, field, value)
    db.commit()
    db.refresh(calibration)
    return calibration


def delete_calibration(db: Session, calibration: models.Calibration) -> None:
    db.delete(calibration)
    db.commit()


def get_sessions(
    db: Session, bench_id: int | None = None, skip: int = 0, limit: int = 100
) -> list[models.ExperimentSession]:
    stmt = select(models.ExperimentSession).order_by(
        models.ExperimentSession.started_at.desc()
    )
    if bench_id is not None:
        stmt = stmt.where(models.ExperimentSession.bench_id == bench_id)
    stmt = stmt.offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def get_session(db: Session, session_id: int) -> models.ExperimentSession | None:
    return db.get(models.ExperimentSession, session_id)


def create_session(
    db: Session, payload: schemas.ExperimentSessionCreate
) -> models.ExperimentSession:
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
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(session_obj, field, value)
    db.commit()
    db.refresh(session_obj)
    return session_obj


def delete_session(db: Session, session_obj: models.ExperimentSession) -> None:
    db.delete(session_obj)
    db.commit()


def get_imu_samples(
    db: Session, session_id: int, skip: int = 0, limit: int = 1000
) -> list[models.ImuSample]:
    stmt = (
        select(models.ImuSample)
        .where(models.ImuSample.session_id == session_id)
        .order_by(models.ImuSample.timestamp_us.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def create_imu_sample(
    db: Session, session_id: int, payload: schemas.ImuSampleCreate
) -> models.ImuSample:
    sample = models.ImuSample(session_id=session_id, **payload.model_dump())
    db.add(sample)
    db.commit()
    db.refresh(sample)
    return sample


def create_imu_samples_batch(
    db: Session, session_id: int, payloads: list[schemas.ImuSampleCreate]
) -> list[models.ImuSample]:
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
    stmt = select(models.ImuSample).where(
        models.ImuSample.id == sample_id,
        models.ImuSample.session_id == session_id,
    )
    return db.scalars(stmt).first()


def delete_imu_sample(db: Session, sample: models.ImuSample) -> None:
    db.delete(sample)
    db.commit()


def get_encoder_events(
    db: Session, session_id: int, skip: int = 0, limit: int = 1000
) -> list[models.EncoderEvent]:
    stmt = (
        select(models.EncoderEvent)
        .where(models.EncoderEvent.session_id == session_id)
        .order_by(models.EncoderEvent.timestamp_us.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def create_encoder_event(
    db: Session, session_id: int, payload: schemas.EncoderEventCreate
) -> models.EncoderEvent:
    event_obj = models.EncoderEvent(session_id=session_id, **payload.model_dump())
    db.add(event_obj)
    db.commit()
    db.refresh(event_obj)
    return event_obj


def create_encoder_events_batch(
    db: Session, session_id: int, payloads: list[schemas.EncoderEventCreate]
) -> list[models.EncoderEvent]:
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
    stmt = select(models.EncoderEvent).where(
        models.EncoderEvent.id == event_id,
        models.EncoderEvent.session_id == session_id,
    )
    return db.scalars(stmt).first()


def delete_encoder_event(db: Session, event_obj: models.EncoderEvent) -> None:
    db.delete(event_obj)
    db.commit()


def get_drift_analysis(db: Session, session_id: int) -> models.DriftAnalysis | None:
    stmt = select(models.DriftAnalysis).where(
        models.DriftAnalysis.session_id == session_id
    )
    return db.scalars(stmt).first()


def create_drift_analysis(
    db: Session, session_id: int, payload: schemas.DriftAnalysisCreate
) -> models.DriftAnalysis:
    analysis = models.DriftAnalysis(session_id=session_id, **payload.model_dump())
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def delete_drift_analysis(db: Session, analysis: models.DriftAnalysis) -> None:
    db.delete(analysis)
    db.commit()