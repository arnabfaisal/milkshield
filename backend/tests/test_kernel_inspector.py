"""YOLO kernel check for lot passport issuance: decoding, tier policy, and API gates."""

from __future__ import annotations

import base64
from collections.abc import Generator
from io import BytesIO

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.exceptions import DomainServiceUnavailableError
from app.main import create_app
from app.modules.verification.kernel_inspector import (
    MODEL_FILENAME,
    KernelInspection,
    OnnxKernelInspector,
    _default_model_dir,
    decode_detections,
    letterbox_tensor,
    tier_for_damage_pct,
)
from app.modules.verification.repository import InMemoryVerificationRepository
from app.modules.verification.service import (
    VerificationService,
    get_verification_repository,
    get_verification_service,
    resolve_issued_tier,
)
from tests.test_verification import _make_tray_png_b64, _WeatherCoordsStub

LABELS = ["healthy", "unhealthy"]


class _FixedInspector:
    def __init__(self, kernel_count: int, unhealthy_count: int) -> None:
        self.result = KernelInspection(
            kernel_count=kernel_count,
            unhealthy_count=unhealthy_count,
            damage_pct=(
                round(unhealthy_count / kernel_count * 100, 1) if kernel_count else 0.0
            ),
            model_version="test-yolo",
        )

    def inspect(self, image_b64: str) -> KernelInspection:
        return self.result


def _client_with(
    inspector: _FixedInspector, keypair: tuple[str, str]
) -> Generator[TestClient, None, None]:
    repo = InMemoryVerificationRepository()
    service = VerificationService(
        repository=repo,
        weather_service=_WeatherCoordsStub(),  # type: ignore[arg-type]
        private_key_b64=keypair[0],
        public_key_b64=keypair[1],
        environment="test",
        kernel_inspector=inspector,
    )
    app = create_app()
    app.dependency_overrides[get_verification_repository] = lambda: repo
    app.dependency_overrides[get_verification_service] = lambda: service
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def _issue(client: TestClient, headers: dict[str, str], lot_id: str, tier: str = "GREEN"):
    return client.post(
        "/api/v1/verify/issue",
        headers=headers,
        json={
            "lot_id": lot_id,
            "union_id": "shahjadpur",
            "feed_mill_id": "sirajganj-mill-01",
            "verdict_tier": tier,
            "attestation_mode": "live_camera",
            "image_b64": _make_tray_png_b64(hash(lot_id) % 10_000),
        },
    )


# --- tier policy -------------------------------------------------------------


@pytest.mark.parametrize(
    ("damage", "tier"),
    [(0.0, "GREEN"), (4.9, "GREEN"), (5.0, "AMBER"), (19.9, "AMBER"), (20.0, "RED"), (100, "RED")],
)
def test_tier_for_damage_pct_thresholds(damage: float, tier: str) -> None:
    assert tier_for_damage_pct(damage) == tier


@pytest.mark.parametrize(
    ("requested", "floor", "issued"),
    [
        ("GREEN", "RED", "RED"),  # operator cannot whitewash a damaged lot
        ("GREEN", "AMBER", "AMBER"),
        ("RED", "GREEN", "RED"),  # operator may be stricter than the model
        ("AMBER", "AMBER", "AMBER"),
        ("ABSTAIN", "GREEN", "ABSTAIN"),  # explicit lab-test escalation is kept
    ],
)
def test_resolve_issued_tier_never_more_lenient_than_model(
    requested: str, floor: str, issued: str
) -> None:
    assert resolve_issued_tier(requested, floor) == issued


# --- YOLO output decoding ----------------------------------------------------


def _head(rows: list[tuple[float, float, float, float, float, float]]) -> np.ndarray:
    """Build a 1x6xN YOLO head from (cx, cy, w, h, healthy, unhealthy) anchors."""
    return np.asarray(rows, dtype=np.float32).T[np.newaxis, ...]


