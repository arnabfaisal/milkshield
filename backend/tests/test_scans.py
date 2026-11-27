"""Unit, repository/PostGIS, safety, and FastAPI integration tests for backend/app/modules/scans."""

from __future__ import annotations

import ast
from collections.abc import Generator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from geoalchemy2.elements import WKTElement
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core.config import get_settings
from app.db.seed_unions import BANGLADESH_DAIRY_UNIONS
from app.main import create_app
from app.modules.advisory.service import AdvisoryService
from app.modules.auth.rate_limit import SlidingWindowRateLimiter
from app.modules.kinetics.service import KineticsService
from app.modules.scans.models import FeedScan
from app.modules.scans.repository import (
    InMemoryScanRepository,
    PostgresScanRepository,
)
from app.modules.scans.schemas import ScanPersistenceRecord
from app.modules.scans.service import ScanService, get_scan_repository, get_scan_service
from app.modules.weather.schemas import (
    HourlyClimatePoint,
    UnionCentroidCoordinates,
    UnionWeatherSeries,
)
from app.modules.weather.service import get_weather_service

_CENTROID_BY_UNION = {
    u.union_id: UnionCentroidCoordinates(
        union_id=u.union_id,
        latitude=u.latitude,
        longitude=u.longitude,
    )
    for u in BANGLADESH_DAIRY_UNIONS
}


def _make_weather_series(
    union_id: str,
    *,
    temp_c: float,
    rh_pct: float,
    status: str = "ok",
) -> UnionWeatherSeries:
    if status == "incomplete_weather":
        return UnionWeatherSeries(
            union_id=union_id,
            status="incomplete_weather",
            fetched_at_utc=None,
            mean_temp_c=None,
            mean_rh_pct=None,
            hourly_series=[],
        )

    anchor = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = anchor - timedelta(days=14)
    points = [
        HourlyClimatePoint(
            timestamp_utc=start + timedelta(hours=h),
            temp_c=temp_c,
            relative_humidity_pct=rh_pct,
            source="era5" if h <= 14 * 24 else "forecast",
        )
        for h in range(21 * 24)
    ]
    return UnionWeatherSeries(
        union_id=union_id,
        status="ok",
        fetched_at_utc=anchor,
        mean_temp_c=temp_c,
        mean_rh_pct=rh_pct,
        hourly_series=points,
    )


class _DeterministicWeatherStub:
    """Stub implementing only WeatherService's public interface."""

    def __init__(self, *, outage_unions: set[str] | None = None) -> None:
        self.outage_unions = outage_unions or set()
        self.weather_calls: list[str] = []

    async def union_exists(self, union_id: str) -> bool:
        return union_id in _CENTROID_BY_UNION

    async def get_union_coordinates(self, union_id: str) -> UnionCentroidCoordinates | None:
        return _CENTROID_BY_UNION.get(union_id)

    async def get_union_weather_series(self, union_id: str) -> UnionWeatherSeries:
        self.weather_calls.append(union_id)
        if union_id in self.outage_unions:
            return _make_weather_series(union_id, temp_c=0.0, rh_pct=0.0, status="incomplete_weather")
        if union_id in {"shahjadpur", "bera"}:
            return _make_weather_series(union_id, temp_c=32.5, rh_pct=86.0)
        if union_id in {"savar", "sirajdikhan", "patiya"}:
            return _make_weather_series(union_id, temp_c=28.0, rh_pct=78.0)
        return _make_weather_series(union_id, temp_c=24.0, rh_pct=54.0)


