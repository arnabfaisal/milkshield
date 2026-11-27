# MilkShield — Project Status & Engineering Handover

**Handover snapshot:** 2026-11-28

**Overall status:** Core application modules and automated checks are implemented;
calibrated vision assets and production integrations/hardware validation remain
open. This is a development/release-candidate handover, not a production safety
certification.

## What has been completed

MilkShield has progressed from a scaffold to an integrated software prototype:

1. **Foundation and contracts:** Docker Compose services, typed API contracts,
   local assets, health routes, initial PostGIS schema, and migrations
   `0001`–`0005`.
2. **Weather and risk calculations:** Open-Meteo archive/forecast client and
   cache, weather-history gap handling, abstention for incomplete weather, and
   deterministic Python kinetics for feed-to-milk risk projections and storage
   what-if scenarios.
3. **Advisories and anonymous scans:** Fixed, versioned Bangla advisory scripts;
   anonymous device/union scan contracts; idempotent scan sync; privacy-preserving
   snapped locations; and optional photo-sharing handling.
4. **Dashboard and commercial trust:** JWT/RBAC and tenant-scoped APIs, village
   aggregation, lab-result recalibration, fixed-script alert dispatch audit
   records, and lot passports using pHash duplicate detection, Ed25519 signatures,
   and SHA-256 ledger digests.
5. **Farmer PWA and Processor Web:** `/farmer`, `/dashboard`, `/verify`,
   `/verify/[lotId]`, and `/login`; explicit request/network states; offline
   support; responsive controls; authenticated navigation; and Google OAuth
   support for already-registered institutional accounts.
6. **Persistence wiring and testing:** PostgreSQL/PostGIS repositories and
   migrations are implemented. The test harness uses fast in-memory adapters for
   external dependencies while keeping real password/JWT behavior active. The
   initial migration sets `alembic_version.version_num` to `String(128)`, so the
   later migration identifiers fit.

Implementation details and historical command results are recorded in
[docs/DEV_RECORD.md](./DEV_RECORD.md); architecture and interface decisions are
in [docs/ARCHITECTURE.md](./ARCHITECTURE.md).

## What currently works

### Backend API

- FastAPI exposes health, auth, scan, weather/kinetics, dashboard, and public
  verification endpoints.
- Password authentication issues the standard MilkShield access/refresh token
  pair. Google ID-token verification is injectable for tests; a Google login
  resolves only an active, already registered institutional account. MilkShield
  database role and tenant scopes remain authoritative.
- Role checks and union/organization scoping protect dashboard, lab,
  recalibration, alert, and passport-issuance operations.
- Scan and dashboard interfaces preserve anonymous scan IDs and aggregate
  processor views at union/village level; dashboard responses exclude
  smallholder/device/photo fields.
- Open-Meteo enrichment is external and can fail or be incomplete. Missing
  history follows the fail-safe abstention path rather than defaulting to GREEN.

### PostGIS persistence

- SQLAlchemy/PostGIS models, repositories, and Alembic revisions `0001`–`0005`
  cover auth/tenancy, scans, passports/audit logs, and dashboard lab/alert data.
- The default development seed data includes six dairy-belt unions and six
  role-scoped demo users.
- Durable behavior requires `USE_MOCK_SERVICES=false`, a reachable PostGIS
  database, migrations applied, and valid signing configuration where passport
  issuance is used.
- **Verification boundary:** repository and migration code exists, but do not
  infer a durable end-to-end write/read test from the fast in-memory pytest suite
  or mock-mode API smoke results. The release-candidate record notes that Docker
  boot and persistent writes were not verified in the environment where Docker
  socket access was denied. A separate live health check during the documentation
  pass reported `mock_services=false`, `database=connected`, and frontend
  `mockMode=false`; this proves health probes only, not a durable write/read
  cycle. Docker container state could not be independently inspected because
  access to `/var/run/docker.sock` was denied.

### Farmer PWA

