"""Commercial trust layer ORM models for Ed25519 lot passports and pHash audit logs."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LotPassport(Base):
    """Cryptographically signed commercial MilkShield-checked lot passport."""

    __tablename__ = "lot_passports"

    lot_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    union_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("dairy_unions.union_id"), nullable=False, index=True
    )
    feed_mill_id: Mapped[str] = mapped_column(String(64), nullable=False)
    submitted_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    snapped_geom: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326),
        nullable=False,
    )
    phash_hex: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    verdict_tier: Mapped[str] = mapped_column(String(16), nullable=False)
    damage_pct: Mapped[float] = mapped_column(Float, nullable=False)
    attestation_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="live_camera")
    captured_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    canonical_payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    ed25519_signature_b64: Mapped[str] = mapped_column(Text, nullable=False)
    ledger_digest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    prev_ledger_digest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    issued_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class SecurityAuditLog(Base):
    """Append-only anti-spoofing security audit log (PASS, PHASH_BLOCKED, TAMPER_DETECTED)."""

    __tablename__ = "security_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lot_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("lot_passports.lot_id"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    hamming_distance: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
