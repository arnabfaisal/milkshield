"""Pydantic v2 contracts for anonymous farmer scan submission, offline sync, and persistence."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.advisory.schemas import AdvisoryTier, AdvisoryVerdict, ScriptId
from app.modules.kinetics.schemas import FeedType, InterventionType, KineticsResult

VisionRejectionReason = Literal["BLUR", "UNDEREXPOSED", "OVEREXPOSED"]


class VisionSummaryInput(BaseModel):
    """Edge vision summary telemetry submitted by the Farmer PWA (extra fields forbidden)."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["OK", "ABSTAIN"]
    quality_passed: bool
    rejection_reason: VisionRejectionReason | None = None
    damaged_kernel_pct: float = Field(ge=0.0, le=100.0)
    model_version: str = Field(min_length=1, max_length=64)
    laplacian_variance: float | None = Field(default=None, ge=0.0, le=100000.0)
    mean_luminance: float | None = Field(default=None, ge=0.0, le=255.0)
    damaged_kernel_count: int | None = Field(default=None, ge=0, le=10000)
    total_kernel_count: int | None = Field(default=None, ge=0, le=10000)
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("model_version")
    @classmethod
    def validate_non_blank_model_version(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("model_version must not be blank")
        return stripped

    @model_validator(mode="after")
    def validate_kernel_counts(self) -> VisionSummaryInput:
        if (
            self.damaged_kernel_count is not None
            and self.total_kernel_count is not None
            and self.damaged_kernel_count > self.total_kernel_count
        ):
            raise ValueError("damaged_kernel_count cannot exceed total_kernel_count")
        return self


class ScanCreateRequest(BaseModel):
    """Anonymous farmer scan payload (forbids unknown fields so zero PII is accepted)."""

    model_config = ConfigDict(extra="forbid")

    client_scan_uuid: UUID
    device_client_id: UUID
    union_id: str = Field(min_length=1, max_length=64)
    feed_type: FeedType
    vision_summary: VisionSummaryInput
    days_stored: int = Field(ge=0, le=365)
    intervention: InterventionType = "none"
    share_photo_opt_in: bool = False
    photo_b64: str | None = Field(default=None, max_length=2_000_000)

    @field_validator("union_id")
    @classmethod
    def normalize_union_id(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("union_id must not be blank")
        return stripped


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


class ScanPersistenceRecord(BaseModel):
    """Typed boundary DTO passed from ScanService into ScanRepositoryProtocol."""

    model_config = ConfigDict(extra="forbid")

    client_scan_uuid: UUID
    device_client_id: UUID
    union_id: str = Field(min_length=1, max_length=64)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    risk_date: date
    feed_type: FeedType
    damaged_kernel_pct: float = Field(ge=0.0, le=100.0)
    days_stored: int = Field(ge=0, le=365)
    intervention: InterventionType
    vision_status: Literal["OK", "ABSTAIN"]
    quality_passed: bool
    rejection_reason: VisionRejectionReason | None = None
    laplacian_variance: float | None = Field(default=None, ge=0.0)
    mean_luminance: float | None = Field(default=None, ge=0.0, le=255.0)
    damaged_kernel_count: int | None = Field(default=None, ge=0)
    total_kernel_count: int | None = Field(default=None, ge=0)
    vision_confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    projected_afm1_ng_l: float | None = None
    risk_score: float | None = Field(default=None, ge=0.0, le=100.0)
    days_to_high_risk: int | None = Field(default=None, ge=0)
    risk_tier: AdvisoryTier
    advisory_script_id: ScriptId
    share_photo_opt_in: bool
    opt_in_photo_b64: str | None = None
    kinetics_snapshot: KineticsResult
    created_at_utc: datetime


class PersistedScanRecord(ScanPersistenceRecord):
    """Hydrated scan record returned by ScanRepositoryProtocol."""

    id: UUID
    photo_retained: bool
