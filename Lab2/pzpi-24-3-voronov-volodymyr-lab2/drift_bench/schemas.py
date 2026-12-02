from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from constants import (
    DEFAULT_BENCH_STATUS,
    DEFAULT_SESSION_STATUS,
    BenchStatus,
    EncoderEventType,
    Locale,
    RoleName,
    SessionStatus,
    UnitSystem,
)


class RoleBase(BaseModel):
    name: RoleName
    description: str | None = None


class RoleCreate(RoleBase):
    pass


class RoleUpdate(BaseModel):
    name: RoleName | None = None
    description: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def name_cannot_be_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Role name cannot be null")
        return value


class RoleRead(RoleBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class UserBase(BaseModel):
    role_id: int
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    preferred_locale: Locale = Locale.UK
    preferred_units: UnitSystem = UnitSystem.SI
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=128)


class UserUpdate(BaseModel):
    role_id: int | None = None
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    preferred_locale: Locale | None = None
    preferred_units: UnitSystem | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator(
        "role_id",
        "email",
        "full_name",
        "preferred_locale",
        "preferred_units",
        "is_active",
        "password",
        mode="before",
    )
    @classmethod
    def reject_null_values_for_required_fields(cls, value: object) -> object:
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class UserRead(UserBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class UserPersonalDataExport(BaseModel):
    """Експорт персональних даних облікового запису користувача за принципами GDPR."""

    exported_at: datetime
    user: UserRead
    sessions: list["ExperimentSessionRead"]
    auth_logs: list["AuthLogRead"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class AccessTokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AuthLogCreate(BaseModel):
    user_id: int | None = None
    event_type: str = Field(..., min_length=2, max_length=50)
    ip_address: str | None = Field(default=None, max_length=45)


class AuthLogRead(AuthLogCreate):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class BenchBase(BaseModel):
    serial_number: str = Field(..., min_length=3, max_length=100)
    name: str = Field(..., min_length=2, max_length=150)
    firmware_version: str = Field(..., min_length=1, max_length=50)
    sampling_rate_hz: int = Field(default=100, gt=0, le=10000)
    status: BenchStatus = DEFAULT_BENCH_STATUS
    registered_by: int | None = None


class BenchCreate(BenchBase):
    pass


class BenchUpdate(BaseModel):
    serial_number: str | None = Field(default=None, min_length=3, max_length=100)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    firmware_version: str | None = Field(default=None, min_length=1, max_length=50)
    sampling_rate_hz: int | None = Field(default=None, gt=0, le=10000)
    status: BenchStatus | None = None
    registered_by: int | None = None

    @field_validator(
        "serial_number",
        "name",
        "firmware_version",
        "sampling_rate_hz",
        "status",
        mode="before",
    )
    @classmethod
    def reject_null_values_for_required_fields(cls, value: object) -> object:
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class BenchRead(BenchBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CalibrationBase(BaseModel):
    bench_id: int
    accel_bias_x: float
    accel_bias_y: float
    accel_bias_z: float
    gyro_bias_x: float
    gyro_bias_y: float
    gyro_bias_z: float
    encoder_ticks_per_meter: float = Field(..., gt=0)
    created_by: int | None = None


class CalibrationCreate(CalibrationBase):
    calibrated_at: datetime | None = None


class CalibrationUpdate(BaseModel):
    accel_bias_x: float | None = None
    accel_bias_y: float | None = None
    accel_bias_z: float | None = None
    gyro_bias_x: float | None = None
    gyro_bias_y: float | None = None
    gyro_bias_z: float | None = None
    encoder_ticks_per_meter: float | None = Field(default=None, gt=0)
    created_by: int | None = None

    @field_validator(
        "accel_bias_x",
        "accel_bias_y",
        "accel_bias_z",
        "gyro_bias_x",
        "gyro_bias_y",
        "gyro_bias_z",
        "encoder_ticks_per_meter",
        mode="before",
    )
    @classmethod
    def reject_null_values_for_required_fields(cls, value: object) -> object:
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class CalibrationRead(CalibrationBase):
    id: int
    calibrated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ExperimentSessionBase(BaseModel):
    bench_id: int
    user_id: int | None = None
    calibration_id: int | None = None
    title: str = Field(..., min_length=2, max_length=200)
    notes: str | None = None
    status: SessionStatus = DEFAULT_SESSION_STATUS


class ExperimentSessionCreate(ExperimentSessionBase):
    started_at: datetime | None = None
    ended_at: datetime | None = None


class ExperimentSessionUpdate(BaseModel):
    bench_id: int | None = None
    user_id: int | None = None
    calibration_id: int | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)
    notes: str | None = None
    ended_at: datetime | None = None
    status: SessionStatus | None = None

    @field_validator("bench_id", "title", "status", mode="before")
    @classmethod
    def reject_null_values_for_required_fields(cls, value: object) -> object:
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class ExperimentSessionRead(ExperimentSessionBase):
    id: int
    started_at: datetime
    ended_at: datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class ImuSampleCreate(BaseModel):
    timestamp_us: int = Field(..., ge=0)
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float
    checksum_valid: bool = True


class ImuSampleRead(ImuSampleCreate):
    id: int
    session_id: int
    model_config = ConfigDict(from_attributes=True)


class EncoderEventCreate(BaseModel):
    timestamp_us: int = Field(..., ge=0)
    position_m: float
    event_type: EncoderEventType


class EncoderEventRead(EncoderEventCreate):
    id: int
    session_id: int
    model_config = ConfigDict(from_attributes=True)


class DriftAnalysisCreate(BaseModel):
    mean_abs_error_m: float | None = Field(default=None, ge=0)
    max_drift_m: float = Field(..., ge=0)
    rms_error_m: float = Field(..., ge=0)
    total_distance_m: float = Field(..., ge=0)


class DriftAnalysisRead(DriftAnalysisCreate):
    id: int
    session_id: int
    calculated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DriftReportRead(BaseModel):
    """Інтернаціоналізований підсумковий протокол випробувального прогону."""

    session_id: int
    session_title: str
    bench_id: int
    locale: Locale
    text_direction: Literal["ltr", "rtl"]
    timezone: str
    unit_system: UnitSystem
    distance_unit: str
    calculated_at_utc: datetime
    calculated_at_local: datetime
    calculated_at_formatted: str
    imu_samples_total: int
    imu_samples_valid: int
    encoder_events_total: int
    mean_abs_error: float | None
    max_drift: float
    rms_error: float
    total_distance: float
    mean_abs_error_m: float | None
    max_drift_m: float
    rms_error_m: float
    total_distance_m: float


class SystemSettingsRead(BaseModel):
    default_sampling_rate_hz: int
    max_telemetry_batch_size: int
    updated_at: datetime
    updated_by_user_id: int | None
    model_config = ConfigDict(from_attributes=True)


class SystemSettingsUpdate(BaseModel):
    default_sampling_rate_hz: int | None = Field(default=None, gt=0, le=10000)
    max_telemetry_batch_size: int | None = Field(default=None, gt=0, le=10000)

    @model_validator(mode="after")
    def require_nonempty_nonnull_update(self) -> "SystemSettingsUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one setting must be provided")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Settings cannot be null")
        return self


class AdminOverview(BaseModel):
    generated_at: datetime
    users_total: int
    users_active: int
    benches_total: int
    sessions_total: int
    sessions_running: int
    imu_samples_total: int
    encoder_events_total: int
    auth_events_last_24h: int
    certificates_total: int = 0
    certificates_expiring_soon: int = 0


class TlsCertificateCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    pem_certificate: str = Field(..., min_length=64, max_length=32768)
    is_active: bool = True


class TlsCertificateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_nonempty_nonnull_update(self) -> "TlsCertificateUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one certificate field must be provided")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Certificate fields cannot be null")
        return self


