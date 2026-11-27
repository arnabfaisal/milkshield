"""Pydantic v2 contracts for MilkShield A. flavus kinetics & AFM1 carry-over."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FeedType = Literal["maize", "oilcake", "mixed"]
InterventionType = Literal["none", "sundry", "pics"]
AssayType = Literal["ELISA", "Strip", "HPLC"]


class KineticsInput(BaseModel):
    union_id: str = Field(min_length=1, max_length=64)
    feed_type: FeedType
    damaged_kernel_pct: float = Field(ge=0.0, le=100.0)
    days_stored: int = Field(ge=0, le=365)
    intervention: InterventionType = "none"
    calibration_factor: float = Field(default=1.0, gt=0.0, le=5.0)
    override_temp_c: float | None = Field(default=None, ge=0.0, le=55.0)
    override_rh_pct: float | None = Field(default=None, ge=0.0, le=100.0)


class DailyProjection(BaseModel):
    day_offset: int = Field(ge=0, le=30)
    baseline_afm1_ng_l: float = Field(ge=0.0)
    intervened_afm1_ng_l: float = Field(ge=0.0)


class KineticsResult(BaseModel):
    status: Literal["OK", "ABSTAIN"]
    abstention_reason: str | None = None
    estimated_feed_afb1_ug_kg: float | None = None
    projected_milk_afm1_ng_l: float | None = None
    days_to_high_risk: int | None = None
    trajectory_7d: list[DailyProjection] = Field(default_factory=list)
    eu_limit_ng_l: float = 50.0


class CalibrationFactor(BaseModel):
    union_id: str
    assay_type: AssayType
    measured_afm1_ng_l: float = Field(ge=0.0)
    calibration_factor: float = Field(gt=0.0)
