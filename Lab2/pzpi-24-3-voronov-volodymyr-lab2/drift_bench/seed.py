from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from constants import (
    DEFAULT_LOCALE,
    DEFAULT_UNITS,
    BenchStatus,
    EncoderEventType,
    RoleName,
    SessionStatus,
)
import models
from database import Base, SessionLocal, engine
from utils.security import hash_password


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        role_descriptions = {
            RoleName.RESEARCHER: "Проведення експериментів та аналіз дрейфу IMU",
            RoleName.BUSINESS_ADMIN: "Управління дослідницькими стендами та звітами",
            RoleName.SECURITY_ADMIN: "Аудит журналів і керування політиками зберігання даних",
            RoleName.SYS_ADMIN: "Повне адміністрування інфраструктури та БД",
        }
        role_map: dict[str, models.Role] = {}
        for role_name, description in role_descriptions.items():
            name = role_name.value
            role = db.scalars(select(models.Role).where(models.Role.name == name)).first()
            if role is None:
                role = models.Role(name=name, description=description)
                db.add(role)
                db.flush()
            role_map[name] = role

        researcher = db.scalars(
            select(models.User).where(models.User.email == "o.kovalenko@driftbench.ua")
        ).first()
        if researcher is None:
            researcher = models.User(
                role_id=role_map[RoleName.RESEARCHER.value].id,
                email="o.kovalenko@driftbench.ua",
                password_hash=hash_password("BenchResearch2025!"),
                full_name="Олександр Коваленко",
                preferred_locale=DEFAULT_LOCALE,
                preferred_units=DEFAULT_UNITS,
                is_active=True,
            )
            db.add(researcher)
            db.flush()

        sec_admin = db.scalars(
            select(models.User).where(models.User.email == "m.bondar@driftbench.ua")
        ).first()
        if sec_admin is None:
            sec_admin = models.User(
                role_id=role_map[RoleName.SECURITY_ADMIN.value].id,
                email="m.bondar@driftbench.ua",
                password_hash=hash_password("SecAuditPass2025!"),
                full_name="Марія Бондар",
                preferred_locale=DEFAULT_LOCALE,
                preferred_units=DEFAULT_UNITS,
                is_active=True,
            )
            db.add(sec_admin)
            db.flush()

        bench = db.scalars(
            select(models.Bench).where(models.Bench.serial_number == "DB-ESP32-001")
        ).first()
        if bench is None:
            bench = models.Bench(
                serial_number="DB-ESP32-001",
                name="Лінійний стенд MPU-6050 №1",
                firmware_version="v1.2.4",
                sampling_rate_hz=100,
                status=BenchStatus.ACTIVE.value,
                registered_by=researcher.id,
            )
            db.add(bench)
            db.flush()

        calibration = db.scalars(
            select(models.Calibration).where(models.Calibration.bench_id == bench.id)
        ).first()
        if calibration is None:
            calibration = models.Calibration(
                bench_id=bench.id,
                accel_bias_x=0.012,
                accel_bias_y=-0.008,
                accel_bias_z=0.019,
                gyro_bias_x=-0.0014,
                gyro_bias_y=0.0009,
                gyro_bias_z=-0.0005,
                encoder_ticks_per_meter=2000.0,
                created_by=researcher.id,
            )
            db.add(calibration)
            db.flush()

        session_obj = db.scalars(
            select(models.ExperimentSession).where(
                models.ExperimentSession.bench_id == bench.id,
                models.ExperimentSession.title == "Контрольний прогін каретки 1.5 м",
            )
        ).first()
        if session_obj is None:
            now = datetime.now(timezone.utc)
            session_obj = models.ExperimentSession(
                bench_id=bench.id,
                user_id=researcher.id,
                calibration_id=calibration.id,
                title="Контрольний прогін каретки 1.5 м",
                notes="Температура в лабораторії 22 C, частота 100 Гц.",
                started_at=now - timedelta(minutes=2),
                ended_at=now - timedelta(minutes=1),
                status=SessionStatus.COMPLETED.value,
            )
            db.add(session_obj)
            db.flush()

            db.add_all(
                [
                    models.ImuSample(
                        session_id=session_obj.id,
                        timestamp_us=i * 10_000,
                        ax=0.15 if i < 3 else 0.01,
                        ay=-0.02,
                        az=9.81,
                        gx=0.001,
                        gy=-0.002,
                        gz=0.0004,
                        checksum_valid=True,
                    )
                    for i in range(5)
                ]
            )
            db.add_all(
                [
                    models.EncoderEvent(
                        session_id=session_obj.id,
                        timestamp_us=0,
                        position_m=0.0,
                        event_type=EncoderEventType.START_SWITCH.value,
                    ),
                    models.EncoderEvent(
                        session_id=session_obj.id,
                        timestamp_us=20_000,
                        position_m=0.75,
                        event_type=EncoderEventType.TICK.value,
                    ),
                    models.EncoderEvent(
                        session_id=session_obj.id,
                        timestamp_us=40_000,
                        position_m=1.50,
                        event_type=EncoderEventType.END_SWITCH.value,
                    ),
                ]
            )
            db.add(
                models.DriftAnalysis(
                    session_id=session_obj.id,
                    max_drift_m=0.042,
                    rms_error_m=0.018,
                    total_distance_m=1.50,
                )
            )
            db.add(
                models.AuthLog(
                    user_id=researcher.id,
                    event_type="login_success",
                    ip_address="192.168.1.24",
                )
            )

        db.commit()
        print("Seed completed successfully.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()