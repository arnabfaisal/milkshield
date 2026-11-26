---
trigger: glob
globs: "ml/**, backend/app/modules/kinetics/**, frontend/src/lib/vision/**"
description: YOLOv11n ONNX INT8 pipeline, Grad-CAM explainability, Aspergillus flavus kinetics, and feed-to-milk AFM1 carry-over equations.
---

# ML Vision & Scientific Modeling Standards

## Vision Pipeline (`YOLOv11n`)
- Training dataset: White Maize Kernels Visible Quality Defects Dataset (Kiwoli et al., 2026; CC BY 4.0).
- Export target: ONNX with static INT8 quantization targeting fast mobile CPU execution in ONNX Runtime Web.
- Pre-inference quality gate MUST reject images failing blur (Laplacian variance), underexposure, or overexposure thresholds BEFORE running risk scoring.
- Always expose bounding boxes + Grad-CAM / activation heatmap overlays so users see *which* kernels drove the damage score.

## Kinetic Fungal Growth & Carry-Over Engine
- Keep all scientific constants (temperature cardinal limits for *Aspergillus flavus*, RH/water-activity thresholds, bovine hepatic AFB1-to-AFM1 transfer rate, EU 50 ng/L limit) in a single documented config file (`constants.py`) with peer-reviewed citations—zero magic numbers inside functions.
- Monotonicity invariant: Holding damage constant, higher monsoon temperature (25–37°C) and higher relative humidity (>75%) MUST strictly increase or maintain risk and reduce `days_to_high_risk`.
- Always provide deterministic unit fixtures (dry-season baseline vs. Sirajganj monsoon peak vs. degraded photo) so frontend and backend devs can test without GPU hardware.