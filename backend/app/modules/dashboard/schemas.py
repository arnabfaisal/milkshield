"""Pydantic v2 contracts for village-level processor dashboard (zero smallholder PII)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.advisory.schemas import AdvisoryTier, ScriptId
from app.modules.kinetics.schemas import AssayType


class VillageRiskSummary(BaseModel):
    """Privacy-preserving union-level risk summary for Leaflet map & testing queue."""

    union_id: str
    name_en: str
    district: str
    latitude: float
    longitude: float
    smallholder_count: int = Field(ge=0)
    scan_count: int = Field(default=0, ge=0)
    mean_damage_pct: float = Field(ge=0.0, le=100.0)
    mean_rh_pct: float = Field(ge=0.0, le=100.0)
    mean_temp_c: float
    projected_afm1_ng_l: float = Field(ge=0.0)
    calibration_factor: float = Field(default=1.0, gt=0.0)
    risk_tier: AdvisoryTier
    recommended_action: str
    last_lab_note: str


class DashboardKpis(BaseModel):
    active_villages: int = Field(ge=0)
    high_risk_hubs: int = Field(ge=0)
    peak_projected_afm1_ng_l: float = Field(ge=0.0)
    testing_efficiency_multiplier: float = Field(ge=1.0)


class DashboardOverviewResponse(BaseModel):
    kpis: DashboardKpis
    villages: list[VillageRiskSummary]
    generated_at_utc: datetime


class LabResultCreate(BaseModel):
    """Recalculate from a stored lab record, or use the legacy one-call assay body."""

    model_config = ConfigDict(extra="forbid")

    record_id: UUID | None = None
    assay_type: AssayType | None = None
    measured_afm1_ng_l: float | None = Field(default=None, ge=0.0, le=5000.0)
    notes: str | None = Field(default=None, max_length=280)

    @model_validator(mode="after")
    def validate_recalibration_mode(self) -> LabResultCreate:
        if self.record_id is not None:
            if (
                self.assay_type is not None
                or self.measured_afm1_ng_l is not None
                or self.notes is not None
            ):
                raise ValueError(
                    "record_id mode cannot be combined with assay values or notes"
                )
        elif self.assay_type is None or self.measured_afm1_ng_l is None:
            raise ValueError(
                "Provide record_id or both assay_type and measured_afm1_ng_l"
            )
        return self


class LabRecordCreate(BaseModel):
    """Payload for POST /api/v1/dashboard/lab-records lab ELISA/Strip/HPLC ingestion."""

    model_config = ConfigDict(extra="forbid")

    union_id: str = Field(min_length=1, max_length=64)
    assay_type: AssayType
    measured_afm1_ng_l: float = Field(ge=0.0, le=5000.0)
    notes: str | None = Field(default=None, max_length=280)


class LabCalibrationRecord(BaseModel):
    record_id: UUID
    union_id: str
    org_id: UUID | None = None
    recorded_by: UUID
    assay_type: AssayType
    measured_afm1_ng_l: float = Field(ge=0.0, le=5000.0)
    calibration_factor: float = Field(default=1.0, gt=0.0)
    notes: str | None = None
    recorded_at_utc: datetime


class LabRecordsResponse(BaseModel):
    records: list[LabCalibrationRecord]


class AlertDispatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    union_ids: list[str] = Field(min_length=1, max_length=50)
    script_id: ScriptId


class AlertDispatchEntry(BaseModel):
    dispatch_id: UUID
    union_id: str
    org_id: UUID | None = None
    dispatched_by: UUID | None = None
    script_id: ScriptId
    recipients_count: int = Field(ge=0)
    bangla_text: str = ""
    audio_asset_path: str = ""
    delivery_provider: str = "deterministic-gateway"
    provider_request_id: str = ""
    delivery_status: str = "queued"
    delivery_attempts: int = Field(default=1, ge=0)
    dispatched_at_utc: datetime


class AlertDispatchResponse(BaseModel):
    total_recipients: int = Field(ge=0)
    dispatches: list[AlertDispatchEntry]


class AlertDispatchesResponse(BaseModel):
    dispatches: list[AlertDispatchEntry]


# ---------------------------------------------------------------------------
# Internal repository DTOs (strict boundary between service and repository)
# ---------------------------------------------------------------------------


class UnionMetadata(BaseModel):
    union_id: str
    name_en: str
    district: str
    smallholder_count: int = Field(ge=0)
    latitude: float
    longitude: float
    calibration_factor: float = Field(default=1.0, gt=0.0)


class UnionAggregateRow(BaseModel):
    """PostGIS GROUP BY union_id aggregation row (zero farmer PII or device IDs)."""

    union_id: str
    name_en: str
    district: str
    smallholder_count: int = Field(ge=0)
    latitude: float
    longitude: float
    union_calibration_factor: float = Field(default=1.0, gt=0.0)
    total_scan_count: int = Field(default=0, ge=0)
    valid_scan_count: int = Field(default=0, ge=0)
    avg_damage_pct: float | None = None
    avg_projected_afm1_ng_l: float | None = None
    cached_temp_c: float | None = None
    cached_rh_pct: float | None = None


class LabCalibrationPersistenceInput(BaseModel):
    union_id: str
    org_id: UUID | None = None
    recorded_by: UUID
    assay_type: AssayType
    measured_afm1_ng_l: float = Field(ge=0.0, le=5000.0)
    calibration_factor: float = Field(gt=0.0)
    notes: str | None = None
    recorded_at_utc: datetime


class AlertDispatchPersistenceInput(BaseModel):
    union_id: str
    org_id: UUID | None = None
    dispatched_by: UUID
    script_id: ScriptId
    recipients_count: int = Field(ge=0)
    dispatched_at_utc: datetime
