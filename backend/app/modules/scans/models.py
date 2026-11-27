"""FeedScan ORM model (union-snapped PostGIS geometry, zero smallholder PII)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FeedScan(Base):
    """Synced farmer feed scan snapped to dairy_unions PostGIS centroid."""

    __tablename__ = "feed_scans"
    __table_args__ = (
        Index("ix_feed_scans_union_risk_date", "union_id", "risk_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_scan_uuid: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), unique=True, nullable=False, index=True
    )
    device_client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    union_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("dairy_unions.union_id"), nullable=False
    )
    snapped_geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326),
        nullable=False,
    )
    risk_date: Mapped[date] = mapped_column(Date, nullable=False)
    feed_type: Mapped[str] = mapped_column(String(32), nullable=False)
    damaged_kernel_pct: Mapped[float] = mapped_column(Float, nullable=False)
    days_stored: Mapped[int] = mapped_column(Integer, nullable=False)
    intervention: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    vision_status: Mapped[str] = mapped_column(String(16), nullable=False, default="OK")
    quality_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    laplacian_variance: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_luminance: Mapped[float | None] = mapped_column(Float, nullable=True)
    damaged_kernel_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_kernel_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vision_confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    projected_afm1_ng_l: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    days_to_high_risk: Mapped[int | None] = mapped_column(Integer, nullable=True)
    risk_tier: Mapped[str] = mapped_column(String(16), nullable=False)
    advisory_script_id: Mapped[str] = mapped_column(String(32), nullable=False)
    share_photo_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opt_in_photo_b64: Mapped[str | None] = mapped_column(Text, nullable=True)
    kinetics_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
