"""Shared pytest fixtures, TestClient, mock auth headers, and ephemeral Ed25519 keypair."""

from __future__ import annotations

import base64
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from nacl.signing import SigningKey

from app.main import create_app


@pytest.fixture(scope="session")
def ephemeral_ed25519_keypair() -> tuple[str, str]:
    """Generate a throwaway Ed25519 keypair for test execution (never persisted)."""
    signing_key = SigningKey.generate()
    priv_b64 = base64.b64encode(bytes(signing_key)).decode("ascii")
    pub_b64 = base64.b64encode(bytes(signing_key.verify_key)).decode("ascii")
    return priv_b64, pub_b64


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """Return FastAPI TestClient using Phase 1 mock-safe app configuration."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def processor_headers() -> dict[str, str]:
    return {"Authorization": "Bearer mock-access-processor"}


@pytest.fixture()
def feed_mill_headers() -> dict[str, str]:
    return {"Authorization": "Bearer mock-access-feed_mill"}


@pytest.fixture()
def farmer_headers() -> dict[str, str]:
    return {"Authorization": "Bearer mock-access-farmer"}
