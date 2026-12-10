"""Unit and FastAPI security tests for MilkShield JWT RBAC, tenant scoping, and field access."""

from __future__ import annotations

import base64
import json
import random
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from google.auth.exceptions import TransportError
from PIL import Image
from sqlalchemy.exc import OperationalError

from app.core.config import Settings, get_settings
from app.core.exceptions import DomainRateLimitError, DomainUnauthorizedError
from app.db.seed_users import DEV_DEMO_USERS, seed_dev_users
from app.modules.auth.google_identity import GoogleTokenVerifier
from app.modules.auth.models import User
from app.modules.auth.rate_limit import SlidingWindowRateLimiter
from app.modules.auth.repository import (
    InMemoryUserRepository,
    PostgresUserRepository,
    UserRecord,
)
from app.modules.auth.router import get_google_token_verifier
from app.modules.auth.schemas import AuthenticatedUser, LoginRequest, RefreshRequest
from app.modules.auth.security import hash_password, verify_password
from app.modules.auth.service import AuthService, get_auth_service


def _scan_payload(
    *,
    device_client_id: UUID | None = None,
    client_scan_uuid: UUID | None = None,
    union_id: str = "sherpur",
) -> dict[str, object]:
    return {
        "client_scan_uuid": str(client_scan_uuid or uuid4()),
        "device_client_id": str(device_client_id or uuid4()),
        "union_id": union_id,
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


@pytest.fixture()
def isolated_client(client: TestClient) -> TestClient:
    """Alias the shared fast, in-memory API client for auth integration tests."""
    return client


def _configure_google_login(
    client: TestClient,
    verifier: GoogleTokenVerifier,
    *,
    client_id: str = "milkshield-test-google-client",
    users: list[UserRecord] | None = None,
) -> None:
    auth = AuthService(
        repository=InMemoryUserRepository(users=users),
        secret_key="google-auth-test-secret-at-least-32-bytes",
        environment="test",
    )
    client.app.dependency_overrides[get_auth_service] = lambda: auth  # type: ignore[union-attr]
    client.app.dependency_overrides[get_settings] = (  # type: ignore[union-attr]
        lambda: Settings(google_client_id=client_id)
    )
    client.app.dependency_overrides[get_google_token_verifier] = (  # type: ignore[union-attr]
        lambda: verifier
    )


def test_bcrypt_password_hashing_and_edge_cases() -> None:
    short_pw = "MilkShield!Dev2026"
    h1 = hash_password(short_pw, rounds=4)
    h2 = hash_password(short_pw, rounds=4)
    assert h1.startswith("$2b$")
    assert h1 != h2  # unique salts
    assert verify_password(short_pw, h1) is True
    assert verify_password("wrong-password", h1) is False

    # Passwords > 72 bytes (up to LoginRequest max_length=128) use SHA-256 pre-hash cleanly
    long_pw = "A" * 100 + "!9"
    long_hash = hash_password(long_pw, rounds=4)
    assert long_hash.startswith("bcrypt-sha256$")
    assert verify_password(long_pw, long_hash) is True
    assert verify_password("A" * 100 + "!8", long_hash) is False
    assert verify_password(long_pw, h1) is False
    assert verify_password("", h1) is False
    assert verify_password(short_pw, "corrupt-hash") is False


@pytest.mark.parametrize(
    ("identifier", "expected_role"),
    [
        ("processor@milkshield.bd", "processor"),
        ("feedmill@milkshield.bd", "feed_mill"),
        ("coop@milkshield.bd", "cooperative"),
        ("farmer@milkshield.bd", "farmer"),
        ("admin@milkshield.bd", "admin"),
    ],
)
def test_seed_users_login_and_me_profile(
    isolated_client: TestClient,
    identifier: str,
    expected_role: str,
) -> None:
    dev_password = get_settings().dev_seed_password
    login_resp = isolated_client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": dev_password},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["user"]["identifier"] == identifier
    assert body["user"]["role"] == expected_role

    me_resp = isolated_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["identifier"] == identifier
    assert me_resp.json()["role"] == expected_role


def test_login_rejects_wrong_password_unknown_user_and_inactive_user(
    isolated_client: TestClient,
) -> None:
    bad_pw = isolated_client.post(
        "/api/v1/auth/login",
        json={"identifier": "processor@milkshield.bd", "password": "WrongPassword!99"},
    )
    assert bad_pw.status_code == 401
    assert bad_pw.json()["error_code"] == "ERR_UNAUTHORIZED"

    unknown_user = isolated_client.post(
        "/api/v1/auth/login",
        json={"identifier": "nobody@milkshield.bd", "password": get_settings().dev_seed_password},
    )
    assert unknown_user.status_code == 401

    inactive_user = UserRecord(
        user_id=uuid4(),
        identifier="disabled@milkshield.bd",
        password_hash=hash_password("ValidPass!23", rounds=4),
        role="processor",
        union_id=None,
        org_id=uuid4(),
        scoped_union_ids=("shahjadpur",),
        is_active=False,
    )
    repo = InMemoryUserRepository(users=[inactive_user])
    auth = AuthService(repository=repo, secret_key="x" * 40, environment="test")
    isolated_client.app.dependency_overrides[get_auth_service] = lambda: auth  # type: ignore[union-attr]
    inactive_resp = isolated_client.post(
        "/api/v1/auth/login",
        json={"identifier": "disabled@milkshield.bd", "password": "ValidPass!23"},
    )
    assert inactive_resp.status_code == 401


def test_google_login_issues_scoped_milkshield_tokens_for_verified_registered_email(
    isolated_client: TestClient,
) -> None:
    def verifier(token: str, audience: str) -> dict[str, object]:
        assert token == "verified-google-token"
        assert audience == "milkshield-test-google-client"
        return {
            "email": " PROCESSOR@MILKSHIELD.BD ",
            "email_verified": True,
            "role": "admin",
            "union_id": "attacker-controlled",
        }

    _configure_google_login(isolated_client, verifier)
    response = isolated_client.post(
        "/api/v1/auth/google",
        json={"id_token": "verified-google-token"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["identifier"] == "processor@milkshield.bd"
    assert body["user"]["role"] == "processor"
    assert body["user"]["union_id"] is None
    from app.db.seed_unions import BANGLADESH_DISTRICT_AREAS

    assert body["user"]["scoped_union_ids"] == [
        "shahjadpur",
        "bera",
        "savar",
        "sirajdikhan",
        "patiya",
        "sherpur",
        *(area.union_id for area in BANGLADESH_DISTRICT_AREAS),
    ]

    me_response = isolated_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["role"] == "processor"
    assert me_response.json()["union_id"] is None
    assert me_response.json()["scoped_union_ids"] == body["user"]["scoped_union_ids"]


def test_google_login_rejects_unverified_email(isolated_client: TestClient) -> None:
    _configure_google_login(
        isolated_client,
        lambda _token, _audience: {
            "email": "processor@milkshield.bd",
            "email_verified": False,
        },
    )

    response = isolated_client.post(
        "/api/v1/auth/google",
        json={"id_token": "unverified-google-token"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "email",
    ["unknown@milkshield.bd", "farmer@milkshield.bd"],
)
def test_google_login_rejects_unregistered_and_non_institutional_accounts(
    isolated_client: TestClient,
    email: str,
) -> None:
    _configure_google_login(
        isolated_client,
        lambda _token, _audience: {"email": email, "email_verified": True},
    )

    response = isolated_client.post(
        "/api/v1/auth/google",
        json={"id_token": "registered-status-google-token"},
    )

    assert response.status_code == 403


def test_google_login_rejects_inactive_account(isolated_client: TestClient) -> None:
    inactive_user = UserRecord(
        user_id=uuid4(),
        identifier="disabled@milkshield.bd",
        password_hash="unused",
        role="processor",
        union_id=None,
        org_id=uuid4(),
        scoped_union_ids=("shahjadpur",),
        is_active=False,
    )
    _configure_google_login(
        isolated_client,
        lambda _token, _audience: {
            "email": "disabled@milkshield.bd",
            "email_verified": True,
        },
        users=[inactive_user],
    )

    response = isolated_client.post(
        "/api/v1/auth/google",
        json={"id_token": "inactive-google-token"},
    )

    assert response.status_code == 403


def test_google_login_rejects_invalid_token_and_reports_missing_configuration(
    isolated_client: TestClient,
) -> None:
    def invalid_verifier(_token: str, _audience: str) -> dict[str, object]:
        raise ValueError("invalid signature")

    _configure_google_login(isolated_client, invalid_verifier)
    invalid_response = isolated_client.post(
        "/api/v1/auth/google",
        json={"id_token": "invalid-google-token"},
    )
    assert invalid_response.status_code == 401

    _configure_google_login(
        isolated_client,
        lambda _token, _audience: {"email": "processor@milkshield.bd", "email_verified": True},
        client_id="",
    )
    unconfigured_response = isolated_client.post(
        "/api/v1/auth/google",
        json={"id_token": "verified-google-token"},
    )
    assert unconfigured_response.status_code == 503


def test_google_login_maps_verifier_transport_failure_to_503(
    isolated_client: TestClient,
) -> None:
    def unavailable_verifier(_token: str, _audience: str) -> dict[str, object]:
        raise TransportError("Google certificate service unavailable")

    _configure_google_login(isolated_client, unavailable_verifier)

    response = isolated_client.post(
        "/api/v1/auth/google",
        json={"id_token": "verified-google-token"},
    )

    assert response.status_code == 503


def test_jwt_expiry_tampering_wrong_secret_alg_none_and_token_type_confusion(
    isolated_client: TestClient,
) -> None:
    secret = "test_secret_key_with_sufficient_length_32b"
    repo = InMemoryUserRepository()
    auth = AuthService(
        repository=repo,
        secret_key=secret,
        algorithm="HS256",
        access_token_expire_minutes=30,
        refresh_token_expire_days=7,
        environment="test",
    )
    isolated_client.app.dependency_overrides[get_auth_service] = lambda: auth  # type: ignore[union-attr]

    seed = DEV_DEMO_USERS[0]
    user = AuthenticatedUser(
        user_id=seed.user_id,
        identifier=seed.identifier,
        role=seed.role,
        union_id=seed.union_id,
        org_id=seed.org_id,
        scoped_union_ids=list(seed.scoped_union_ids),
    )

    # 1. Expired access token -> 401
    expired_pair = auth.issue_token_pair(
        user,
        now_utc=datetime.now(UTC) - timedelta(hours=2),
    )
    assert (
        isolated_client.get(
            "/api/v1/dashboard/overview",
            headers={"Authorization": f"Bearer {expired_pair.access_token}"},
        ).status_code
        == 401
    )

    # 2. Tampered signature -> 401
    valid_pair = auth.issue_token_pair(user)
    header_b64, payload_b64, sig_b64 = valid_pair.access_token.split(".")
    decoded_payload = json.loads(base64.urlsafe_b64decode(payload_b64 + "=="))
    decoded_payload["role"] = "admin"
    forged_payload_b64 = (
        base64.urlsafe_b64encode(json.dumps(decoded_payload).encode("utf-8"))
        .decode("ascii")
        .rstrip("=")
    )
    tampered_token = f"{header_b64}.{forged_payload_b64}.{sig_b64}"
    assert (
        isolated_client.get(
            "/api/v1/dashboard/overview",
            headers={"Authorization": f"Bearer {tampered_token}"},
        ).status_code
        == 401
    )

    # 3. Signed with wrong secret -> 401
    wrong_secret_auth = AuthService(repository=repo, secret_key="y" * 40, environment="test")
    wrong_sig_pair = wrong_secret_auth.issue_token_pair(user)
    assert (
        isolated_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {wrong_sig_pair.access_token}"},
        ).status_code
        == 401
    )

    # 4. Unsigned alg=none forgery -> 401
    none_header = (
        base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').decode("ascii").rstrip("=")
    )
    alg_none_token = f"{none_header}.{forged_payload_b64}."
    assert (
        isolated_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {alg_none_token}"},
        ).status_code
        == 401
    )

    # 5. Refresh token presented as Bearer access token -> 401
    assert (
        isolated_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {valid_pair.refresh_token}"},
        ).status_code
        == 401
    )

    # 6. Access token presented to /auth/refresh -> 401
    assert (
        isolated_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": valid_pair.access_token},
        ).status_code
        == 401
    )

    # 7. Malformed Authorization header -> 401
    assert (
        isolated_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Basic dXNlcjpwYXNz"},
        ).status_code
        == 401
    )


