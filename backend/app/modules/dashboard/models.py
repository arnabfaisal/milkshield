"""Processor dashboard ORM models for lab recalibrations and alert dispatches."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LabCalibration(Base):
    """Accredited ELISA / Strip / HPLC lab result recalibrating a union's baseline."""

    __tablename__ = "lab_calibrations"
    __table_args__ = (
        Index(
            "ix_lab_calibrations_union_org_recorded",
            "union_id",
            "org_id",
            "recorded_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    union_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("dairy_unions.union_id"), nullable=False, index=True
    )
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    recorded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    assay_type: Mapped[str] = mapped_column(String(32), nullable=False)
    measured_afm1_ng_l: Mapped[float] = mapped_column(Float, nullable=False)
    calibration_factor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    notes: Mapped[str | None] = mapped_column(String(280), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class AlertDispatch(Base):
    """Audit log of deterministic Bangla voice/PWA monsoon alerts dispatched to unions."""

    __tablename__ = "alert_dispatches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    union_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("dairy_unions.union_id"), nullable=False, index=True
    )
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    dispatched_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    script_id: Mapped[str] = mapped_column(String(32), nullable=False)
    recipients_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dispatched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
