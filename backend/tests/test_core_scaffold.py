"""Baseline verification suite for Milestone 0 / Phase 1 core scaffold."""

from __future__ import annotations

import base64
import json
import random
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.db.base import Base, import_all_models
from app.db.seed_unions import BANGLADESH_DAIRY_UNIONS
from app.modules.advisory.constants_scripts import ADVISORY_SCRIPTS

REPO_ROOT = Path(__file__).resolve().parents[2]
ADVISORIES_JSON_PATH = REPO_ROOT / "docs" / "contracts" / "advisories.v1.json"


def _make_patterned_png_b64(seed: int) -> str:
    rng = random.Random(seed)
    img = Image.new("RGB", (64, 64))
    pixels = [
        (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
        for _ in range(64 * 64)
    ]
    img.putdata(pixels)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_health_endpoints(client: TestClient) -> None:
    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "milkshield-backend"


def test_advisory_registry_matches_canonical_contract_and_safety_invariants(
    client: TestClient,
) -> None:
    resp = client.get("/api/v1/advisories/registry")
    assert resp.status_code == 200
    api_data = resp.json()
    disk_data = json.loads(ADVISORIES_JSON_PATH.read_text(encoding="utf-8"))

    assert api_data["disclaimer_text"] == disk_data["disclaimer_text"]
    assert set(api_data["scripts"].keys()) == set(disk_data["scripts"].keys())
    for script_id, disk_entry in disk_data["scripts"].items():
        api_entry = api_data["scripts"][script_id]
        for key in ("tier", "badge_label", "audio_asset_path", "bangla_text", "english_text", "allow_sync"):
            assert api_entry[key] == disk_entry[key]

        # Constitutional invariant: never claim feed or milk is "toxin-free" or "100% safe"
        combined_text = f"{api_entry['english_text']} {api_entry['bangla_text']} {api_entry['disclaimer_text']}".lower()
        assert "toxin-free" not in combined_text
        assert "100% safe" not in combined_text


def test_scan_abstention_and_privacy_invariants(client: TestClient) -> None:
    # 1. Blurry photo MUST abstain and never default to GREEN
    blurry_payload = {
        "client_scan_uuid": str(uuid4()),
        "device_client_id": str(uuid4()),
        "union_id": "sherpur",
        "feed_type": "maize",
        "vision_summary": {
            "status": "ABSTAIN",
            "quality_passed": False,
            "rejection_reason": "BLUR",
            "damaged_kernel_pct": 0.0,
            "model_version": "yolov11n-maize-int8-v1.0",
        },
        "days_stored": 4,
        "intervention": "none",
        "share_photo_opt_in": False,
        "photo_b64": "should-not-be-retained",
    }
    resp = client.post("/api/v1/scans", json=blurry_payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["advisory"]["tier"] == "ABSTAIN"
    assert body["advisory"]["script_id"] == "MS_ABSTAIN_PHOTO_01"
    assert body["advisory"]["allow_sync"] is False
    assert body["photo_retained"] is False

    # 2. Missing weather history MUST abstain and never default to GREEN
    from app.modules.weather.schemas import UnionWeatherSeries
    from app.modules.weather.service import get_weather_service

    class _OutageWeatherStub:
        async def union_exists(self, union_id: str) -> bool:
            return union_id == "sherpur"

        async def get_union_weather_series(self, union_id: str) -> UnionWeatherSeries:
            return UnionWeatherSeries(
                union_id=union_id,
                status="incomplete_weather",
                fetched_at_utc=None,
                mean_temp_c=None,
                mean_rh_pct=None,
                hourly_series=[],
            )

    original_weather_override = client.app.dependency_overrides[get_weather_service]  # type: ignore[union-attr]
    client.app.dependency_overrides[get_weather_service] = lambda: _OutageWeatherStub()  # type: ignore[union-attr]
    try:
        outage_payload = {
            "client_scan_uuid": str(uuid4()),
            "device_client_id": str(uuid4()),
            "union_id": "sherpur",
            "feed_type": "maize",
            "vision_summary": {
                "status": "OK",
                "quality_passed": True,
                "rejection_reason": None,
                "damaged_kernel_pct": 3.0,
                "model_version": "yolov11n-maize-int8-v1.0",
            },
            "days_stored": 4,
            "intervention": "none",
            "share_photo_opt_in": False,
        }
        outage_resp = client.post("/api/v1/scans", json=outage_payload)
        assert outage_resp.status_code == 201
        outage_body = outage_resp.json()
        assert outage_body["kinetics"]["status"] == "ABSTAIN"
        assert outage_body["advisory"]["tier"] == "ABSTAIN"
        assert outage_body["advisory"]["script_id"] == "MS_ABSTAIN_WEATHER_01"
    finally:
        client.app.dependency_overrides[get_weather_service] = original_weather_override  # type: ignore[union-attr]


def test_dashboard_rbac_and_village_privacy(
    client: TestClient,
    processor_headers: dict[str, str],
    farmer_headers: dict[str, str],
) -> None:
    # Unauthenticated -> 401
    assert client.get("/api/v1/dashboard/overview").status_code == 401
    # Farmer role -> 403 Forbidden
    assert client.get("/api/v1/dashboard/overview", headers=farmer_headers).status_code == 403

    # Processor role -> 200 with 6 Bangladesh dairy hubs sorted descending by AFM1
    resp = client.get("/api/v1/dashboard/overview", headers=processor_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["villages"]) == 6
    afm1_values = [v["projected_afm1_ng_l"] for v in data["villages"]]
    assert afm1_values == sorted(afm1_values, reverse=True)
    # Zero smallholder PII fields
    serialized = json.dumps(data)
    assert "device_client_id" not in serialized
    assert "phone" not in serialized


def test_verification_ed25519_and_rbac(
    client: TestClient,
    feed_mill_headers: dict[str, str],
    farmer_headers: dict[str, str],
) -> None:
    demo_issue = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={
            "lot_id": "MS-BD-2026-8841",
            "union_id": "shahjadpur",
            "feed_mill_id": "sirajganj-coop-mill-01",
            "verdict_tier": "RED",
            "damage_pct": 34.0,
            "attestation_mode": "live_camera",
            "image_b64": _make_patterned_png_b64(8841),
        },
    )
    assert demo_issue.status_code == 201

    # Public QR check works without auth
    verify_resp = client.get("/api/v1/verify/MS-BD-2026-8841")
    assert verify_resp.status_code == 200
    assert verify_resp.json()["status"] == "VALID"

    # Red-team tamper simulation
    tamper_resp = client.post(
        "/api/v1/verify/simulate",
        json={"lot_id": "MS-BD-2026-8841", "mode": "tamper_payload"},
        headers=feed_mill_headers,
    )
    assert tamper_resp.status_code == 200
    assert tamper_resp.json()["status"] == "INVALID_SIGNATURE"

    # Issuance blocked for farmer role
    issue_payload = {
        "lot_id": "MS-BD-2026-9901",
        "union_id": "shahjadpur",
        "feed_mill_id": "mill-01",
        "verdict_tier": "GREEN",
        "damage_pct": 3.0,
        "attestation_mode": "live_camera",
        "image_b64": _make_patterned_png_b64(9901),
    }
    assert client.post("/api/v1/verify/issue", json=issue_payload, headers=farmer_headers).status_code == 403

    # Gallery upload blocked even for feed_mill
    gallery_payload = {**issue_payload, "attestation_mode": "gallery_upload"}
    assert client.post("/api/v1/verify/issue", json=gallery_payload, headers=feed_mill_headers).status_code == 400

    # Valid live_camera issuance succeeds
    ok_resp = client.post("/api/v1/verify/issue", json=issue_payload, headers=feed_mill_headers)
    assert ok_resp.status_code == 201
    assert ok_resp.json()["attestation_mode"] == "live_camera"


def test_orm_metadata_and_seed_unions_complete() -> None:
    import_all_models()
    expected_tables = {
        "dairy_unions",
        "users",
        "weather_cache",
        "feed_scans",
        "lab_calibrations",
        "alert_dispatches",
        "lot_passports",
        "security_audit_logs",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))
    assert len(BANGLADESH_DAIRY_UNIONS) == 6
    assert len(ADVISORY_SCRIPTS) == 6

    # Verify PostgreSQL DDL compiles cleanly for every table
    pg_dialect = postgresql.dialect()
    for table_name in expected_tables:
        ddl = str(CreateTable(Base.metadata.tables[table_name]).compile(dialect=pg_dialect))
        assert table_name in ddl


