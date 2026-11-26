# MilkShield — Engineering Constitution & Architecture Rules

## 1. Mission & Product Identity
MilkShield is a 100% software-based, zero-hardware aflatoxin early-warning platform ("Snap, Sense, Speak") protecting Bangladesh's dairy supply chain from Aflatoxin B1 (cattle feed) to Aflatoxin M1 (children's milk).
- **Surface A — Farmer Mobile PWA:** Offline-first Next.js PWA running quantized YOLOv11n (INT8 ONNX) locally via ONNX Runtime Web, delivering fixed, human-authored Bangla voice alerts (Green / Amber / Red).
- **Surface B — Processor & Feed Mill Dashboard:** Next.js + Leaflet + Recharts web cockpit showing village-level risk maps, ranked collection-point testing queues, feed-to-milk AFM1 carry-over estimates, and lab-result recalibration.
- **Surface C — Commercial Trust Layer:** "MilkShield-checked" feed-mill verification using live-camera attestation, perceptual hashing (pHash) duplicate-tray detection, and Ed25519 cryptographically signed QR lot reports.

## 2. Non-Negotiable Safety & Ethical Invariants
Never violate these rules under any circumstances:
1. **Risk, Not Measurement:** Never display text claiming feed or milk is "toxin-free" or "100% safe." MilkShield ranks risk and directs strip/lab testing.
2. **Zero Generative LLM Text to Farmers:** Never wire an LLM to generate farmer advice. Farmer alerts MUST map deterministically to fixed, human-reviewed Bangla safety scripts and pre-recorded Bangla audio clips.
3. **Fail-Safe Abstention:** Poor lighting, blurry images, low confidence, or missing weather history MUST trigger a retake prompt or strip-test recommendation. NEVER default to Green.
4. **Village-Level Privacy by Default:** Processor dashboards aggregate risk at the village/union level so individual smallholders cannot be blacklisted. Raw farmer photos stay on-device (IndexedDB) unless explicitly shared.
5. **Production Zero-Cloud-LLM Rule:** Production inference runs locally (ONNX Runtime Web) + deterministic Python (NumPy/SciPy) kinetics + Open-Meteo API. Do not introduce paid cloud LLM calls or MCP servers into production runtime paths.

## 3. Locked Technology Stack
Do not add new frameworks, ORMs, or cloud services without explicit user approval:
- **Frontend:** Next.js (App Router), React, TypeScript (strict), Tailwind CSS, Zod, IndexedDB (Dexie or idb), ONNX Runtime Web, Leaflet, Recharts.
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 + GeoAlchemy2, Alembic, PostgreSQL + PostGIS, httpx, ImageHash (pHash), PyNaCl (Ed25519).
- **ML / Science:** PyTorch, Ultralytics YOLO11 (`YOLOv11n` → ONNX INT8), OpenCV, Grad-CAM, NumPy, SciPy.
- **Testing & Ops:** pytest, httpx TestClient, Vitest, Playwright, Docker & Docker Compose.

## 4. Engineering Working Rules
- **Architecture Before Code:** Before implementing any new feature or module, update `docs/ARCHITECTURE.md` and produce an Implementation Plan artifact with module boundaries, schemas, and Mermaid diagrams. Wait for approval.
- **Strict Modularity:** Modules communicate only via typed interfaces, Pydantic/Zod contracts, and FastAPI REST endpoints. Never import internal files across module boundaries.
- **Team Parallelism:** Provide mock adapters/fixtures when a module depends on an unfinished module so teammates can work independently.
- **No Fake Completeness:** Never leave stubbed logic disguised as finished code. Clearly mark any mock/placeholder with `TODO(phase-X)` and log it in `docs/DEV_RECORD.md`.
- **Mandatory Verification:** Never claim code works until you have executed tests/commands and inspected real outputs. After every completed milestone, update `docs/DEV_RECORD.md` with what is implemented, tested, verified, or still pending.
- **Preserve Visual Identity:** Reference `docs/reference-ui/` for all frontend work. Maintain our fresh, young, minimalist, non-generic aesthetic.