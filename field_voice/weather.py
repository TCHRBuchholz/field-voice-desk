"""National Weather Service forecast for the published field pin. No API key."""

from __future__ import annotations

import json
from collections.abc import Callable
from urllib.error import URLError
from urllib.request import Request, urlopen

FIELD_LAT = 43.31858
FIELD_LON = -89.07277
USER_AGENT = "field-voice-agent/0.1 (demo field desk)"


class WeatherError(Exception):
    pass


def _http_get(url: str) -> dict:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json"})
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        raise WeatherError(str(exc)) from exc
    if not isinstance(payload, dict):
        raise WeatherError("weather payload was not an object")
    return payload


def summarize_forecast(payload: dict) -> str:
    periods = ((payload.get("properties") or {}).get("periods")) or []
    if not periods or not isinstance(periods[0], dict):
        raise WeatherError("forecast had no periods")
    period = periods[0]
    name = str(period.get("name") or "Now")
    short = str(period.get("shortForecast") or "no short forecast")
    temperature = period.get("temperature")
    unit = str(period.get("temperatureUnit") or "F")
    if temperature is None:
        return f"{name}: {short}."
    return f"{name}: {short}, {temperature} degrees {unit}."


class WeatherClient:
    def __init__(self, fetch: Callable[[str], dict] | None = None, lat: float = FIELD_LAT, lon: float = FIELD_LON):
        self.fetch = fetch or _http_get
        self.lat = lat
        self.lon = lon

    def speak(self) -> str:
        try:
            point = self.fetch(f"https://api.weather.gov/points/{self.lat},{self.lon}")
            forecast_url = ((point.get("properties") or {}).get("forecast")) or ""
            if not forecast_url:
                raise WeatherError("point response had no forecast url")
            forecast = self.fetch(str(forecast_url))
            return summarize_forecast(forecast)
        except WeatherError:
            raise
        except Exception as exc:
            raise WeatherError(str(exc)) from exc
