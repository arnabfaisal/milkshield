"""Physics-informed Aspergillus flavus growth & bovine hepatic AFM1 carry-over engine.

Integrates WeatherService hourly temperature and relative-humidity series using
NumPy/SciPy (trapezoidal integration of cardinal-temperature & water-activity
proliferation rates), logistic AFB1 accumulation, bovine hepatic carry-over bounds,
What-If intervention deltas (sun-drying / hermetic PICS), and fail-safe abstention.
"""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import trapezoid

from app.modules.kinetics.constants import (
    A_FLAVUS_MAX_SPECIFIC_GROWTH_PER_HOUR,
    A_FLAVUS_MIN_AW,
    A_FLAVUS_T_MAX_C,
    A_FLAVUS_T_MIN_C,
    A_FLAVUS_T_OPT_C,
    A_FLAVUS_T_PLATEAU_MAX_C,
    AFB1_CARRYING_CAPACITY_UG_KG,
    ASSAY_RELIABILITY_WEIGHTS,
    AW_BAG_RESPIRATION_OFFSET,
    AW_EFFECTIVE_CEILING,
    AW_RESPONSE_EXPONENT,
    BASE_INITIAL_AFB1_UG_KG,
    CALIBRATION_FACTOR_MAX,
    CALIBRATION_FACTOR_MIN,
    COUNTDOWN_MAX_DAYS,
    COUNTDOWN_MIN_DAYS,
    DAIRY_COW_CONCENTRATE_DMI_KG_DAY,
    DAIRY_COW_MILK_YIELD_L_DAY,
    DAMAGE_INITIAL_AFB1_COEFF,
    DAMAGE_RATE_BASE_FACTOR,
    DAMAGE_RATE_SLOPE_PER_PCT,
    EU_AFM1_LIMIT_NG_L,
    EXP_GROWTH_CLAMP,
    FATTAH_HABIB_2026_DEFAULT_BASELINE_AFM1_NG_L,
    FEED_SUBSTRATE_SUSCEPTIBILITY,
    HEPATIC_CARRYOVER_MAX_PCT,
    HEPATIC_CARRYOVER_MIN_PCT,
    HEPATIC_CARRYOVER_NOMINAL_PCT,
    HIGH_RISK_AFM1_THRESHOLD_NG_L,
    HOURS_PER_DAY,
    INTERVENTION_DAILY_GROWTH_DAMPING,
    INTERVENTION_MULTIPLIERS,
    MIN_POSITIVE_GROWTH_RATE,
    PERCENT_SCALE,
    RH_PERCENT_SCALE,
    RISK_SCORE_EU_ANCHOR,
    RISK_SCORE_HIGH_RISK_ANCHOR,
    RISK_SCORE_MAX,
    RISK_SCORE_MIN,
    RISK_SCORE_SATURATION_SCALE_NG_L,
    TRAJECTORY_HORIZON_DAYS,
    UG_PER_L_TO_NG_PER_L,
    UNION_BASELINE_AFM1_NG_L,
)
from app.modules.kinetics.schemas import (
    AssayType,
    CalibrationFactor,
    CarryoverRange,
    DailyProjection,
    FeedType,
    InterventionDelta,
    InterventionType,
    KineticsInput,
    KineticsResult,
)
from app.modules.weather.schemas import UnionWeatherSeries


