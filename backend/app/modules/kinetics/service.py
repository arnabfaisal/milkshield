"""Kinetics service interface and Phase 1 deterministic mock adapter."""

from __future__ import annotations

from app.modules.kinetics.constants import (
    A_FLAVUS_RH_THRESHOLD_PCT,
    A_FLAVUS_T_MIN_C,
    EU_AFM1_LIMIT_NG_L,
    HIGH_RISK_AFM1_THRESHOLD_NG_L,
    INTERVENTION_MULTIPLIERS,
)
from app.modules.kinetics.schemas import (
    AssayType,
    CalibrationFactor,
    DailyProjection,
    KineticsInput,
    KineticsResult,
)
from app.modules.weather.schemas import UnionWeatherSeries


class MockKineticsService:
    """Deterministic Phase 1 kinetics adapter matching Sirajganj/Savar/Bogura presets.

    TODO(phase-2): Replace with full SciPy/NumPy hourly temperature-aw integration and ELISA Bayesian offset.
    """

    def simulate_risk(self, inp: KineticsInput, weather: UnionWeatherSeries) -> KineticsResult:
        if weather.status == "incomplete_weather" or weather.mean_temp_c is None or weather.mean_rh_pct is None:
            return KineticsResult(
                status="ABSTAIN",
                abstention_reason="incomplete_weather",
                estimated_feed_afb1_ug_kg=None,
                projected_milk_afm1_ng_l=None,
                days_to_high_risk=None,
                trajectory_7d=[],
                eu_limit_ng_l=EU_AFM1_LIMIT_NG_L,
            )

        temp_c = inp.override_temp_c if inp.override_temp_c is not None else weather.mean_temp_c
        rh_pct = inp.override_rh_pct if inp.override_rh_pct is not None else weather.mean_rh_pct

        # Monotonic phase-1 deterministic estimator bounded cleanly to presets
        temp_factor = max(0.15, (temp_c - A_FLAVUS_T_MIN_C) / 22.5)
        rh_factor = max(0.20, 1.0 + max(0.0, rh_pct - A_FLAVUS_RH_THRESHOLD_PCT) * 0.08)
        damage_factor = 0.2 + (inp.damaged_kernel_pct / 15.0)
        storage_factor = 0.5 + (inp.days_stored / 21.0)
        feed_mult = 1.1 if inp.feed_type == "oilcake" else 1.0

        baseline_afm1 = round(
            18.0 * temp_factor * rh_factor * damage_factor * storage_factor * feed_mult * inp.calibration_factor,
            1,
        )
        intervention_mult = INTERVENTION_MULTIPLIERS[inp.intervention]
        projected_afm1 = round(baseline_afm1 * intervention_mult, 1)
        estimated_afb1 = round(projected_afm1 * 0.2, 2)

        if projected_afm1 >= HIGH_RISK_AFM1_THRESHOLD_NG_L:
            days_to_high_risk = max(1, round(4 * (HIGH_RISK_AFM1_THRESHOLD_NG_L / max(projected_afm1, 1.0)) + 1.5))
        elif projected_afm1 >= EU_AFM1_LIMIT_NG_L:
            days_to_high_risk = max(5, round(12 - (projected_afm1 - EU_AFM1_LIMIT_NG_L) * 0.1))
        else:
            days_to_high_risk = max(14, round(28 - projected_afm1 * 0.3))

        trajectory = [
            DailyProjection(
                day_offset=day,
                baseline_afm1_ng_l=round(baseline_afm1 * (1.0 + 0.06 * day), 1),
                intervened_afm1_ng_l=round(projected_afm1 * (1.0 + 0.04 * day), 1),
            )
            for day in range(8)
        ]

        return KineticsResult(
            status="OK",
            abstention_reason=None,
            estimated_feed_afb1_ug_kg=estimated_afb1,
            projected_milk_afm1_ng_l=projected_afm1,
            days_to_high_risk=days_to_high_risk,
            trajectory_7d=trajectory,
            eu_limit_ng_l=EU_AFM1_LIMIT_NG_L,
        )

    def apply_lab_calibration(
        self,
        union_id: str,
        measured_afm1_ng_l: float,
        assay_type: AssayType,
    ) -> CalibrationFactor:
        baseline = 136.0 if union_id == "shahjadpur" else 62.0
        factor = max(0.25, min(3.0, round(measured_afm1_ng_l / max(baseline, 1.0), 3)))
        return CalibrationFactor(
            union_id=union_id,
            assay_type=assay_type,
            measured_afm1_ng_l=measured_afm1_ng_l,
            calibration_factor=factor,
        )


def get_kinetics_service() -> MockKineticsService:
    """Dependency returning the active KineticsService."""
    return MockKineticsService()
