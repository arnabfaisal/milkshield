"""Shared pytest fixtures, TestClient, real JWT RBAC headers, and ephemeral Ed25519 keypair."""

from __future__ import annotations

import base64
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from nacl.signing import SigningKey

from app.db.seed_users import DEV_DEMO_USERS
from app.main import create_app
from app.modules.auth.schemas import AuthenticatedUser, RoleEnum
from app.modules.auth.service import AuthService, get_auth_service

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
def client() -> Generator[TestClient, None, None]:
    """Return FastAPI TestClient using clean app configuration."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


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
