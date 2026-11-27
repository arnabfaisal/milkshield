"""Pydantic v2 contracts for MilkShield-checked commercial trust & QR verification."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.advisory.schemas import AdvisoryTier

AttestationMode = Literal["live_camera", "gallery_upload"]
VerificationStatus = Literal["VALID", "PHASH_BLOCKED", "INVALID_SIGNATURE", "NOT_FOUND"]
RedTeamMode = Literal["phash_replay", "tamper_payload", "reset"]


class PassportIssueRequest(BaseModel):
    lot_id: str = Field(min_length=4, max_length=64)
    union_id: str = Field(min_length=1, max_length=64)
    feed_mill_id: str = Field(min_length=2, max_length=64)
    verdict_tier: AdvisoryTier
    damage_pct: float = Field(ge=0.0, le=100.0)
    attestation_mode: AttestationMode = "live_camera"
    image_b64: str = Field(min_length=8)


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


class AuditLogItem(BaseModel):
    event_type: Literal["PASS", "PHASH_BLOCKED", "TAMPER_DETECTED"]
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
    lot_id: str = Field(min_length=4, max_length=64)
    mode: RedTeamMode
