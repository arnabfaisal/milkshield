"""Unit, property, safety, and FastAPI integration tests for backend/app/modules/kinetics."""

from __future__ import annotations

import itertools
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import numpy as np
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.advisory.service import AdvisoryService
from app.modules.kinetics import constants
from app.modules.kinetics.schemas import KineticsInput
from app.modules.kinetics.service import (
    KineticsService,
    compute_thermal_suitability,
    compute_water_activity_suitability,
)
from app.modules.scans.repository import InMemoryScanRepository
from app.modules.scans.service import ScanService, get_scan_service
from app.modules.weather.schemas import HourlyClimatePoint, UnionWeatherSeries
from app.modules.weather.service import get_weather_service


def _make_hourly_weather(
    union_id: str,
    *,
    base_temp_c: float,
    base_rh_pct: float,
    diurnal_temp_amp_c: float = 2.0,
    diurnal_rh_amp_pct: float = 3.0,
    lookback_days: int = 14,
    forecast_days: int = 7,
) -> UnionWeatherSeries:
    """Build deterministic zero-gap hourly climate series matching WeatherService output."""
    start_utc = datetime(2026, 7, 1, 0, 0, tzinfo=UTC)
    total_hours = (lookback_days + forecast_days) * 24
    cutoff_hours = lookback_days * 24
    points: list[HourlyClimatePoint] = []
    for hour_idx in range(total_hours):
        phase = 2.0 * math.pi * (hour_idx % 24) / 24.0
        temp = base_temp_c + diurnal_temp_amp_c * math.sin(phase)
        rh = min(100.0, max(0.0, base_rh_pct - diurnal_rh_amp_pct * math.sin(phase)))
        points.append(
            HourlyClimatePoint(
                timestamp_utc=start_utc + timedelta(hours=hour_idx),
                temp_c=round(temp, 2),
                relative_humidity_pct=round(rh, 2),
                source="era5" if hour_idx < cutoff_hours else "forecast",
            )
        )
    mean_t = round(sum(p.temp_c for p in points) / len(points), 2)
    mean_rh = round(sum(p.relative_humidity_pct for p in points) / len(points), 2)
    return UnionWeatherSeries(
        union_id=union_id,
        status="ok",
        fetched_at_utc=start_utc + timedelta(hours=cutoff_hours),
        mean_temp_c=mean_t,
        mean_rh_pct=mean_rh,
        hourly_series=points,
    )


def test_constants_centralized_with_scientific_citations() -> None:
    constants_path = Path(constants.__file__)
    text = constants_path.read_text(encoding="utf-8")

    assert constants.A_FLAVUS_T_MIN_C == 10.0
    assert constants.A_FLAVUS_T_OPT_C == 32.5
    assert constants.A_FLAVUS_T_MAX_C == 42.0
    assert constants.A_FLAVUS_MIN_AW == 0.78
    assert constants.A_FLAVUS_RH_THRESHOLD_PCT == 75.0
    assert constants.HEPATIC_CARRYOVER_MIN_PCT == 1.7
    assert constants.HEPATIC_CARRYOVER_NOMINAL_PCT == 2.0
    assert constants.HEPATIC_CARRYOVER_MAX_PCT == 2.5
    assert constants.EU_AFM1_LIMIT_NG_L == 50.0
    assert constants.FATTAH_HABIB_2026_EXCEEDANCE_PCT == 83.0

    for citation in ("Pitt & Miscamble", "Marin et al.", "Britzi et al.", "Fattah & Habib", "2023/915"):
        assert citation in text


