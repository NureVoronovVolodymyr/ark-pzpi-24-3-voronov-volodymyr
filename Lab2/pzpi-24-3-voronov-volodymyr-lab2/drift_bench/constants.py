from enum import Enum


class RoleName(str, Enum):
    RESEARCHER = "researcher"
    BUSINESS_ADMIN = "business_admin"
    SECURITY_ADMIN = "security_admin"
    SYS_ADMIN = "sys_admin"


class BenchStatus(str, Enum):
    ACTIVE = "active"
    CALIBRATING = "calibrating"
    OFFLINE = "offline"


class SessionStatus(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class EncoderEventType(str, Enum):
    TICK = "tick"
    START_SWITCH = "start_switch"
    END_SWITCH = "end_switch"


class Locale(str, Enum):
    UK = "uk"
    EN = "en"


class UnitSystem(str, Enum):
    SI = "SI"
    IMPERIAL = "IMPERIAL"
    US = "US"


DEFAULT_LOCALE = Locale.UK.value
DEFAULT_ERROR_LOCALE = Locale.EN.value
DEFAULT_UNITS = UnitSystem.SI.value
DEFAULT_SAMPLING_RATE_HZ = 100
DEFAULT_MAX_TELEMETRY_BATCH_SIZE = 1000
DEFAULT_BENCH_STATUS = BenchStatus.OFFLINE
DEFAULT_SESSION_STATUS = SessionStatus.CREATED