def compute_thermal_suitability(temp_c: NDArray[np.float64]) -> NDArray[np.float64]:
    """Evaluate A. flavus cardinal thermal growth suitability in [0.0, 1.0].

    Uses Rosso et al. (1993) CTMI on (T_min, T_opt), maintains optimal activity across
    the tropical monsoon plateau [T_opt, T_plateau_max], and applies quadratic heat
    inhibition on (T_plateau_max, T_max).
    """
    suitability = np.zeros_like(temp_c, dtype=np.float64)

    ramp_mask = (temp_c > A_FLAVUS_T_MIN_C) & (temp_c < A_FLAVUS_T_OPT_C)
    if np.any(ramp_mask):
        t_ramp = temp_c[ramp_mask]
        opt_span = A_FLAVUS_T_OPT_C - A_FLAVUS_T_MIN_C
        numerator = (t_ramp - A_FLAVUS_T_MAX_C) * np.square(t_ramp - A_FLAVUS_T_MIN_C)
        denominator = opt_span * (
            opt_span * (t_ramp - A_FLAVUS_T_OPT_C)
            - (A_FLAVUS_T_OPT_C - A_FLAVUS_T_MAX_C)
            * (A_FLAVUS_T_OPT_C + A_FLAVUS_T_MIN_C - 2.0 * t_ramp)
        )
        suitability[ramp_mask] = numerator / denominator

    plateau_mask = (temp_c >= A_FLAVUS_T_OPT_C) & (temp_c <= A_FLAVUS_T_PLATEAU_MAX_C)
    suitability[plateau_mask] = 1.0

    decline_mask = (temp_c > A_FLAVUS_T_PLATEAU_MAX_C) & (temp_c < A_FLAVUS_T_MAX_C)
    if np.any(decline_mask):
        heat_span = A_FLAVUS_T_MAX_C - A_FLAVUS_T_PLATEAU_MAX_C
        suitability[decline_mask] = np.square((A_FLAVUS_T_MAX_C - temp_c[decline_mask]) / heat_span)

    return np.clip(suitability, 0.0, 1.0)


def compute_water_activity_suitability(rh_pct: NDArray[np.float64]) -> NDArray[np.float64]:
    """Evaluate moisture/water-activity proliferation factor in [0.0, 1.0].

    Converts ambient RH (%) to effective grain-bag microclimate water activity
    and activates proliferation strictly above A_FLAVUS_MIN_AW (0.78).
    """
    aw_effective = np.clip(
        rh_pct / RH_PERCENT_SCALE + AW_BAG_RESPIRATION_OFFSET,
        0.0,
        AW_EFFECTIVE_CEILING,
    )
    suitability = np.zeros_like(aw_effective, dtype=np.float64)
    active_mask = aw_effective > A_FLAVUS_MIN_AW
    if np.any(active_mask):
        aw_span = AW_EFFECTIVE_CEILING - A_FLAVUS_MIN_AW
        normalized = (aw_effective[active_mask] - A_FLAVUS_MIN_AW) / aw_span
        suitability[active_mask] = np.power(normalized, AW_RESPONSE_EXPONENT)
    return np.clip(suitability, 0.0, 1.0)


def compute_hourly_growth_rates(
    temps_c: NDArray[np.float64],
    rhs_pct: NDArray[np.float64],
    damaged_kernel_pct: float,
    feed_type: FeedType,
) -> NDArray[np.float64]:
    """Compute hourly A. flavus specific proliferation rates (h^-1)."""
    thermal = compute_thermal_suitability(temps_c)
    moisture = compute_water_activity_suitability(rhs_pct)
    damage_factor = DAMAGE_RATE_BASE_FACTOR + DAMAGE_RATE_SLOPE_PER_PCT * damaged_kernel_pct
    feed_factor = FEED_SUBSTRATE_SUSCEPTIBILITY[feed_type]
    return A_FLAVUS_MAX_SPECIFIC_GROWTH_PER_HOUR * thermal * moisture * damage_factor * feed_factor


def integrate_proliferation(hourly_rates: NDArray[np.float64]) -> float:
    """Integrate hourly proliferation rates over time via SciPy trapezoidal rule."""
    n_hours = int(hourly_rates.size)
    if n_hours == 0:
        return 0.0
    if n_hours == 1:
        return float(hourly_rates[0])
    return float(trapezoid(hourly_rates, dx=1.0))


def compute_logistic_afb1(initial_afb1_ug_kg: float, proliferation_integral: float) -> float:
    """Analytical Baranyi/logistic AFB1 concentration (µg/kg) for cumulative integral G."""
    clamped_g = min(max(proliferation_integral, 0.0), EXP_GROWTH_CLAMP)
    exp_g = math.exp(clamped_g)
    numerator = AFB1_CARRYING_CAPACITY_UG_KG * initial_afb1_ug_kg * exp_g
    denominator = AFB1_CARRYING_CAPACITY_UG_KG + initial_afb1_ug_kg * (exp_g - 1.0)
    return numerator / denominator


