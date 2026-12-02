"""ORM-моделі бази даних системи Drift-Bench у третій нормальній формі (3NF)."""

from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from constants import (
    DEFAULT_BENCH_STATUS,
    DEFAULT_LOCALE,
    DEFAULT_MAX_TELEMETRY_BATCH_SIZE,
    DEFAULT_SAMPLING_RATE_HZ,
    DEFAULT_SESSION_STATUS,
    DEFAULT_UNITS,
)
from database import Base


def utc_now() -> datetime:
    """Повертає поточну часову мітку в UTC."""
    return datetime.now(timezone.utc)


class Role(Base):
    """Довідник ролей доступу користувачів (RBAC)."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    users: Mapped[list["User"]] = relationship("User", back_populates="role")


class User(Base):
    """Обліковий запис користувача системи з хешованим паролем і налаштуваннями локалі."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    role_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    preferred_locale: Mapped[str] = mapped_column(
        String(10), nullable=False, default=DEFAULT_LOCALE
    )
    preferred_units: Mapped[str] = mapped_column(
        String(10), nullable=False, default=DEFAULT_UNITS
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    role: Mapped["Role"] = relationship("Role", back_populates="users")
    # Делегує встановлення user_id у NULL безпосередньо СУБД.
    auth_logs: Mapped[list["AuthLog"]] = relationship(
        "AuthLog", back_populates="user", passive_deletes=True
    )
    registered_benches: Mapped[list["Bench"]] = relationship(
        "Bench", back_populates="registered_by_user", passive_deletes=True
    )
    calibrations: Mapped[list["Calibration"]] = relationship(
        "Calibration", back_populates="created_by_user", passive_deletes=True
    )
    experiment_sessions: Mapped[list["ExperimentSession"]] = relationship(
        "ExperimentSession", back_populates="user", passive_deletes=True
    )


class SystemSettings(Base):
    """Поточні параметри серверної частини, керовані адміністратором."""

    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    default_sampling_rate_hz: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_SAMPLING_RATE_HZ
    )
    max_telemetry_batch_size: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_MAX_TELEMETRY_BATCH_SIZE
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )
    updated_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class AuthLog(Base):
    """Журнал подій автентифікації для аудиту безпеки."""

    __tablename__ = "auth_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    user: Mapped["User | None"] = relationship("User", back_populates="auth_logs")


class Bench(Base):
    """Апаратний випробувальний стенд на базі ESP32, MPU-6050 та лінійного енкодера."""

    __tablename__ = "benches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    serial_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    firmware_version: Mapped[str] = mapped_column(String(50), nullable=False)
    sampling_rate_hz: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=DEFAULT_BENCH_STATUS.value
    )
    registered_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    registered_by_user: Mapped["User | None"] = relationship(
        "User", back_populates="registered_benches"
    )
    calibrations: Mapped[list["Calibration"]] = relationship(
        "Calibration", back_populates="bench", passive_deletes=True
    )
    experiment_sessions: Mapped[list["ExperimentSession"]] = relationship(
        "ExperimentSession", back_populates="bench", passive_deletes=True
    )


class Calibration(Base):
    """Параметри зміщень акселерометра, гіроскопа та масштабу енкодера для конкретного стенда."""

    __tablename__ = "calibrations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    bench_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("benches.id", ondelete="CASCADE"), nullable=False
    )
    accel_bias_x: Mapped[float] = mapped_column(Float, nullable=False)
    accel_bias_y: Mapped[float] = mapped_column(Float, nullable=False)
    accel_bias_z: Mapped[float] = mapped_column(Float, nullable=False)
    gyro_bias_x: Mapped[float] = mapped_column(Float, nullable=False)
    gyro_bias_y: Mapped[float] = mapped_column(Float, nullable=False)
    gyro_bias_z: Mapped[float] = mapped_column(Float, nullable=False)
    encoder_ticks_per_meter: Mapped[float] = mapped_column(Float, nullable=False)
    calibrated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    bench: Mapped["Bench"] = relationship("Bench", back_populates="calibrations")
    created_by_user: Mapped["User | None"] = relationship(
        "User", back_populates="calibrations"
    )
    experiment_sessions: Mapped[list["ExperimentSession"]] = relationship(
        "ExperimentSession", back_populates="calibration", passive_deletes=True
    )


class ExperimentSession(Base):
    """Сеанс експериментального вимірювання дрейфу на вибраному стенді."""

    __tablename__ = "experiment_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    bench_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("benches.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    calibration_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("calibrations.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=DEFAULT_SESSION_STATUS.value
    )

    bench: Mapped["Bench"] = relationship("Bench", back_populates="experiment_sessions")
    user: Mapped["User | None"] = relationship(
        "User", back_populates="experiment_sessions"
    )
    calibration: Mapped["Calibration | None"] = relationship(
        "Calibration", back_populates="experiment_sessions"
    )
    imu_samples: Mapped[list["ImuSample"]] = relationship(
        "ImuSample", back_populates="session", passive_deletes=True
    )
    encoder_events: Mapped[list["EncoderEvent"]] = relationship(
        "EncoderEvent", back_populates="session", passive_deletes=True
    )
    drift_analysis: Mapped["DriftAnalysis | None"] = relationship(
        "DriftAnalysis", back_populates="session", uselist=False, passive_deletes=True
    )


class ImuSample(Base):
    """Сирий відлік інерційного сенсора MPU-6050 у системі одиниць СІ (м/с^2, рад/с)."""

    __tablename__ = "imu_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("experiment_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    timestamp_us: Mapped[int] = mapped_column(BigInteger, nullable=False)
    ax: Mapped[float] = mapped_column(Float, nullable=False)
    ay: Mapped[float] = mapped_column(Float, nullable=False)
    az: Mapped[float] = mapped_column(Float, nullable=False)
    gx: Mapped[float] = mapped_column(Float, nullable=False)
    gy: Mapped[float] = mapped_column(Float, nullable=False)
    gz: Mapped[float] = mapped_column(Float, nullable=False)
    checksum_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    session: Mapped["ExperimentSession"] = relationship(
        "ExperimentSession", back_populates="imu_samples"
    )


class EncoderEvent(Base):
    """Контрольна позначка лінійного енкодера або кінцевого вимикача (позиція в метрах)."""

    __tablename__ = "encoder_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("experiment_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    timestamp_us: Mapped[int] = mapped_column(BigInteger, nullable=False)
    position_m: Mapped[float] = mapped_column(Float, nullable=False)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)

    session: Mapped["ExperimentSession"] = relationship(
        "ExperimentSession", back_populates="encoder_events"
    )


class DriftAnalysis(Base):
    """Підсумкові метрики похибки дрейфу (1-до-1 із сесією експерименту)."""

    __tablename__ = "drift_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("experiment_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    mean_abs_error_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_drift_m: Mapped[float] = mapped_column(Float, nullable=False)
    rms_error_m: Mapped[float] = mapped_column(Float, nullable=False)
    total_distance_m: Mapped[float] = mapped_column(Float, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    session: Mapped["ExperimentSession"] = relationship(
        "ExperimentSession", back_populates="drift_analysis"
    )


class TlsCertificate(Base):
    """Реєстр публічних X.509 TLS-сертифікатів для контролю строку дії та адміністрування."""

    __tablename__ = "tls_certificates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    issuer: Mapped[str] = mapped_column(String(255), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(128), nullable=False)
    fingerprint_sha256: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )
    not_before: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    not_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    uploaded_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )