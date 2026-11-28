"""Baseline tests for ml/vision contracts, Phase 1 ONNX artifact, and Bangla audio fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from schemas import VisionResult

ML_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = ML_DIR.parents[1]
FIXTURES_PATH = ML_DIR / "fixtures" / "mock_vision_fixtures.json"
ONNX_WEIGHTS_PATH = ML_DIR / "weights" / "yolov11n_maize_fp32.onnx"
INT8_WEIGHTS_PATH = ML_DIR / "weights" / "yolov11n_maize_int8.onnx"
FRONTEND_ONNX_PATH = REPO_ROOT / "frontend" / "public" / "models" / "yolov11n_maize_fp32.onnx"
FRONTEND_MANIFEST_PATH = REPO_ROOT / "frontend" / "public" / "models" / "manifest.json"
METRICS_PATH = ML_DIR / "reports" / "metrics.json"
AUDIO_DIR = REPO_ROOT / "frontend" / "public" / "audio" / "bn"


def test_mock_vision_fixtures_conform_to_schema() -> None:
    payload = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
    assert set(payload.keys()) == {"sirajganj", "savar", "bogura", "blurry"}

    parsed = {key: VisionResult.model_validate(val) for key, val in payload.items()}
    assert parsed["sirajganj"].status == "OK"
    assert parsed["sirajganj"].damaged_kernel_pct == 34.0
    assert parsed["savar"].damaged_kernel_pct == 14.0
    assert parsed["bogura"].damaged_kernel_pct == 3.0

    # Safety invariant: blurry input MUST abstain and never return OK
    assert parsed["blurry"].status == "ABSTAIN"
    assert parsed["blurry"].quality.passed is False
    assert parsed["blurry"].quality.rejection_reason == "BLUR"


def test_trained_onnx_artifact_matches_manifest_and_runs() -> None:
    assert ONNX_WEIGHTS_PATH.exists(), "Missing ml/vision/weights/yolov11n_maize_fp32.onnx"
    assert FRONTEND_ONNX_PATH.exists(), "Missing frontend/public/models/yolov11n_maize_fp32.onnx"
    assert ONNX_WEIGHTS_PATH.read_bytes() == FRONTEND_ONNX_PATH.read_bytes()

    manifest = json.loads(FRONTEND_MANIFEST_PATH.read_text(encoding="utf-8"))
    labels = manifest["labels"]
    assert labels == ["healthy", "unhealthy"]
    assert manifest["preprocess"] == "letterbox"

    for path in (ONNX_WEIGHTS_PATH, INT8_WEIGHTS_PATH):
        onnx.checker.check_model(onnx.load(str(path)))
        session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        dummy_input = np.random.default_rng(42).random((1, 3, 640, 640), dtype=np.float32)
        outputs = session.run(["output0"], {"images": dummy_input})
        assert len(outputs) == 1
        assert outputs[0].shape == (1, 4 + len(labels), 8400)
        assert np.all(np.isfinite(outputs[0]))


def test_shipped_model_meets_recorded_test_metrics() -> None:
    """The served FP32 model must keep the held-out test quality recorded at training time."""
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    fp32 = metrics["onnx_fp32_test"]
    assert fp32["mAP50"] >= 0.95
    assert fp32["recall"] >= 0.89
    assert metrics["io"]["output"][1] == [1, 6, 8400]
    assert sum(metrics["dataset"].values()) == 5143


def test_bangla_audio_ogg_fixtures_exist_and_valid() -> None:
    expected = [
        "red_02.ogg",
        "amber_02.ogg",
        "green_02.ogg",
        "abstain_photo_02.ogg",
        "abstain_weather_02.ogg",
    ]
    for name in expected:
        audio_path = AUDIO_DIR / name
        assert audio_path.exists(), f"Missing audio fixture: {audio_path}"
        header = audio_path.read_bytes()[:4]
        assert header == b"OggS", f"{name} does not start with valid OggS header"
        assert audio_path.stat().st_size > 256