def test_refresh_token_rotation_and_replay_rejection(isolated_client: TestClient) -> None:
    pw = get_settings().dev_seed_password
    login_resp = isolated_client.post(
        "/api/v1/auth/login",
        json={"identifier": "coop@milkshield.bd", "password": pw},
    )
    assert login_resp.status_code == 200
    first_refresh = login_resp.json()["refresh_token"]

    rotate_resp = isolated_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh},
    )
    assert rotate_resp.status_code == 200
    rotated_pair = rotate_resp.json()
    assert rotated_pair["refresh_token"] != first_refresh
    assert rotated_pair["user"]["identifier"] == "coop@milkshield.bd"

    # Reusing the already-consumed refresh token MUST fail with 401
    replay_resp = isolated_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh},
    )
    assert replay_resp.status_code == 401


@pytest.mark.asyncio
async def test_expired_refresh_token_rejected() -> None:
    auth = AuthService(repository=InMemoryUserRepository(), secret_key="z" * 40, environment="test")
    seed = DEV_DEMO_USERS[0]
    expired_pair = auth.issue_token_pair(
        AuthenticatedUser(
            user_id=seed.user_id,
            identifier=seed.identifier,
            role=seed.role,
            union_id=seed.union_id,
            org_id=seed.org_id,
            scoped_union_ids=list(seed.scoped_union_ids),
        ),
        now_utc=datetime.now(UTC) - timedelta(days=30),
    )
    with pytest.raises(DomainUnauthorizedError) as exc_info:
        await auth.refresh_session(RefreshRequest(refresh_token=expired_pair.refresh_token))
    assert "expired" in str(exc_info.value).lower()