def test_all_64_districts_are_selectable_areas_with_bangladesh_coordinates() -> None:
    from app.db.seed_unions import ALL_FARMER_AREAS, BANGLADESH_DISTRICT_AREAS
    from app.modules.scans.service import _SEED_COORDS as scan_coords
    from app.modules.weather.repository import _SEED_CENTROID_MAP as weather_coords

    assert len(BANGLADESH_DISTRICT_AREAS) == 64
    ids = [area.union_id for area in ALL_FARMER_AREAS]
    assert len(ids) == len(set(ids)) == 70
    for area in BANGLADESH_DISTRICT_AREAS:
        assert area.union_id.startswith("dist_")
        assert 20.5 < area.latitude < 26.7 and 88.0 < area.longitude < 92.7, area
        assert area.smallholder_count == 0  # no unverified farm counts
        assert area.union_id in weather_coords and area.union_id in scan_coords


def test_api_docs_hidden_in_production(monkeypatch) -> None:
    from nacl.signing import SigningKey

    from app.core.config import get_settings
    from app.main import create_app

    seed = SigningKey.generate()
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("USE_MOCK_SERVICES", "false")
    monkeypatch.setenv(
        "MILKSHIELD_ED25519_PRIVATE_KEY_B64", base64.b64encode(bytes(seed)).decode()
    )
    monkeypatch.setenv(
        "MILKSHIELD_ED25519_PUBLIC_KEY_B64",
        base64.b64encode(bytes(seed.verify_key)).decode(),
    )
    get_settings.cache_clear()
    try:
        app = create_app()
        paths = {getattr(route, "path", None) for route in app.routes}
        assert {"/docs", "/redoc", "/openapi.json"}.isdisjoint(paths)
        assert "/health" in paths
    finally:
        get_settings.cache_clear()


def test_api_docs_available_in_development(client: TestClient) -> None:
    assert client.get("/openapi.json").status_code == 200
