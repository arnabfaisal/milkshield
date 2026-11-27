"""Weather & PostGIS dairy union ORM models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DairyUnion(Base):
    """Bangladesh dairy belt union/village centroid registry (privacy aggregation boundary)."""

    __tablename__ = "dairy_unions"

    union_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    district: Mapped[str] = mapped_column(String(120), nullable=False)
    smallholder_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    centroid_geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326),
        nullable=False,
    )
    calibration_factor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)


class WeatherCache(Base):
    """6-hour cached Open-Meteo ERA5 + Forecast hourly series per dairy union."""

    __tablename__ = "weather_cache"

    union_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("dairy_unions.union_id"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="incomplete_weather")
    hourly_series: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    mean_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_rh_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    fetched_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