def test_cross_role_403_enforcement_matrix(
    isolated_client: TestClient,
    farmer_headers: dict[str, str],
    cooperative_headers: dict[str, str],
    processor_headers: dict[str, str],
    feed_mill_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    def _png(seed: int) -> str:
        rng = random.Random(seed)
        img = Image.new("RGB", (64, 64))
        img.putdata(
            [(rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255)) for _ in range(4096)]
        )
        buf = BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")

    lab_payload = {"assay_type": "ELISA", "measured_afm1_ng_l": 122.0}
    alert_payload = {"union_ids": ["shahjadpur"], "script_id": "MS_RED_01"}
    passport_payload = {
        "lot_id": "MS-BD-2026-9910",
        "union_id": "shahjadpur",
        "feed_mill_id": "sirajganj-coop-mill-01",
        "verdict_tier": "GREEN",
        "damage_pct": 2.5,
        "attestation_mode": "live_camera",
        "image_b64": _png(9910),
    }

    # Unauthenticated -> 401 on all protected routes
    assert isolated_client.get("/api/v1/dashboard/overview").status_code == 401
    assert isolated_client.get("/api/v1/dashboard/lab-records").status_code == 401
    assert (
        isolated_client.post(
            "/api/v1/dashboard/unions/shahjadpur/recalibrate", json=lab_payload
        ).status_code
        == 401
    )
    assert isolated_client.post("/api/v1/dashboard/alerts", json=alert_payload).status_code == 401
    assert isolated_client.post("/api/v1/verify/issue", json=passport_payload).status_code == 401

    # Farmer blocked from all operator/commercial endpoints with 403
    assert isolated_client.get("/api/v1/dashboard/overview", headers=farmer_headers).status_code == 403
    assert (
        isolated_client.get("/api/v1/dashboard/lab-records", headers=farmer_headers).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/dashboard/unions/shahjadpur/recalibrate",
            json=lab_payload,
            headers=farmer_headers,
        ).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/dashboard/alerts", json=alert_payload, headers=farmer_headers
        ).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/verify/issue", json=passport_payload, headers=farmer_headers
        ).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/verify/simulate",
            json={"lot_id": "MS-BD-2026-8841", "mode": "tamper_payload"},
            headers=farmer_headers,
        ).status_code
        == 403
    )

    # Feed mill blocked from dashboard & lab ELISA & alerts (403), allowed on passport issuance
    assert (
        isolated_client.get("/api/v1/dashboard/overview", headers=feed_mill_headers).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/dashboard/unions/shahjadpur/recalibrate",
            json=lab_payload,
            headers=feed_mill_headers,
        ).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/dashboard/alerts", json=alert_payload, headers=feed_mill_headers
        ).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/verify/issue", json=passport_payload, headers=feed_mill_headers
        ).status_code
        == 201
    )

    # Cooperative blocked from issuing commercial passports (403); Processor & Admin allowed (201)
    assert (
        isolated_client.post(
            "/api/v1/verify/issue", json=passport_payload, headers=cooperative_headers
        ).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/verify/issue",
            json={**passport_payload, "lot_id": "MS-BD-2026-9911", "image_b64": _png(9911)},
            headers=processor_headers,
        ).status_code
        == 201
    )

    # Processor & Cooperative & Admin allowed on scoped dashboard endpoints
    assert (
        isolated_client.post(
            "/api/v1/dashboard/unions/shahjadpur/recalibrate",
            json=lab_payload,
            headers=processor_headers,
        ).status_code
        == 200
    )
    assert (
        isolated_client.post(
            "/api/v1/dashboard/alerts", json=alert_payload, headers=cooperative_headers
        ).status_code
        == 200
    )
    assert (
        isolated_client.post(
            "/api/v1/verify/issue",
            json={**passport_payload, "lot_id": "MS-BD-2026-9912", "image_b64": _png(9912)},
            headers=admin_headers,
        ).status_code
        == 201
    )


