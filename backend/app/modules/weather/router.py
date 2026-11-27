"""Weather API routes (/api/v1/weather/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.modules.auth.schemas import AuthenticatedUser
from app.modules.auth.service import require_roles
from app.modules.weather.schemas import UnionWeatherSeries, WeatherRefreshSummary
from app.modules.weather.service import WeatherService, get_weather_service

router = APIRouter(prefix="/api/v1/weather", tags=["weather"])


@router.get("/{union_id}", response_model=UnionWeatherSeries)
async def get_union_weather(
    union_id: str,
    lookback_days: int = Query(default=14, ge=1, le=30),
    forecast_days: int = Query(default=7, ge=1, le=14),
    service: WeatherService = Depends(get_weather_service),
) -> UnionWeatherSeries:
    """Return hourly ERA5 + forecast weather series for a dairy union."""
    return await service.get_union_weather_series(
        union_id=union_id,
        lookback_days=lookback_days,
        forecast_days=forecast_days,
    )


@router.post("/refresh", response_model=WeatherRefreshSummary)
async def refresh_all_union_weather(
    _actor: AuthenticatedUser = Depends(require_roles("processor", "cooperative", "admin")),
    service: WeatherService = Depends(get_weather_service),
) -> WeatherRefreshSummary:
    """Trigger immediate Open-Meteo refresh for all registered dairy unions."""
    return await service.refresh_all_unions()
