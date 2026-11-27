"""Weather service interface and Phase 1 deterministic mock adapter."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.modules.weather.schemas import HourlyClimatePoint, UnionWeatherSeries

_UNION_CLIMATE_PRESETS: dict[str, tuple[float, float]] = {
    "shahjadpur": (32.0, 86.0),
    "bera": (31.0, 83.0),
    "savar": (29.0, 76.0),
    "sirajdikhan": (30.0, 78.0),
    "patiya": (28.0, 74.0),
    "sherpur": (24.0, 54.0),
}


class MockWeatherService:
    """Deterministic Phase 1 Open-Meteo mock adapter.

    TODO(phase-2): Replace with Open-Meteo ERA5 + Forecast gap-stitcher and 6h PostGIS cache.
    """

    async def get_union_weather_series(
        self,
        union_id: str,
        lookback_days: int = 14,
        forecast_days: int = 7,
    ) -> UnionWeatherSeries:
        if union_id == "weather_outage":
            return UnionWeatherSeries(
                union_id=union_id,
                status="incomplete_weather",
                fetched_at_utc=None,
                mean_temp_c=None,
                mean_rh_pct=None,
                hourly_series=[],
            )

        temp_c, rh_pct = _UNION_CLIMATE_PRESETS.get(union_id, (29.0, 76.0))
        now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        start = now - timedelta(days=lookback_days)
        total_hours = (lookback_days + forecast_days) * 24

        series = [
            HourlyClimatePoint(
                timestamp_utc=start + timedelta(hours=h),
                temp_c=temp_c,
                relative_humidity_pct=rh_pct,
                source="era5" if (start + timedelta(hours=h)) <= now else "forecast",
            )
            for h in range(total_hours)
        ]
        return UnionWeatherSeries(
            union_id=union_id,
            status="ok",
            fetched_at_utc=now,
            mean_temp_c=temp_c,
            mean_rh_pct=rh_pct,
            hourly_series=series,
        )


def get_weather_service() -> MockWeatherService:
    """Dependency returning the active WeatherService."""
    return MockWeatherService()