def test_processor_tenant_and_org_scoping(
    isolated_client: TestClient,
    processor_headers: dict[str, str],
    feed_mill_headers: dict[str, str],
) -> None:
    pw = get_settings().dev_seed_password
    # Login as Chattogram regional processor (Org B, scoped strictly to 'patiya')
    ctg_login = isolated_client.post(
        "/api/v1/auth/login",
        json={"identifier": "processor.chattogram@milkshield.bd", "password": pw},
    )
    assert ctg_login.status_code == 200
    ctg_headers = {"Authorization": f"Bearer {ctg_login.json()['access_token']}"}

    # 1. Chattogram processor only sees 'patiya' on dashboard overview
    ctg_overview = isolated_client.get("/api/v1/dashboard/overview", headers=ctg_headers)
    assert ctg_overview.status_code == 200
    ctg_villages = ctg_overview.json()["villages"]
    assert [v["union_id"] for v in ctg_villages] == ["patiya"]

    # 2. Chattogram processor is blocked (403) from recalibrating or alerting outside its scope
    assert (
        isolated_client.post(
            "/api/v1/dashboard/unions/shahjadpur/recalibrate",
            json={"assay_type": "ELISA", "measured_afm1_ng_l": 145.0},
            headers=ctg_headers,
        ).status_code
        == 403
    )
    assert (
        isolated_client.post(
            "/api/v1/dashboard/alerts",
            json={"union_ids": ["patiya", "shahjadpur"], "script_id": "MS_AMBER_01"},
            headers=ctg_headers,
        ).status_code
        == 403
    )
    assert (
        isolated_client.get(
            "/api/v1/dashboard/lab-records?union_id=shahjadpur",
            headers=ctg_headers,
        ).status_code
        == 403
    )

    # 3. Org isolation on lab records within shared union ('patiya'):
    # National processor records a private ELISA result on patiya
    rec_national = isolated_client.post(
        "/api/v1/dashboard/unions/patiya/recalibrate",
        json={"assay_type": "ELISA", "measured_afm1_ng_l": 98.5},
        headers=processor_headers,
    )
    assert rec_national.status_code == 200

    # Chattogram processor does NOT see National org's lab record in /lab-records or /overview
    ctg_records = isolated_client.get("/api/v1/dashboard/lab-records", headers=ctg_headers)
    assert ctg_records.status_code == 200
    assert ctg_records.json()["records"] == []
    ctg_patiya_after = isolated_client.get("/api/v1/dashboard/overview", headers=ctg_headers).json()
    assert ctg_patiya_after["villages"][0]["projected_afm1_ng_l"] == 44.0

    # Chattogram processor CAN record its own lab calibration for patiya
    rec_ctg = isolated_client.post(
        "/api/v1/dashboard/unions/patiya/recalibrate",
        json={"assay_type": "HPLC", "measured_afm1_ng_l": 52.0},
        headers=ctg_headers,
    )
    assert rec_ctg.status_code == 200
    ctg_records_after = isolated_client.get("/api/v1/dashboard/lab-records", headers=ctg_headers)
    assert len(ctg_records_after.json()["records"]) == 1
    assert ctg_records_after.json()["records"][0]["measured_afm1_ng_l"] == 52.0

    # 4. Feed mill scoped to (shahjadpur, bera) cannot issue passport for patiya
    assert (
        isolated_client.post(
            "/api/v1/verify/issue",
            json={
                "lot_id": "MS-BD-2026-9955",
                "union_id": "patiya",
                "feed_mill_id": "sirajganj-coop-mill-01",
                "verdict_tier": "GREEN",
                "damage_pct": 2.0,
                "attestation_mode": "live_camera",
                "image_b64": "ZmFrZS1saXZlLWNhbWVyYS1mcmFtZQ==",
            },
            headers=feed_mill_headers,
        ).status_code
        == 403
    )

    # 5. Processor missing org_id fails closed
    auth = get_auth_service()
    orphan_proc = AuthenticatedUser(
        user_id=uuid4(),
        identifier="orphan.proc@milkshield.bd",
        role="processor",
        union_id=None,
        org_id=None,
        scoped_union_ids=["shahjadpur"],
    )
    orphan_headers = {"Authorization": f"Bearer {auth.issue_token_pair(orphan_proc).access_token}"}
    orphan_overview = isolated_client.get("/api/v1/dashboard/overview", headers=orphan_headers)
    assert orphan_overview.status_code == 200
    assert orphan_overview.json()["villages"] == []
    assert (
        isolated_client.post(
            "/api/v1/dashboard/unions/shahjadpur/recalibrate",
            json={"assay_type": "ELISA", "measured_afm1_ng_l": 80.0},
            headers=orphan_headers,
        ).status_code
        == 403
    )


