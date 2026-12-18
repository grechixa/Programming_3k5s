import io
import json
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

import pytest

from weather_window import ForecastSlot, WeatherClient, WeatherError

NOW = datetime(2026, 6, 1, 12, tzinfo=timezone.utc)


def stub_http(monkeypatch, *responses):
    queue = iter(responses)
    calls = []

    def open_response(url, *, timeout):
        calls.append((urlsplit(url), timeout))
        response = next(queue)
        if isinstance(response, Exception):
            raise response
        if isinstance(response, bytes):
            return io.BytesIO(response)
        return io.BytesIO(json.dumps(response).encode())

    monkeypatch.setattr("weather_window.client.urlopen", open_response)
    return calls


def test_fetches_geocoding_and_local_forecast(monkeypatch):
    monkeypatch.setenv("OPENWEATHER_API_KEY", "test-key")
    calls = stub_http(
        monkeypatch,
        [{"lat": 59.9, "lon": 30.3}],
        {
            "city": {"timezone": 10800},
            "list": [{"dt": NOW.timestamp(), "main": {"temp": 12}, "pop": 0.1}],
        },
    )
    assert WeatherClient(timeout=2).forecast(" Санкт-Петербург,RU ") == [
        ForecastSlot(
            datetime(2026, 6, 1, 12, tzinfo=timezone(timedelta(hours=3))), 12, 0.1
        )
    ]
    geocoding, forecast = calls
    assert geocoding[0].path == "/geo/1.0/direct"
    assert geocoding[1] == 2
    assert parse_qs(geocoding[0].query) == {
        "q": ["Санкт-Петербург,RU"],
        "limit": ["1"],
        "appid": ["test-key"],
    }
    assert forecast[0].path == "/data/2.5/forecast"
    assert parse_qs(forecast[0].query) == {
        "lat": ["59.9"],
        "lon": ["30.3"],
        "units": ["metric"],
        "appid": ["test-key"],
    }


def test_client_validation(monkeypatch):
    monkeypatch.delenv("OPENWEATHER_API_KEY", raising=False)
    with pytest.raises(ValueError, match="API key"):
        WeatherClient()
    with pytest.raises(ValueError, match="Timeout"):
        WeatherClient("key", timeout=0)
    with pytest.raises(ValueError, match="City"):
        WeatherClient("key").forecast(" ")


@pytest.mark.parametrize(
    ("responses", "message"),
    [
        (([],), "City not found"),
        (([{}],), "invalid location"),
        (([{"lat": 1, "lon": 2}], {}), "invalid forecast"),
        ((b"not json",), "invalid JSON"),
        ((URLError("offline"),), "Could not connect"),
        (
            (
                HTTPError(
                    "https://example.test/?appid=secret", 401, "unauthorized", {}, None
                ),
            ),
            "HTTP 401",
        ),
    ],
)
def test_api_errors_do_not_expose_key(monkeypatch, responses, message):
    stub_http(monkeypatch, *responses)
    with pytest.raises(WeatherError, match=message) as error:
        WeatherClient("secret").forecast("London,GB")
    assert "secret" not in str(error.value)
