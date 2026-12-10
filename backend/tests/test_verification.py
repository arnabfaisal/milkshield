"""Unit, security, pHash/Ed25519, repository/PostGIS, and FastAPI integration tests for verification."""

from __future__ import annotations

import ast
import base64
import random
from collections.abc import Generator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from geoalchemy2.elements import WKTElement
from nacl.signing import SigningKey
from PIL import Image, ImageDraw
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.db.seed_unions import BANGLADESH_DAIRY_UNIONS
from app.main import create_app
from app.modules.verification.kernel_inspector import KernelInspection
from app.modules.verification.models import LotPassport, SecurityAuditLog
from app.modules.verification.repository import (
    GENESIS_LEDGER_DIGEST,
    InMemoryVerificationRepository,
    PostgresVerificationRepository,
)
from app.modules.verification.schemas import (
    AuditLogCreateInput,
    LotPassportPersistenceInput,
)
from app.modules.verification.service import (
    VerificationService,
    compute_image_phash_hex,
    get_verification_repository,
    get_verification_service,
    phash_hamming_distance,
)
from app.modules.weather.schemas import UnionCentroidCoordinates

_CENTROID_BY_UNION = {
    u.union_id: UnionCentroidCoordinates(
        union_id=u.union_id,
        latitude=u.latitude,
        longitude=u.longitude,
    )
    for u in BANGLADESH_DAIRY_UNIONS
}


class _FakeKernelInspector:
    """Deterministic stand-in for the ONNX YOLO kernel check (synthetic test images)."""

    def __init__(self, kernel_count: int = 20, unhealthy_count: int = 0) -> None:
        self.kernel_count = kernel_count
        self.unhealthy_count = unhealthy_count

    def inspect(self, image_b64: str) -> KernelInspection:
        pct = round(self.unhealthy_count / self.kernel_count * 100, 1) if self.kernel_count else 0.0
        return KernelInspection(
            kernel_count=self.kernel_count,
            unhealthy_count=self.unhealthy_count,
            damage_pct=pct,
            model_version="test-yolo",
        )


class _WeatherCoordsStub:
    async def get_union_coordinates(self, union_id: str) -> UnionCentroidCoordinates | None:
        return _CENTROID_BY_UNION.get(union_id)