def test_anonymous_farmer_scan_validation_and_zero_pii(isolated_client: TestClient) -> None:
    # 1. Anonymous farmer scan (no Authorization header) succeeds with valid device_client_id + union_id
    device_id = uuid4()
    resp = isolated_client.post(
        "/api/v1/scans",
        json=_scan_payload(device_client_id=device_id, union_id="sherpur"),
    )
    assert resp.status_code == 201
    assert resp.json()["union_id"] == "sherpur"
    assert resp.json()["photo_retained"] is False

    # 2. Offline batch sync also works anonymously
    sync_resp = isolated_client.post(
        "/api/v1/scans/sync",
        json={"items": [_scan_payload(device_client_id=device_id, union_id="savar")]},
    )
    assert sync_resp.status_code == 200
    assert sync_resp.json()["processed_count"] == 1

    # 3. Nil UUID rejected
    nil_resp = isolated_client.post(
        "/api/v1/scans",
        json=_scan_payload(device_client_id=UUID(int=0), union_id="sherpur"),
    )
    assert nil_resp.status_code == 400
    assert nil_resp.json()["error_code"] == "ERR_INVALID_DEVICE_ID"

    # 4. Invalid union_id rejected
    bad_union = isolated_client.post(
        "/api/v1/scans",
        json=_scan_payload(device_client_id=device_id, union_id="nonexistent_union"),
    )
    assert bad_union.status_code == 404
    assert bad_union.json()["error_code"] == "ERR_UNKNOWN_UNION"

    # 5. Extra PII fields rejected at Pydantic ingress (422)
    pii_payload = {
        **_scan_payload(device_client_id=device_id, union_id="sherpur"),
        "phone": "+8801711000000",
        "farmer_name": "Karim Mia",
    }
    pii_resp = isolated_client.post("/api/v1/scans", json=pii_payload)
    assert pii_resp.status_code == 422


