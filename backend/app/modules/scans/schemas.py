"""Pydantic v2 contracts for anonymous farmer scan submission and offline sync."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.advisory.schemas import AdvisoryVerdict
from app.modules.kinetics.schemas import FeedType, InterventionType, KineticsResult


class VisionSummaryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["OK", "ABSTAIN"]
    quality_passed: bool
    rejection_reason: Literal["BLUR", "UNDEREXPOSED", "OVEREXPOSED"] | None = None
    damaged_kernel_pct: float = Field(ge=0.0, le=100.0)
    model_version: str = Field(min_length=1, max_length=64)


class ScanCreateRequest(BaseModel):
    # Forbid unknown fields so farmer PII (phone, name, NID, raw GPS) is rejected at ingress.
    model_config = ConfigDict(extra="forbid")

    client_scan_uuid: UUID
    device_client_id: UUID
    union_id: str = Field(min_length=1, max_length=64)
    feed_type: FeedType
    vision_summary: VisionSummaryInput
    days_stored: int = Field(ge=0, le=365)
    intervention: InterventionType = "none"
    share_photo_opt_in: bool = False
    photo_b64: str | None = None


class ScanResponse(BaseModel):
    client_scan_uuid: UUID
    union_id: str
    kinetics: KineticsResult
    advisory: AdvisoryVerdict
    photo_retained: bool
    synced_at_utc: datetime


class BatchSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ScanCreateRequest] = Field(min_length=1, max_length=50)


class BatchSyncResponse(BaseModel):
    processed_count: int = Field(ge=0)
    results: list[ScanResponse]