def test_dry_season_vs_savar_vs_sirajganj_monsoon_fixtures() -> None:
    svc = KineticsService()

    # 1. Dry-season Bogura baseline: cool, dry, intact maize -> GREEN (< 50 ng/L)
    bogura_weather = _make_hourly_weather("sherpur", base_temp_c=24.0, base_rh_pct=54.0)
    bogura_res = svc.simulate_risk(
        KineticsInput(
            union_id="sherpur",
            feed_type="maize",
            damaged_kernel_pct=3.0,
            days_stored=4,
            intervention="none",
        ),
        bogura_weather,
    )
    assert bogura_res.status == "OK"
    assert bogura_res.projected_milk_afm1_ng_l is not None
    assert bogura_res.risk_score is not None
    assert bogura_res.days_to_high_risk is not None
    assert bogura_res.projected_milk_afm1_ng_l < constants.EU_AFM1_LIMIT_NG_L
    assert bogura_res.eu_limit_exceedance_ratio is not None
    assert bogura_res.eu_limit_exceedance_ratio < 1.0
    assert bogura_res.cumulative_proliferation_index == 0.0
    assert bogura_res.days_to_high_risk >= 20

    # 2. Savar moderate peri-urban oilcake: warm, threshold humidity -> AMBER (50-85 ng/L)
    savar_weather = _make_hourly_weather("savar", base_temp_c=29.0, base_rh_pct=76.5)
    savar_res = svc.simulate_risk(
        KineticsInput(
            union_id="savar",
            feed_type="oilcake",
            damaged_kernel_pct=14.0,
            days_stored=10,
            intervention="none",
        ),
        savar_weather,
    )
    assert savar_res.status == "OK"
    assert savar_res.projected_milk_afm1_ng_l is not None
    assert constants.EU_AFM1_LIMIT_NG_L <= savar_res.projected_milk_afm1_ng_l < constants.HIGH_RISK_AFM1_THRESHOLD_NG_L
    assert savar_res.days_to_high_risk is not None
    assert 1 <= savar_res.days_to_high_risk < bogura_res.days_to_high_risk

    # 3. Sirajganj monsoon peak: hot, 86% RH, high damage, 21 days -> RED (>= 85 ng/L)
    sirajganj_weather = _make_hourly_weather("shahjadpur", base_temp_c=32.0, base_rh_pct=86.0)
    sirajganj_res = svc.simulate_risk(
        KineticsInput(
            union_id="shahjadpur",
            feed_type="maize",
            damaged_kernel_pct=34.0,
            days_stored=21,
            intervention="none",
        ),
        sirajganj_weather,
    )
    assert sirajganj_res.status == "OK"
    assert sirajganj_res.projected_milk_afm1_ng_l is not None
    assert sirajganj_res.risk_score is not None
    assert sirajganj_res.days_to_high_risk is not None
    assert sirajganj_res.projected_milk_afm1_ng_l >= constants.HIGH_RISK_AFM1_THRESHOLD_NG_L
    assert sirajganj_res.eu_limit_exceedance_ratio is not None
    assert sirajganj_res.eu_limit_exceedance_ratio >= 2.0
    assert sirajganj_res.risk_score >= 75.0
    assert sirajganj_res.cumulative_proliferation_index is not None
    assert sirajganj_res.cumulative_proliferation_index > 1.0
    assert sirajganj_res.days_to_high_risk <= savar_res.days_to_high_risk

    # Cross-fixture strict risk ordering
    assert sirajganj_res.risk_score > savar_res.risk_score > bogura_res.risk_score  # type: ignore[operator]
    assert sirajganj_res.projected_milk_afm1_ng_l > savar_res.projected_milk_afm1_ng_l > bogura_res.projected_milk_afm1_ng_l


