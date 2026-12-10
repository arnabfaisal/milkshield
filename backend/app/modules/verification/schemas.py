"""Pydantic v2 contracts for MilkShield-checked commercial trust & QR verification."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.advisory.schemas import AdvisoryTier

AttestationMode = Literal["live_camera", "gallery_upload"]
VerificationStatus = Literal["VALID", "PHASH_BLOCKED", "INVALID_SIGNATURE", "NOT_FOUND"]
AuditEventType = Literal["PASS", "PHASH_BLOCKED", "TAMPER_DETECTED"]
RedTeamMode = Literal["phash_replay", "tamper_payload", "reset"]


class PassportIssueRequest(BaseModel):
    """Commercial lot passport issuance request with live-camera & optional GPS/time attestation."""

    model_config = ConfigDict(extra="forbid")

    lot_id: str = Field(min_length=4, max_length=64)
    union_id: str = Field(min_length=1, max_length=64)
    feed_mill_id: str = Field(min_length=2, max_length=64)
    # Operator's tier; the issued tier is never more lenient than the YOLO kernel check.
    verdict_tier: AdvisoryTier
    # Deprecated and ignored: the damaged-kernel share is measured by the YOLO kernel check.
    damage_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    attestation_mode: AttestationMode = "live_camera"
    image_b64: str = Field(min_length=8, max_length=5_000_000)
    captured_at_utc: datetime | None = None
    capture_latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    capture_longitude: float | None = Field(default=None, ge=-180.0, le=180.0)

    @field_validator("lot_id", "union_id", "feed_mill_id")
    @classmethod
    def validate_non_blank_strings(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank")
        return stripped

    @model_validator(mode="after")
    def validate_gps_pair(self) -> PassportIssueRequest:
        if (self.capture_latitude is None) != (self.capture_longitude is None):
            raise ValueError(
                "capture_latitude and capture_longitude must both be provided together"
            )
        return self


class LotPassportResponse(BaseModel):
    lot_id: str
    union_id: str
    feed_mill_id: str
    verdict_tier: AdvisoryTier
    damage_pct: float
    attestation_mode: Literal["live_camera"]
    phash_hex: str
    ed25519_signature_b64: str
    ledger_digest_sha256: str
    prev_ledger_digest_sha256: str
    issued_at_utc: datetime
    qr_verify_url: str
    requested_tier: AdvisoryTier | None = None
    kernel_count: int | None = None
    unhealthy_kernel_count: int | None = None
    model_minimum_tier: AdvisoryTier | None = None
    vision_model_version: str | None = None


class AuditLogItem(BaseModel):
    event_type: AuditEventType
    hamming_distance: int | None = None
    detail: str
    created_at_utc: datetime


class PassportVerifyResponse(BaseModel):
    lot_id: str
    status: VerificationStatus
    verdict_tier: AdvisoryTier | None = None
    damage_pct: float | None = None
    union_id: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    phash_hex: str | None = None
    ed25519_signature_b64: str | None = None
    ledger_digest_sha256: str | None = None
    issued_at_utc: datetime | None = None
    audit_logs: list[AuditLogItem] = Field(default_factory=list)


class RedTeamSimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lot_id: str = Field(min_length=4, max_length=64)
    mode: RedTeamMode


class LotPassportPersistenceInput(BaseModel):
    """Typed boundary DTO passed from VerificationService into VerificationRepositoryProtocol."""

    model_config = ConfigDict(extra="forbid")

    lot_id: str = Field(min_length=4, max_length=64)
    union_id: str = Field(min_length=1, max_length=64)
    feed_mill_id: str = Field(min_length=2, max_length=64)
    submitted_by: UUID
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    phash_hex: str = Field(min_length=16, max_length=32)
    verdict_tier: AdvisoryTier
    damage_pct: float = Field(ge=0.0, le=100.0)
    attestation_mode: Literal["live_camera"] = "live_camera"
    captured_at_utc: datetime | None = None
    canonical_payload_json: str = Field(min_length=2)
    ed25519_signature_b64: str = Field(min_length=16)
    ledger_digest_sha256: str = Field(min_length=64, max_length=64)
    prev_ledger_digest_sha256: str = Field(min_length=64, max_length=64)
    issued_at_utc: datetime


class PersistedLotPassport(LotPassportPersistenceInput):
    """Hydrated lot passport record returned by VerificationRepositoryProtocol."""

    audit_logs: list[AuditLogItem] = Field(default_factory=list)


class AuditLogCreateInput(BaseModel):
    """Typed DTO for appending a SecurityAuditLog entry."""

    model_config = ConfigDict(extra="forbid")

    lot_id: str = Field(min_length=4, max_length=64)
    event_type: AuditEventType
    hamming_distance: int | None = Field(default=None, ge=0, le=64)
    detail: str = Field(min_length=1)
    created_at_utc: datetime