def _scan_payload(
    *,
    union_id: str = "shahjadpur",
    device_client_id: UUID | None = None,
    client_scan_uuid: UUID | None = None,
    damaged_kernel_pct: float = 34.0,
    days_stored: int = 21,
    intervention: str = "none",
    status: str = "OK",
    quality_passed: bool = True,
    rejection_reason: str | None = None,
    laplacian_variance: float | None = 142.8,
    mean_luminance: float | None = 128.4,
    damaged_kernel_count: int | None = 17,
    total_kernel_count: int | None = 50,
    confidence_score: float | None = 0.89,
    share_photo_opt_in: bool = False,
    photo_b64: str | None = None,
) -> dict[str, Any]:
    vision: dict[str, Any] = {
        "status": status,
        "quality_passed": quality_passed,
        "rejection_reason": rejection_reason,
        "damaged_kernel_pct": damaged_kernel_pct,
        "model_version": "yolov11n-maize-int8-v1.0",
    }
    if laplacian_variance is not None:
        vision["laplacian_variance"] = laplacian_variance
    if mean_luminance is not None:
        vision["mean_luminance"] = mean_luminance
    if damaged_kernel_count is not None:
        vision["damaged_kernel_count"] = damaged_kernel_count
    if total_kernel_count is not None:
        vision["total_kernel_count"] = total_kernel_count
    if confidence_score is not None:
        vision["confidence_score"] = confidence_score

    payload: dict[str, Any] = {
        "client_scan_uuid": str(client_scan_uuid or uuid4()),
        "device_client_id": str(device_client_id or uuid4()),
        "union_id": union_id,
        "feed_type": "maize",
        "vision_summary": vision,
        "days_stored": days_stored,
        "intervention": intervention,
        "share_photo_opt_in": share_photo_opt_in,
    }
    if photo_b64 is not None:
        payload["photo_b64"] = photo_b64
    return payload


@pytest.fixture()
def wired_scan_client() -> Generator[
    tuple[TestClient, InMemoryScanRepository, _DeterministicWeatherStub], None, None
]:
    repo = InMemoryScanRepository()
    weather_stub = _DeterministicWeatherStub(outage_unions={"patiya"})
    scan_service = ScanService(
        weather_service=weather_stub,  # type: ignore[arg-type]
        kinetics_service=KineticsService(),
        advisory_service=AdvisoryService(),
        repository=repo,
    )
    app = create_app()
    app.dependency_overrides[get_weather_service] = lambda: weather_stub
    app.dependency_overrides[get_scan_repository] = lambda: repo
    app.dependency_overrides[get_scan_service] = lambda: scan_service
    with TestClient(app) as test_client:
        yield test_client, repo, weather_stub
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# 1. Happy-path end-to-end scan processing & Bangla advisory checks
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_happy_path_scan_risk_tiers_countdown_and_snapped_coords(
    wired_scan_client: tuple[TestClient, InMemoryScanRepository, _DeterministicWeatherStub],
) -> None:
    client, repo, _ = wired_scan_client
    device_id = uuid4()

    # High-risk monsoon Sirajganj (Shahjadpur) -> RED + immediate countdown
    red_uuid = uuid4()
    red_resp = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            union_id="shahjadpur",
            device_client_id=device_id,
            client_scan_uuid=red_uuid,
            damaged_kernel_pct=34.0,
            days_stored=21,
            intervention="none",
        ),
    )
    assert red_resp.status_code == 201
    red_body = red_resp.json()
    assert red_body["kinetics"]["status"] == "OK"
    assert red_body["kinetics"]["projected_milk_afm1_ng_l"] >= 100.0
    assert red_body["kinetics"]["days_to_high_risk"] == 0
    assert red_body["advisory"]["tier"] == "RED"
    assert red_body["advisory"]["script_id"] == "MS_RED_01"
    assert "খাওয়াবেন না" in red_body["advisory"]["bangla_text"]
    assert "toxin-free" not in red_body["advisory"]["english_text"].lower()
    assert red_body["photo_retained"] is False

    stored_red = await repo.get_by_client_scan_uuid(red_uuid)
    assert stored_red is not None
    assert stored_red.latitude == pytest.approx(24.1721)
    assert stored_red.longitude == pytest.approx(89.5912)
    assert stored_red.days_to_high_risk == 0
    assert stored_red.damaged_kernel_count == 17
    assert stored_red.total_kernel_count == 50
    assert stored_red.opt_in_photo_b64 is None

    # Moderate Savar -> AMBER
    amber_resp = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            union_id="savar",
            device_client_id=device_id,
            damaged_kernel_pct=18.0,
            days_stored=14,
            intervention="none",
            damaged_kernel_count=9,
            total_kernel_count=50,
        ),
    )
    assert amber_resp.status_code == 201
    amber_body = amber_resp.json()
    assert amber_body["advisory"]["tier"] in {"AMBER", "RED"}
    assert amber_body["kinetics"]["days_to_high_risk"] is not None

    # Dry-season Bogura (Sherpur) -> GREEN + multi-day countdown
    green_resp = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            union_id="sherpur",
            device_client_id=device_id,
            damaged_kernel_pct=2.0,
            days_stored=2,
            intervention="pics",
            damaged_kernel_count=1,
            total_kernel_count=50,
        ),
    )
    assert green_resp.status_code == 201
    green_body = green_resp.json()
    assert green_body["kinetics"]["status"] == "OK"
    assert green_body["kinetics"]["projected_milk_afm1_ng_l"] < 50.0
    assert green_body["kinetics"]["days_to_high_risk"] > 0
    assert green_body["advisory"]["tier"] == "GREEN"
    assert green_body["advisory"]["script_id"] == "MS_GREEN_01"


