"""Async httpx client for Open-Meteo ERA5 historical archive and 7-day forecast."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from typing import Any

import httpx

_MIN_VALID_TEMP_C = -10.0
_MAX_VALID_TEMP_C = 55.0
_MIN_VALID_RH_PCT = 0.0
_MAX_VALID_RH_PCT = 100.0


class OpenMeteoClientError(Exception):
    """Raised when an upstream Open-Meteo request fails or returns malformed data."""


def _parse_utc_timestamp(raw: str) -> datetime:
    """Parse an ISO-8601 timestamp string and normalize it to timezone-aware UTC."""
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _is_valid_reading(temp_val: Any, rh_val: Any) -> bool:
    """Return True if temperature and relative humidity are finite numbers within bounds."""
    if temp_val is None or rh_val is None:
        return False
    if isinstance(temp_val, bool) or isinstance(rh_val, bool):
        return False
    try:
        temp = float(temp_val)
        rh = float(rh_val)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(temp) and math.isfinite(rh)):
        return False
    return (
        _MIN_VALID_TEMP_C <= temp <= _MAX_VALID_TEMP_C
        and _MIN_VALID_RH_PCT <= rh <= _MAX_VALID_RH_PCT
    )


def parse_hourly_payload(payload: Any) -> dict[datetime, tuple[float, float]]:
    """Parse Open-Meteo hourly JSON payload into a UTC timestamp -> (temp_c, rh_pct) map."""
    if not isinstance(payload, dict):
        raise OpenMeteoClientError("Open-Meteo response root must be a JSON object")

    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise OpenMeteoClientError("Open-Meteo response missing 'hourly' object")

    times = hourly.get("time")
    temps = hourly.get("temperature_2m")
    rhs = hourly.get("relative_humidity_2m")

    if not (isinstance(times, list) and isinstance(temps, list) and isinstance(rhs, list)):
        raise OpenMeteoClientError("Open-Meteo 'hourly' missing time/temperature_2m/relative_humidity_2m arrays")

    if not (len(times) == len(temps) == len(rhs)):
        raise OpenMeteoClientError("Open-Meteo 'hourly' arrays have mismatched lengths")

    parsed: dict[datetime, tuple[float, float]] = {}
    for raw_ts, raw_temp, raw_rh in zip(times, temps, rhs, strict=True):
        if not isinstance(raw_ts, str):
            raise OpenMeteoClientError("Open-Meteo hourly timestamp entry must be a string")
        try:
            ts_utc = _parse_utc_timestamp(raw_ts).replace(minute=0, second=0, microsecond=0)
        except ValueError as exc:
            raise OpenMeteoClientError(f"Invalid Open-Meteo timestamp: {raw_ts!r}") from exc

        if _is_valid_reading(raw_temp, raw_rh):
            parsed[ts_utc] = (float(raw_temp), float(raw_rh))

    return parsed


class OpenMeteoClient:
    """Async HTTP client wrapping Open-Meteo ERA5 Archive and Forecast APIs."""

    def __init__(
        self,
        archive_url: str,
        forecast_url: str,
        timeout_seconds: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._archive_url = archive_url
        self._forecast_url = forecast_url
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    async def _get_json(self, url: str, params: dict[str, Any]) -> Any:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise OpenMeteoClientError(f"Open-Meteo request failed for {url}: {exc}") from exc

    async def fetch_era5_history(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> dict[datetime, tuple[float, float]]:
        """Fetch hourly ERA5 reanalysis temperature & humidity from Open-Meteo Archive."""
        params = {
            "latitude": round(latitude, 5),
            "longitude": round(longitude, 5),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "hourly": "temperature_2m,relative_humidity_2m",
            "timezone": "UTC",
        }
        payload = await self._get_json(self._archive_url, params)
        return parse_hourly_payload(payload)

    async def fetch_forecast_series(
        self,
        latitude: float,
        longitude: float,
        past_days: int,
        forecast_days: int,
    ) -> dict[datetime, tuple[float, float]]:
        """Fetch hourly recent-past + forecast series via Open-Meteo Forecast API."""
        params = {
            "latitude": round(latitude, 5),
            "longitude": round(longitude, 5),
            "past_days": past_days,
            "forecast_days": forecast_days,
            "hourly": "temperature_2m,relative_humidity_2m",
            "timezone": "UTC",
        }
        payload = await self._get_json(self._forecast_url, params)
        return parse_hourly_payload(payload)