def test_monotonicity_across_monsoon_temp_rh_damage_and_storage() -> None:
    svc = KineticsService()

    # 1. Temperature sweep across monsoon band 25°C -> 37°C at fixed RH=85%, damage=15%
    temps = [25.0, 27.5, 30.0, 32.5, 34.5, 37.0]
    temp_results = [
        svc.simulate_risk(
            KineticsInput(
                union_id="shahjadpur",
                feed_type="maize",
                damaged_kernel_pct=15.0,
                days_stored=14,
            ),
            _make_hourly_weather(
                "shahjadpur",
                base_temp_c=t,
                base_rh_pct=85.0,
                diurnal_temp_amp_c=0.0,
                diurnal_rh_amp_pct=0.0,
            ),
        )
        for t in temps
    ]
    for earlier, later in itertools.pairwise(temp_results):
        assert later.projected_milk_afm1_ng_l >= earlier.projected_milk_afm1_ng_l  # type: ignore[operator]
        assert later.risk_score >= earlier.risk_score  # type: ignore[operator]
        assert later.days_to_high_risk <= earlier.days_to_high_risk  # type: ignore[operator]
    # Strictly higher at 32.5°C than 25.0°C
    assert temp_results[3].projected_milk_afm1_ng_l > temp_results[0].projected_milk_afm1_ng_l  # type: ignore[operator]

    # 2. Relative humidity sweep across >75% band (75% -> 99%)
    rhs = [75.0, 78.0, 81.0, 85.0, 90.0, 95.0, 99.0]
    rh_results = [
        svc.simulate_risk(
            KineticsInput(
                union_id="shahjadpur",
                feed_type="maize",
                damaged_kernel_pct=15.0,
                days_stored=14,
            ),
            _make_hourly_weather(
                "shahjadpur",
                base_temp_c=31.0,
                base_rh_pct=rh,
                diurnal_temp_amp_c=0.0,
                diurnal_rh_amp_pct=0.0,
            ),
        )
        for rh in rhs
    ]
    for earlier, later in itertools.pairwise(rh_results):
        assert later.projected_milk_afm1_ng_l > earlier.projected_milk_afm1_ng_l  # type: ignore[operator]
        assert later.risk_score >= earlier.risk_score  # type: ignore[operator]
        assert later.days_to_high_risk <= earlier.days_to_high_risk  # type: ignore[operator]

    # 3. Kernel damage sweep (0% -> 60%)
    damages = [0.0, 5.0, 15.0, 25.0, 40.0, 60.0]
    monsoon_w = _make_hourly_weather("shahjadpur", base_temp_c=31.5, base_rh_pct=84.0)
    dmg_results = [
        svc.simulate_risk(
            KineticsInput(
                union_id="shahjadpur",
                feed_type="maize",
                damaged_kernel_pct=d,
                days_stored=12,
            ),
            monsoon_w,
        )
        for d in damages
    ]
    for earlier, later in itertools.pairwise(dmg_results):
        assert later.projected_milk_afm1_ng_l > earlier.projected_milk_afm1_ng_l  # type: ignore[operator]
        assert later.days_to_high_risk <= earlier.days_to_high_risk  # type: ignore[operator]

    # 4. Randomized property test across 40 dominated monsoon pairs
    rng = random.Random(2026)
    for _ in range(40):
        t1 = rng.uniform(25.0, 34.0)
        t2 = rng.uniform(t1, 37.0)
        rh1 = rng.uniform(75.0, 92.0)
        rh2 = rng.uniform(rh1, 98.0)
        d1 = rng.uniform(1.0, 35.0)
        d2 = rng.uniform(d1, 50.0)
        days1 = rng.randint(1, 20)
        days2 = rng.randint(days1, 30)

        r1 = svc.simulate_risk(
            KineticsInput(union_id="shahjadpur", feed_type="maize", damaged_kernel_pct=d1, days_stored=days1),
            _make_hourly_weather("shahjadpur", base_temp_c=t1, base_rh_pct=rh1, diurnal_temp_amp_c=0.0, diurnal_rh_amp_pct=0.0),
        )
        r2 = svc.simulate_risk(
            KineticsInput(union_id="shahjadpur", feed_type="maize", damaged_kernel_pct=d2, days_stored=days2),
            _make_hourly_weather("shahjadpur", base_temp_c=t2, base_rh_pct=rh2, diurnal_temp_amp_c=0.0, diurnal_rh_amp_pct=0.0),
        )
        assert r2.projected_milk_afm1_ng_l >= r1.projected_milk_afm1_ng_l  # type: ignore[operator]
        assert r2.risk_score >= r1.risk_score  # type: ignore[operator]
        assert r2.days_to_high_risk <= r1.days_to_high_risk  # type: ignore[operator]