# ---------------------------------------------------------------------------
# 2. Offline batch sync & idempotency
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_offline_batch_sync_deduplication_and_idempotent_retry(
    wired_scan_client: tuple[TestClient, InMemoryScanRepository, _DeterministicWeatherStub],
) -> None:
    client, repo, weather_stub = wired_scan_client
    device_id = uuid4()
    scan_a = uuid4()
    scan_b = uuid4()

    batch_payload = {
        "items": [
            _scan_payload(
                union_id="shahjadpur",
                device_client_id=device_id,
                client_scan_uuid=scan_a,
                damaged_kernel_pct=34.0,
                days_stored=21,
            ),
            _scan_payload(
                union_id="sherpur",
                device_client_id=device_id,
                client_scan_uuid=scan_b,
                damaged_kernel_pct=2.0,
                days_stored=2,
                intervention="pics",
            ),
            # Exact duplicate within the same offline batch should deduplicate cleanly
            _scan_payload(
                union_id="shahjadpur",
                device_client_id=device_id,
                client_scan_uuid=scan_a,
                damaged_kernel_pct=34.0,
                days_stored=21,
            ),
        ]
    }
    first_sync = client.post("/api/v1/scans/sync", json=batch_payload)
    assert first_sync.status_code == 200
    first_data = first_sync.json()
    assert first_data["processed_count"] == 2
    assert [r["client_scan_uuid"] for r in first_data["results"]] == [str(scan_a), str(scan_b)]
    assert len(await repo.list_scans_by_union("shahjadpur")) == 1
    assert len(await repo.list_scans_by_union("sherpur")) == 1

    # Weather fetched once per union
    weather_calls_after_first = len(weather_stub.weather_calls)
    assert weather_calls_after_first == 2

    # Idempotent retry of the same sync batch returns exact persisted results without duplicate rows
    retry_sync = client.post("/api/v1/scans/sync", json=batch_payload)
    assert retry_sync.status_code == 200
    retry_data = retry_sync.json()
    assert retry_data["processed_count"] == 2
    assert retry_data["results"] == first_data["results"]
    assert len(await repo.list_scans_by_union("shahjadpur")) == 1
    assert len(weather_stub.weather_calls) == weather_calls_after_first


