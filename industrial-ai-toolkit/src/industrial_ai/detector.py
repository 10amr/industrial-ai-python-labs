"""Per-sensor robust deviation scores, not failure probabilities."""
from dataclasses import dataclass
from math import isfinite
from typing import Iterable, Mapping


@dataclass(frozen=True)
class SensorResult:
    sensor: str
    value: float
    score: float
    anomalous: bool


def finite_median(values):
    """Preserve ordinary median rounding; avoid overflow averaging large pairs."""
    ordered = sorted(values)
    n = len(ordered)
    if n % 2:
        return ordered[n // 2]
    low, high = ordered[n // 2 - 1], ordered[n // 2]
    average = (low + high) / 2
    if not isfinite(average) and isfinite(low) and isfinite(high):
        return low / 2 + high / 2
    return average


class BaselineDetector:
    """Fit on known healthy samples, then score previously unseen samples.

    Scale floors are explicit per sensor, in the sensor's physical units.
    They prevent division by zero for constant or quantized sensors.
    """
    def __init__(self, sensors: Iterable[str], scale_floors: Mapping[str, float],
                 threshold: float = 3.5):
        self.sensors = tuple(sensors)
        if (not self.sensors
                or any(not isinstance(s, str) or not s.strip() for s in self.sensors)
                or len(set(self.sensors)) != len(self.sensors)):
            raise ValueError("Provide unique nonblank string sensor names")
        try:
            self.threshold = float(threshold)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Threshold must be finite and positive") from exc
        if not isfinite(self.threshold) or self.threshold <= 0:
            raise ValueError("Threshold must be finite and positive")
        if set(scale_floors) != set(self.sensors):
            raise ValueError("Provide one scale floor per sensor")
        try:
            self.floors = {s: float(scale_floors[s]) for s in self.sensors}
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Scale floors must be finite and positive") from exc
        if any(not isfinite(v) or v <= 0 for v in self.floors.values()):
            raise ValueError("Scale floors must be finite and positive")
        self._stats: dict[str, tuple[float, float]] = {}

    def _value(self, row: Mapping[str, float], sensor: str) -> float:
        try:
            value = float(row[sensor])
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f"Missing or invalid sensor: {sensor}") from exc
        if not isfinite(value):
            raise ValueError(f"Non-finite sensor value: {sensor}")
        return value

    def fit(self, rows: Iterable[Mapping[str, float]], *, max_rows: int | None = None) -> "BaselineDetector":
        # A failed refit must not silently leave a previously fitted model active.
        self._stats = {}
        if max_rows is not None and (type(max_rows) is not int or max_rows < 5):
            raise ValueError("Baseline row budget must be an integer of at least five")
        samples = {s: [] for s in self.sensors}
        for index, row in enumerate(rows, start=1):
            if max_rows is not None and index > max_rows:
                raise ValueError("Baseline exceeds configured row budget")
            for sensor in self.sensors:
                samples[sensor].append(self._value(row, sensor))
        if len(samples[self.sensors[0]]) < 5:
            raise ValueError("At least five healthy samples are required")
        stats = {}
        for sensor, values in samples.items():
            center = finite_median(values)
            mad = finite_median(abs(v - center) for v in values)
            scale = max(1.4826 * mad, self.floors[sensor])
            if not isfinite(center) or not isfinite(scale):
                raise ValueError("Baseline statistics exceed finite numeric range")
            stats[sensor] = (center, scale)
        self._stats = stats
        return self

    def score(self, row: Mapping[str, float]) -> list[SensorResult]:
        if not self._stats:
            raise RuntimeError("Fit the healthy baseline first")
        results = []
        for sensor in self.sensors:
            value = self._value(row, sensor)
            center, scale = self._stats[sensor]
            difference = abs(value - center)
            score = difference / scale
            if not isfinite(difference):
                # If only the subtraction overflowed, the scaled ratio can
                # still be representable. Preserve ordinary arithmetic otherwise.
                score = abs(value / scale - center / scale)
            if not isfinite(score):
                raise ValueError("Deviation exceeds finite numeric range")
            results.append(SensorResult(sensor, value, score,
                                        score >= self.threshold))
        return results
