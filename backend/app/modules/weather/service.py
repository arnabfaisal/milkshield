"""Weather service with Open-Meteo ERA5 + Forecast gap-stitching, 6h cache, and fail-safe abstention."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.modules.weather.client import OpenMeteoClient
from app.modules.weather.repository import (
    PostgresWeatherRepository,
    WeatherCacheEntry,
    WeatherRepositoryProtocol,
)
from app.modules.weather.schemas import (
    HourlyClimatePoint,
    UnionCentroidCoordinates,
    UnionWeatherSeries,
    WeatherRefreshSummary,
)

logger = logging.getLogger(__name__)


def _incomplete_series(union_id: str) -> UnionWeatherSeries:
    """Return fail-safe incomplete_weather response (downstream Kinetics/Advisory never return Green)."""
    return UnionWeatherSeries(
        union_id=union_id,
        status="incomplete_weather",
        fetched_at_utc=None,
        mean_temp_c=None,
        mean_rh_pct=None,
        hourly_series=[],
    )


def _compute_means(series: list[HourlyClimatePoint]) -> tuple[float, float]:
    count = len(series)
    mean_temp = round(sum(pt.temp_c for pt in series) / count, 2)
    mean_rh = round(sum(pt.relative_humidity_pct for pt in series) / count, 2)
    return mean_temp, mean_rh


def stitch_hourly_series(
    *,
    start_utc: datetime,
    now_hour_utc: datetime,
    total_hours: int,
    era5_points: dict[datetime, tuple[float, float]],
    forecast_points: dict[datetime, tuple[float, float]],
) -> list[HourlyClimatePoint] | None:
    """Stitch ERA5 historical points with Forecast past_days + 7-day forecast with zero gaps.

    Returns None if any hour in the target grid is missing from both sources.
    """
    stitched: list[HourlyClimatePoint] = []
    for hour_offset in range(total_hours):
        ts = start_utc + timedelta(hours=hour_offset)
        if ts <= now_hour_utc and ts in era5_points:
            temp_c, rh_pct = era5_points[ts]
            stitched.append(
                HourlyClimatePoint(
                    timestamp_utc=ts,
                    temp_c=temp_c,
                    relative_humidity_pct=rh_pct,
                    source="era5",
                )
            )
        elif ts in forecast_points:
            temp_c, rh_pct = forecast_points[ts]
            stitched.append(
                HourlyClimatePoint(
                    timestamp_utc=ts,
                    temp_c=temp_c,
                    relative_humidity_pct=rh_pct,
                    source="forecast",
                )
            )
        else:
            return None
    return stitched


def _extract_cached_window(
    cached: WeatherCacheEntry,
    *,
    exact_now_utc: datetime,
    cache_ttl_seconds: int,
    lookback_days: int,
    forecast_days: int,
) -> list[HourlyClimatePoint] | None:
    """Return a zero-gap hourly slice if the cached entry is fresh and covers the requested span."""
    if cached.status != "ok" or not cached.hourly_series:
        return None

    age_seconds = (exact_now_utc - cached.fetched_at_utc).total_seconds()
    if age_seconds < 0 or age_seconds > cache_ttl_seconds:
        return None

    anchor_utc = cached.fetched_at_utc.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    req_start = anchor_utc - timedelta(days=lookback_days)
    total_hours = (lookback_days + forecast_days) * 24

    point_by_hour: dict[datetime, HourlyClimatePoint] = {
        pt.timestamp_utc.astimezone(UTC).replace(minute=0, second=0, microsecond=0): pt
        for pt in cached.hourly_series
    }

    sliced: list[HourlyClimatePoint] = []
    for hour_offset in range(total_hours):
        ts = req_start + timedelta(hours=hour_offset)
        pt = point_by_hour.get(ts)
        if pt is None:
            return None
        sliced.append(pt)
    return sliced


class WeatherService:
    """Union-level microclimate service combining Open-Meteo ERA5 + Forecast and 6h caching."""

    def __init__(
        self,
        client: OpenMeteoClient,
        repository: WeatherRepositoryProtocol,
        cache_ttl_seconds: int = 21600,
    ) -> None:
        self._client = client
        self._repo = repository
        self._cache_ttl_seconds = cache_ttl_seconds

    async def get_union_weather_series(
        self,
        union_id: str,
        lookback_days: int = 14,
        forecast_days: int = 7,
        *,
        force_refresh: bool = False,
        now_utc: datetime | None = None,
    ) -> UnionWeatherSeries:
        """Fetch or serve cached zero-gap hourly ERA5 + forecast climate series for a dairy union."""
        exact_now = (now_utc or datetime.now(UTC)).astimezone(UTC)
        now_hour = exact_now.replace(minute=0, second=0, microsecond=0)

        centroid = await self._repo.get_union_centroid(union_id)
        if centroid is None:
            return _incomplete_series(union_id)

        if not force_refresh:
            cached = await self._repo.get_cached_weather(union_id)
            if cached is not None:
                cached_window = _extract_cached_window(
                    cached,
                    exact_now_utc=exact_now,
                    cache_ttl_seconds=self._cache_ttl_seconds,
                    lookback_days=lookback_days,
                    forecast_days=forecast_days,
                )
                if cached_window is not None:
                    mean_temp, mean_rh = _compute_means(cached_window)
                    return UnionWeatherSeries(
                        union_id=union_id,
                        status="ok",
                        fetched_at_utc=cached.fetched_at_utc,
                        mean_temp_c=mean_temp,
                        mean_rh_pct=mean_rh,
                        hourly_series=cached_window,
                    )

        start_utc = now_hour - timedelta(days=lookback_days)
        total_hours = (lookback_days + forecast_days) * 24
        api_past_days = min(lookback_days, 92)
        # Open-Meteo forecast_days includes the current UTC calendar day, so add +1 after 00:00Z.
        api_forecast_days = forecast_days if now_hour.hour == 0 else min(forecast_days + 1, 16)

        era5_res, forecast_res = await asyncio.gather(
            self._client.fetch_era5_history(
                latitude=centroid.latitude,
                longitude=centroid.longitude,
                start_date=start_utc.date(),
                end_date=now_hour.date(),
            ),
            self._client.fetch_forecast_series(
                latitude=centroid.latitude,
                longitude=centroid.longitude,
                past_days=api_past_days,
                forecast_days=api_forecast_days,
            ),
            return_exceptions=True,
        )

        if (
            isinstance(era5_res, BaseException)
            or isinstance(forecast_res, BaseException)
            or not era5_res
            or not forecast_res
        ):
            logger.warning(
                "Upstream Open-Meteo fetch incomplete for union %s (era5=%s, forecast=%s)",
                union_id,
                type(era5_res).__name__ if isinstance(era5_res, BaseException) else len(era5_res),
                type(forecast_res).__name__
                if isinstance(forecast_res, BaseException)
                else len(forecast_res),
            )
            await self._repo.upsert_cached_weather(
                WeatherCacheEntry(
                    union_id=union_id,
                    status="incomplete_weather",
                    hourly_series=[],
                    mean_temp_c=None,
                    mean_rh_pct=None,
                    fetched_at_utc=exact_now,
                )
            )
            return _incomplete_series(union_id)

        stitched = stitch_hourly_series(
            start_utc=start_utc,
            now_hour_utc=now_hour,
            total_hours=total_hours,
            era5_points=era5_res,
            forecast_points=forecast_res,
        )
        if stitched is None:
            logger.warning("Detected timestamp gap in stitched Open-Meteo series for %s", union_id)
            await self._repo.upsert_cached_weather(
                WeatherCacheEntry(
                    union_id=union_id,
                    status="incomplete_weather",
                    hourly_series=[],
                    mean_temp_c=None,
                    mean_rh_pct=None,
                    fetched_at_utc=exact_now,
                )
            )
            return _incomplete_series(union_id)

        mean_temp, mean_rh = _compute_means(stitched)
        await self._repo.upsert_cached_weather(
            WeatherCacheEntry(
                union_id=union_id,
                status="ok",
                hourly_series=stitched,
                mean_temp_c=mean_temp,
                mean_rh_pct=mean_rh,
                fetched_at_utc=exact_now,
            )
        )
        return UnionWeatherSeries(
            union_id=union_id,
            status="ok",
            fetched_at_utc=exact_now,
            mean_temp_c=mean_temp,
            mean_rh_pct=mean_rh,
            hourly_series=stitched,
        )

    async def refresh_all_unions(self) -> WeatherRefreshSummary:
        """Refresh Open-Meteo weather cache for every registered dairy union."""
        centroids = await self._repo.list_union_centroids()
        semaphore = asyncio.Semaphore(4)

        async def _refresh_one(union_id: str) -> UnionWeatherSeries:
            async with semaphore:
                return await self.get_union_weather_series(union_id, force_refresh=True)

        results = await asyncio.gather(*(_refresh_one(c.union_id) for c in centroids))
        refreshed_count = sum(1 for r in results if r.status == "ok")
        incomplete_count = len(results) - refreshed_count
        return WeatherRefreshSummary(
            refreshed_unions=refreshed_count,
            incomplete_unions=incomplete_count,
            refreshed_at_utc=datetime.now(UTC),
        )

    async def union_exists(self, union_id: str) -> bool:
        """Return True if the given dairy union_id exists in the union registry."""
        return (await self._repo.get_union_centroid(union_id)) is not None

    async def get_union_coordinates(self, union_id: str) -> UnionCentroidCoordinates | None:
        """Return village-snapped WGS84 coordinates for a registered dairy union."""
        centroid = await self._repo.get_union_centroid(union_id)
        if centroid is None:
            return None
        return UnionCentroidCoordinates(
            union_id=centroid.union_id,
            latitude=centroid.latitude,
            longitude=centroid.longitude,
        )


def create_weather_scheduler(service: WeatherService | None = None) -> AsyncIOScheduler:
    """Build APScheduler instance running daily Open-Meteo refresh at 06:00 BST (Asia/Dhaka)."""
    active_service = service or get_weather_service()
    scheduler = AsyncIOScheduler(timezone="Asia/Dhaka")
    scheduler.add_job(
        active_service.refresh_all_unions,
        trigger=CronTrigger(hour=6, minute=0, timezone="Asia/Dhaka"),
        id="daily_weather_refresh_0600_bst",
        replace_existing=True,
    )
    return scheduler


def get_weather_service() -> WeatherService:
    """FastAPI dependency returning the live Open-Meteo WeatherService."""
    settings = get_settings()
    client = OpenMeteoClient(
        archive_url=settings.open_meteo_archive_url,
        forecast_url=settings.open_meteo_forecast_url,
        timeout_seconds=settings.open_meteo_timeout_seconds,
    )
    repository = PostgresWeatherRepository()
    return WeatherService(
        client=client,
        repository=repository,
        cache_ttl_seconds=settings.weather_cache_ttl_seconds,
    )