def _make_tray_png_b64(seed: int, *, size: tuple[int, int] = (96, 96)) -> str:
    """Create a deterministic textured tray PNG image with rich DCT frequencies."""
    rng = random.Random(seed)
    img = Image.new("RGB", size)
    pixels = [
        (rng.randint(15, 240), rng.randint(15, 240), rng.randint(15, 240))
        for _ in range(size[0] * size[1])
    ]
    img.putdata(pixels)
    draw = ImageDraw.Draw(img)
    draw.rectangle([8, 8, size[0] // 2, size[1] // 2], fill=(rng.randint(0, 255), 80, 40))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _recompress_resize_b64(png_b64: str) -> str:
    """Simulate camera re-upload: resize down, re-encode as lossy JPEG quality=55."""
    raw = base64.b64decode(png_b64)
    with Image.open(BytesIO(raw)) as img:
        resized = img.resize((64, 64), Image.Resampling.BILINEAR).resize(
            (96, 96), Image.Resampling.BILINEAR
        )
        buf = BytesIO()
        resized.save(buf, format="JPEG", quality=55)
    return base64.b64encode(buf.getvalue()).decode("ascii")


@pytest.fixture()
def wired_verification_client(
    ephemeral_ed25519_keypair: tuple[str, str],
) -> Generator[
    tuple[TestClient, InMemoryVerificationRepository, VerificationService], None, None
]:
    priv_b64, pub_b64 = ephemeral_ed25519_keypair
    repo = InMemoryVerificationRepository()
    service = VerificationService(
        repository=repo,
        weather_service=_WeatherCoordsStub(),  # type: ignore[arg-type]
        private_key_b64=priv_b64,
        public_key_b64=pub_b64,
        environment="test",
        kernel_inspector=_FakeKernelInspector(),
    )
    app = create_app()
    app.dependency_overrides[get_verification_repository] = lambda: repo
    app.dependency_overrides[get_verification_service] = lambda: service
    with TestClient(app) as test_client:
        yield test_client, repo, service
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# 1. Happy-path issuance, ledger chaining, & public QR verification
# ---------------------------------------------------------------------------


def test_issue_and_public_verify_roundtrip_and_ledger_chaining(
    wired_verification_client: tuple[TestClient, InMemoryVerificationRepository, VerificationService],
    feed_mill_headers: dict[str, str],
    processor_headers: dict[str, str],
) -> None:
    client, _, _ = wired_verification_client
    now = datetime.now(UTC)

    # First passport chains off genesis digest
    resp1 = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={
            "lot_id": "MS-BD-2026-1001",
            "union_id": "shahjadpur",
            "feed_mill_id": "sirajganj-mill-01",
            "verdict_tier": "GREEN",
            "damage_pct": 2.4,
            "attestation_mode": "live_camera",
            "image_b64": _make_tray_png_b64(1001),
            "captured_at_utc": now.isoformat(),
            "capture_latitude": 24.175,
            "capture_longitude": 89.595,
        },
    )
    assert resp1.status_code == 201
    p1 = resp1.json()
    assert len(p1["phash_hex"]) == 16
    assert p1["prev_ledger_digest_sha256"] == GENESIS_LEDGER_DIGEST
    assert p1["qr_verify_url"] == "/verify/MS-BD-2026-1001"

    # Second passport (processor role allowed) chains off p1's ledger digest
    resp2 = client.post(
        "/api/v1/verify/issue",
        headers=processor_headers,
        json={
            "lot_id": "MS-BD-2026-1002",
            "union_id": "savar",
            "feed_mill_id": "dhaka-mill-02",
            "verdict_tier": "AMBER",
            "damage_pct": 14.2,
            "attestation_mode": "live_camera",
            "image_b64": _make_tray_png_b64(2002),
        },
    )
    assert resp2.status_code == 201
    p2 = resp2.json()
    assert p2["prev_ledger_digest_sha256"] == p1["ledger_digest_sha256"]
    assert p2["phash_hex"] != p1["phash_hex"]

    # Public verification (zero auth headers) validates Ed25519 signature cleanly
    verify1 = client.get("/api/v1/verify/MS-BD-2026-1001")
    assert verify1.status_code == 200
    v1_body = verify1.json()
    assert v1_body["status"] == "VALID"
    assert v1_body["verdict_tier"] == "GREEN"
    assert v1_body["latitude"] == pytest.approx(24.1721)
    assert v1_body["longitude"] == pytest.approx(89.5912)
    assert v1_body["audit_logs"][0]["event_type"] == "PASS"

    # Unknown lot_id -> NOT_FOUND
    missing = client.get("/api/v1/verify/MS-BD-DOES-NOT-EXIST")
    assert missing.status_code == 200
    assert missing.json()["status"] == "NOT_FOUND"


# ---------------------------------------------------------------------------
# 2. pHash duplicate-tray detection & live-camera / GPS / time attestation
# ---------------------------------------------------------------------------


def test_phash_duplicate_and_recompressed_photo_blocked_with_audit_log(
    wired_verification_client: tuple[TestClient, InMemoryVerificationRepository, VerificationService],
    feed_mill_headers: dict[str, str],
) -> None:
    client, _, _ = wired_verification_client
    original_img_b64 = _make_tray_png_b64(3003)
    recompressed_img_b64 = _recompress_resize_b64(original_img_b64)

    dist = phash_hamming_distance(
        compute_image_phash_hex(original_img_b64),
        compute_image_phash_hex(recompressed_img_b64),
    )
    assert dist <= 5

    first = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={
            "lot_id": "MS-BD-2026-3003",
            "union_id": "shahjadpur",
            "feed_mill_id": "sirajganj-mill-01",
            "verdict_tier": "GREEN",
            "damage_pct": 1.8,
            "attestation_mode": "live_camera",
            "image_b64": original_img_b64,
        },
    )
    assert first.status_code == 201

    # Exact replay under new lot_id -> 409 ERR_PHASH_DUPLICATE
    exact_replay = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={
            "lot_id": "MS-BD-2026-3004",
            "union_id": "bera",
            "feed_mill_id": "sirajganj-mill-01",
            "verdict_tier": "GREEN",
            "damage_pct": 1.8,
            "attestation_mode": "live_camera",
            "image_b64": original_img_b64,
        },
    )
    assert exact_replay.status_code == 409
    assert exact_replay.json()["error_code"] == "ERR_PHASH_DUPLICATE"

    # Resized & JPEG-recompressed near-duplicate under new lot_id -> 409 ERR_PHASH_DUPLICATE
    recompressed_replay = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={
            "lot_id": "MS-BD-2026-3005",
            "union_id": "bera",
            "feed_mill_id": "sirajganj-mill-01",
            "verdict_tier": "GREEN",
            "damage_pct": 1.8,
            "attestation_mode": "live_camera",
            "image_b64": recompressed_img_b64,
        },
    )
    assert recompressed_replay.status_code == 409
    assert recompressed_replay.json()["error_code"] == "ERR_PHASH_DUPLICATE"

    # Audit log on original lot records PHASH_BLOCKED attempts
    verified = client.get("/api/v1/verify/MS-BD-2026-3003").json()
    blocked_events = [a for a in verified["audit_logs"] if a["event_type"] == "PHASH_BLOCKED"]
    assert len(blocked_events) == 2
    assert blocked_events[0]["hamming_distance"] == 0
    assert blocked_events[1]["hamming_distance"] <= 5