- Mobile image capture, blur/brightness checks, local ONNX Runtime Web
  initialization, What-If storage controls, fixed advisory selection, and
  IndexedDB scan queue/sync code are implemented.
- Poor-quality images, missing weather, and an uncalibrated model abstain; the
  interface does not convert them to a GREEN result.
- Scan sync targets `POST /api/v1/scans` and `POST /api/v1/scans/sync` using
  anonymous `device_client_id` plus `union_id`. Photos are not sent by default.
- The UI uses deterministic fixed scripts and audio paths with a Web Audio chime
  fallback; it makes no generative LLM calls.
- The documented browser checks covered the 390x844 and 1280x800 layouts,
  service-worker/offline behavior, local inference setup, and expected
  abstention. A real calibrated prediction and physical-phone offline-to-online
  sync cycle remain unverified.

### Processor dashboard

- The dashboard is JWT-protected and uses village/union aggregates only.
- Leaflet uses the bundled Bangladesh dairy-belt GeoJSON as its offline base;
  OpenStreetMap tiles are optional online decoration. Recharts currently
  visualizes current snapshots/comparisons, not historical time-series data.
- The testing queue is ranked by risk. Lab ELISA/strip/HPLC ingestion and
  recalibration APIs, fixed Bangla warning script selection, and persisted alert
  audit records are implemented.
- A recorded alert dispatch is an audit action, not proof that a message reached
  a farmer or organization.

### Lot passport verification

- Passport issuance requires an authenticated eligible role and live-camera
  attestation; the client issuance flow does not offer a gallery-upload path.
- Public lookup shows signature, digest, and pHash/attestation information.
  Tampered payloads and invalid signatures have explicit integrity alerts.
- Tests and mock-mode smoke checks exercise valid Ed25519 verification, digest
  checks, tamper rejection, and duplicate pHash rejection. A mock signature or
  fixture is labeled as such and must not be presented as a real cryptographic
  verification.

### Automated verification gates

The latest recorded auth-extension run reports:

| Gate | Recorded result |
|---|---|
| `./.venv/bin/pytest backend/tests -v` | 84 passed in 12.27s |
| `./.venv/bin/ruff check backend` | Passed |
| `./.venv/bin/pytest ml/vision/tests -v` | 3 passed (recorded in release verification) |
| `./.venv/bin/ruff check backend ml/vision` | Passed (recorded in release verification) |
| `npm --prefix frontend run typecheck` | Passed |
| `npm --prefix frontend test` | 21 passed across 5 files |
| `npm --prefix frontend run build` | Passed; all 9 routes generated |
| `docker compose config --quiet` | Passed |

These are historical results from the recorded environment, not a claim that the
commands were rerun as part of this document update. Earlier release-candidate
smoke requests returned successful HTTP responses while mock adapters were
enabled; they did **not** establish durable database writes or carrier delivery.

## Known limitations and outstanding work

1. **Vision model is an uncalibrated fixture.** The bundled
   `frontend/public/models/yolov11n_maize_int8.onnx` is a small runnable Phase 1
   fixture, and `frontend/public/models/manifest.json` explicitly says
   `calibrated: false`. It is not trained/calibrated field evidence. The farmer
   flow abstains on its output, so scans must not be treated as real positive
   predictions or synced as calibrated results. The supplied model does not
   expose gradients; the current activation preview is not gradient-based
   Grad-CAM.
2. **Bangla audio assets are synthetic.** The five `.ogg` files are deterministic
   generated tones produced by `ml/vision/generate_audio_fixtures.py`, not
   human-recorded Bangla voice guidance. The player attempts the bundled clip
   and falls back to a deterministic Web Audio chime. Fixed script text remains
   human-authored; no browser speech generation or LLM-generated advice is
   required.
