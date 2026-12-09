"""PostGIS union centroid lookup and 6-hour PostgreSQL weather cache repository."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import get_session_factory
from app.db.seed_unions import ALL_FARMER_AREAS, BANGLADESH_DAIRY_UNIONS
from app.modules.weather.models import DairyUnion, WeatherCache
from app.modules.weather.schemas import HourlyClimatePoint, WeatherStatus

logger = logging.getLogger(__name__)

_SEED_CENTROID_MAP: dict[str, tuple[float, float]] = {
    u.union_id: (u.latitude, u.longitude) for u in ALL_FARMER_AREAS
}


@dataclass(frozen=True)
class UnionCentroid:
    union_id: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class WeatherCacheEntry:
    union_id: str
    status: WeatherStatus
    hourly_series: list[HourlyClimatePoint]
    mean_temp_c: float | None
    mean_rh_pct: float | None
    fetched_at_utc: datetime


class WeatherRepositoryProtocol(Protocol):
    """Typed repository boundary for union centroids and 6-hour weather caching."""

    async def get_union_centroid(self, union_id: str) -> UnionCentroid | None: ...

    async def list_union_centroids(self) -> list[UnionCentroid]: ...

    async def get_cached_weather(self, union_id: str) -> WeatherCacheEntry | None: ...

    async def upsert_cached_weather(self, entry: WeatherCacheEntry) -> None: ...


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class PostgresWeatherRepository:
    """PostgreSQL + PostGIS implementation of WeatherRepositoryProtocol."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> None:
        self._session_factory = session_factory or get_session_factory()

    async def get_union_centroid(self, union_id: str) -> UnionCentroid | None:
        try:
            async with self._session_factory() as session:
                stmt = select(
                    DairyUnion.union_id,
                    func.ST_Y(DairyUnion.centroid_geom).label("latitude"),
                    func.ST_X(DairyUnion.centroid_geom).label("longitude"),
                ).where(DairyUnion.union_id == union_id)
                row = (await session.execute(stmt)).first()
                if row is None:
                    return None
                return UnionCentroid(
                    union_id=row.union_id,
                    latitude=float(row.latitude),
                    longitude=float(row.longitude),
                )
        except (SQLAlchemyError, OSError) as exc:
            logger.warning(
                "PostGIS centroid lookup failed for %s (%s); falling back to seed registry",
                union_id,
                exc,
            )
            coords = _SEED_CENTROID_MAP.get(union_id)
            if coords is None:
                return None
            return UnionCentroid(union_id=union_id, latitude=coords[0], longitude=coords[1])

    async def list_union_centroids(self) -> list[UnionCentroid]:
        try:
            async with self._session_factory() as session:
                stmt = select(
                    DairyUnion.union_id,
                    func.ST_Y(DairyUnion.centroid_geom).label("latitude"),
                    func.ST_X(DairyUnion.centroid_geom).label("longitude"),
                ).order_by(DairyUnion.union_id)
                rows = (await session.execute(stmt)).all()
                return [
                    UnionCentroid(
                        union_id=row.union_id,
                        latitude=float(row.latitude),
                        longitude=float(row.longitude),
                    )
                    for row in rows
                ]
        except (SQLAlchemyError, OSError) as exc:
            logger.warning(
                "PostGIS union list failed (%s); falling back to seed registry",
                exc,
            )
            return [
                UnionCentroid(
                    union_id=u.union_id,
                    latitude=u.latitude,
                    longitude=u.longitude,
                )
                for u in BANGLADESH_DAIRY_UNIONS
            ]

    async def get_cached_weather(self, union_id: str) -> WeatherCacheEntry | None:
        try:
            async with self._session_factory() as session:
                row = await session.get(WeatherCache, union_id)
                if row is None:
                    return None
                points = [HourlyClimatePoint.model_validate(item) for item in row.hourly_series]
                status: WeatherStatus = (
                    row.status
                    if row.status in ("ok", "stale_cache", "incomplete_weather")
                    else "incomplete_weather"
                )
                return WeatherCacheEntry(
                    union_id=row.union_id,
                    status=status,
                    hourly_series=points,
                    mean_temp_c=row.mean_temp_c,
                    mean_rh_pct=row.mean_rh_pct,
                    fetched_at_utc=_ensure_utc(row.fetched_at_utc),
                )
        except (SQLAlchemyError, OSError, ValidationError) as exc:
            logger.warning("Weather cache read skipped for %s: %s", union_id, exc)
            return None

    async def upsert_cached_weather(self, entry: WeatherCacheEntry) -> None:
        serialized_series = [pt.model_dump(mode="json") for pt in entry.hourly_series]
        try:
            async with self._session_factory() as session:
                existing = await session.get(WeatherCache, entry.union_id)
                if existing is None:
                    session.add(
                        WeatherCache(
                            union_id=entry.union_id,
                            status=entry.status,
                            hourly_series=serialized_series,
                            mean_temp_c=entry.mean_temp_c,
                            mean_rh_pct=entry.mean_rh_pct,
                            fetched_at_utc=_ensure_utc(entry.fetched_at_utc),
                        )
                    )
                else:
                    existing.status = entry.status
                    existing.hourly_series = serialized_series
                    existing.mean_temp_c = entry.mean_temp_c
                    existing.mean_rh_pct = entry.mean_rh_pct
                    existing.fetched_at_utc = _ensure_utc(entry.fetched_at_utc)
                await session.commit()
        except (SQLAlchemyError, OSError) as exc:
            logger.warning("Weather cache upsert skipped for %s: %s", entry.union_id, exc)
