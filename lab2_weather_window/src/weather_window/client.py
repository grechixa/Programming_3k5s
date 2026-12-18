import json
from datetime import datetime, timedelta, timezone
from math import isfinite
from os import getenv
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from .windows import SLOT_DURATION, ForecastSlot


class WeatherError(RuntimeError):
    """OpenWeather could not provide a usable forecast."""


class WeatherClient:
    """Fetch three-hour forecasts in Celsius using an OpenWeather API key."""

    def __init__(self, api_key: str | None = None, *, timeout: float = 10) -> None:
        key = api_key if api_key is not None else getenv("OPENWEATHER_API_KEY", "")
        if not key.strip():
            raise ValueError("Pass an API key or set OPENWEATHER_API_KEY.")
        if not isfinite(timeout) or timeout <= 0:
            raise ValueError("Timeout must be positive and finite.")
        self._api_key = key.strip()
        self._timeout = timeout

    def forecast(self, city: str) -> list[ForecastSlot]:
        """Look up a city such as London,GB and return its local forecast slots."""
        if not city.strip():
            raise ValueError("City must not be empty.")
        locations = self._get_json("/geo/1.0/direct", q=city.strip(), limit=1)
        if locations == []:
            raise WeatherError(f"City not found: {city.strip()}.")

        try:
            latitude = float(locations[0]["lat"])
            longitude = float(locations[0]["lon"])
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            raise WeatherError("OpenWeather returned invalid location data.") from None

        data = self._get_json(
            "/data/2.5/forecast", lat=latitude, lon=longitude, units="metric"
        )
        try:
            local_zone = timezone(timedelta(seconds=data["city"]["timezone"]))
            return [
                ForecastSlot(
                    start=datetime.fromtimestamp(
                        entry["dt"] - SLOT_DURATION.total_seconds(), local_zone
                    ),
                    temperature_c=float(entry["main"]["temp"]),
                    precipitation_probability=float(entry["pop"]),
                )
                for entry in data["list"]
            ]
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            raise WeatherError("OpenWeather returned invalid forecast data.") from None

    def _get_json(self, path: str, **parameters: str | int | float) -> Any:
        query = urlencode({**parameters, "appid": self._api_key})
        try:
            with urlopen(
                f"https://api.openweathermap.org{path}?{query}", timeout=self._timeout
            ) as response:
                return json.load(response)
        except HTTPError as error:
            error.close()
            raise WeatherError(f"OpenWeather returned HTTP {error.code}.") from None
        except (URLError, OSError):
            raise WeatherError("Could not connect to OpenWeather.") from None
        except ValueError:
            raise WeatherError("OpenWeather returned invalid JSON.") from None