def test_anonymous_scan_rate_limiting_per_device_and_ip(isolated_client: TestClient) -> None:
    # Configure tight rate limits on the app's rate limiter for deterministic testing
    limiter = SlidingWindowRateLimiter(max_per_device=3, max_per_ip=5, window_seconds=60)
    isolated_client.app.state.scan_rate_limiter = limiter  # type: ignore[union-attr]

    dev_a = uuid4()
    dev_b = uuid4()

    # Device A can submit 3 scans cleanly
    for _ in range(3):
        ok = isolated_client.post(
            "/api/v1/scans",
            json=_scan_payload(device_client_id=dev_a, union_id="sherpur"),
        )
        assert ok.status_code == 201

    # 4th scan from Device A hits per-device rate limit (429)
    blocked_dev_a = isolated_client.post(
        "/api/v1/scans",
        json=_scan_payload(device_client_id=dev_a, union_id="sherpur"),
    )
    assert blocked_dev_a.status_code == 429
    assert blocked_dev_a.json()["error_code"] == "ERR_RATE_LIMITED"

    # Device B on same IP still has device quota and remaining IP quota (3 + 2 <= 5)
    for _ in range(2):
        ok_b = isolated_client.post(
            "/api/v1/scans",
            json=_scan_payload(device_client_id=dev_b, union_id="sherpur"),
        )
        assert ok_b.status_code == 201

    # 6th total scan from same IP hits IP limit (429) even with a brand-new device_client_id
    blocked_ip = isolated_client.post(
        "/api/v1/scans",
        json=_scan_payload(device_client_id=uuid4(), union_id="sherpur"),
    )
    assert blocked_ip.status_code == 429
    assert blocked_ip.json()["error_code"] == "ERR_RATE_LIMITED"

    # Verify window expiration resets quota cleanly
    window_limiter = SlidingWindowRateLimiter(max_per_device=1, max_per_ip=5, window_seconds=60)
    dev_c = uuid4()
    window_limiter.check_and_consume(device_client_id=dev_c, client_ip="10.0.0.1", now_monotonic=100.0)
    with pytest.raises(DomainRateLimitError):
        window_limiter.check_and_consume(
            device_client_id=dev_c, client_ip="10.0.0.1", now_monotonic=120.0
        )
    # After 60s window expires, succeeds again
    window_limiter.check_and_consume(device_client_id=dev_c, client_ip="10.0.0.1", now_monotonic=161.0)


