"""Kinetics API routes (/api/v1/kinetics/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.modules.kinetics.schemas import KineticsInput, KineticsResult
from app.modules.kinetics.service import MockKineticsService, get_kinetics_service
from app.modules.weather.service import MockWeatherService, get_weather_service

router = APIRouter(prefix="/api/v1/kinetics", tags=["kinetics"])


@router.post("/simulate", response_model=KineticsResult)
async def simulate_kinetics(
    payload: KineticsInput,
    kinetics_service: MockKineticsService = Depends(get_kinetics_service),
    weather_service: MockWeatherService = Depends(get_weather_service),
) -> KineticsResult:
    """Simulate 7-day feed AFB1 -> milk AFM1 trajectory for What-If parity."""
    weather = await weather_service.get_union_weather_series(union_id=payload.union_id)
    return kinetics_service.simulate_risk(payload, weather)