def _carryover_conversion_factor(carryover_pct: float) -> float:
    """Convert feed AFB1 (µg/kg) -> milk AFM1 (ng/L) per bovine ration stoichiometry."""
    return (
        (DAIRY_COW_CONCENTRATE_DMI_KG_DAY / DAIRY_COW_MILK_YIELD_L_DAY)
        * (carryover_pct / PERCENT_SCALE)
        * UG_PER_L_TO_NG_PER_L
    )


def afb1_to_afm1_ng_l(
    feed_afb1_ug_kg: float,
    carryover_pct: float = HEPATIC_CARRYOVER_NOMINAL_PCT,
) -> float:
    """Project milk AFM1 (ng/L) from feed AFB1 (µg/kg) via hepatic hydroxylation."""
    return feed_afb1_ug_kg * _carryover_conversion_factor(carryover_pct)


def compute_risk_score(projected_afm1_ng_l: float) -> float:
    """Map projected milk AFM1 (ng/L) monotonically onto a 0-100 risk score.

    Anchored at: 0 ng/L -> 0, EU 50 ng/L ceiling -> 50, high-risk 85 ng/L -> 75,
    smoothly approaching 100 asymptotically above 85 ng/L.
    """
    afm1 = max(0.0, projected_afm1_ng_l)
    if afm1 <= EU_AFM1_LIMIT_NG_L:
        score = RISK_SCORE_EU_ANCHOR * (afm1 / EU_AFM1_LIMIT_NG_L)
    elif afm1 <= HIGH_RISK_AFM1_THRESHOLD_NG_L:
        band_span = HIGH_RISK_AFM1_THRESHOLD_NG_L - EU_AFM1_LIMIT_NG_L
        score_span = RISK_SCORE_HIGH_RISK_ANCHOR - RISK_SCORE_EU_ANCHOR
        score = RISK_SCORE_EU_ANCHOR + score_span * ((afm1 - EU_AFM1_LIMIT_NG_L) / band_span)
    else:
        excess = afm1 - HIGH_RISK_AFM1_THRESHOLD_NG_L
        tail_span = RISK_SCORE_MAX - RISK_SCORE_HIGH_RISK_ANCHOR
        score = RISK_SCORE_HIGH_RISK_ANCHOR + tail_span * (
            1.0 - math.exp(-excess / RISK_SCORE_SATURATION_SCALE_NG_L)
        )
    return round(min(RISK_SCORE_MAX, max(RISK_SCORE_MIN, score)), 1)


def compute_days_to_high_risk(
    *,
    current_afm1_ng_l: float,
    unscaled_current_afb1_ug_kg: float,
    forecast_daily_growth_rate: float,
    intervention: InterventionType,
    calibration_factor: float,
) -> int:
    """Solve days until projected milk AFM1 reaches HIGH_RISK_AFM1_THRESHOLD_NG_L."""
    if current_afm1_ng_l >= HIGH_RISK_AFM1_THRESHOLD_NG_L:
        return COUNTDOWN_MIN_DAYS

    effective_daily_rate = (
        forecast_daily_growth_rate * INTERVENTION_DAILY_GROWTH_DAMPING[intervention]
    )
    if effective_daily_rate <= MIN_POSITIVE_GROWTH_RATE:
        return COUNTDOWN_MAX_DAYS

    conversion = _carryover_conversion_factor(HEPATIC_CARRYOVER_NOMINAL_PCT)
    intervention_mult = INTERVENTION_MULTIPLIERS[intervention]
    target_unscaled_afb1 = HIGH_RISK_AFM1_THRESHOLD_NG_L / (
        conversion * calibration_factor * intervention_mult
    )

    if (
        target_unscaled_afb1 >= AFB1_CARRYING_CAPACITY_UG_KG
        or unscaled_current_afb1_ug_kg >= AFB1_CARRYING_CAPACITY_UG_KG
    ):
        return COUNTDOWN_MAX_DAYS

    if unscaled_current_afb1_ug_kg >= target_unscaled_afb1:
        return COUNTDOWN_MIN_DAYS

    ratio = (
        target_unscaled_afb1 * (AFB1_CARRYING_CAPACITY_UG_KG - unscaled_current_afb1_ug_kg)
    ) / (
        unscaled_current_afb1_ug_kg * (AFB1_CARRYING_CAPACITY_UG_KG - target_unscaled_afb1)
    )
    days_exact = math.log(ratio) / effective_daily_rate
    return max(1, min(COUNTDOWN_MAX_DAYS, math.ceil(days_exact)))


