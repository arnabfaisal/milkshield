# MilkShield Vision Pipeline (`ml/vision`)

Edge computer-vision pipeline for cattle-feed kernel screening (`YOLOv11n` ONNX) and pre-inference image quality gating.

## Dataset Provenance
- **Dataset:** White Maize Kernels Visible Quality Defects Dataset (Kiwoli et al., 2026), Harvard Dataverse [`doi:10.7910/DVN/IWAUTS`](https://doi.org/10.7910/DVN/IWAUTS) — Dataverse license CC0 1.0 (article: CC BY 4.0).
- **5,143** smartphone photos, **13,533** YOLO-format kernel boxes.
- **Classes (2):** `0 = healthy`, `1 = unhealthy` (visible surface defect). Labels are visual judgements, not mycotoxin measurements.

## Trained model (Phase 2, 2026-11-28)
`train_export_colab.ipynb` downloads the dataset on a Colab GPU, makes a seeded 80/10/10 split, trains `yolo11n.pt` at 640 px for 60 epochs, evaluates on the held-out test split, exports ONNX FP32 and static-QDQ INT8, and packages everything into `milkshield_model.zip`.

Held-out test split (515 images) — full numbers in [`reports/metrics.json`](reports/metrics.json):

| Model | mAP50 | mAP50-95 | Precision | Recall |
|---|---|---|---|---|
| ONNX FP32 — **served by the PWA** | 0.954 | 0.903 | 0.897 | 0.900 |
| ONNX INT8 (not served) | 0.939 | 0.853 | 0.816 | 0.862 |

INT8 loses too much recall (missed unhealthy kernels are the unsafe error), so the PWA serves `weights/yolov11n_maize_fp32.onnx`, copied byte-identical to `frontend/public/models/yolov11n_maize_fp32.onnx`. Signature: `images [1, 3, 640, 640]` → `output0 [1, 6, 8400]`.

`frontend/public/models/manifest.json` tells the PWA the label order, confidence threshold and preprocessing (`letterbox`), so replacing the model only needs a new `.onnx` and manifest.

## Phase 1 fixture (legacy)
`build_phase1_onnx.py` still generates the original untrained 5-label fixture (`output0 [1, 9, 8400]`) for pipeline tests. It is no longer shipped; the PWA decoder accepts it only when the manifest lists no `labels`.

## Bangla Audio Fixtures (ADR-007)
`generate_audio_fixtures.py` synthesizes deterministic, valid `.ogg` audio fixtures under `frontend/public/audio/bn/` for all 5 canonical advisory scripts (`MS_RED_01`, `MS_AMBER_01`, `MS_GREEN_01`, `MS_ABSTAIN_PHOTO_01`, `MS_ABSTAIN_WEATHER_01`) so studio-recorded Bangla voice files can swap in without code changes.
