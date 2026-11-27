"""FeedScan ORM model (union-snapped, zero smallholder PII)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FeedScan(Base):
    """Synced farmer feed scan snapped to dairy_unions centroid."""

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
    risk_date: Mapped[date] = mapped_column(Date, nullable=False)
    feed_type: Mapped[str] = mapped_column(String(32), nullable=False)
    damaged_kernel_pct: Mapped[float] = mapped_column(Float, nullable=False)
    days_stored: Mapped[int] = mapped_column(Integer, nullable=False)
    intervention: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    projected_afm1_ng_l: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_tier: Mapped[str] = mapped_column(String(16), nullable=False)
    advisory_script_id: Mapped[str] = mapped_column(String(32), nullable=False)
    share_photo_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