def _abstain_result(reason: str) -> KineticsResult:
    """Build fail-safe ABSTAIN KineticsResult with null projections."""
    return KineticsResult(
        status="ABSTAIN",
        abstention_reason=reason,
        risk_score=None,
        estimated_feed_afb1_ug_kg=None,
        projected_milk_afm1_ng_l=None,
        eu_limit_exceedance_ratio=None,
        carryover_range_ng_l=None,
        cumulative_proliferation_index=None,
        days_to_high_risk=None,
        trajectory_7d=[],
        intervention_deltas=None,
        eu_limit_ng_l=EU_AFM1_LIMIT_NG_L,
    )


def _tile_to_length(values: NDArray[np.float64], target_len: int) -> NDArray[np.float64]:
    """Repeat a diurnal climate pattern cleanly to match target_len hours."""
    if target_len <= 0:
        return np.empty(0, dtype=np.float64)
    if values.size >= target_len:
        return values[-target_len:]
    repeats = math.ceil(target_len / values.size)
    return np.tile(values, repeats)[:target_len]


def _extract_climate_arrays(
    inp: KineticsInput,
    weather: UnionWeatherSeries,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Extract historical (days_stored * 24h) and 7-day forecast (168h) climate arrays."""
    forecast_hours = TRAJECTORY_HORIZON_DAYS * HOURS_PER_DAY
    if weather.hourly_series:
        all_temps = np.array([pt.temp_c for pt in weather.hourly_series], dtype=np.float64)
        all_rhs = np.array(
            [pt.relative_humidity_pct for pt in weather.hourly_series],
            dtype=np.float64,
        )
        if all_temps.size > forecast_hours:
            hist_source_temps = all_temps[:-forecast_hours]
            hist_source_rhs = all_rhs[:-forecast_hours]
            fcst_source_temps = all_temps[-forecast_hours:]
            fcst_source_rhs = all_rhs[-forecast_hours:]
        else:
            hist_source_temps = all_temps
            hist_source_rhs = all_rhs
            fcst_source_temps = all_temps
            fcst_source_rhs = all_rhs
    else:
        assert weather.mean_temp_c is not None and weather.mean_rh_pct is not None
        hist_source_temps = np.full(HOURS_PER_DAY, weather.mean_temp_c, dtype=np.float64)
        hist_source_rhs = np.full(HOURS_PER_DAY, weather.mean_rh_pct, dtype=np.float64)
        fcst_source_temps = hist_source_temps
        fcst_source_rhs = hist_source_rhs

    if inp.override_temp_c is not None:
        hist_source_temps = np.full_like(hist_source_temps, inp.override_temp_c)
        fcst_source_temps = np.full_like(fcst_source_temps, inp.override_temp_c)
    if inp.override_rh_pct is not None:
        hist_source_rhs = np.full_like(hist_source_rhs, inp.override_rh_pct)
        fcst_source_rhs = np.full_like(fcst_source_rhs, inp.override_rh_pct)

    hist_hours = inp.days_stored * HOURS_PER_DAY
    hist_temps = _tile_to_length(hist_source_temps, hist_hours)
    hist_rhs = _tile_to_length(hist_source_rhs, hist_hours)
    fcst_temps = _tile_to_length(fcst_source_temps, forecast_hours)
    fcst_rhs = _tile_to_length(fcst_source_rhs, forecast_hours)
    return hist_temps, hist_rhs, fcst_temps, fcst_rhs


class KineticsService:
    """Physics-informed A. flavus fungal proliferation & bovine AFM1 carry-over service."""

    def simulate_risk(self, inp: KineticsInput, weather: UnionWeatherSeries) -> KineticsResult:
        # Fail-safe gate 1: degraded or abstained vision quality never produces a risk score
        if (
            inp.vision_status == "ABSTAIN"
            or not inp.vision_quality_passed
            or inp.vision_rejection_reason is not None
        ):
            return _abstain_result(inp.vision_rejection_reason or "vision_quality_failed")

        # Fail-safe gate 2: incomplete weather series never defaults to Green
        has_weather_values = bool(weather.hourly_series) or (
            weather.mean_temp_c is not None and weather.mean_rh_pct is not None
        )
        if weather.status == "incomplete_weather" or not has_weather_values:
            return _abstain_result("incomplete_weather")

        hist_temps, hist_rhs, fcst_temps, fcst_rhs = _extract_climate_arrays(inp, weather)

        initial_afb1 = (
            BASE_INITIAL_AFB1_UG_KG + DAMAGE_INITIAL_AFB1_COEFF * inp.damaged_kernel_pct
        ) * FEED_SUBSTRATE_SUSCEPTIBILITY[inp.feed_type]

        hist_rates = compute_hourly_growth_rates(
            hist_temps,
            hist_rhs,
            inp.damaged_kernel_pct,
            inp.feed_type,
        )
        g_hist = integrate_proliferation(hist_rates)

        fcst_rates = compute_hourly_growth_rates(
            fcst_temps,
            fcst_rhs,
            inp.damaged_kernel_pct,
            inp.feed_type,
        )
        forecast_daily_growth = (
            integrate_proliferation(fcst_rates) / float(TRAJECTORY_HORIZON_DAYS)
        )

        # Cumulative forecast integrals for day_offset = 0..7
        forecast_day_integrals: list[float] = [0.0]
        for day in range(1, TRAJECTORY_HORIZON_DAYS + 1):
            slice_end = day * HOURS_PER_DAY
            forecast_day_integrals.append(integrate_proliferation(fcst_rates[:slice_end]))

        def _project_for_intervention(
            intervention: InterventionType,
        ) -> tuple[list[float], float]:
            damping = INTERVENTION_DAILY_GROWTH_DAMPING[intervention]
            mult = INTERVENTION_MULTIPLIERS[intervention]
            daily_afm1: list[float] = []
            day0_afb1 = 0.0
            for day_idx, g_fcst in enumerate(forecast_day_integrals):
                unscaled_afb1 = compute_logistic_afb1(initial_afb1, g_hist + g_fcst * damping)
                calibrated_afb1 = unscaled_afb1 * inp.calibration_factor * mult
                if day_idx == 0:
                    day0_afb1 = calibrated_afb1
                daily_afm1.append(afb1_to_afm1_ng_l(calibrated_afb1))
            return daily_afm1, day0_afb1

        baseline_curve, _ = _project_for_intervention("none")
        active_curve, active_day0_afb1 = _project_for_intervention(inp.intervention)
        unscaled_day0_afb1 = compute_logistic_afb1(initial_afb1, g_hist)

        projected_afm1 = round(active_curve[0], 1)
        estimated_afb1 = round(active_day0_afb1, 2)
        risk_score = compute_risk_score(projected_afm1)

        days_to_high_risk = compute_days_to_high_risk(
            current_afm1_ng_l=projected_afm1,
            unscaled_current_afb1_ug_kg=unscaled_day0_afb1,
            forecast_daily_growth_rate=forecast_daily_growth,
            intervention=inp.intervention,
            calibration_factor=inp.calibration_factor,
        )

        trajectory_7d = [
            DailyProjection(
                day_offset=day,
                baseline_afm1_ng_l=round(baseline_curve[day], 1),
                intervened_afm1_ng_l=round(active_curve[day], 1),
            )
            for day in range(TRAJECTORY_HORIZON_DAYS + 1)
        ]

        baseline_day0_afm1 = round(baseline_curve[0], 1)
        baseline_day7_afm1 = round(baseline_curve[-1], 1)
        baseline_risk_score = compute_risk_score(baseline_day0_afm1)

        deltas: dict[Literal["sundry", "pics"], InterventionDelta] = {}
        for option in ("sundry", "pics"):
            opt_curve, _ = _project_for_intervention(option)
            opt_day0 = round(opt_curve[0], 1)
            opt_day7 = round(opt_curve[-1], 1)
            opt_score = compute_risk_score(opt_day0)
            opt_countdown = compute_days_to_high_risk(
                current_afm1_ng_l=opt_day0,
                unscaled_current_afb1_ug_kg=unscaled_day0_afb1,
                forecast_daily_growth_rate=forecast_daily_growth,
                intervention=option,
                calibration_factor=inp.calibration_factor,
            )
            reduction_pct = (
                round(((baseline_day0_afm1 - opt_day0) / baseline_day0_afm1) * PERCENT_SCALE, 1)
                if baseline_day0_afm1 > 0.0
                else 0.0
            )
            deltas[option] = InterventionDelta(
                intervention=option,
                projected_afm1_ng_l=opt_day0,
                afm1_reduction_ng_l=round(max(0.0, baseline_day0_afm1 - opt_day0), 1),
                afm1_reduction_pct=min(PERCENT_SCALE, max(0.0, reduction_pct)),
                day7_afm1_ng_l=opt_day7,
                day7_reduction_ng_l=round(max(0.0, baseline_day7_afm1 - opt_day7), 1),
                risk_score=opt_score,
                risk_score_delta=round(max(0.0, baseline_risk_score - opt_score), 1),
                days_to_high_risk=opt_countdown,
            )

        carryover_range = CarryoverRange(
            min_afm1_ng_l=round(
                afb1_to_afm1_ng_l(active_day0_afb1, HEPATIC_CARRYOVER_MIN_PCT), 1
            ),
            nominal_afm1_ng_l=projected_afm1,
            max_afm1_ng_l=round(
                afb1_to_afm1_ng_l(active_day0_afb1, HEPATIC_CARRYOVER_MAX_PCT), 1
            ),
        )

        return KineticsResult(
            status="OK",
            abstention_reason=None,
            risk_score=risk_score,
            estimated_feed_afb1_ug_kg=estimated_afb1,
            projected_milk_afm1_ng_l=projected_afm1,
            eu_limit_exceedance_ratio=round(projected_afm1 / EU_AFM1_LIMIT_NG_L, 2),
            carryover_range_ng_l=carryover_range,
            cumulative_proliferation_index=round(g_hist, 4),
            days_to_high_risk=days_to_high_risk,
            trajectory_7d=trajectory_7d,
            intervention_deltas=deltas,
            eu_limit_ng_l=EU_AFM1_LIMIT_NG_L,
        )

    def apply_lab_calibration(
        self,
        union_id: str,
        measured_afm1_ng_l: float,
        assay_type: AssayType,
    ) -> CalibrationFactor:
        """Compute Bayesian-shrunk empirical calibration multiplier from lab assay."""
        baseline = UNION_BASELINE_AFM1_NG_L.get(
            union_id,
            FATTAH_HABIB_2026_DEFAULT_BASELINE_AFM1_NG_L,
        )
        raw_ratio = measured_afm1_ng_l / max(baseline, 1.0)
        weight = ASSAY_RELIABILITY_WEIGHTS[assay_type]
        shrunk_factor = 1.0 + weight * (raw_ratio - 1.0)
        clamped = max(CALIBRATION_FACTOR_MIN, min(CALIBRATION_FACTOR_MAX, round(shrunk_factor, 3)))
        return CalibrationFactor(
            union_id=union_id,
            assay_type=assay_type,
            measured_afm1_ng_l=measured_afm1_ng_l,
            calibration_factor=clamped,
        )


def get_kinetics_service() -> KineticsService:
    """Dependency returning the active physics-informed KineticsService."""
    return KineticsService()
