"""Приклад після рефакторингу: Encapsulate Collection (на основі models.py Drift-Bench)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Calibration:
    id: int
    bench_id: int
    accel_bias_x: float
    encoder_ticks_per_meter: float


class Bench:
    """Колекція калібрувань прихована; зміни можливі лише через контрольовані методи."""

    def __init__(self, id: int, serial_number: str, name: str) -> None:
        self.id = id
        self.serial_number = serial_number
        self.name = name
        self._calibrations: list[Calibration] = []

    @property
    def calibrations(self) -> tuple[Calibration, ...]:
        """Повертає незмінну копію колекції для безпечного читання."""
        return tuple(self._calibrations)

    def add_calibration(self, calibration: Calibration) -> None:
        """Додає калібрування після перевірки належності стенду та коректності даних."""
        if calibration.bench_id != self.id:
            raise ValueError("Калібрування не належить цьому стенду")
        if calibration.encoder_ticks_per_meter <= 0:
            raise ValueError("Кількість тиків енкодера на метр має бути додатною")
        if any(item.id == calibration.id for item in self._calibrations):
            raise ValueError(f"Калібрування з id={calibration.id} уже додане")
        self._calibrations.append(calibration)

    def remove_calibration(self, calibration_id: int) -> None:
        """Видаляє калібрування за ідентифікатором."""
        for index, item in enumerate(self._calibrations):
            if item.id == calibration_id:
                del self._calibrations[index]
                return
        raise KeyError(f"Калібрування з id={calibration_id} не знайдено")

    def latest_calibration(self) -> Calibration | None:
        """Повертає останнє додане калібрування або None."""
        return self._calibrations[-1] if self._calibrations else None
