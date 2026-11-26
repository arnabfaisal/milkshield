# MilkShield Development Record

## Current Status
- **Stage:** Architecture & Setup Complete (Transitioning from Prototype to Modular Production App)
- **Reference UI:** Stored in `docs/reference-ui/`

## Architectural Decisions Log
- **ADR-001:** 100% software, zero-hardware architecture (Smartphone ONNX INT8 + Open-Meteo ERA5 + FastAPI/PostGIS).
- **ADR-002:** Deterministic human-authored Bangla voice clips for farmer safety; zero generative LLM outputs to farmers.
- **ADR-003:** Village-level default aggregation in Processor Dashboard to prevent smallholder blacklisting.
- **ADR-004:** Anti-spoofing layer (`pHash` duplicate detection + `Ed25519` signed QR reports) for commercial feed checks.
- **ADR-005:** Farmer PWA zero-friction offline use & scan sync via anonymous locally generated `device_client_id` scoped to `union_id` (rate-limited, village-snapped, zero PII); strict JWT RBAC enforced on all `/dashboard` endpoints, lab ELISA uploads, bulk monsoon alerts, and commercial verification issuance.
- **ADR-006:** Processor `/dashboard` Leaflet map renders over bundled local `bd_dairy_belt.geojson` so offline/congested venue demos work 100% reliably, with OpenStreetMap tiles loaded only as an optional online enhancement.
- **ADR-007:** Phase 1 generates deterministic valid `.ogg` audio fixtures for all 5 Bangla advisory scripts (`RED`, `AMBER`, `GREEN`, `ABSTAIN_PHOTO`, `ABSTAIN_WEATHER`) plus Web Audio chime fallback under clean drop-in paths (`frontend/public/audio/bn/`) for zero-code-change studio audio swaps.
- **ADR-008:** Phase 1–2 ships a valid, runnable `yolov11n_maize_int8.onnx` artifact + `mock_vision_fixtures.json` to verify `onnxruntime-web`, WASM headers, and E2E pipeline immediately; real White Maize Kernels fine-tuning & INT8 export live in a standalone script/notebook under `ml/vision/` for Colab/Kaggle GPU training.

## Module Checklist
| Module | Owner | Status | Tests Verified | Notes |
| :--- | :--- | :--- | :---: | :--- |
| `docs/ARCHITECTURE.md` & `UI_SPEC.md` | Tech Lead | Approved Baseline | N/A | Locked with ADR-005..008 |
| `backend/auth` (JWT + RBAC) | Dev A | Pending | No | |
| `backend/weather` (Open-Meteo + Cache) | Dev A | Pending | No | |
| `backend/kinetics` (*A. flavus* + AFM1) | Dev A | Pending | No | |
| `backend/advisory` (Bangla Rule Engine) | Dev B | Pending | No | |
| `backend/scans` (Anonymous Sync + Privacy) | Dev B | Pending | No | |
| `backend/verification` (pHash + Ed25519) | Dev B | Pending | No | |
| `backend/dashboard` (PostGIS Map + Queue) | Dev B | Pending | No | |
| `ml/vision` (YOLOv11n → ONNX INT8) | Dev C | Pending | No | Phase 1 ONNX + Colab trainer |
| `frontend/farmer-pwa` (Snap/Sense/Speak) | Dev D | Pending | No | Offline-first IndexedDB + `.ogg` |
| `frontend/processor-web` (Leaflet/Recharts) | Dev D | Pending | No | GeoJSON offline map + `reference-ui` |

## Known Issues & Limitations
- Initial prototype (`docs/reference-ui/milkshield_demo.html`) uses simulated inference; Phase 1–2 ships a valid runnable `yolov11n_maize_int8.onnx` artifact for E2E `onnxruntime-web` verification, to be swapped with Colab/Kaggle-trained White Maize weights without code changes.