@pytest.mark.asyncio
async def test_postgres_user_repository_and_production_guardrails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. Production environment must reject insecure placeholder JWT secret
    with pytest.raises(RuntimeError):
        AuthService(
            repository=InMemoryUserRepository(),
            secret_key="dev_only_insecure_placeholder_override_in_env",
            environment="production",
        )

    # 2. PostgresUserRepository maps ORM User row cleanly
    user_uuid = uuid4()
    org_uuid = uuid4()
    orm_user = User(
        id=user_uuid,
        identifier="db.processor@milkshield.bd",
        password_hash=hash_password("DbPass!123", rounds=4),
        role="processor",
        union_id=None,
        org_id=org_uuid,
        scoped_union_ids=["shahjadpur", "bera"],
        is_active=True,
    )
    mock_session = MagicMock()
    mock_session.scalar = AsyncMock(return_value=orm_user)

    @asynccontextmanager
    async def fake_session_factory():
        yield mock_session

    repo = PostgresUserRepository(session_factory=fake_session_factory)  # type: ignore[arg-type]
    auth = AuthService(repository=repo, secret_key="p" * 40, environment="production")
    pair = await auth.authenticate_user(
        LoginRequest(identifier="db.processor@milkshield.bd", password="DbPass!123")
    )
    assert pair.user.user_id == user_uuid
    assert pair.user.org_id == org_uuid
    assert pair.user.scoped_union_ids == ["shahjadpur", "bera"]
    verified = auth.verify_access_token(pair.access_token)
    assert verified.role == "processor"
    assert jwt.get_unverified_header(pair.access_token)["alg"] == "HS256"

    # 3. In production, DB failure fails closed (no fallback to dev demo users)
    failing_session = MagicMock()
    failing_session.scalar = AsyncMock(
        side_effect=OperationalError("SELECT 1", {}, Exception("db down"))
    )

    @asynccontextmanager
    async def failing_factory():
        yield failing_session

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("USE_MOCK_SERVICES", "false")
    get_settings.cache_clear()
    try:
        prod_repo = PostgresUserRepository(session_factory=failing_factory)  # type: ignore[arg-type]
        with pytest.raises(OperationalError):
            await prod_repo.get_by_identifier("processor@milkshield.bd")
        with pytest.raises(RuntimeError):
            await seed_dev_users()
    finally:
        get_settings.cache_clear()


def test_seed_users_registers_all_orm_mappers_no_referenced_table_error() -> None:
    """Ensure importing seed_users registers DairyUnion and all FK targets in Base.metadata."""
    import app.db.seed_users  # noqa: F401
    from app.db.base import Base

    table_names = [table.name for table in Base.metadata.sorted_tables]
    assert "dairy_unions" in table_names
    assert "users" in table_names
    assert table_names.index("dairy_unions") < table_names.index("users")
