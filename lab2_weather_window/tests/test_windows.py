from datetime import datetime, timedelta, timezone

import pytest

from weather_window import ForecastSlot, WeatherWindow, find_windows

START = datetime(2026, 6, 1, 9, tzinfo=timezone(timedelta(hours=3)))


def slot(hours=0, temperature=10, probability=0.2):
    return ForecastSlot(START + timedelta(hours=hours), temperature, probability)


def test_windows_include_overlapping_starts_and_exact_thresholds():
    assert find_windows([slot(6), slot(), slot(3)], duration_hours=6) == [
        WeatherWindow(slot().start, slot(6).start),
        WeatherWindow(slot(3).start, slot(9).start),
    ]


def test_gaps_and_unsuitable_slots_break_a_window():
    forecast = [
        slot(),
        slot(6),
        slot(9, temperature=9),
        slot(12),
        slot(15, probability=0.3),
        slot(18),
        slot(21),
    ]
    assert find_windows(forecast, duration_hours=6) == [
        WeatherWindow(slot(18).start, slot(24).start)
    ]
    assert find_windows([]) == []


def test_overlapping_forecast_input_is_rejected():
    with pytest.raises(ValueError, match="overlap"):
        find_windows([slot(), slot(1)])


@pytest.mark.parametrize(
    "options",
    [
        {"duration_hours": 0},
        {"duration_hours": 4},
        {"duration_hours": 3.0},
        {"min_temp": float("inf")},
        {"max_precipitation_probability": 1.1},
    ],
)
def test_invalid_window_options(options):
    with pytest.raises(ValueError):
        find_windows([], **options)


@pytest.mark.parametrize(
    ("start", "temperature", "probability"),
    [(START.replace(tzinfo=None), 10, 0), (START, float("nan"), 0), (START, 10, -1)],
)
def test_invalid_forecast_slot(start, temperature, probability):
    with pytest.raises(ValueError):
        ForecastSlot(start, temperature, probability)