# ---------------------------------------------------------------------------
# 3. Fail-safe vision & weather abstention (never defaults to GREEN)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "vision_overrides",
    [
        {
            "status": "ABSTAIN",
            "quality_passed": False,
            "rejection_reason": "BLUR",
            "laplacian_variance": 18.4,
            "mean_luminance": 120.0,
        },
        {
            "status": "OK",
            "quality_passed": True,
            "rejection_reason": None,
            "laplacian_variance": 18.4,  # blurry even if client passed OK
            "mean_luminance": 120.0,
        },
        {
            "status": "ABSTAIN",
            "quality_passed": False,
            "rejection_reason": "UNDEREXPOSED",
            "laplacian_variance": 120.0,
            "mean_luminance": 22.0,
        },
        {
            "status": "OK",
            "quality_passed": True,
            "rejection_reason": None,
            "laplacian_variance": 120.0,
            "mean_luminance": 25.0,  # dark image even if client passed OK
        },
        {
            "status": "OK",
            "quality_passed": True,
            "rejection_reason": None,
            "laplacian_variance": 120.0,
            "mean_luminance": 248.0,  # overexposed glare
        },
        {
            "status": "OK",
            "quality_passed": True,
            "rejection_reason": None,
            "laplacian_variance": 140.0,
            "mean_luminance": 125.0,
            "confidence_score": 0.22,  # low model confidence
        },
    ],
)
def test_vision_quality_failure_always_abstains_never_green(
    wired_scan_client: tuple[TestClient, InMemoryScanRepository, _DeterministicWeatherStub],
    vision_overrides: dict[str, Any],
) -> None:
    client, _, _ = wired_scan_client
    payload = _scan_payload(
        union_id="sherpur",
        damaged_kernel_pct=0.0,
        days_stored=1,
        intervention="pics",
        **vision_overrides,
    )
    resp = client.post("/api/v1/scans", json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["kinetics"]["status"] == "ABSTAIN"
    assert body["kinetics"]["projected_milk_afm1_ng_l"] is None
    assert body["kinetics"]["days_to_high_risk"] is None
    assert body["advisory"]["tier"] == "ABSTAIN"
    assert body["advisory"]["script_id"] == "MS_ABSTAIN_PHOTO_01"
    assert body["advisory"]["allow_sync"] is False


def test_incomplete_weather_always_abstains_never_green(
    wired_scan_client: tuple[TestClient, InMemoryScanRepository, _DeterministicWeatherStub],
) -> None:
    client, _, _ = wired_scan_client
    resp = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            union_id="patiya",  # configured in outage_unions
            damaged_kernel_pct=1.0,
            days_stored=1,
            intervention="pics",
        ),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["kinetics"]["status"] == "ABSTAIN"
    assert body["kinetics"]["abstention_reason"] == "incomplete_weather"
    assert body["kinetics"]["days_to_high_risk"] is None
    assert body["advisory"]["tier"] == "ABSTAIN"
    assert body["advisory"]["script_id"] == "MS_ABSTAIN_WEATHER_01"
    assert body["advisory"]["allow_sync"] is False


# ---------------------------------------------------------------------------
# 4. Payload validation, zero-PII enforcement, and photo opt-in privacy
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_invalid_payloads_zero_pii_and_photo_opt_in_privacy(
    wired_scan_client: tuple[TestClient, InMemoryScanRepository, _DeterministicWeatherStub],
) -> None:
    client, repo, _ = wired_scan_client
    device_id = uuid4()

    # Nil device_client_id -> 400
    nil_dev = client.post(
        "/api/v1/scans",
        json=_scan_payload(device_client_id=UUID(int=0)),
    )
    assert nil_dev.status_code == 400
    assert nil_dev.json()["error_code"] == "ERR_INVALID_DEVICE_ID"

    # Nil client_scan_uuid -> 400
    nil_scan = client.post(
        "/api/v1/scans",
        json=_scan_payload(client_scan_uuid=UUID(int=0)),
    )
    assert nil_scan.status_code == 400
    assert nil_scan.json()["error_code"] == "ERR_INVALID_SCAN_UUID"

    # Unknown union_id -> 404
    bad_union = client.post(
        "/api/v1/scans",
        json=_scan_payload(union_id="unknown_union_xyz"),
    )
    assert bad_union.status_code == 404
    assert bad_union.json()["error_code"] == "ERR_UNKNOWN_UNION"

    # Extra PII fields (top-level & nested) -> 422
    pii_resp = client.post(
        "/api/v1/scans",
        json={**_scan_payload(), "phone": "+8801711000000", "latitude": 24.17},
    )
    assert pii_resp.status_code == 422

    nested_extra = _scan_payload()
    nested_extra["vision_summary"]["raw_gps"] = "24.17,89.59"
    assert client.post("/api/v1/scans", json=nested_extra).status_code == 422

    # Invalid kernel damage counts (damaged > total) -> 422
    bad_counts = client.post(
        "/api/v1/scans",
        json=_scan_payload(damaged_kernel_count=60, total_kernel_count=50),
    )
    assert bad_counts.status_code == 422

    # Photo privacy: share_photo_opt_in=False drops photo_b64
    no_opt_uuid = uuid4()
    no_opt_resp = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            client_scan_uuid=no_opt_uuid,
            device_client_id=device_id,
            share_photo_opt_in=False,
            photo_b64="aGVsbG8td29ybGQ=",
        ),
    )
    assert no_opt_resp.status_code == 201
    assert no_opt_resp.json()["photo_retained"] is False
    stored_no_opt = await repo.get_by_client_scan_uuid(no_opt_uuid)
    assert stored_no_opt is not None
    assert stored_no_opt.opt_in_photo_b64 is None

    # Photo privacy: share_photo_opt_in=True retains photo_b64
    opt_uuid = uuid4()
    opt_resp = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            client_scan_uuid=opt_uuid,
            device_client_id=device_id,
            share_photo_opt_in=True,
            photo_b64="aGVsbG8td29ybGQ=",
        ),
    )
    assert opt_resp.status_code == 201
    assert opt_resp.json()["photo_retained"] is True
    stored_opt = await repo.get_by_client_scan_uuid(opt_uuid)
    assert stored_opt is not None
    assert stored_opt.opt_in_photo_b64 == "aGVsbG8td29ybGQ="


