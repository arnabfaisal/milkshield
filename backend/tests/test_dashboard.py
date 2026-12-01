"""Unit, privacy-aggregation, PostGIS repository, RBAC, and integration tests for dashboard."""

from __future__ import annotations

import ast
import json
from collections.abc import Generator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.main import create_app
from app.modules.advisory.constants_scripts import ADVISORY_SCRIPTS
from app.modules.advisory.service import get_advisory_service
from app.modules.auth.schemas import AuthenticatedUser
from app.modules.auth.service import get_auth_service
from app.modules.dashboard.models import AlertDispatch, LabCalibration
from app.modules.dashboard.repository import (
    InMemoryDashboardRepository,
    PostgresDashboardRepository,
)
from app.modules.dashboard.schemas import (
    AlertDispatchPersistenceInput,
    LabCalibrationPersistenceInput,
)
from app.modules.dashboard.service import DashboardService, get_dashboard_service
from app.modules.kinetics.service import get_kinetics_service

_ORG_A = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1")
_ORG_B = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2")


@pytest.fixture()
def wired_dashboard_client() -> Generator[
    tuple[TestClient, InMemoryDashboardRepository, DashboardService], None, None
]:
    """Provide isolated TestClient backed by an in-memory DashboardRepository."""
    repo = InMemoryDashboardRepository()
    service = DashboardService(
        repository=repo,
        kinetics_service=get_kinetics_service(),
        advisory_service=get_advisory_service(),
    )
    app = create_app()
    app.dependency_overrides[get_dashboard_service] = lambda: service
    with TestClient(app) as test_client:
        yield test_client, repo, service
    app.dependency_overrides.clear()


def _make_headers(
    *,
    role: str,
    union_id: str | None = None,
    org_id: UUID | None = None,
    scoped_union_ids: list[str] | None = None,
) -> dict[str, str]:
    auth = get_auth_service()
    user = AuthenticatedUser(
        user_id=uuid4(),
        identifier=f"{role}-{uuid4().hex[:6]}@milkshield.bd",
        role=role,  # type: ignore[arg-type]
        union_id=union_id,
        org_id=org_id,
        scoped_union_ids=scoped_union_ids or [],
    )
    token = auth.issue_token_pair(user).access_token
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# 1. Overview aggregation, testing queue ranking & constitutional invariants
# ---------------------------------------------------------------------------


def test_overview_aggregates_scans_weather_and_ranks_testing_queue(
    wired_dashboard_client: tuple[TestClient, InMemoryDashboardRepository, DashboardService],
    processor_headers: dict[str, str],
) -> None:
    client, repo, _ = wired_dashboard_client

    # Populate scans for sherpur (elevated damage/AFM1) and patiya (including an ABSTAIN scan)
    repo.record_synthetic_scan(
        union_id="sherpur",
        damaged_kernel_pct=36.0,
        projected_afm1_ng_l=160.0,
    )
    repo.record_synthetic_scan(
        union_id="sherpur",
        damaged_kernel_pct=32.0,
        projected_afm1_ng_l=144.0,
    )
    # Abstention scans (projected_afm1_ng_l=None) must NOT dilute valid AFM1 or damage averages
    repo.record_synthetic_scan(
        union_id="sherpur",
        damaged_kernel_pct=0.0,
        projected_afm1_ng_l=None,
    )
    repo.set_weather_snapshot(union_id="sherpur", mean_temp_c=33.1, mean_rh_pct=88.4)

    resp = client.get("/api/v1/dashboard/overview", headers=processor_headers)
    assert resp.status_code == 200
    body = resp.json()

    villages = body["villages"]
    assert len(villages) == 6
    # Ranked strictly descending by projected_afm1_ng_l (sherpur jumped to #1 at 152.0 ng/L)
    assert villages[0]["union_id"] == "sherpur"
    assert villages[0]["projected_afm1_ng_l"] == 152.0
    assert villages[0]["mean_damage_pct"] == 34.0
    assert villages[0]["scan_count"] == 2
    assert villages[0]["mean_temp_c"] == 33.1
    assert villages[0]["mean_rh_pct"] == 88.4
    assert villages[0]["risk_tier"] == "RED"

    afm1_values = [v["projected_afm1_ng_l"] for v in villages]
    assert afm1_values == sorted(afm1_values, reverse=True)

    kpis = body["kpis"]
    assert kpis["active_villages"] == 6
    assert kpis["high_risk_hubs"] == 3  # sherpur, shahjadpur, bera
    assert kpis["peak_projected_afm1_ng_l"] == 152.0
    assert kpis["testing_efficiency_multiplier"] >= 1.0

    # Constitutional invariant: never claim feed or milk is toxin-free or 100% safe
    serialized_lower = json.dumps(body).lower()
    assert "toxin-free" not in serialized_lower
    assert "100% safe" not in serialized_lower


