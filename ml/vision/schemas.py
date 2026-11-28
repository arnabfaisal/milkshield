"""Shared Pydantic v2 contracts for MilkShield edge vision output (ADR-008)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

KernelLabel = Literal[
    "cracked",
    "insect_hole",
    "mold_spot",
    "discolored",
    "intact",
    # Trained model labels (White Maize Kernels dataset, Kiwoli et al. 2026)
    "healthy",
    "unhealthy",
]
RejectionReason = Literal["BLUR", "UNDEREXPOSED", "OVEREXPOSED"]


class KernelBox(BaseModel):
    """Normalized bounding box and defect class emitted by YOLOv11n INT8."""

    model_config = ConfigDict(populate_by_name=True)

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    w: float = Field(gt=0.0, le=1.0)
    h: float = Field(gt=0.0, le=1.0)
    label: KernelLabel
    confidence: float = Field(ge=0.0, le=1.0)


class QualityMetrics(BaseModel):
    """Pre-inference image quality gate telemetry (Laplacian blur & luminance)."""

    model_config = ConfigDict(populate_by_name=True)

    laplacian_variance: float = Field(alias="laplacianVariance", ge=0.0)
    mean_luminance: float = Field(alias="meanLuminance", ge=0.0, le=255.0)
    passed: bool
    rejection_reason: RejectionReason | None = Field(default=None, alias="rejectionReason")

    @model_validator(mode="after")
    def validate_abstention_consistency(self) -> QualityMetrics:
        if not self.passed and self.rejection_reason is None:
            raise ValueError("rejectionReason must be set when quality gate fails")
        if self.passed and self.rejection_reason is not None:
            raise ValueError("rejectionReason must be null when quality gate passes")
        return self


class VisionResult(BaseModel):
    """Canonical VisionResult contract shared with frontend/src/types/api.ts."""

    model_config = ConfigDict(populate_by_name=True)

    status: Literal["OK", "ABSTAIN"]
    quality: QualityMetrics
    damaged_kernel_pct: float = Field(alias="damagedKernelPct", ge=0.0, le=100.0)
    detections: list[KernelBox]
    heatmap_grid: list[list[float]] = Field(alias="heatmapGrid")
    inference_ms: float = Field(alias="inferenceMs", ge=0.0)
    model_version: str = Field(alias="modelVersion", min_length=1)

    @model_validator(mode="after")
    def validate_heatmap_and_abstain(self) -> VisionResult:
        if len(self.heatmap_grid) != 16 or any(len(row) != 16 for row in self.heatmap_grid):
            raise ValueError("heatmapGrid must be a 16x16 matrix")
        for row in self.heatmap_grid:
            for val in row:
                if not (0.0 <= val <= 1.0):
                    raise ValueError("heatmapGrid values must be normalized within [0, 1]")
        if not self.quality.passed and self.status != "ABSTAIN":
            raise ValueError("VisionResult.status must be ABSTAIN when quality.passed is False")
        return self
