"""Server-side YOLO kernel inspection for lot passport issuance.

Runs the same trained YOLOv11n maize model the Farmer PWA serves
(``frontend/public/models``), with the same letterbox preprocessing, confidence
threshold, label order and per-class NMS as ``frontend/src/lib/vision/onnxVision.ts``.
The passport's damaged-kernel share and minimum risk tier therefore come from the
model, not from a value typed by the issuing operator.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.exceptions import DomainServiceUnavailableError, MilkShieldDomainError

MODEL_FILENAME = "yolov11n_maize_fp32.onnx"
MANIFEST_FILENAME = "manifest.json"
INPUT_SIZE = 640
LETTERBOX_FILL = 114
NMS_IOU_THRESHOLD = 0.45
MAX_DETECTIONS = 60
DEFAULT_CONFIDENCE_THRESHOLD = 0.45
SOUND_LABELS = frozenset({"healthy", "intact"})

# A damaged-kernel share needs a handful of kernels to mean anything; the Farmer PWA
# already treats a single-kernel photo as a caution case.
MIN_KERNELS_FOR_PASSPORT = 5
# Damaged-kernel share -> minimum risk tier. Matches the app's demo presets
# (3% GREEN, 14% AMBER, 34% RED). Provisional: pending food-safety review.
AMBER_MIN_DAMAGE_PCT = 5.0
RED_MIN_DAMAGE_PCT = 20.0


@dataclass(frozen=True)
class KernelInspection:
    kernel_count: int
    unhealthy_count: int
    damage_pct: float
    model_version: str

    @property
    def minimum_tier(self) -> str:
        return tier_for_damage_pct(self.damage_pct)

    def summary(self) -> str:
        return (
            f"YOLO kernel check ({self.model_version}): {self.kernel_count} kernels, "
            f"{self.unhealthy_count} unhealthy ({self.damage_pct:.1f}% damaged) "
            f"-> minimum tier {self.minimum_tier}."
        )


class KernelInspectorProtocol(Protocol):
    def inspect(self, image_b64: str) -> KernelInspection: ...


def tier_for_damage_pct(damage_pct: float) -> str:
    if damage_pct >= RED_MIN_DAMAGE_PCT:
        return "RED"
    if damage_pct >= AMBER_MIN_DAMAGE_PCT:
        return "AMBER"
    return "GREEN"


def _decode_image(image_b64: str) -> Image.Image:
    data = image_b64.split(",", 1)[1] if image_b64.startswith("data:") else image_b64
    try:
        raw = base64.b64decode(data, validate=False)
        with Image.open(BytesIO(raw)) as img:
            # Browsers honour EXIF orientation when drawing a photo; do the same here.
            return ImageOps.exif_transpose(img).convert("RGB")
    except (binascii.Error, UnidentifiedImageError, OSError, ValueError) as exc:
        raise MilkShieldDomainError(
            "Tray photo could not be decoded for kernel inspection.",
            error_code="ERR_INVALID_IMAGE",
        ) from exc


def letterbox_tensor(image: Image.Image) -> NDArray[np.float32]:
    """Scale into a 640x640 frame keeping aspect ratio, pad grey; return 1x3x640x640."""
    width, height = image.size
    ratio = min(INPUT_SIZE / width, INPUT_SIZE / height)
    draw_w = max(1, round(width * ratio))
    draw_h = max(1, round(height * ratio))
    left = (INPUT_SIZE - draw_w) // 2
    top = (INPUT_SIZE - draw_h) // 2
    canvas = Image.new("RGB", (INPUT_SIZE, INPUT_SIZE), (LETTERBOX_FILL,) * 3)
    canvas.paste(image.resize((draw_w, draw_h), Image.Resampling.BILINEAR), (left, top))
    chw = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1) / 255.0
    return chw[np.newaxis, ...]


def _iou(a: NDArray[np.float32], b: NDArray[np.float32]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return float(inter / union) if union > 0 else 0.0


def decode_detections(
    output: NDArray[np.float32], labels: list[str], threshold: float
) -> list[str]:
    """Decode a 1x(4+C)xN YOLO head into kept labels (per-class NMS, max 60)."""
    channels = 4 + len(labels)
    if output.ndim != 3 or output.shape[0] != 1 or output.shape[1] != channels:
        raise DomainServiceUnavailableError(
            f"Kernel model output shape {tuple(output.shape)} does not match "
            f"{len(labels)} labels.",
            error_code="ERR_VISION_MODEL_INVALID",
        )
    preds = output[0]
    scores = preds[4:]
    class_idx = scores.argmax(axis=0)
    confidence = scores.max(axis=0)
    keep = confidence >= threshold
    if not keep.any():
        return []
    cx, cy, w, h = preds[0][keep], preds[1][keep], preds[2][keep], preds[3][keep]
    boxes = np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], axis=1)
    conf = confidence[keep]
    cls = class_idx[keep]

    kept: list[int] = []
    for i in np.argsort(-conf):
        if len(kept) >= MAX_DETECTIONS:
            break
        if all(
            cls[j] != cls[i] or _iou(boxes[i], boxes[j]) <= NMS_IOU_THRESHOLD for j in kept
        ):
            kept.append(int(i))
    return [labels[int(cls[i])] for i in kept]


class OnnxKernelInspector:
    """Lazy-loaded onnxruntime session over the served Farmer PWA model."""

    def __init__(self, model_dir: Path) -> None:
        self._model_dir = model_dir
        self._session: Any = None
        self._manifest: dict[str, Any] = {}

    def _load(self) -> None:
        if self._session is not None:
            return
        model_path = self._model_dir / MODEL_FILENAME
        manifest_path = self._model_dir / MANIFEST_FILENAME
        try:
            import onnxruntime as ort

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            session = ort.InferenceSession(
                str(model_path), providers=["CPUExecutionProvider"]
            )
        except (ImportError, OSError, ValueError, RuntimeError) as exc:
            raise DomainServiceUnavailableError(
                f"Kernel inspection model is unavailable ({model_path}).",
                error_code="ERR_VISION_MODEL_UNAVAILABLE",
            ) from exc
        if not manifest.get("calibrated") or not manifest.get("labels"):
            raise DomainServiceUnavailableError(
                "Kernel inspection model is not a calibrated, labelled release.",
                error_code="ERR_VISION_MODEL_UNAVAILABLE",
            )
        self._manifest = manifest
        self._session = session

    def inspect(self, image_b64: str) -> KernelInspection:
        image = _decode_image(image_b64)
        self._load()
        output = self._session.run(
            None, {self._session.get_inputs()[0].name: letterbox_tensor(image)}
        )[0]
        labels = list(self._manifest["labels"])
        threshold = float(
            self._manifest.get("confidence_threshold", DEFAULT_CONFIDENCE_THRESHOLD)
        )
        found = decode_detections(np.asarray(output, dtype=np.float32), labels, threshold)
        unhealthy = sum(1 for label in found if label not in SOUND_LABELS)
        damage_pct = round(unhealthy / len(found) * 100, 1) if found else 0.0
        return KernelInspection(
            kernel_count=len(found),
            unhealthy_count=unhealthy,
            damage_pct=damage_pct,
            model_version=str(self._manifest.get("model_version", "unknown")),
        )


def _default_model_dir() -> Path:
    configured = get_settings().vision_model_dir.strip()
    if configured:
        return Path(configured)
    # backend/app/modules/verification/kernel_inspector.py -> repo root
    return Path(__file__).resolve().parents[4] / "frontend" / "public" / "models"


@lru_cache(maxsize=1)
def get_kernel_inspector() -> OnnxKernelInspector:
    return OnnxKernelInspector(_default_model_dir())
