"""Приклад до рефакторингу: Separate Query from Modifier (на основі crud.py Drift-Bench)."""

from dataclasses import dataclass

DEFAULT_SAMPLING_RATE_HZ = 100
DEFAULT_MAX_TELEMETRY_BATCH_SIZE = 1000


@dataclass
class SystemSettings:
    id: int = 1
    default_sampling_rate_hz: int = DEFAULT_SAMPLING_RATE_HZ
    max_telemetry_batch_size: int = DEFAULT_MAX_TELEMETRY_BATCH_SIZE
    updated_by_user_id: int | None = None


class SettingsStore:
    """Спрощена імітація сесії SQLAlchemy для демонстрації побічних ефектів."""

    def __init__(self) -> None:
        self._records: dict[int, SystemSettings] = {}
        self.commits: int = 0

    def get(self, record_id: int) -> SystemSettings | None:
        return self._records.get(record_id)

    def add(self, settings: SystemSettings) -> None:
        self._records[settings.id] = settings

    def commit(self) -> None:
        self.commits += 1


def get_system_settings(db: SettingsStore) -> SystemSettings:
    """Антипатерн: функція читання мовчки створює запис і робить commit у БД."""
    settings = db.get(1)
    if settings is None:
        settings = SystemSettings(id=1)
        db.add(settings)
        db.commit()
    return settings


def get_effective_sampling_rate(db: SettingsStore) -> int:
    """Виглядає як чисте читання, але насправді змінює стан бази даних."""
    return get_system_settings(db).default_sampling_rate_hz