def test_biological_cardinal_bounds_and_carrying_capacity_saturation() -> None:
    # Sub-minimum and supra-maximum temperatures halt fungal growth
    thermal = compute_thermal_suitability(np.array([5.0, 10.0, 25.0, 32.5, 37.5, 40.0, 42.0, 45.0]))
    assert thermal[0] == 0.0
    assert thermal[1] == 0.0
    assert 0.0 < thermal[2] < thermal[3] == 1.0
    assert thermal[4] == 1.0
    assert 0.0 < thermal[5] < 1.0
    assert thermal[6] == 0.0
    assert thermal[7] == 0.0

    # Sub-threshold RH halts active proliferation
    moisture = compute_water_activity_suitability(np.array([40.0, 70.0, 74.0, 76.0, 86.0, 100.0]))
    assert moisture[0] == 0.0
    assert moisture[1] == 0.0
    assert moisture[2] == 0.0
    assert 0.0 < moisture[3] < moisture[4] < moisture[5] == 1.0

    # Extreme 365-day storage stays bounded by logistic carrying capacity (no numerical blowup)
    svc = KineticsService()
    extreme = svc.simulate_risk(
        KineticsInput(
            union_id="shahjadpur",
            feed_type="oilcake",
            damaged_kernel_pct=100.0,
            days_stored=365,
        ),
        _make_hourly_weather("shahjadpur", base_temp_c=32.5, base_rh_pct=95.0),
    )
    assert extreme.status == "OK"
    assert extreme.estimated_feed_afb1_ug_kg is not None
    assert extreme.estimated_feed_afb1_ug_kg <= constants.AFB1_CARRYING_CAPACITY_UG_KG * 1.35 + 0.1
    assert extreme.risk_score is not None and extreme.risk_score <= 100.0


def test_carryover_bounds_trajectory_and_what_if_interventions() -> None:
    svc = KineticsService()
    weather = _make_hourly_weather("shahjadpur", base_temp_c=31.5, base_rh_pct=85.0)

    res_none = svc.simulate_risk(
        KineticsInput(union_id="shahjadpur", feed_type="maize", damaged_kernel_pct=20.0, days_stored=14, intervention="none"),
        weather,
    )
    res_sundry = svc.simulate_risk(
        KineticsInput(union_id="shahjadpur", feed_type="maize", damaged_kernel_pct=20.0, days_stored=14, intervention="sundry"),
        weather,
    )
    res_pics = svc.simulate_risk(
        KineticsInput(union_id="shahjadpur", feed_type="maize", damaged_kernel_pct=20.0, days_stored=14, intervention="pics"),
        weather,
    )

    # Carry-over bounds check (1.7% < 2.0% < 2.5%)
    assert res_none.carryover_range_ng_l is not None
    c_range = res_none.carryover_range_ng_l
    assert c_range.min_afm1_ng_l < c_range.nominal_afm1_ng_l < c_range.max_afm1_ng_l
    assert c_range.nominal_afm1_ng_l == res_none.projected_milk_afm1_ng_l
    assert math.isclose(c_range.min_afm1_ng_l / c_range.nominal_afm1_ng_l, 1.7 / 2.0, abs_tol=0.02)
    assert math.isclose(c_range.max_afm1_ng_l / c_range.nominal_afm1_ng_l, 2.5 / 2.0, abs_tol=0.02)

    # Intervention effectiveness ordering: pics < sundry < none
    assert res_pics.projected_milk_afm1_ng_l < res_sundry.projected_milk_afm1_ng_l < res_none.projected_milk_afm1_ng_l  # type: ignore[operator]
    assert res_pics.days_to_high_risk >= res_sundry.days_to_high_risk >= res_none.days_to_high_risk  # type: ignore[operator]

    # 7-day trajectory integrity (day_offset 0..7)
    assert len(res_none.trajectory_7d) == 8
    assert [pt.day_offset for pt in res_none.trajectory_7d] == list(range(8))
    for pt in res_none.trajectory_7d:
        assert pt.baseline_afm1_ng_l == pt.intervened_afm1_ng_l
    for d0, d1 in itertools.pairwise(res_none.trajectory_7d):
        assert d1.baseline_afm1_ng_l >= d0.baseline_afm1_ng_l

    for pt in res_pics.trajectory_7d:
        assert pt.intervened_afm1_ng_l < pt.baseline_afm1_ng_l

    # What-if intervention_deltas match standalone runs
    assert res_none.intervention_deltas is not None
    assert res_none.intervention_deltas["sundry"].projected_afm1_ng_l == res_sundry.projected_milk_afm1_ng_l
    assert res_none.intervention_deltas["pics"].projected_afm1_ng_l == res_pics.projected_milk_afm1_ng_l
    assert res_none.intervention_deltas["pics"].afm1_reduction_ng_l > res_none.intervention_deltas["sundry"].afm1_reduction_ng_l > 0.0