# ---------------------------------------------------------------------------
# 2. Privacy aggregation & zero smallholder PII leakage
# ---------------------------------------------------------------------------


def test_dashboard_responses_never_expose_smallholder_pii_or_device_ids(
    wired_dashboard_client: tuple[TestClient, InMemoryDashboardRepository, DashboardService],
    processor_headers: dict[str, str],
) -> None:
    client, repo, _ = wired_dashboard_client
    repo.record_synthetic_scan(
        union_id="shahjadpur",
        damaged_kernel_pct=29.0,
        projected_afm1_ng_l=131.5,
    )

    overview_resp = client.get("/api/v1/dashboard/overview", headers=processor_headers)
    assert overview_resp.status_code == 200
    lab_post = client.post(
        "/api/v1/dashboard/lab-records",
        json={"union_id": "shahjadpur", "assay_type": "ELISA", "measured_afm1_ng_l": 140.0},
        headers=processor_headers,
    )
    assert lab_post.status_code == 201
    alert_post = client.post(
        "/api/v1/dashboard/alerts",
        json={"union_ids": ["shahjadpur"], "script_id": "MS_RED_01"},
        headers=processor_headers,
    )
    assert alert_post.status_code == 200

    for payload in (overview_resp.json(), lab_post.json(), alert_post.json()):
        text = json.dumps(payload).lower()
        for forbidden_key in (
            "device_client_id",
            "client_scan_uuid",
            "opt_in_photo_b64",
            "photo_b64",
            "farmer_name",
            "phone",
            "gps",
        ):
            assert forbidden_key not in text


