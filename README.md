# MilkShield — AI-Powered Aflatoxin Early Warning ("Snap, Sense, Speak")

MilkShield is a 100% software-based, zero-hardware aflatoxin early-warning platform protecting Bangladesh's dairy supply chain from **Aflatoxin B1 (AFB1)** in cattle feed to **Aflatoxin M1 (AFM1)** in milk.

## Architecture Overview
- **Surface A — Farmer Mobile PWA (`/farmer`):** Offline-first Next.js PWA running quantized `YOLOv11n` INT8 locally via ONNX Runtime Web with pre-inference blur/exposure quality gates, deterministic human-reviewed Bangla voice alerts (`.ogg`), and IndexedDB offline scan queueing (`device_client_id`).
- **Surface B — Processor & Feed Mill Dashboard (`/dashboard`):** JWT RBAC-protected clinical cockpit featuring a village-level Leaflet map over bundled `bd_dairy_belt.geojson`, ranked collection-point testing queue, 3-step hepatic carry-over simulator, and lab ELISA/strip recalibration.
- **Surface C — Commercial Trust Layer (`/verify`):** Live-camera attestation, 64-bit DCT `pHash` duplicate-tray detection (`Hamming <= 5`), and `Ed25519` cryptographically signed QR lot passports.

## Quickstart (Docker Compose)

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
2. Boot PostgreSQL+PostGIS, FastAPI, and Next.js:
   ```bash
   docker compose up --build -d
   ```
3. Run database migrations & seed the 6 Bangladesh dairy belt unions:
   ```bash
   docker compose exec backend alembic upgrade head
   docker compose exec backend python -m app.db.seed_unions
   ```
4. Verify health checks:
   - Backend: `curl http://localhost:8000/health`
   - Frontend: `curl http://localhost:3000/api/health`

## Local Development & Verification

- **Backend tests:**
  ```bash
  cd backend && pytest -v
  ```
- **ML Vision & Audio fixture checks:**
  ```bash
  cd ml/vision && pytest -v
  ```
- **Frontend typecheck, Vitest & production build:**
  ```bash
  cd frontend && npx tsc --noEmit && npm test && npm run build
  ```

## Key Documentation
- [System Architecture](docs/ARCHITECTURE.md)
- [UI/UX Design Specification](docs/UI_SPEC.md)
- [Development Record](docs/DEV_RECORD.md)
- [Engineering Constitution](AGENTS.md)