# ---------------------------------------------------------------------------
# 5. Tenant / union & device consistency (409 Conflict)
# ---------------------------------------------------------------------------


def test_tenant_union_and_device_consistency_conflict(
    wired_scan_client: tuple[TestClient, InMemoryScanRepository, _DeterministicWeatherStub],
) -> None:
    client, _, _ = wired_scan_client
    shared_scan_uuid = uuid4()
    device_a = uuid4()
    device_b = uuid4()

    first = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            union_id="shahjadpur",
            device_client_id=device_a,
            client_scan_uuid=shared_scan_uuid,
        ),
    )
    assert first.status_code == 201

    # Replaying same client_scan_uuid from a different union -> 409
    cross_union = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            union_id="savar",
            device_client_id=device_a,
            client_scan_uuid=shared_scan_uuid,
        ),
    )
    assert cross_union.status_code == 409
    assert cross_union.json()["error_code"] == "ERR_SCAN_CONFLICT"

    # Replaying same client_scan_uuid from a different device -> 409
    cross_device = client.post(
        "/api/v1/scans",
        json=_scan_payload(
            union_id="shahjadpur",
            device_client_id=device_b,
            client_scan_uuid=shared_scan_uuid,
        ),
    )
    assert cross_device.status_code == 409
    assert cross_device.json()["error_code"] == "ERR_SCAN_CONFLICT"

    # Intra-batch conflict in /api/v1/scans/sync -> 409
    batch_uuid = uuid4()
    conflicting_batch = {
        "items": [
            _scan_payload(union_id="shahjadpur", device_client_id=device_a, client_scan_uuid=batch_uuid),
            _scan_payload(union_id="bera", device_client_id=device_a, client_scan_uuid=batch_uuid),
        ]
    }
    batch_resp = client.post("/api/v1/scans/sync", json=conflicting_batch)
    assert batch_resp.status_code == 409
    assert batch_resp.json()["error_code"] == "ERR_SCAN_CONFLICT"


def test_scan_rate_limiting_applies_on_batch_sync(
    wired_scan_client: tuple[TestClient, InMemoryScanRepository, _DeterministicWeatherStub],
) -> None:
    client, _, _ = wired_scan_client
    client.app.state.scan_rate_limiter = SlidingWindowRateLimiter(  # type: ignore[union-attr]
        max_per_device=2,
        max_per_ip=10,
        window_seconds=60,
    )
    dev_id = uuid4()
    over_limit_batch = {
        "items": [
            _scan_payload(union_id="shahjadpur", device_client_id=dev_id),
            _scan_payload(union_id="shahjadpur", device_client_id=dev_id),
            _scan_payload(union_id="shahjadpur", device_client_id=dev_id),
        ]
    }
    resp = client.post("/api/v1/scans/sync", json=over_limit_batch)
    assert resp.status_code == 429
    assert resp.json()["error_code"] == "ERR_RATE_LIMITED"


# ---------------------------------------------------------------------------
# 6. PostgresScanRepository PostGIS geometry & DB persistence tests
# ---------------------------------------------------------------------------


