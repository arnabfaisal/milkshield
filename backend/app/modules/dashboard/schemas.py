"""Pydantic v2 contracts for village-level processor dashboard (zero smallholder PII)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.advisory.schemas import AdvisoryTier, ScriptId
from app.modules.kinetics.schemas import AssayType


class VillageRiskSummary(BaseModel):
    union_id: str
    name_en: str
    district: str
    latitude: float
    longitude: float
    smallholder_count: int = Field(ge=0)
    mean_damage_pct: float = Field(ge=0.0, le=100.0)
    mean_rh_pct: float = Field(ge=0.0, le=100.0)
    mean_temp_c: float
    projected_afm1_ng_l: float = Field(ge=0.0)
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
    assay_type: AssayType
    measured_afm1_ng_l: float = Field(ge=0.0, le=5000.0)


class LabCalibrationRecord(BaseModel):
    record_id: UUID
    union_id: str
    org_id: UUID | None = None
    recorded_by: UUID
    assay_type: AssayType
    measured_afm1_ng_l: float = Field(ge=0.0, le=5000.0)
    recorded_at_utc: datetime


class LabRecordsResponse(BaseModel):
    records: list[LabCalibrationRecord]


class AlertDispatchRequest(BaseModel):
    union_ids: list[str] = Field(min_length=1, max_length=50)
    script_id: ScriptId


class AlertDispatchEntry(BaseModel):
    dispatch_id: UUID
    union_id: str
    script_id: ScriptId
    recipients_count: int = Field(ge=0)
    dispatched_at_utc: datetime


class AlertDispatchResponse(BaseModel):
    total_recipients: int = Field(ge=0)
    dispatches: list[AlertDispatchEntry]
