from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite

SLOT_DURATION = timedelta(hours=3)


@dataclass(frozen=True)
class ForecastSlot:
    """A three-hour slot beginning at a timezone-aware timestamp."""

    start: datetime
    temperature_c: float
    precipitation_probability: float

    def __post_init__(self) -> None:
        if self.start.utcoffset() is None:
            raise ValueError("Forecast timestamps must include a time zone.")
        if not isfinite(self.temperature_c):
            raise ValueError("Forecast temperature must be finite.")
        if not 0 <= self.precipitation_probability <= 1:
            raise ValueError("Precipitation probability must be between 0 and 1.")


@dataclass(frozen=True)
class WeatherWindow:
    """An interval with an inclusive start and an exclusive end."""

    start: datetime
    end: datetime


def find_windows(
    forecast: Iterable[ForecastSlot],
    *,
    duration_hours: int = 3,
    min_temp: float = 10,
    max_precipitation_probability: float = 0.2,
) -> list[WeatherWindow]:
    """Return all qualifying windows, including overlapping ones, in time order."""
    if type(duration_hours) is not int or duration_hours <= 0 or duration_hours % 3:
        raise ValueError("Duration must be a positive integer multiple of three hours.")
    if not isfinite(min_temp):
        raise ValueError("Minimum temperature must be finite.")
    if not 0 <= max_precipitation_probability <= 1:
        raise ValueError("Maximum precipitation probability must be between 0 and 1.")

    slots = sorted(forecast, key=lambda slot: slot.start.timestamp())
    windows: list[WeatherWindow] = []
    needed = duration_hours // 3
    consecutive = 0
    previous_end: float | None = None

    for index, slot in enumerate(slots):
        start = slot.start.timestamp()
        if previous_end is not None and start < previous_end:
            raise ValueError("Forecast slots must not overlap.")
        if start != previous_end:
            consecutive = 0

        previous_end = start + SLOT_DURATION.total_seconds()
        if (
            slot.temperature_c < min_temp
            or slot.precipitation_probability > max_precipitation_probability
        ):
            consecutive = 0
            continue

        consecutive += 1
        if consecutive >= needed:
            end = datetime.fromtimestamp(previous_end, slot.start.tzinfo)
            windows.append(WeatherWindow(slots[index - needed + 1].start, end))

    return windows