def test_decode_applies_threshold_and_per_class_nms() -> None:
    head = _head(
        [
            (100, 100, 40, 40, 0.90, 0.10),  # healthy
            (102, 101, 40, 40, 0.80, 0.10),  # same kernel, same class -> suppressed
            (101, 100, 40, 40, 0.10, 0.70),  # overlapping but other class -> kept
            (400, 400, 40, 40, 0.20, 0.30),  # below threshold -> dropped
            (300, 300, 40, 40, 0.05, 0.60),  # unhealthy
        ]
    )
    assert sorted(decode_detections(head, LABELS, 0.45)) == ["healthy", "unhealthy", "unhealthy"]


def test_decode_rejects_mismatched_output_shape() -> None:
    with pytest.raises(DomainServiceUnavailableError):
        decode_detections(np.zeros((1, 9, 10), dtype=np.float32), LABELS, 0.45)


def test_letterbox_keeps_aspect_ratio_with_grey_padding() -> None:
    tensor = letterbox_tensor(Image.new("RGB", (1280, 640), (255, 255, 255)))
    assert tensor.shape == (1, 3, 640, 640)
    assert tensor[0, :, 0, 320] == pytest.approx(114 / 255)  # top padding
    assert tensor[0, :, 320, 320] == pytest.approx(1.0)  # photo content


# --- issuance gates ----------------------------------------------------------


def test_issue_rejects_photo_without_kernels(
    ephemeral_ed25519_keypair: tuple[str, str], feed_mill_headers: dict[str, str]
) -> None:
    for client in _client_with(_FixedInspector(0, 0), ephemeral_ed25519_keypair):
        resp = _issue(client, feed_mill_headers, "MS-BD-2026-7001")
        assert resp.status_code == 400
        assert resp.json()["error_code"] == "ERR_NO_KERNELS_DETECTED"
        assert client.get("/api/v1/verify/MS-BD-2026-7001").json()["status"] == "NOT_FOUND"


def test_issue_rejects_too_few_kernels(
    ephemeral_ed25519_keypair: tuple[str, str], feed_mill_headers: dict[str, str]
) -> None:
    for client in _client_with(_FixedInspector(3, 0), ephemeral_ed25519_keypair):
        resp = _issue(client, feed_mill_headers, "MS-BD-2026-7002")
        assert resp.status_code == 400
        assert resp.json()["error_code"] == "ERR_TOO_FEW_KERNELS"


def test_issue_uses_model_damage_and_raises_lenient_tier(
    ephemeral_ed25519_keypair: tuple[str, str], feed_mill_headers: dict[str, str]
) -> None:
    for client in _client_with(_FixedInspector(20, 10), ephemeral_ed25519_keypair):
        resp = _issue(client, feed_mill_headers, "MS-BD-2026-7003", tier="GREEN")
        assert resp.status_code == 201
        body = resp.json()
        assert body["requested_tier"] == "GREEN"
        assert body["verdict_tier"] == "RED"
        assert body["damage_pct"] == pytest.approx(50.0)
        assert body["kernel_count"] == 20
        assert body["unhealthy_kernel_count"] == 10
        assert body["model_minimum_tier"] == "RED"

        verified = client.get("/api/v1/verify/MS-BD-2026-7003").json()
        assert verified["status"] == "VALID"  # signed with the model-derived values
        assert verified["verdict_tier"] == "RED"
        detail = verified["audit_logs"][0]["detail"]
        assert "20 kernels, 10 unhealthy" in detail
        assert "raised to RED" in detail


# --- real model smoke test ---------------------------------------------------


@pytest.mark.skipif(
    not (_default_model_dir() / MODEL_FILENAME).exists(), reason="served YOLO model not present"
)
def test_real_model_finds_no_kernels_in_blank_image() -> None:
    buf = BytesIO()
    Image.new("RGB", (800, 600), (40, 90, 200)).save(buf, format="PNG")
    result = OnnxKernelInspector(_default_model_dir()).inspect(
        base64.b64encode(buf.getvalue()).decode("ascii")
    )
    assert result.kernel_count == 0
    assert result.model_version.startswith("yolov11n-maize")