class TlsCertificateBackup(BaseModel):
    id: int
    name: str
    subject: str
    issuer: str
    serial_number: str
    fingerprint_sha256: str
    not_before: datetime
    not_after: datetime
    is_active: bool
    uploaded_by_user_id: int | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TlsCertificateRead(TlsCertificateBackup):
    status: Literal[
        "active", "expiring_soon", "expired", "not_yet_valid", "inactive"
    ]
    days_remaining: int


class AdminBackupUser(UserRead):
    """Backup-only user record including the password hash for restoration."""

    password_hash: str = Field(..., min_length=1, max_length=255)


class AdminBackup(BaseModel):
    """Versioned logical backup of server data and system settings."""

    format_version: Literal[1] = 1
    exported_at: datetime
    roles: list[RoleRead]
    users: list[AdminBackupUser]
    system_settings: SystemSettingsRead | None
    auth_logs: list[AuthLogRead]
    benches: list[BenchRead]
    calibrations: list[CalibrationRead]
    sessions: list[ExperimentSessionRead]
    imu_samples: list[ImuSampleRead]
    encoder_events: list[EncoderEventRead]
    drift_analyses: list[DriftAnalysisRead]
    tls_certificates: list[TlsCertificateBackup] = Field(default_factory=list)


class AdminBackupImportResult(BaseModel):
    roles_imported: int
    users_imported: int
    system_settings_imported: bool
    auth_logs_imported: int
    benches_imported: int
    calibrations_imported: int
    sessions_imported: int
    imu_samples_imported: int
    encoder_events_imported: int
    drift_analyses_imported: int
    tls_certificates_imported: int = 0