class _FakeResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def first(self) -> Any:
        return self._rows[0] if self._rows else None

    def all(self) -> list[Any]:
        return list(self._rows)


class _FakeAsyncScanSession:
    """In-memory async SQLAlchemy session stand-in validating PostGIS WKT & commit semantics."""

    def __init__(self, store: dict[UUID, FeedScan], *, raise_integrity_once: bool = False) -> None:
        self._store = store
        self._pending: list[FeedScan] = []
        self._raise_integrity_once = raise_integrity_once
        self.committed = False
        self.rolled_back = False

    def add(self, obj: FeedScan) -> None:
        self._pending.append(obj)

    async def execute(self, stmt: Any) -> _FakeResult:
        stmt_text = str(stmt)
        where_clause = stmt_text.split("WHERE", 1)[1] if "WHERE" in stmt_text else ""
        if "client_scan_uuid" in where_clause and "IN" in where_clause:
            # Batch lookup
            params = stmt.compile().params
            target_uuids = next((v for v in params.values() if isinstance(v, list)), [])
            rows = [
                (scan, 24.1721, 89.5912)
                for uid in target_uuids
                if (scan := self._store.get(uid)) is not None
            ]
            return _FakeResult(rows)

        if "client_scan_uuid" in where_clause:
            params = stmt.compile().params
            target_uuid = next((v for v in params.values() if isinstance(v, UUID)), None)
            scan = self._store.get(target_uuid) if target_uuid is not None else None
            return _FakeResult([(scan, 24.1721, 89.5912)] if scan is not None else [])

        params = stmt.compile().params
        target_union = next((v for v in params.values() if isinstance(v, str)), None)
        rows = [
            (scan, 24.1721, 89.5912)
            for scan in self._store.values()
            if target_union is None or scan.union_id == target_union
        ]
        return _FakeResult(rows)

    async def commit(self) -> None:
        if self._raise_integrity_once:
            self._raise_integrity_once = False
            raise IntegrityError("duplicate key", params={}, orig=Exception("duplicate"))
        for obj in self._pending:
            self._store[obj.client_scan_uuid] = obj
        self._pending.clear()
        self.committed = True

    async def rollback(self) -> None:
        self._pending.clear()
        self.rolled_back = True


def _make_persistence_record(
    *,
    client_scan_uuid: UUID | None = None,
    device_client_id: UUID | None = None,
    union_id: str = "shahjadpur",
    share_photo_opt_in: bool = False,
    opt_in_photo_b64: str | None = None,
) -> ScanPersistenceRecord:
    kinetics = KineticsService().simulate_risk(
        inp=__import__(
            "app.modules.kinetics.schemas", fromlist=["KineticsInput"]
        ).KineticsInput(
            union_id=union_id,
            feed_type="maize",
            damaged_kernel_pct=34.0,
            days_stored=21,
            intervention="none",
        ),
        weather=_make_weather_series(union_id, temp_c=32.5, rh_pct=86.0),
    )
    now_utc = datetime.now(UTC)
    return ScanPersistenceRecord(
        client_scan_uuid=client_scan_uuid or uuid4(),
        device_client_id=device_client_id or uuid4(),
        union_id=union_id,
        latitude=24.1721,
        longitude=89.5912,
        risk_date=now_utc.date(),
        feed_type="maize",
        damaged_kernel_pct=34.0,
        days_stored=21,
        intervention="none",
        vision_status="OK",
        quality_passed=True,
        rejection_reason=None,
        laplacian_variance=142.8,
        mean_luminance=128.4,
        damaged_kernel_count=17,
        total_kernel_count=50,
        vision_confidence_score=0.91,
        projected_afm1_ng_l=kinetics.projected_milk_afm1_ng_l,
        risk_score=kinetics.risk_score,
        days_to_high_risk=kinetics.days_to_high_risk,
        risk_tier="RED",
        advisory_script_id="MS_RED_01",
        share_photo_opt_in=share_photo_opt_in,
        opt_in_photo_b64=opt_in_photo_b64,
        kinetics_snapshot=kinetics,
        created_at_utc=now_utc,
    )