# ---------------------------------------------------------------------------
# 3. PostGIS repository SQL & persistence tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_postgres_dashboard_repository_postgis_aggregation_and_persistence() -> None:
    executed_sql: list[str] = []
    committed_objects: list[Any] = []

    class _FakeExecResult:
        def __init__(self, rows: list[Any]) -> None:
            self._rows = rows

        def all(self) -> list[Any]:
            return self._rows

        def first(self) -> Any:
            return self._rows[0] if self._rows else None

    class _FakeScalarResult:
        def __init__(self, rows: list[Any]) -> None:
            self._rows = rows

        def all(self) -> list[Any]:
            return self._rows

    class _FakeAsyncSession:
        def __init__(self) -> None:
            self.added: list[Any] = []

        def add(self, obj: Any) -> None:
            self.added.append(obj)
            committed_objects.append(obj)

        def add_all(self, objs: list[Any]) -> None:
            for obj in objs:
                self.add(obj)

        async def execute(self, stmt: Any) -> _FakeExecResult:
            compiled = str(stmt.compile(dialect=postgresql.dialect()))
            executed_sql.append(compiled)
            if "ST_Centroid" in compiled:
                return _FakeExecResult(
                    [
                        SimpleNamespace(
                            union_id="shahjadpur",
                            name_en="Shahjadpur",
                            district="Sirajganj",
                            smallholder_count=340,
                            calibration_factor=1.05,
                            latitude=24.1721,
                            longitude=89.5912,
                            total_scan_count=4,
                            valid_scan_count=3,
                            avg_damage_pct=30.5,
                            avg_projected_afm1_ng_l=138.2,
                            mean_temp_c=32.4,
                            mean_rh_pct=86.1,
                        )
                    ]
                )
            if "FROM dairy_unions" in compiled and "UPDATE" not in compiled:
                return _FakeExecResult(
                    [
                        SimpleNamespace(
                            union_id="shahjadpur",
                            name_en="Shahjadpur",
                            district="Sirajganj",
                            smallholder_count=340,
                            calibration_factor=1.05,
                            latitude=24.1721,
                            longitude=89.5912,
                        )
                    ]
                )
            return _FakeExecResult([])

        async def scalars(self, stmt: Any) -> _FakeScalarResult:
            compiled = str(stmt.compile(dialect=postgresql.dialect()))
            executed_sql.append(compiled)
            if "FROM lab_calibrations" in compiled:
                return _FakeScalarResult(
                    [obj for obj in committed_objects if isinstance(obj, LabCalibration)]
                )
            if "FROM alert_dispatches" in compiled:
                return _FakeScalarResult(
                    [obj for obj in committed_objects if isinstance(obj, AlertDispatch)]
                )
            return _FakeScalarResult([])

        async def commit(self) -> None:
            return None

    @asynccontextmanager
    async def _session_factory() -> Any:
        yield _FakeAsyncSession()

    repo = PostgresDashboardRepository(session_factory=_session_factory)  # type: ignore[arg-type]

    # 1. PostGIS village-only aggregation query
    rows = await repo.get_union_aggregates({"shahjadpur"})
    assert len(rows) == 1
    assert rows[0].union_id == "shahjadpur"
    assert rows[0].valid_scan_count == 3
    assert rows[0].avg_projected_afm1_ng_l == pytest.approx(138.2)
    agg_sql = executed_sql[0]
    assert "ST_Centroid" in agg_sql
    assert "ST_Collect" in agg_sql
    assert "ST_Y" in agg_sql
    assert "ST_X" in agg_sql
    assert "GROUP BY dairy_unions.union_id" in agg_sql
    assert "device_client_id" not in agg_sql
    assert "opt_in_photo_b64" not in agg_sql

    # 2. Lab calibration insert + baseline update + listing
    now = datetime.now(UTC)
    created_lab = await repo.create_lab_calibration(
        LabCalibrationPersistenceInput(
            union_id="shahjadpur",
            org_id=_ORG_A,
            recorded_by=uuid4(),
            assay_type="ELISA",
            measured_afm1_ng_l=142.5,
            calibration_factor=1.044,
            notes="Batch #SJD-09",
            recorded_at_utc=now,
        ),
        update_union_baseline=True,
    )
    assert created_lab.union_id == "shahjadpur"
    assert created_lab.calibration_factor == pytest.approx(1.044)
    assert any("UPDATE dairy_unions" in sql for sql in executed_sql)

    listed_labs = await repo.list_lab_calibrations(
        union_ids={"shahjadpur"},
        org_id=_ORG_A,
        filter_by_org=True,
    )
    assert len(listed_labs) == 1
    assert listed_labs[0].notes == "Batch #SJD-09"

    # 3. Alert dispatch batch persistence + listing
    dispatched = await repo.create_alert_dispatches(
        [
            AlertDispatchPersistenceInput(
                union_id="shahjadpur",
                org_id=_ORG_A,
                dispatched_by=uuid4(),
                script_id="MS_RED_01",
                recipients_count=340,
                dispatched_at_utc=now,
            )
        ]
    )
    assert len(dispatched) == 1
    assert dispatched[0].recipients_count == 340
    listed_alerts = await repo.list_alert_dispatches(
        union_ids={"shahjadpur"},
        org_id=_ORG_A,
        filter_by_org=True,
    )
    assert len(listed_alerts) == 1
    assert listed_alerts[0].script_id == "MS_RED_01"


@pytest.mark.asyncio
async def test_postgres_dashboard_repository_disables_fallback_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @asynccontextmanager
    async def _offline_factory() -> Any:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))
        yield  # pragma: no cover

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("USE_MOCK_SERVICES", "false")
    get_settings.cache_clear()
    try:
        repo = PostgresDashboardRepository(session_factory=_offline_factory)  # type: ignore[arg-type]
        with pytest.raises(OperationalError):
            await repo.get_union_aggregates({"shahjadpur"})
    finally:
        monkeypatch.delenv("ENVIRONMENT", raising=False)
        monkeypatch.delenv("USE_MOCK_SERVICES", raising=False)
        get_settings.cache_clear()


# ---------------------------------------------------------------------------
# 4. Lab ELISA ingestion & Bayesian recalibration integration tests
# ---------------------------------------------------------------------------


