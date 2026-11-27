"""Pydantic v2 contracts for MilkShield Weather & Open-Meteo gap-stitching."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

WeatherStatus = Literal["ok", "stale_cache", "incomplete_weather"]


class HourlyClimatePoint(BaseModel):
    timestamp_utc: datetime
    temp_c: float = Field(ge=-10.0, le=55.0)
    relative_humidity_pct: float = Field(ge=0.0, le=100.0)
    source: Literal["era5", "forecast"]


class UnionWeatherSeries(BaseModel):
    union_id: str = Field(min_length=1, max_length=64)
    status: WeatherStatus
    fetched_at_utc: datetime | None = None
    mean_temp_c: float | None = None
    mean_rh_pct: float | None = None
    hourly_series: list[HourlyClimatePoint] = Field(default_factory=list)


class WeatherRefreshSummary(BaseModel):
    refreshed_unions: int = Field(ge=0)
    incomplete_unions: int = Field(ge=0)
    refreshed_at_utc: datetime


class UnionCentroidCoordinates(BaseModel):
    """Village-snapped WGS84 centroid coordinates for a registered dairy union."""

    union_id: str = Field(min_length=1, max_length=64)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)