3. **Google sign-in needs deployment configuration.** The current environment
   leaves `GOOGLE_CLIENT_ID` and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` blank. The login
   screen therefore shows a configuration hint and disables the button. A
   live Google-issued token exchange has not been verified.
4. **External alert delivery is not integrated.** Alert requests resolve fixed
   Bangla scripts and write audit records to `alert_dispatches`; there is no
   live SMS, WhatsApp, or IVR carrier gateway connected.
5. **Physical-device workflow is pending.** Camera behavior and a real offline
   queue-to-online-sync cycle have not been verified on physical Android
   hardware.
6. **Production-readiness gaps remain.** Current recorded smoke checks include
   development/mock modes. Staging deployment, production key management,
   operational monitoring, backup/restore, carrier integration, and field
   validation are not established by passing unit tests.
7. **Dashboard history is limited.** Charts represent current snapshots and
   comparisons; historical trend storage/querying is not implemented as a
   verified capability.

## Prioritized roadmap for teammates

### P0 — Train, calibrate, and validate vision weights

- Implement the Phase 2 training/export workflow described in
  [ml/vision/README.md](../ml/vision/README.md), using the documented dataset
  provenance and license.
- Add reproducible evaluation, held-out data, INT8-vs-reference metrics,
  calibration/threshold documentation, and safety review before replacing
  `ml/vision/weights/` and
  `frontend/public/models/yolov11n_maize_int8.onnx`.
- Update `frontend/public/models/manifest.json` only when real model version,
  calibration state, labels, and validated thresholds are known. Preserve
  abstention for out-of-distribution, low-confidence, blurry, dark, and
  overexposed inputs. Validate whether a gradient/saliency-capable export is
  feasible before describing any overlay as Grad-CAM.

### P1 — Record and review Bangla voice prompts

- Record all five fixed advisory clips corresponding to
  `frontend/public/audio/bn/` filenames and the script registry in
  `backend/app/modules/advisory/`.
- Have Bangla-speaking food-safety reviewers approve the wording, pronunciation,
  urgency, and audio quality. Replace the generated tones without changing
  advisory selection logic.
- Test playback, download size, offline precache, and chime fallback on
  low-cost Android browsers.

### P1 — Validate a real mobile offline-to-online scan cycle

- Configure a non-mock API and migrated PostGIS database; run the Farmer PWA on
  physical Android devices at 390x844-equivalent and smaller viewports.
- Exercise permission denial, camera capture, poor lighting/blur abstention,
  lost connectivity, queued scan persistence across reload/restart, reconnect,
  duplicate/idempotent sync, and server rejection/error recovery.
- Verify API/database records contain only anonymous device and union-scoped
  scan data by default; confirm no raw photo transfer without opt-in.
- Do not use the uncalibrated fixture as evidence of predictive performance.

### P2 — Integrate real alert delivery

- Define an adapter/interface and provider-specific secrets/configuration outside
  the dashboard domain, then implement the selected SMS/WhatsApp/IVR gateway.
- Keep script IDs and Bangla copy deterministic and human-reviewed; record
  provider request IDs, delivery results, retry state, and audit events without
  exposing smallholder identities to dashboard aggregation.
- Add mocked-transport tests for success, timeout, retry, and provider rejection
  before a controlled staging trial.

### P2 — Complete staging and production hardening

- Deploy with `ENVIRONMENT=production`, `USE_MOCK_SERVICES=false`, and
  `NEXT_PUBLIC_USE_MOCK_API=false`; use strong unique secrets and rotate
  development/demo credentials and signing keys.
- Set exact production `CORS_ORIGINS`, Google OAuth audience/origins (if enabled),
  HTTPS, secure proxy headers, database TLS/least privilege, backups and restore
  drills, log redaction, monitoring, rate-limit review, and incident procedures.
- Apply migrations against a disposable staging database first; verify the
  production build receives the intended `NEXT_PUBLIC_*` values and does not
  ship development keys or mock data.
- Run end-to-end tests against a real staged database and API, then repeat the
  privacy/safety/anti-spoofing audit. Do not equate mock-mode smoke checks with
  production certification.