def test_lab_record_ingestion_and_bayesian_union_recalibration(
    wired_dashboard_client: tuple[TestClient, InMemoryDashboardRepository, DashboardService],
    processor_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    client, _, _ = wired_dashboard_client

    # 1. Direct ELISA ingestion via POST /api/v1/dashboard/lab-records (201)
    ingest_resp = client.post(
        "/api/v1/dashboard/lab-records",
        json={
            "union_id": "savar",
            "assay_type": "ELISA",
            "measured_afm1_ng_l": 124.0,
            "notes": "Savar Chilling Hub #2 ELISA",
        },
        headers=processor_headers,
    )
    assert ingest_resp.status_code == 201
    ingested = ingest_resp.json()
    assert ingested["union_id"] == "savar"
    assert ingested["assay_type"] == "ELISA"
    assert ingested["measured_afm1_ng_l"] == 124.0
    # KineticsService Bayesian shrinkage for savar baseline 62.0 -> 1.920
    assert ingested["calibration_factor"] == pytest.approx(1.92)
    assert ingested["notes"] == "Savar Chilling Hub #2 ELISA"

    # 2. Verify record persists in GET /api/v1/dashboard/lab-records
    list_resp = client.get("/api/v1/dashboard/lab-records?union_id=savar", headers=processor_headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()["records"]) == 1
    assert list_resp.json()["records"][0]["record_id"] == ingested["record_id"]

    # 3. Recalculate from the uploaded record without inserting it a second time.
    saved_record_recalibration = client.post(
        "/api/v1/dashboard/unions/savar/recalibrate",
        json={"record_id": ingested["record_id"]},
        headers=processor_headers,
    )
    assert saved_record_recalibration.status_code == 200
    assert saved_record_recalibration.json()["projected_afm1_ng_l"] == pytest.approx(119.0)
    list_after_recalibration = client.get(
        "/api/v1/dashboard/lab-records?union_id=savar",
        headers=processor_headers,
    )
    assert len(list_after_recalibration.json()["records"]) == 1

    # 4. Legacy one-call recalibration still ingests an assay and returns its updated summary.
    recal_resp = client.post(
        "/api/v1/dashboard/unions/sherpur/recalibrate",
        json={"assay_type": "ELISA", "measured_afm1_ng_l": 160.0},
        headers=processor_headers,
    )
    assert recal_resp.status_code == 200
    recal_body = recal_resp.json()
    # Posterior = 0.08 * 14.0 + 0.92 * 160.0 = 148.3 ng/L
    assert recal_body["projected_afm1_ng_l"] == pytest.approx(148.3)
    assert recal_body["risk_tier"] == "RED"
    assert recal_body["calibration_factor"] == pytest.approx(3.0)  # clamped max 3.0x

    # 5. Overview queue reflects sherpur recalibrated to #1
    overview = client.get("/api/v1/dashboard/overview", headers=processor_headers).json()
    assert overview["villages"][0]["union_id"] == "sherpur"
    assert overview["villages"][0]["risk_tier"] == "RED"

    # 6. Strip assay has lower Bayesian weight (0.75) than HPLC (1.00)
    strip_resp = client.post(
        "/api/v1/dashboard/unions/bera/recalibrate",
        json={"assay_type": "Strip", "measured_afm1_ng_l": 40.0},
        headers=processor_headers,
    )
    assert strip_resp.status_code == 200
    # 0.25 * 112.0 + 0.75 * 40.0 = 58.0 -> AMBER (caution preserved against single strip test)
    assert strip_resp.json()["projected_afm1_ng_l"] == pytest.approx(58.0)
    assert strip_resp.json()["risk_tier"] == "AMBER"

    # 7. Unknown union returns 404 (checked as admin), invalid fields return 422
    assert (
        client.post(
            "/api/v1/dashboard/unions/unknown_hub/recalibrate",
            json={"assay_type": "ELISA", "measured_afm1_ng_l": 50.0},
            headers=admin_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/dashboard/unions/savar/recalibrate",
            json={
                "record_id": ingested["record_id"],
                "assay_type": "ELISA",
                "measured_afm1_ng_l": 55.0,
            },
            headers=processor_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/dashboard/unions/savar/recalibrate",
            json={"record_id": str(uuid4())},
            headers=processor_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/dashboard/lab-records",
            json={"union_id": "savar", "assay_type": "ELISA", "measured_afm1_ng_l": -5.0},
            headers=processor_headers,
        ).status_code
        == 422
    )
    assert len(
        client.get(
            "/api/v1/dashboard/lab-records?union_id=savar",
            headers=processor_headers,
        ).json()["records"]
    ) == 1


def test_saved_lab_recalibration_respects_organization_scope(
    wired_dashboard_client: tuple[TestClient, InMemoryDashboardRepository, DashboardService],
    processor_headers: dict[str, str],
) -> None:
    client, _, _ = wired_dashboard_client
    lab_response = client.post(
        "/api/v1/dashboard/lab-records",
        json={
            "union_id": "savar",
            "assay_type": "ELISA",
            "measured_afm1_ng_l": 124.0,
        },
        headers=processor_headers,
    )
    assert lab_response.status_code == 201
    record_id = lab_response.json()["record_id"]

    other_org_headers = _make_headers(
        role="processor",
        org_id=_ORG_B,
        scoped_union_ids=["savar"],
    )
    response = client.post(
        "/api/v1/dashboard/unions/savar/recalibrate",
        json={"record_id": record_id},
        headers=other_org_headers,
    )
    assert response.status_code == 404
    assert response.json()["error_code"] == "ERR_LAB_RECORD_NOT_FOUND"
    assert (
        client.post(
            "/api/v1/dashboard/lab-records",
            json={
                "union_id": "savar",
                "assay_type": "ELISA",
                "measured_afm1_ng_l": 55.0,
                "farmer_name": "leak",
            },
            headers=processor_headers,
        ).status_code
        == 422
    )


# ---------------------------------------------------------------------------
# 5. Bulk monsoon warning dispatch & fixed Bangla advisory tests
# ---------------------------------------------------------------------------


def test_bulk_monsoon_alert_dispatch_uses_fixed_bangla_scripts_and_persists(
    wired_dashboard_client: tuple[TestClient, InMemoryDashboardRepository, DashboardService],
    processor_headers: dict[str, str],
    cooperative_headers: dict[str, str],
) -> None:
    client, _, _ = wired_dashboard_client

    # Duplicate union_ids are deduplicated cleanly; recipients sum to 340 + 295 = 635
    resp = client.post(
        "/api/v1/dashboard/alerts",
        json={
            "union_ids": ["shahjadpur", "bera", "shahjadpur"],
            "script_id": "MS_RED_01",
        },
        headers=processor_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_recipients"] == 635
    assert len(body["dispatches"]) == 2
    expected_script = ADVISORY_SCRIPTS["MS_RED_01"]
    for entry in body["dispatches"]:
        assert entry["script_id"] == "MS_RED_01"
        assert entry["bangla_text"] == expected_script["bangla_text"]
        assert entry["audio_asset_path"] == expected_script["audio_asset_path"]

    # Persisted dispatch log retrievable via GET /api/v1/dashboard/alerts (org-scoped)
    proc_logs = client.get("/api/v1/dashboard/alerts", headers=processor_headers)
    assert proc_logs.status_code == 200
    assert len(proc_logs.json()["dispatches"]) == 2

    # Cooperative org does not see National processor's alert dispatch logs
    coop_logs = client.get("/api/v1/dashboard/alerts", headers=cooperative_headers)
    assert coop_logs.status_code == 200
    assert coop_logs.json()["dispatches"] == []

    # Free-form generative text or unknown script_id MUST be rejected (422)
    bad_script = client.post(
        "/api/v1/dashboard/alerts",
        json={"union_ids": ["shahjadpur"], "script_id": "CUSTOM_LLM_TEXT"},
        headers=processor_headers,
    )
    assert bad_script.status_code == 422


def test_bulk_monsoon_alert_atomic_tenant_rejection(
    wired_dashboard_client: tuple[TestClient, InMemoryDashboardRepository, DashboardService],
) -> None:
    client, _, _ = wired_dashboard_client
    coop_headers = _make_headers(
        role="cooperative",
        union_id="shahjadpur",
        org_id=_ORG_B,
        scoped_union_ids=["shahjadpur"],
    )

    # Batch containing 1 allowed + 1 unauthorized union MUST fail 403 and persist 0 rows
    resp = client.post(
        "/api/v1/dashboard/alerts",
        json={"union_ids": ["shahjadpur", "savar"], "script_id": "MS_AMBER_01"},
        headers=coop_headers,
    )
    assert resp.status_code == 403
    logs = client.get("/api/v1/dashboard/alerts", headers=coop_headers)
    assert logs.status_code == 200
    assert logs.json()["dispatches"] == []


# ---------------------------------------------------------------------------
# 6. RBAC & tenant isolation across all dashboard endpoints
# ---------------------------------------------------------------------------


def test_dashboard_rbac_and_tenant_isolation_all_endpoints(
    wired_dashboard_client: tuple[TestClient, InMemoryDashboardRepository, DashboardService],
    farmer_headers: dict[str, str],
    feed_mill_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    client, _, _ = wired_dashboard_client

    # Unauthenticated -> 401 on all endpoints
    assert client.get("/api/v1/dashboard/overview").status_code == 401
    assert client.get("/api/v1/dashboard/lab-records").status_code == 401
    assert (
        client.post(
            "/api/v1/dashboard/lab-records",
            json={"union_id": "shahjadpur", "assay_type": "ELISA", "measured_afm1_ng_l": 90.0},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/dashboard/unions/shahjadpur/recalibrate",
            json={"assay_type": "ELISA", "measured_afm1_ng_l": 90.0},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/dashboard/alerts",
            json={"union_ids": ["shahjadpur"], "script_id": "MS_RED_01"},
        ).status_code
        == 401
    )
    assert client.get("/api/v1/dashboard/alerts").status_code == 401

    # Farmer & feed_mill -> 403 on all endpoints
    for bad_headers in (farmer_headers, feed_mill_headers):
        assert client.get("/api/v1/dashboard/overview", headers=bad_headers).status_code == 403
        assert client.get("/api/v1/dashboard/lab-records", headers=bad_headers).status_code == 403
        assert (
            client.post(
                "/api/v1/dashboard/lab-records",
                json={"union_id": "shahjadpur", "assay_type": "ELISA", "measured_afm1_ng_l": 90.0},
                headers=bad_headers,
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/dashboard/unions/shahjadpur/recalibrate",
                json={"assay_type": "ELISA", "measured_afm1_ng_l": 90.0},
                headers=bad_headers,
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/dashboard/alerts",
                json={"union_ids": ["shahjadpur"], "script_id": "MS_RED_01"},
                headers=bad_headers,
            ).status_code
            == 403
        )
        assert client.get("/api/v1/dashboard/alerts", headers=bad_headers).status_code == 403

    # Cross-org isolation on shared union ('patiya')
    org_a_headers = _make_headers(role="processor", org_id=_ORG_A, scoped_union_ids=["patiya"])
    org_b_headers = _make_headers(role="processor", org_id=_ORG_B, scoped_union_ids=["patiya"])

    assert (
        client.post(
            "/api/v1/dashboard/lab-records",
            json={"union_id": "patiya", "assay_type": "HPLC", "measured_afm1_ng_l": 95.0},
            headers=org_a_headers,
        ).status_code
        == 201
    )
    assert (
        client.get("/api/v1/dashboard/lab-records", headers=org_b_headers).json()["records"]
        == []
    )
    assert (
        client.get("/api/v1/dashboard/overview", headers=org_b_headers).json()["villages"][0][
            "projected_afm1_ng_l"
        ]
        == 44.0
    )

    # Admin sees all 6 unions and global audit logs
    admin_overview = client.get("/api/v1/dashboard/overview", headers=admin_headers)
    assert admin_overview.status_code == 200
    assert len(admin_overview.json()["villages"]) == 6
    assert (
        len(client.get("/api/v1/dashboard/lab-records", headers=admin_headers).json()["records"])
        == 1
    )


# ---------------------------------------------------------------------------
# 7. Strict module boundary verification
# ---------------------------------------------------------------------------


def test_dashboard_module_boundaries_no_raw_sql_or_cross_repo_imports() -> None:
    dash_dir = Path(__file__).resolve().parents[1] / "app" / "modules" / "dashboard"
    router_src = (dash_dir / "router.py").read_text(encoding="utf-8")
    assert "select(" not in router_src
    assert "text(" not in router_src
    assert "repository" not in router_src

    for py_file in dash_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.endswith(".repository") or node.module.startswith(
                    "app.modules.dashboard"
                ), f"{py_file.name} must not import cross-module repository {node.module}"
                for forbidden_models in (
                    "weather.models",
                    "scans.models",
                    "auth.models",
                    "verification.models",
                ):
                    assert forbidden_models not in node.module


def test_alert_dispatch_records_gateway_receipt_metadata(
    wired_dashboard_client: tuple[TestClient, InMemoryDashboardRepository, DashboardService],
    processor_headers: dict[str, str],
) -> None:
    client, _, _ = wired_dashboard_client
    resp = client.post(
        "/api/v1/dashboard/alerts",
        json={"union_ids": ["shahjadpur"], "script_id": "MS_RED_01"},
        headers=processor_headers,
    )
    assert resp.status_code == 200
    entry = resp.json()["dispatches"][0]
    assert entry["delivery_provider"] == "deterministic-gateway"
    assert entry["provider_request_id"].startswith("gw-shahjadpur-ms_red_01-")
    assert entry["delivery_status"] == "queued"
    assert entry["delivery_attempts"] == 1
    assert entry["bangla_text"] == ADVISORY_SCRIPTS["MS_RED_01"]["bangla_text"]
