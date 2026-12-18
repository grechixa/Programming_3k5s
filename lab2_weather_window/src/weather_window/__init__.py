"""Fetch OpenWeather forecasts and find intervals for outdoor plans."""

from .client import WeatherClient, WeatherError
from .windows import ForecastSlot, WeatherWindow, find_windows

__all__ = [
    "ForecastSlot",
    "WeatherClient",
    "WeatherError",
    "WeatherWindow",
    "find_windows",
]
