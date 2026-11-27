# MilkShield Vision Pipeline (`ml/vision`)

Edge computer-vision pipeline for cattle-feed defect detection (`YOLOv11n` INT8 ONNX) and pre-inference image quality gating.

## Dataset Provenance
- **Dataset:** White Maize Kernels Visible Quality Defects Dataset (Kiwoli et al., 2026; **CC BY 4.0**).
- **Defect Classes (5):** `cracked`, `insect_hole`, `mold_spot`, `discolored`, `intact`.

## Phase 1 Runnable ONNX Artifact (ADR-008)
`build_phase1_onnx.py` generates a valid, lightweight INT8-quantized ONNX model (`weights/yolov11n_maize_int8.onnx`) matching the exact YOLOv11n tensor signature (`images: [1, 3, 640, 640]` -> `output0: [1, 9, 8400]`) and copies it to `frontend/public/models/yolov11n_maize_int8.onnx` so `onnxruntime-web`, WASM headers, and end-to-end preprocessing can be verified immediately without GPU hardware.

## Phase 2 Fine-Tuning (Colab / Kaggle GPU)
TODO(phase-2): Add `train_yolov11n.py`, `export_int8_onnx.py`, and `train_export_colab.ipynb` to fine-tune `yolo11n.pt` on White Maize Kernels and drop the calibrated INT8 `.onnx` into `frontend/public/models/yolov11n_maize_int8.onnx` with zero frontend/backend code changes.

## Bangla Audio Fixtures (ADR-007)
`generate_audio_fixtures.py` synthesizes deterministic, valid `.ogg` audio fixtures under `frontend/public/audio/bn/` for all 5 canonical advisory scripts (`MS_RED_01`, `MS_AMBER_01`, `MS_GREEN_01`, `MS_ABSTAIN_PHOTO_01`, `MS_ABSTAIN_WEATHER_01`) so studio-recorded Bangla voice files can swap in without code changes.