def test_failsafe_abstention_for_incomplete_weather_and_vision_failure() -> None:
    svc = KineticsService()
    dry_weather = _make_hourly_weather("sherpur", base_temp_c=24.0, base_rh_pct=50.0)
    incomplete_weather = UnionWeatherSeries(
        union_id="sherpur",
        status="incomplete_weather",
        fetched_at_utc=None,
        mean_temp_c=None,
        mean_rh_pct=None,
        hourly_series=[],
    )

    # 1. Incomplete weather MUST abstain even with low damage and PICS intervention
    res_w = svc.simulate_risk(
        KineticsInput(
            union_id="sherpur",
            feed_type="maize",
            damaged_kernel_pct=0.0,
            days_stored=1,
            intervention="pics",
        ),
        incomplete_weather,
    )
    assert res_w.status == "ABSTAIN"
    assert res_w.abstention_reason == "incomplete_weather"
    assert res_w.risk_score is None
    assert res_w.projected_milk_afm1_ng_l is None
    assert res_w.days_to_high_risk is None
    assert res_w.trajectory_7d == []
    assert res_w.intervention_deltas is None

    # 2. Failed vision quality MUST abstain even when weather is dry and damage_pct == 0
    for reason in ("BLUR", "UNDEREXPOSED", "OVEREXPOSED"):
        res_v = svc.simulate_risk(
            KineticsInput(
                union_id="sherpur",
                feed_type="maize",
                damaged_kernel_pct=0.0,
                days_stored=1,
                intervention="pics",
                vision_status="ABSTAIN",
                vision_quality_passed=False,
                vision_rejection_reason=reason,  # type: ignore[arg-type]
            ),
            dry_weather,
        )
        assert res_v.status == "ABSTAIN"
        assert res_v.abstention_reason == reason
        assert res_v.risk_score is None
        assert res_v.projected_milk_afm1_ng_l is None

        advisory = AdvisoryService().resolve_advisory(
            vision_status="ABSTAIN",
            quality_reason=reason,
            kinetics=res_v,
        )
        assert advisory.tier == "ABSTAIN"
        assert advisory.script_id == "MS_ABSTAIN_PHOTO_01"


def test_lab_calibration_bayesian_shrinkage_and_bounds() -> None:
    svc = KineticsService()
    # Exact baseline match yields factor 1.0 regardless of assay type
    exact = svc.apply_lab_calibration("shahjadpur", 136.0, "ELISA")
    assert exact.calibration_factor == 1.0

    # HPLC moves fully, Strip shrinks more strongly toward 1.0
    hplc_high = svc.apply_lab_calibration("savar", 124.0, "HPLC")
    strip_high = svc.apply_lab_calibration("savar", 124.0, "Strip")
    assert hplc_high.calibration_factor > strip_high.calibration_factor > 1.0

    # Clamping bounds [0.25, 3.0]
    floor_cal = svc.apply_lab_calibration("shahjadpur", 0.0, "HPLC")
    ceil_cal = svc.apply_lab_calibration("sherpur", 500.0, "HPLC")
    assert floor_cal.calibration_factor == constants.CALIBRATION_FACTOR_MIN
    assert ceil_cal.calibration_factor == constants.CALIBRATION_FACTOR_MAX