def test_attestation_blocks_gallery_stale_timestamp_gps_mismatch_and_corrupt_image(
    wired_verification_client: tuple[TestClient, InMemoryVerificationRepository, VerificationService],
    feed_mill_headers: dict[str, str],
) -> None:
    client, _, _ = wired_verification_client
    base = {
        "lot_id": "MS-BD-2026-4001",
        "union_id": "shahjadpur",
        "feed_mill_id": "sirajganj-mill-01",
        "verdict_tier": "GREEN",
        "damage_pct": 2.0,
        "attestation_mode": "live_camera",
        "image_b64": _make_tray_png_b64(4001),
    }

    # 1. Gallery upload blocked -> 400
    gallery = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={**base, "attestation_mode": "gallery_upload"},
    )
    assert gallery.status_code == 400
    assert gallery.json()["error_code"] == "ERR_GALLERY_UPLOAD_BLOCKED"

    # 2. Stale capture timestamp (> 15 minutes ago) -> 400
    stale_ts = (datetime.now(UTC) - timedelta(minutes=30)).isoformat()
    stale = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={**base, "captured_at_utc": stale_ts},
    )
    assert stale.status_code == 400
    assert stale.json()["error_code"] == "ERR_STALE_CAPTURE_TIMESTAMP"

    # 3. GPS mismatch (~290 km away in Chattogram while claiming Shahjadpur) -> 400
    gps_bad = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={**base, "capture_latitude": 22.295, "capture_longitude": 91.979},
    )
    assert gps_bad.status_code == 400
    assert gps_bad.json()["error_code"] == "ERR_GPS_ATTESTATION_MISMATCH"

    # 4. Partial GPS pair -> 422
    partial_gps = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={**base, "capture_latitude": 24.17},
    )
    assert partial_gps.status_code == 422

    # 5. Corrupt image bytes -> 400 ERR_INVALID_IMAGE
    corrupt_img = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={**base, "image_b64": base64.b64encode(b"not-an-image").decode("ascii")},
    )
    assert corrupt_img.status_code == 400
    assert corrupt_img.json()["error_code"] == "ERR_INVALID_IMAGE"


