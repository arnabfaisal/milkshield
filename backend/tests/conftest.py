"""Shared pytest fixtures, TestClient, real JWT RBAC headers, and ephemeral Ed25519 keypair."""

from __future__ import annotations

import base64
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from nacl.signing import SigningKey

from app.db.seed_users import DEV_DEMO_USERS
from app.main import create_app
from app.modules.advisory.service import get_advisory_service
from app.modules.auth.repository import InMemoryUserRepository
from app.modules.auth.schemas import AuthenticatedUser, RoleEnum
from app.modules.auth.service import AuthService, get_auth_service
from app.modules.dashboard.repository import InMemoryDashboardRepository
from app.modules.dashboard.service import DashboardService, get_dashboard_service
from app.modules.kinetics.service import get_kinetics_service
from app.modules.scans.repository import InMemoryScanRepository
from app.modules.scans.service import ScanService, get_scan_service
from app.modules.verification.kernel_inspector import KernelInspection
from app.modules.verification.repository import InMemoryVerificationRepository
from app.modules.verification.service import VerificationService, get_verification_service
from app.modules.weather.schemas import HourlyClimatePoint, UnionWeatherSeries
from app.modules.weather.service import WeatherService, get_weather_service

_SEED_USER_BY_ROLE: dict[RoleEnum, AuthenticatedUser] = {
    seed.role: AuthenticatedUser(
        user_id=seed.user_id,
        identifier=seed.identifier,
        role=seed.role,
        union_id=seed.union_id,
        org_id=seed.org_id,
        scoped_union_ids=list(seed.scoped_union_ids),
    )
    for seed in reversed(DEV_DEMO_USERS)
}


class _DeterministicWeatherStub:
    """Local weather dependency for API tests without HTTP or database access."""

    _KNOWN_UNIONS = frozenset(
        {"shahjadpur", "bera", "savar", "sirajdikhan", "patiya", "sherpur"}
    )

    async def union_exists(self, union_id: str) -> bool:
        return union_id in self._KNOWN_UNIONS

    async def get_union_weather_series(self, union_id: str) -> UnionWeatherSeries:
        now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        hourly_series = [
            HourlyClimatePoint(
                timestamp_utc=now - timedelta(hours=hours_ago),
                temp_c=24.0,
                relative_humidity_pct=54.0,
                source="era5",
            )
            for hours_ago in range(48, 0, -1)
        ]
        return UnionWeatherSeries(
            union_id=union_id,
            status="ok",
            fetched_at_utc=now,
            mean_temp_c=24.0,
            mean_rh_pct=54.0,
            hourly_series=hourly_series,
        )


def _install_fast_service_overrides(
    app: FastAPI,
    ephemeral_ed25519_keypair: tuple[str, str],
) -> DashboardService:
    """Use in-memory adapters while retaining real auth, scan, and verification logic."""
    private_key_b64, public_key_b64 = ephemeral_ed25519_keypair
    weather_service = _DeterministicWeatherStub()
    scan_repository = InMemoryScanRepository()
    dashboard_service = DashboardService(repository=InMemoryDashboardRepository())
    verification_repository = InMemoryVerificationRepository()
    auth_service = AuthService(repository=InMemoryUserRepository())

    def provide_scan_service(
        weather: WeatherService = Depends(get_weather_service),
    ) -> ScanService:
        return ScanService(
            weather_service=weather,
            kinetics_service=get_kinetics_service(),
            advisory_service=get_advisory_service(),
            repository=scan_repository,
        )

    def provide_verification_service(
        weather: WeatherService = Depends(get_weather_service),
    ) -> VerificationService:
        return VerificationService(
            repository=verification_repository,
            weather_service=weather,
            private_key_b64=private_key_b64,
            public_key_b64=public_key_b64,
            environment="test",
        )

    app.dependency_overrides.update(
        {
            get_auth_service: lambda: auth_service,
            get_weather_service: lambda: weather_service,
            get_scan_service: provide_scan_service,
            get_dashboard_service: lambda: dashboard_service,
            get_verification_service: provide_verification_service,
        }
    )
    return dashboard_service


def _make_bearer_header(role: RoleEnum, auth_service: AuthService) -> dict[str, str]:
    user = _SEED_USER_BY_ROLE[role]
    pair = auth_service.issue_token_pair(user)
    return {"Authorization": f"Bearer {pair.access_token}"}


@pytest.fixture(scope="session")
def ephemeral_ed25519_keypair() -> tuple[str, str]:
    """Generate a throwaway Ed25519 keypair for test execution (never persisted)."""
    signing_key = SigningKey.generate()
    priv_b64 = base64.b64encode(bytes(signing_key)).decode("ascii")
    pub_b64 = base64.b64encode(bytes(signing_key.verify_key)).decode("ascii")
    return priv_b64, pub_b64


@pytest.fixture()
def client(
    ephemeral_ed25519_keypair: tuple[str, str],
) -> Generator[TestClient, None, None]:
    """Return an in-memory API client with real AuthService and JWT verification."""
    app = create_app()
    _install_fast_service_overrides(app, ephemeral_ed25519_keypair)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def processor_headers() -> dict[str, str]:
    return _make_bearer_header("processor", get_auth_service())


@pytest.fixture()
def cooperative_headers() -> dict[str, str]:
    return _make_bearer_header("cooperative", get_auth_service())


@pytest.fixture()
def feed_mill_headers() -> dict[str, str]:
    return _make_bearer_header("feed_mill", get_auth_service())


@pytest.fixture()
def farmer_headers() -> dict[str, str]:
    return _make_bearer_header("farmer", get_auth_service())


@pytest.fixture()
def admin_headers() -> dict[str, str]:
    return _make_bearer_header("admin", get_auth_service())


class _AllHealthyKernelInspector:
    """Default test stand-in for the ONNX YOLO kernel check: 20 healthy kernels."""

    def inspect(self, image_b64: str) -> KernelInspection:
        return KernelInspection(
            kernel_count=20, unhealthy_count=0, damage_pct=0.0, model_version="test-yolo"
        )


@pytest.fixture(autouse=True)
def _stub_default_kernel_inspector(monkeypatch: pytest.MonkeyPatch) -> None:
    """Synthetic test trays contain no real kernels; tests opt into the real model explicitly."""
    monkeypatch.setattr(
        "app.modules.verification.service.get_kernel_inspector",
        lambda: _AllHealthyKernelInspector(),
    )
