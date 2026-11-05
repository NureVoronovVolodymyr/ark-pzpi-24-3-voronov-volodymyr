from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

RoleName = Literal["researcher", "business_admin", "security_admin", "sys_admin"]
BenchStatus = Literal["active", "calibrating", "offline"]
SessionStatus = Literal["created", "running", "completed", "failed"]
EncoderEventType = Literal["tick", "start_switch", "end_switch"]


class RoleBase(BaseModel):
    name: RoleName
    description: str | None = None


class RoleCreate(RoleBase):
    pass


class RoleRead(RoleBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class UserBase(BaseModel):
    role_id: int
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    preferred_locale: str = Field(default="uk", max_length=10)
    preferred_units: str = Field(default="SI", max_length=10)
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=128)


class UserUpdate(BaseModel):
    role_id: int | None = None
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    preferred_locale: str | None = Field(default=None, max_length=10)
    preferred_units: str | None = Field(default=None, max_length=10)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserRead(UserBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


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
    status: BenchStatus = "offline"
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
    status: SessionStatus = "created"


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
    max_drift_m: float = Field(..., ge=0)
    rms_error_m: float = Field(..., ge=0)
    total_distance_m: float = Field(..., ge=0)


class DriftAnalysisRead(DriftAnalysisCreate):
    id: int
    session_id: int
    calculated_at: datetime
    model_config = ConfigDict(from_attributes=True)