# ---------------------------------------------------------------------------
# 3. Ed25519 tamper detection & env-var key management
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ed25519_tamper_detection_catches_altered_lot_score_and_signature(
    wired_verification_client: tuple[TestClient, InMemoryVerificationRepository, VerificationService],
    feed_mill_headers: dict[str, str],
) -> None:
    client, repo, _ = wired_verification_client
    lot_id = "MS-BD-2026-5001"

    issued = client.post(
        "/api/v1/verify/issue",
        headers=feed_mill_headers,
        json={
            "lot_id": lot_id,
            "union_id": "shahjadpur",
            "feed_mill_id": "sirajganj-mill-01",
            "verdict_tier": "RED",
            "damage_pct": 34.0,
            "attestation_mode": "live_camera",
            "image_b64": _make_tray_png_b64(5001),
        },
    )
    assert issued.status_code == 201
    assert client.get(f"/api/v1/verify/{lot_id}").json()["status"] == "VALID"

    # Red-team non-destructive simulation check
    sim_tamper = client.post(
        "/api/v1/verify/simulate",
        headers=feed_mill_headers,
        json={"lot_id": lot_id, "mode": "tamper_payload"},
    )
    assert sim_tamper.status_code == 200
    assert sim_tamper.json()["status"] == "INVALID_SIGNATURE"
    # Stored record remains untouched & VALID
    assert client.get(f"/api/v1/verify/{lot_id}").json()["status"] == "VALID"

    # Direct tampering in persistence:
    original = await repo.get_passport(lot_id)
    assert original is not None

    # A. Alter verdict_tier (RED -> GREEN)
    repo._passports[lot_id] = original.model_copy(update={"verdict_tier": "GREEN"})
    v_tier = client.get(f"/api/v1/verify/{lot_id}").json()
    assert v_tier["status"] == "INVALID_SIGNATURE"
    assert v_tier["audit_logs"][-1]["event_type"] == "TAMPER_DETECTED"

    # B. Alter damage_pct score (34.0 -> 2.0)
    repo._passports[lot_id] = original.model_copy(update={"damage_pct": 2.0})
    assert client.get(f"/api/v1/verify/{lot_id}").json()["status"] == "INVALID_SIGNATURE"

    # C. Alter canonical JSON payload directly without valid signature
    tampered_json = original.canonical_payload_json.replace('"RED"', '"GREEN"')
    repo._passports[lot_id] = original.model_copy(update={"canonical_payload_json": tampered_json})
    assert client.get(f"/api/v1/verify/{lot_id}").json()["status"] == "INVALID_SIGNATURE"

    # D. Alter Ed25519 signature bytes
    bad_sig = base64.b64encode(b"x" * 64).decode("ascii")
    repo._passports[lot_id] = original.model_copy(update={"ed25519_signature_b64": bad_sig})
    assert client.get(f"/api/v1/verify/{lot_id}").json()["status"] == "INVALID_SIGNATURE"


def test_ed25519_env_var_loading_and_production_guardrails(
    monkeypatch: pytest.MonkeyPatch,
    ephemeral_ed25519_keypair: tuple[str, str],
) -> None:
    priv_b64, pub_b64 = ephemeral_ed25519_keypair

    # 1. Missing private key in production raises RuntimeError
    with pytest.raises(RuntimeError):
        VerificationService(
            repository=InMemoryVerificationRepository(),
            weather_service=_WeatherCoordsStub(),  # type: ignore[arg-type]
            private_key_b64="",
            environment="production",
            use_mock_services=False,
        )

    # 2. Mismatched public/private keypair raises RuntimeError
    other_pub = base64.b64encode(bytes(SigningKey.generate().verify_key)).decode("ascii")
    with pytest.raises(RuntimeError):
        VerificationService(
            repository=InMemoryVerificationRepository(),
            weather_service=_WeatherCoordsStub(),  # type: ignore[arg-type]
            private_key_b64=priv_b64,
            public_key_b64=other_pub,
            environment="test",
        )

    # 3. Loads exact keypair from environment variables via Settings
    monkeypatch.setenv("MILKSHIELD_ED25519_PRIVATE_KEY_B64", priv_b64)
    monkeypatch.setenv("MILKSHIELD_ED25519_PUBLIC_KEY_B64", pub_b64)
    get_settings.cache_clear()
    try:
        svc = VerificationService(
            repository=InMemoryVerificationRepository(),
            weather_service=_WeatherCoordsStub(),  # type: ignore[arg-type]
        )
        assert svc.verify_key_b64 == pub_b64
    finally:
        monkeypatch.delenv("MILKSHIELD_ED25519_PRIVATE_KEY_B64", raising=False)
        monkeypatch.delenv("MILKSHIELD_ED25519_PUBLIC_KEY_B64", raising=False)
        get_settings.cache_clear()