def test_kinetics_router_and_scans_end_to_end() -> None:
    sirajganj_weather = _make_hourly_weather("shahjadpur", base_temp_c=32.0, base_rh_pct=86.0)
    incomplete_weather = UnionWeatherSeries(
        union_id="weather_outage",
        status="incomplete_weather",
        fetched_at_utc=None,
        mean_temp_c=None,
        mean_rh_pct=None,
        hourly_series=[],
    )

    class StubWeatherService:
        async def get_union_weather_series(self, union_id: str) -> UnionWeatherSeries:
            if union_id == "shahjadpur":
                return sirajganj_weather
            return incomplete_weather

    app = create_app()
    stub_weather = StubWeatherService()
    app.dependency_overrides[get_weather_service] = lambda: stub_weather
    app.dependency_overrides[get_scan_service] = lambda: ScanService(
        weather_service=stub_weather,  # type: ignore[arg-type]
        kinetics_service=KineticsService(),
        advisory_service=AdvisoryService(),
        repository=InMemoryScanRepository(),
    )

    with TestClient(app) as test_client:
        # 1. Happy path simulate endpoint
        ok_resp = test_client.post(
            "/api/v1/kinetics/simulate",
            json={
                "union_id": "shahjadpur",
                "feed_type": "maize",
                "damaged_kernel_pct": 34.0,
                "days_stored": 21,
                "intervention": "none",
            },
        )
        assert ok_resp.status_code == 200
        body = ok_resp.json()
        assert body["status"] == "OK"
        assert body["projected_milk_afm1_ng_l"] >= 85.0
        assert body["risk_score"] >= 75.0
        assert body["eu_limit_ng_l"] == 50.0
        assert body["intervention_deltas"]["pics"]["afm1_reduction_ng_l"] > 0

        # 2. Failed vision quality via kinetics router abstains
        vision_abstain = test_client.post(
            "/api/v1/kinetics/simulate",
            json={
                "union_id": "shahjadpur",
                "feed_type": "maize",
                "damaged_kernel_pct": 0.0,
                "days_stored": 1,
                "vision_status": "ABSTAIN",
                "vision_quality_passed": False,
                "vision_rejection_reason": "UNDEREXPOSED",
            },
        )
        assert vision_abstain.status_code == 200
        assert vision_abstain.json()["status"] == "ABSTAIN"
        assert vision_abstain.json()["abstention_reason"] == "UNDEREXPOSED"

        # 3. Incomplete weather via kinetics router abstains
        weather_abstain = test_client.post(
            "/api/v1/kinetics/simulate",
            json={
                "union_id": "weather_outage",
                "feed_type": "maize",
                "damaged_kernel_pct": 2.0,
                "days_stored": 2,
            },
        )
        assert weather_abstain.status_code == 200
        assert weather_abstain.json()["status"] == "ABSTAIN"
        assert weather_abstain.json()["abstention_reason"] == "incomplete_weather"

        # 4. Invalid schema input rejected with 422
        bad_resp = test_client.post(
            "/api/v1/kinetics/simulate",
            json={
                "union_id": "shahjadpur",
                "feed_type": "maize",
                "damaged_kernel_pct": 150.0,
                "days_stored": -1,
            },
        )
        assert bad_resp.status_code == 422

        # 5. End-to-end /api/v1/scans returns RED advisory for Sirajganj monsoon scan
        scan_resp = test_client.post(
            "/api/v1/scans",
            json={
                "client_scan_uuid": str(uuid4()),
                "device_client_id": str(uuid4()),
                "union_id": "shahjadpur",
                "feed_type": "maize",
                "vision_summary": {
                    "status": "OK",
                    "quality_passed": True,
                    "rejection_reason": None,
                    "damaged_kernel_pct": 34.0,
                    "model_version": "yolov11n-maize-int8-v1.0",
                },
                "days_stored": 21,
                "intervention": "none",
                "share_photo_opt_in": False,
            },
        )
        assert scan_resp.status_code == 201
        scan_body = scan_resp.json()
        assert scan_body["kinetics"]["status"] == "OK"
        assert scan_body["advisory"]["tier"] == "RED"
        assert scan_body["advisory"]["script_id"] == "MS_RED_01"
