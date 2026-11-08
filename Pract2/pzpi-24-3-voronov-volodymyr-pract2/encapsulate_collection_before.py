"""Приклад до рефакторингу: Encapsulate Collection (на основі models.py Drift-Bench)."""

from dataclasses import dataclass, field


@dataclass
class Calibration:
    id: int
    bench_id: int
    accel_bias_x: float
    encoder_ticks_per_meter: float


@dataclass
class Bench:
    """Антипатерн: відкритий список calibrations дозволяє мутації в обхід перевірок."""

    id: int
    serial_number: str
    name: str
    calibrations: list[Calibration] = field(default_factory=list)


def attach_calibrations_unchecked(bench: Bench, foreign: Calibration) -> None:
    """Зовнішній код може додати чуже калібрування або очистити список напряму."""
    bench.calibrations.append(foreign)
