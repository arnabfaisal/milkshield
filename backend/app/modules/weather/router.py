"""Weather API routes (/api/v1/weather/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.modules.weather.schemas import UnionWeatherSeries
from app.modules.weather.service import MockWeatherService, get_weather_service

router = APIRouter(prefix="/api/v1/weather", tags=["weather"])


@router.get("/{union_id}", response_model=UnionWeatherSeries)
async def get_union_weather(
    union_id: str,
    lookback_days: int = Query(default=14, ge=1, le=30),
    forecast_days: int = Query(default=7, ge=1, le=14),
    service: MockWeatherService = Depends(get_weather_service),
) -> UnionWeatherSeries:
    """Return hourly ERA5 + forecast weather series for a dairy union."""
    return await service.get_union_weather_series(
        union_id=union_id,
        lookback_days=lookback_days,
        forecast_days=forecast_days,
    )