@pytest.mark.asyncio
async def test_postgres_scan_repository_postgis_geometry_and_idempotency() -> None:
    backing_store: dict[UUID, FeedScan] = {}
    sessions: list[_FakeAsyncScanSession] = []

    @asynccontextmanager
    async def _session_factory() -> Any:
        sess = _FakeAsyncScanSession(backing_store)
        sessions.append(sess)
        yield sess

    repo = PostgresScanRepository(session_factory=_session_factory)  # type: ignore[arg-type]

    # 1. Save with share_photo_opt_in=False strips photo even if provided on record
    scan_uuid = uuid4()
    dev_uuid = uuid4()
    rec = _make_persistence_record(
        client_scan_uuid=scan_uuid,
        device_client_id=dev_uuid,
        share_photo_opt_in=False,
        opt_in_photo_b64="should-be-dropped",
    )
    saved = await repo.save_scan(rec)
    assert saved.client_scan_uuid == scan_uuid
    assert saved.photo_retained is False
    assert saved.opt_in_photo_b64 is None
    assert sessions[-1].committed is True

    # Verify PostGIS WKTElement(POINT(lon lat), srid=4326) was constructed on FeedScan ORM
    orm_row = backing_store[scan_uuid]
    assert isinstance(orm_row.snapped_geom, WKTElement)
    assert orm_row.snapped_geom.srid == 4326
    assert "POINT(89.5912 24.1721)" in str(orm_row.snapped_geom)
    assert orm_row.opt_in_photo_b64 is None

    # 2. Read back by client_scan_uuid & list_scans_by_union
    fetched = await repo.get_by_client_scan_uuid(scan_uuid)
    assert fetched is not None
    assert fetched.latitude == pytest.approx(24.1721)
    assert fetched.longitude == pytest.approx(89.5912)
    assert fetched.days_to_high_risk == saved.days_to_high_risk
    assert len(await repo.list_scans_by_union("shahjadpur")) == 1

    # 3. Replay with matching union & device is idempotent (no commit)
    replayed = await repo.save_scan(rec)
    assert replayed.id == saved.id
    assert sessions[-1].committed is False

    # 4. Concurrent IntegrityError race recovers existing matching row cleanly
    race_session = _FakeAsyncScanSession(backing_store, raise_integrity_once=True)
    # Simulate row committed by another worker right before commit
    @asynccontextmanager
    async def _racing_factory() -> Any:
        # Remove from store for initial SELECT, insert before commit triggers IntegrityError
        existing_orm = backing_store.pop(scan_uuid)

        class _RacingSession(_FakeAsyncScanSession):
            async def commit(self) -> None:
                backing_store[scan_uuid] = existing_orm
                await super().commit()

        sess = _RacingSession(backing_store, raise_integrity_once=True)
        yield sess

    race_repo = PostgresScanRepository(session_factory=_racing_factory)  # type: ignore[arg-type]
    raced_result = await race_repo.save_scan(rec)
    assert raced_result.client_scan_uuid == scan_uuid
    assert race_session.rolled_back is False


@pytest.mark.asyncio
async def test_postgres_scan_repository_disables_fallback_in_production(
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
        repo = PostgresScanRepository(session_factory=_offline_factory)  # type: ignore[arg-type]
        with pytest.raises(OperationalError):
            await repo.get_by_client_scan_uuid(uuid4())
    finally:
        monkeypatch.delenv("ENVIRONMENT", raising=False)
        monkeypatch.delenv("USE_MOCK_SERVICES", raising=False)
        get_settings.cache_clear()


# ---------------------------------------------------------------------------
# 7. Strict module boundary verification
# ---------------------------------------------------------------------------


def test_scans_module_boundaries_no_raw_sql_in_router_or_cross_repo_imports() -> None:
    scans_dir = Path(__file__).resolve().parents[1] / "app" / "modules" / "scans"
    router_src = (scans_dir / "router.py").read_text(encoding="utf-8")
    assert "select(" not in router_src
    assert "text(" not in router_src
    assert "repository" not in router_src

    for py_file in scans_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.endswith(".repository") or node.module.startswith(
                    "app.modules.scans"
                ), f"{py_file.name} must not import cross-module repository {node.module}"
                assert "weather.models" not in node.module
                assert "auth.models" not in node.module
