# MilkShield — Project Status & Engineering Handover

**Handover snapshot:** 2026-12-10 (first snapshot 2026-11-28)

**Overall status:** Core application modules, a trained YOLOv11n maize model and
automated checks are in place, and the farmer → API → PostGIS → dashboard loop
has been verified on the Docker stack. Field validation (yellow maize, physical
Android phones), human-recorded Bangla audio and production integrations remain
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
6. **Trained vision model (2026-11-28):** YOLOv11n on the White Maize Kernels
   dataset, two classes (`healthy`/`unhealthy`); ONNX FP32 served (held-out
   mAP50 0.954, recall 0.900). See [ml/vision/README.md](../ml/vision/README.md).
7. **Farmer app updates (2026-12-01 to 12-09):** single-kernel GREEN scans routed
   to AMBER; feed-type selector (maize photo check, oilcake/mixed picture
   questions, never GREEN without a photo); Bangla picture-first screens; all 64
   districts plus the six dairy-belt unions; "আপনি কে?" start page; interim
   text-to-speech Bangla clips of the fixed scripts.
8. **Alert gateway adapter (2026-12-01):** dashboard alerts go through an
   `AlertDeliveryGateway` interface (deterministic default) that records provider,
   request ID, status and attempts.
9. **Passport hardening (2026-12-10):** a reused photo no longer marks the
   original lot as blocked; issuance runs the YOLO model on the server, rejects
   photos without (enough) kernels, measures the damaged-kernel share, and never
   issues a tier more lenient than the model's.
10. **Persistence wiring and testing:** PostgreSQL/PostGIS repositories and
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
- **Verified on the Docker stack** (`mock_services=false`, real PostGIS): a farmer
  scan persisted to `feed_scans` and appeared on the processor dashboard
  (2026-11-28, again for a district scan on 2026-12-09), and lot passports were
  issued, verified and replay-blocked through the API (2026-12-10). The fast
  pytest suite itself uses in-memory adapters.

### Farmer PWA

- Mobile image capture, blur/brightness checks, local ONNX Runtime Web
  initialization, What-If storage controls, fixed advisory selection, and
  IndexedDB scan queue/sync code are implemented.
- Poor-quality images, photos with no detected kernel and missing weather
  abstain; a single-kernel GREEN becomes AMBER. The interface never converts an
  abstention to GREEN.
- Oilcake and mixed feed have no photo model; they use storage-time and
  visible-damage picture questions and are never GREEN.
- Scan sync targets `POST /api/v1/scans` and `POST /api/v1/scans/sync` using
  anonymous `device_client_id` plus `union_id`. Photos are not sent by default.
- The UI uses deterministic fixed scripts and audio paths with a Web Audio chime
  fallback; it makes no generative LLM calls.
- Browser checks covered the 390x844 and 1366x860 layouts, GREEN and RED
  predictions on held-out dataset photos, an offline scan from the service-worker
  cache, and scan sync to PostGIS. A physical-phone camera and offline-to-online
  cycle, and photos of Bangladeshi yellow maize, remain unverified.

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
- The server runs the YOLO model on the issuance photo: no kernels → `400
  ERR_NO_KERNELS_DETECTED`, fewer than 5 → `400 ERR_TOO_FEW_KERNELS`. The signed
  damage share comes from the model; the minimum tier is < 5 % GREEN, 5–20 %
  AMBER, ≥ 20 % RED (provisional, pending food-safety review) and the operator
  can only make it stricter. The audit log records kernel counts and any raised
  tier.
- Public lookup shows the signed risk tier and damage share, signature, digest,
  and pHash/attestation information. Tampered payloads and invalid signatures
  have explicit integrity alerts. A photo-replay attempt is shown on the original
  lot as an amber note; the original stays `VALID`.
- Limit: the check proves a fresh photo of real kernels was taken, not that the
  photographed kernels came from the shipped lot. Buyer sampling and lab tests
  remain necessary.
- Tests and mock-mode smoke checks exercise valid Ed25519 verification, digest
  checks, tamper rejection, and duplicate pHash rejection. A mock signature or
  fixture is labeled as such and must not be presented as a real cryptographic
  verification.

### Automated verification gates

Run on 2026-12-10:

| Gate | Result |
|---|---|
| `pytest backend/tests` | 104 passed |
| `pytest ml/vision/tests` | 4 passed |
| `ruff check backend ml/vision` | Passed |
| `npx tsc --noEmit` (frontend) | Passed |
| `npx vitest run` (frontend) | 43 passed across 10 files |
| `docker compose up -d --build` | Frontend and backend images built; stack healthy |

Passing tests do not establish carrier delivery, field accuracy or production
readiness.

## Known limitations and outstanding work

1. **Model trained on white maize only.** The dataset is white maize on a plain
   background, mostly one kernel per photo. Accuracy on Bangladeshi yellow maize
   and field photos is unmeasured; yellow colour may be read as damage. About 10 %
   of unhealthy kernels are missed on the test split (recall 0.900). The
   activation preview is not gradient-based Grad-CAM.
2. **Bangla audio is interim text-to-speech.** The clips are TTS
   (`ml/vision/generate_bangla_tts.py`) of the fixed, human-authored scripts, not
   human recordings approved by food-safety reviewers. A Web Audio chime is the
   fallback.
3. **Google sign-in works locally, in Testing mode.** A live Google-issued
   token exchange was verified on 2026-12-10 (`POST /api/v1/auth/google` → 200)
   for a Gmail registered as a feed-mill operator. The OAuth app is in Google's
   Testing mode (test users only), operators are added with
   `app.db.register_google_operator` rather than an admin screen, and a deployed
   origin must be added to the OAuth client before Google sign-in works there.
4. **External alert delivery is not integrated.** Alerts resolve fixed Bangla
   scripts and go through the `AlertDeliveryGateway` interface, whose default is
   a deterministic adapter; no live SMS, WhatsApp or IVR carrier is connected.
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
8. **Passport thresholds are provisional.** The 5 % / 20 % damage cut-offs and
   the 5-kernel minimum are engineering choices aligned with the demo presets,
   not food-safety-reviewed values.
9. **Oilcake/mixed-feed checks are not synced** to the processor dashboard, and
   their 10 % damage proxy is an assumption.

## Prioritized roadmap for teammates

### Done — Train and validate vision weights (2026-11-28)

Trained, evaluated on a held-out split and served; see
[ml/vision/README.md](../ml/vision/README.md) and
[DEV_RECORD](./DEV_RECORD.md).

### P0 — Validate the model on Bangladeshi yellow maize

- Photograph healthy and damaged yellow maize from local markets/farms under the
  farmer-app guidance (plain paper, daylight, 5+ kernels) and measure detection
  and healthy/unhealthy accuracy in the Farmer PWA.
- If accuracy drops, label a local set and fine-tune from the current weights
  with the existing notebook; keep the held-out evaluation and the FP32-vs-INT8
  recall check before replacing `frontend/public/models/`.
- Have food-safety reviewers confirm the passport damage thresholds.

### P1 — Record and review Bangla voice prompts

- Record all six fixed advisory clips (including `red_feed_01`) corresponding to
  `frontend/public/audio/bn/` filenames and the script registry in
  `backend/app/modules/advisory/`.
- Have Bangla-speaking food-safety reviewers approve the wording, pronunciation,
  urgency, and audio quality. Replace the interim TTS clips without changing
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
