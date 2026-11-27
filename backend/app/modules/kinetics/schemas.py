"""Pydantic v2 contracts for MilkShield A. flavus kinetics & AFM1 carry-over."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.modules.kinetics.constants import EU_AFM1_LIMIT_NG_L

FeedType = Literal["maize", "oilcake", "mixed"]
InterventionType = Literal["none", "sundry", "pics"]
AssayType = Literal["ELISA", "Strip", "HPLC"]
VisionStatus = Literal["OK", "ABSTAIN"]
VisionRejectionReason = Literal["BLUR", "UNDEREXPOSED", "OVEREXPOSED"]


class KineticsInput(BaseModel):
    union_id: str = Field(min_length=1, max_length=64)
    feed_type: FeedType
    damaged_kernel_pct: float = Field(ge=0.0, le=100.0)
    days_stored: int = Field(ge=0, le=365)
    intervention: InterventionType = "none"
    calibration_factor: float = Field(default=1.0, gt=0.0, le=5.0)
    override_temp_c: float | None = Field(default=None, ge=0.0, le=55.0)
    override_rh_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    vision_status: VisionStatus = "OK"
    vision_quality_passed: bool = True
    vision_rejection_reason: VisionRejectionReason | None = None


class DailyProjection(BaseModel):
    day_offset: int = Field(ge=0, le=30)
    baseline_afm1_ng_l: float = Field(ge=0.0)
    intervened_afm1_ng_l: float = Field(ge=0.0)


class CarryoverRange(BaseModel):
    """Milk AFM1 carry-over bounds across the Britzi et al. (2013) 1.7%-2.5% range."""

    min_afm1_ng_l: float = Field(ge=0.0)
    nominal_afm1_ng_l: float = Field(ge=0.0)
    max_afm1_ng_l: float = Field(ge=0.0)


class InterventionDelta(BaseModel):
    """What-If mitigation impact relative to un-intervened baseline."""

    intervention: Literal["sundry", "pics"]
    projected_afm1_ng_l: float = Field(ge=0.0)
    afm1_reduction_ng_l: float = Field(ge=0.0)
    afm1_reduction_pct: float = Field(ge=0.0, le=100.0)
    day7_afm1_ng_l: float = Field(ge=0.0)
    day7_reduction_ng_l: float = Field(ge=0.0)
    risk_score: float = Field(ge=0.0, le=100.0)
    risk_score_delta: float = Field(ge=0.0)
    days_to_high_risk: int = Field(ge=0)


class KineticsResult(BaseModel):
    status: Literal["OK", "ABSTAIN"]
    abstention_reason: str | None = None
    risk_score: float | None = Field(default=None, ge=0.0, le=100.0)
    estimated_feed_afb1_ug_kg: float | None = None
    projected_milk_afm1_ng_l: float | None = None
    eu_limit_exceedance_ratio: float | None = Field(default=None, ge=0.0)
    carryover_range_ng_l: CarryoverRange | None = None
    cumulative_proliferation_index: float | None = Field(default=None, ge=0.0)
    days_to_high_risk: int | None = None
    trajectory_7d: list[DailyProjection] = Field(default_factory=list)
    intervention_deltas: dict[Literal["sundry", "pics"], InterventionDelta] | None = None
    eu_limit_ng_l: float = EU_AFM1_LIMIT_NG_L


class CalibrationFactor(BaseModel):
    union_id: str
    assay_type: AssayType
    measured_afm1_ng_l: float = Field(ge=0.0)
    calibration_factor: float = Field(gt=0.0)
