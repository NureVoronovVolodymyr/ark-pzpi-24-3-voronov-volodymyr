"""Приклад після рефакторингу: Separate Query from Modifier (на основі crud.py Drift-Bench)."""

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
    """Спрощена імітація сесії SQLAlchemy для перевірки відсутності побічних ефектів."""

    def __init__(self) -> None:
        self._records: dict[int, SystemSettings] = {}
        self.commits: int = 0

    def get(self, record_id: int) -> SystemSettings | None:
        return self._records.get(record_id)

    def add(self, settings: SystemSettings) -> None:
        self._records[settings.id] = settings

    def commit(self) -> None:
        self.commits += 1


def find_system_settings(db: SettingsStore) -> SystemSettings | None:
    """Чистий запит: повертає запис налаштувань або None без змін у БД."""
    return db.get(1)


def get_effective_sampling_rate(db: SettingsStore) -> int:
    """Чистий запит: читає частоту або повертає типове значення без запису в БД."""
    settings = find_system_settings(db)
    if settings is None:
        return DEFAULT_SAMPLING_RATE_HZ
    return settings.default_sampling_rate_hz


def initialize_system_settings(db: SettingsStore) -> None:
    """Явний модифікатор: створює початковий рядок налаштувань під час ініціалізації."""
    if db.get(1) is None:
        db.add(SystemSettings(id=1))
        db.commit()


def update_system_settings(
    db: SettingsStore,
    *,
    sampling_rate_hz: int,
    max_batch_size: int,
    updated_by_user_id: int,
) -> SystemSettings:
    """Явний модифікатор: гарантує наявність запису та зберігає нові параметри."""
    initialize_system_settings(db)
    settings = find_system_settings(db)
    assert settings is not None
    settings.default_sampling_rate_hz = sampling_rate_hz
    settings.max_telemetry_batch_size = max_batch_size
    settings.updated_by_user_id = updated_by_user_id
    db.commit()
    return settings
