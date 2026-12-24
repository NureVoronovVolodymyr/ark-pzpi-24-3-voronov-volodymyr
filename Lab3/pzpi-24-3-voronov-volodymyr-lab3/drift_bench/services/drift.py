"""Business calculations for comparing inertial and encoder positions."""

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite, sqrt

import models


class DriftCalculationError(ValueError):
    """Raised when a session does not contain usable synchronized measurements."""


@dataclass(frozen=True)
class DriftMetrics:
    """Summary error metrics comparing integrated IMU position to encoder marks."""

    mean_abs_error_m: float
    max_drift_m: float
    rms_error_m: float
    total_distance_m: float


class _PiecewiseLinearSeries:
    """Time-ordered scalar series with O(log N) linear interpolation."""

    def __init__(self, points: Sequence[tuple[int, float]]) -> None:
        self._timestamps = [timestamp for timestamp, _ in points]
        self._values = [value for _, value in points]

    @property
    def last_timestamp(self) -> int:
        return self._timestamps[-1]

    def interpolate(self, timestamp_us: int) -> float:
        if not self._timestamps:
            raise DriftCalculationError("Measurement timestamps do not overlap")
        if timestamp_us < self._timestamps[0] or timestamp_us > self._timestamps[-1]:
            raise DriftCalculationError("Measurement timestamps do not overlap")

        right_index = bisect_left(self._timestamps, timestamp_us)
        if self._timestamps[right_index] == timestamp_us:
            return self._values[right_index]

        left_index = right_index - 1
        left_time = self._timestamps[left_index]
        right_time = self._timestamps[right_index]
        fraction = (timestamp_us - left_time) / (right_time - left_time)
        return self._values[left_index] + fraction * (
            self._values[right_index] - self._values[left_index]
        )


def _validate_inputs(
    samples: Sequence[models.ImuSample],
    events: Sequence[models.EncoderEvent],
    calibration: models.Calibration,
) -> list[tuple[int, float]]:
    """Validate sample counts, finiteness, and timestamp uniqueness."""
    if len(samples) < 2:
        raise DriftCalculationError("At least two valid IMU samples are required")
    if len(events) < 2:
        raise DriftCalculationError("At least two encoder reference events are required")

    sample_points = [(sample.timestamp_us, sample.ax) for sample in samples]
    if any(not isfinite(value) for _, value in sample_points):
        raise DriftCalculationError("IMU measurements must be finite numbers")
    if not isfinite(calibration.accel_bias_x):
        raise DriftCalculationError("Calibration bias must be a finite number")
    if any(not isfinite(event.position_m) for event in events):
        raise DriftCalculationError("Encoder positions must be finite numbers")
    if len({timestamp for timestamp, _ in sample_points}) != len(sample_points):
        raise DriftCalculationError("IMU timestamps must be unique")
    if len({event.timestamp_us for event in events}) != len(events):
        raise DriftCalculationError("Encoder timestamps must be unique")
    return sample_points


def _integrate_positions(
    integration_points: Sequence[tuple[int, float]],
    initial_position: float,
) -> list[tuple[int, float]]:
    """Double-integrate acceleration using the trapezoidal rule."""
    start_time_us = integration_points[0][0]
    positions = [(start_time_us, initial_position)]
    velocity = 0.0
    position = initial_position
    previous_time, previous_acceleration = integration_points[0]

    for timestamp_us, acceleration in integration_points[1:]:
        elapsed_seconds = (timestamp_us - previous_time) / 1_000_000
        next_velocity = velocity + (
            (previous_acceleration + acceleration) / 2
        ) * elapsed_seconds
        position += ((velocity + next_velocity) / 2) * elapsed_seconds
        positions.append((timestamp_us, position))
        velocity = next_velocity
        previous_time = timestamp_us
        previous_acceleration = acceleration

    return positions


def calculate_drift_metrics(
    imu_samples: Sequence[models.ImuSample],
    encoder_events: Sequence[models.EncoderEvent],
    calibration: models.Calibration,
) -> DriftMetrics:
    """Integrate calibrated X-axis acceleration and compare at encoder timestamps."""
    samples = sorted(
        (sample for sample in imu_samples if sample.checksum_valid),
        key=lambda sample: sample.timestamp_us,
    )
    events = sorted(encoder_events, key=lambda event: event.timestamp_us)
    sample_points = _validate_inputs(samples, events, calibration)

    start_time_us = events[0].timestamp_us
    if not samples[0].timestamp_us <= start_time_us < samples[-1].timestamp_us:
        raise DriftCalculationError("Encoder start must be inside the IMU time range")

    calibrated_acceleration = [
        (timestamp, acceleration - calibration.accel_bias_x)
        for timestamp, acceleration in sample_points
    ]
    accel_series = _PiecewiseLinearSeries(calibrated_acceleration)
    initial_acceleration = accel_series.interpolate(start_time_us)
    integration_points = [(start_time_us, initial_acceleration)]
    integration_points.extend(
        point for point in calibrated_acceleration if point[0] > start_time_us
    )
    if len(integration_points) < 2:
        raise DriftCalculationError("Not enough IMU data after the encoder start")

    position_series = _PiecewiseLinearSeries(
        _integrate_positions(integration_points, events[0].position_m)
    )
    comparable_events = [
        event
        for event in events
        if start_time_us <= event.timestamp_us <= position_series.last_timestamp
    ]
    if len(comparable_events) < 2:
        raise DriftCalculationError(
            "At least two encoder events must overlap the valid IMU time range"
        )

    errors = [
        position_series.interpolate(event.timestamp_us) - event.position_m
        for event in comparable_events
    ]
    absolute_errors = [abs(error) for error in errors]
    total_distance = sum(
        abs(right.position_m - left.position_m)
        for left, right in zip(comparable_events, comparable_events[1:])
    )

    return DriftMetrics(
        mean_abs_error_m=sum(absolute_errors) / len(absolute_errors),
        max_drift_m=max(absolute_errors),
        rms_error_m=sqrt(sum(error * error for error in errors) / len(errors)),
        total_distance_m=total_distance,
    )