# ---------------------------------------------------------------------------
# 4. RBAC & tenant scoping enforcement
# ---------------------------------------------------------------------------


def test_verification_rbac_and_tenant_scoping(
    wired_verification_client: tuple[TestClient, InMemoryVerificationRepository, VerificationService],
    farmer_headers: dict[str, str],
    cooperative_headers: dict[str, str],
    feed_mill_headers: dict[str, str],
    processor_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    client, _, _ = wired_verification_client

    def _payload(lot_id: str, union_id: str, seed: int) -> dict[str, Any]:
        return {
            "lot_id": lot_id,
            "union_id": union_id,
            "feed_mill_id": "mill-01",
            "verdict_tier": "GREEN",
            "damage_pct": 2.0,
            "attestation_mode": "live_camera",
            "image_b64": _make_tray_png_b64(seed),
        }

    # Unauthenticated -> 401
    assert client.post("/api/v1/verify/issue", json=_payload("MS-BD-2026-6001", "shahjadpur", 6001)).status_code == 401

    # Farmer & Cooperative -> 403
    assert (
        client.post(
            "/api/v1/verify/issue",
            json=_payload("MS-BD-2026-6001", "shahjadpur", 6001),
            headers=farmer_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/verify/issue",
            json=_payload("MS-BD-2026-6001", "shahjadpur", 6001),
            headers=cooperative_headers,
        ).status_code
        == 403
    )

    # Feed mill outside its union scope (patiya) -> 403
    assert (
        client.post(
            "/api/v1/verify/issue",
            json=_payload("MS-BD-2026-6002", "patiya", 6002),
            headers=feed_mill_headers,
        ).status_code
        == 403
    )

    # Feed mill, Processor, Admin succeed for authorized unions
    assert (
        client.post(
            "/api/v1/verify/issue",
            json=_payload("MS-BD-2026-6003", "shahjadpur", 6003),
            headers=feed_mill_headers,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/verify/issue",
            json=_payload("MS-BD-2026-6004", "savar", 6004),
            headers=processor_headers,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/verify/issue",
            json=_payload("MS-BD-2026-6005", "patiya", 6005),
            headers=admin_headers,
        ).status_code
        == 201
    )


# ---------------------------------------------------------------------------
# 5. PostgresVerificationRepository PostGIS + Audit Log persistence tests
# ---------------------------------------------------------------------------


class _FakeResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def first(self) -> Any:
        return self._rows[0] if self._rows else None

    def all(self) -> list[Any]:
        return list(self._rows)


class _FakeAsyncVerificationSession:
    def __init__(
        self,
        passports: dict[str, LotPassport],
        audits: dict[str, list[SecurityAuditLog]],
    ) -> None:
        self._passports = passports
        self._audits = audits
        self._pending: list[Any] = []
        self.committed = False

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    async def scalar(self, stmt: Any) -> Any:
        stmt_text = str(stmt)
        if "ledger_digest_sha256" in stmt_text:
            if not self._passports:
                return None
            latest = max(self._passports.values(), key=lambda p: p.issued_at_utc)
            return latest.ledger_digest_sha256
        params = stmt.compile().params
        lot_id = next((v for v in params.values() if isinstance(v, str)), None)
        return lot_id if lot_id in self._passports else None

    async def scalars(self, stmt: Any) -> _FakeResult:
        params = stmt.compile().params
        lot_id = next((v for v in params.values() if isinstance(v, str)), None)
        return _FakeResult(self._audits.get(lot_id or "", []))

    async def execute(self, stmt: Any) -> _FakeResult:
        stmt_text = str(stmt)
        if "WHERE" not in stmt_text:
            return _FakeResult([(p.lot_id, p.phash_hex) for p in self._passports.values()])
        params = stmt.compile().params
        lot_id = next((v for v in params.values() if isinstance(v, str)), None)
        p = self._passports.get(lot_id or "")
        return _FakeResult([(p, 24.1721, 89.5912)] if p is not None else [])

    async def commit(self) -> None:
        for obj in self._pending:
            if isinstance(obj, LotPassport):
                self._passports[obj.lot_id] = obj
            elif isinstance(obj, SecurityAuditLog):
                self._audits.setdefault(obj.lot_id, []).append(obj)
        self._pending.clear()
        self.committed = True

    async def rollback(self) -> None:
        self._pending.clear()


@pytest.mark.asyncio
async def test_postgres_verification_repository_postgis_and_audit_logs() -> None:
    passports: dict[str, LotPassport] = {}
    audits: dict[str, list[SecurityAuditLog]] = {}

    @asynccontextmanager
    async def _session_factory() -> Any:
        yield _FakeAsyncVerificationSession(passports, audits)

    repo = PostgresVerificationRepository(session_factory=_session_factory)  # type: ignore[arg-type]
    now = datetime.now(UTC)

    record = LotPassportPersistenceInput(
        lot_id="MS-BD-2026-7701",
        union_id="shahjadpur",
        feed_mill_id="sirajganj-mill-01",
        submitted_by=uuid4(),
        latitude=24.1721,
        longitude=89.5912,
        phash_hex="a1b2c3d4e5f60718",
        verdict_tier="GREEN",
        damage_pct=2.5,
        attestation_mode="live_camera",
        captured_at_utc=now,
        canonical_payload_json='{"lot_id":"MS-BD-2026-7701"}',
        ed25519_signature_b64="ZmFrZS1zaWduYXR1cmUtYnl0ZXM=",
        ledger_digest_sha256="a" * 64,
        prev_ledger_digest_sha256=GENESIS_LEDGER_DIGEST,
        issued_at_utc=now,
    )
    audit = AuditLogCreateInput(
        lot_id="MS-BD-2026-7701",
        event_type="PASS",
        hamming_distance=None,
        detail="Verified cleanly.",
        created_at_utc=now,
    )
    saved = await repo.create_passport(record, audit)
    assert saved.lot_id == "MS-BD-2026-7701"
    assert isinstance(passports["MS-BD-2026-7701"].snapped_geom, WKTElement)
    assert passports["MS-BD-2026-7701"].snapped_geom.srid == 4326
    assert await repo.list_phashes() == [("MS-BD-2026-7701", "a1b2c3d4e5f60718")]
    assert await repo.get_latest_ledger_digest() == "a" * 64

    await repo.append_audit_log(
        AuditLogCreateInput(
            lot_id="MS-BD-2026-7701",
            event_type="PHASH_BLOCKED",
            hamming_distance=2,
            detail="Duplicate tray attempt blocked.",
            created_at_utc=now,
        )
    )
    fetched = await repo.get_passport("MS-BD-2026-7701")
    assert fetched is not None
    assert len(fetched.audit_logs) == 2
    assert fetched.audit_logs[1].event_type == "PHASH_BLOCKED"


@pytest.mark.asyncio
async def test_postgres_verification_repository_disables_fallback_in_production(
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
        repo = PostgresVerificationRepository(session_factory=_offline_factory)  # type: ignore[arg-type]
        with pytest.raises(OperationalError):
            await repo.get_passport("MS-BD-2026-8841")
    finally:
        monkeypatch.delenv("ENVIRONMENT", raising=False)
        monkeypatch.delenv("USE_MOCK_SERVICES", raising=False)
        get_settings.cache_clear()


def test_verification_module_boundaries_no_raw_sql_or_cross_repo_imports() -> None:
    ver_dir = Path(__file__).resolve().parents[1] / "app" / "modules" / "verification"
    router_src = (ver_dir / "router.py").read_text(encoding="utf-8")
    assert "select(" not in router_src
    assert "text(" not in router_src
    assert "repository" not in router_src

    for py_file in ver_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.endswith(".repository") or node.module.startswith(
                    "app.modules.verification"
                ), f"{py_file.name} must not import cross-module repository {node.module}"
                assert "weather.models" not in node.module
                assert "auth.models" not in node.module
