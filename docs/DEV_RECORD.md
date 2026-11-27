# MilkShield Development Record

## Current Status
- **Stage:** Milestones 2–3 Farmer PWA and Processor Web Complete & Verified; real calibrated vision weights remain pending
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
| `core-scaffold` (Milestone 0 / Phase 1) | Tech Lead | Complete | Yes | Docker Compose, `.env.example`, Alembic `0001`, Pydantic/Zod contracts, ONNX/GeoJSON/`.ogg` fixtures, Mock adapters |
| `backend/auth` (JWT + RBAC) | Dev A | Complete | Yes | `security.py` (bcrypt), `rate_limit.py` (sliding-window device/IP limiter), `repository.py` (`PostgresUserRepository`), `service.py` (PyJWT HS256 access/refresh + rotation, `require_roles`, tenant/org scoping, anonymous field-scan validation), `router.py`, `seed_users.py`, Alembic `0002` |
| `backend/weather` (Open-Meteo + Cache) | Dev A | Complete | Yes | `client.py` (async `httpx` ERA5 + Forecast), `repository.py` (PostGIS centroid + 6h `WeatherCache`), `service.py` (`past_days` gap-stitching, `incomplete_weather` abstention, 06:00 BST scheduler), `router.py` |
| `backend/kinetics` (*A. flavus* + AFM1) | Dev A | Complete | Yes | `constants.py` (cardinal limits, aw, hepatic transfer, EU 50 ng/L, Fattah & Habib 2026 baselines), `schemas.py`, `KineticsService` (NumPy/SciPy hourly integration, 7d trajectory, What-If deltas, fail-safe abstention), `router.py` |
| `backend/advisory` (Bangla Rule Engine) | Dev B | Complete | Yes | Deterministic rules + `constants_scripts.py` synced with `docs/contracts/advisories.v1.json` |
| `backend/scans` (Anonymous Sync + Privacy) | Dev B | Complete | Yes | `FeedScan` PostGIS model (`snapped_geom`), `PostgresScanRepository`, `ScanService` (`WeatherService` -> `KineticsService` -> `AdvisoryService`), anonymous `device_client_id` + `union_id` validation, `client_scan_uuid` idempotency, conflict guard (`409`), opt-in photo privacy, Alembic `0003` |
| `backend/verification` (pHash + Ed25519) | Dev B | Complete | Yes | `LotPassport`/`SecurityAuditLog` PostGIS models, `PostgresVerificationRepository`, `VerificationService` (`ImageHash` 64-bit pHash Hamming `<= 5` check, live-camera/GPS/timestamp attestation, `PyNaCl` Ed25519 signing/verification from env keys), JWT RBAC (`feed_mill`/`processor`/`admin`) & tenant union guard, Alembic `0004` |
| `backend/dashboard` (PostGIS Map + Queue) | Dev B | Complete | Yes | `LabCalibration`/`AlertDispatch` models, `PostgresDashboardRepository` (PostGIS `ST_Centroid(ST_Collect(snapped_geom))` + `GROUP BY union_id`), `DashboardService` (Bayesian `KineticsService` calibration, fixed Bangla `AdvisoryService` bulk alerts), JWT RBAC & org/union tenant scoping, Alembic `0005` |
| `ml/vision` (YOLOv11n → ONNX INT8) | Dev C | Phase 1 Artifact Ready | Yes | `schemas.py`, `mock_vision_fixtures.json`, `build_phase1_onnx.py` (`yolov11n_maize_int8.onnx`), `generate_audio_fixtures.py` |
| `frontend/farmer-pwa` (Snap/Sense/Speak) | Dev D | Complete | Yes | Mobile-first capture, quality gating, local ONNX abstention, deterministic Bangla audio, What-If storage controls, Dexie offline queue and background sync; see Milestone 2 log and model limitations below |
| `frontend/processor-web` (Leaflet/Recharts) | Dev D | Complete | Yes | JWT role guards, village-aggregate offline map, snapshot analytics, testing queue, lab recalibration, fixed-script alerts, public passport proof, and live-camera issuance |

## Milestone 0 Verification Log (2026-11-27)
- **Docker Compose Config:** `docker compose config --quiet` passed.
- **Alembic PostGIS Migration DDL:** `alembic upgrade head --sql` compiled cleanly (`CREATE EXTENSION IF NOT EXISTS postgis`, all 8 tables, GiST spatial index `idx_dairy_unions_centroid_geom`, `ix_feed_scans_union_risk_date`).
- **Python Lint (`ruff`):** `ruff check backend ml/vision` passed (`0` errors).
- **Python Tests (`pytest`):** `ml/vision/tests` (`3 passed`) + `backend/tests` (`6 passed`) = **9 passed** in `0.54s`.
- **Frontend Verification:** `npx tsc --noEmit` (`0` errors), `npm test` (Vitest: `4 passed`), `npm run build` (Next.js production build: 9/9 routes compiled).
- **Live Health & Asset Checks:** Booted `uvicorn app.main:app` (`:8011`) and `next start` (`:3011`) locally; verified `200 OK` on `/health`, `/api/v1/health`, `/api/v1/advisories/registry`, `/api/v1/verify/MS-BD-2026-8841`, `/api/health`, `/farmer`, `/dashboard`, `/verify`, `/models/yolov11n_maize_int8.onnx`, `/audio/bn/red_01.ogg`, and `/geo/bd_dairy_belt.geojson`.

## Milestone 1 Verification Log — `backend/weather` (2026-11-27)
- **Implemented Files:** `backend/app/modules/weather/client.py`, `backend/app/modules/weather/repository.py`, `backend/app/modules/weather/service.py`, `backend/app/modules/weather/router.py`, `backend/tests/test_weather.py` (plus `WeatherService` type updates in `backend/app/modules/kinetics/router.py` and `backend/app/modules/scans/service.py`).
- **Behavior Verified:**
  - Async `httpx` Open-Meteo ERA5 Archive + Forecast (`past_days`) client with UTC normalization and bounds/null filtering.
  - Zero-gap ERA5-to-Forecast stitching (`stitch_hourly_series`), 6-hour union-level PostgreSQL `weather_cache` hit & TTL expiry, and `06:00 BST` (`Asia/Dhaka`) `APScheduler` job setup.
  - Fail-safe `status="incomplete_weather"` on archive 503, forecast timeout, timestamp gaps, or unknown unions — verified downstream with `MockKineticsService` + `AdvisoryService` to yield `ABSTAIN` (`MS_ABSTAIN_WEATHER_01`) and never `GREEN`.
  - RBAC-protected `POST /api/v1/weather/refresh` (`401` unauthenticated, `403` farmer, `200` processor).
- **Executed Commands:**
  - `./.venv/bin/pytest backend/tests -v` → **19 passed** (`6` core scaffold + `13` weather unit, mocked-HTTP, repository, and FastAPI router tests) in `0.53s`.
  - `./.venv/bin/ruff check backend` → **All checks passed!** (`0` errors).

## Milestone 1 Verification Log — `backend/kinetics` (2026-11-27)
- **Implemented Files:** `backend/app/modules/kinetics/constants.py`, `backend/app/modules/kinetics/schemas.py`, `backend/app/modules/kinetics/service.py`, `backend/app/modules/kinetics/router.py`, `backend/app/modules/scans/service.py` (vision fail-safe propagation + `KineticsService` wiring), `backend/tests/test_kinetics.py`, `backend/tests/test_weather.py` (`KineticsService` reference update).
- **Behavior Verified:**
  - Centralized all peer-reviewed scientific & regulatory constants in `constants.py` with citations (*A. flavus* cardinal temperatures `10.0 / 32.5 / 37.5 / 42.0 °C`, `aw >= 0.78` / `RH 75%` threshold, bovine hepatic carry-over `1.7%–2.5%` on `4.5 kg/d` concentrate & `9.0 L/d` yield, EU Reg `2023/915` `50 ng/L` AFM1 ceiling, Fattah & Habib `2026` `83%` exceedance & union baselines).
  - Hourly NumPy/SciPy (`scipy.integrate.trapezoid`) cumulative fungal proliferation + logistic AFB1 accumulation outputting `risk_score`, `days_to_high_risk` countdown, `trajectory_7d`, What-If `intervention_deltas` (`sundry`, `pics`), `carryover_range_ng_l`, and `eu_limit_exceedance_ratio`.
  - Monotonicity property tests across monsoon temperature (`25–37°C`), RH (`75–99%`), kernel damage (`0–60%`), and 40 randomized dominated monsoon pairs; dry-season Bogura vs. Savar moderate vs. Sirajganj monsoon fixtures; fail-safe `ABSTAIN` propagation on `incomplete_weather` and failed vision quality (`BLUR`, `UNDEREXPOSED`, `OVEREXPOSED`).
- **Executed Commands:**
  - `./.venv/bin/pytest backend/tests -v` → **27 passed** (`6` core scaffold + `8` kinetics unit/property/safety/router tests + `13` weather tests) in `0.79s`.
  - `./.venv/bin/ruff check backend` → **All checks passed!** (`0` errors).

## Milestone 1 Verification Log — `backend/auth` (2026-11-27)
- **Implemented Files:** `backend/app/core/config.py`, `backend/app/core/database.py`, `backend/app/main.py`, `backend/app/db/base.py`, `backend/app/db/seed_unions.py`, `backend/app/db/seed_users.py`, `backend/app/modules/auth/models.py`, `backend/app/modules/auth/schemas.py`, `backend/app/modules/auth/security.py`, `backend/app/modules/auth/rate_limit.py`, `backend/app/modules/auth/repository.py`, `backend/app/modules/auth/service.py`, `backend/app/modules/auth/router.py`, `backend/alembic/versions/0002_auth_tenant_scoping.py`, `backend/app/modules/weather/service.py` (`union_exists`), `backend/app/modules/scans/` (`schemas.py`, `service.py`, `router.py`), `backend/app/modules/dashboard/` (`schemas.py`, `service.py`, `router.py`), `backend/app/modules/verification/service.py`, `backend/tests/conftest.py`, `backend/tests/test_core_scaffold.py`, `backend/tests/test_auth.py`, `.agents/rules/02.backend-api-db.md`.
- **Behavior Verified:**
  - Bcrypt password hashing & verification (`security.py`), including SHA-256 pre-hash support for >72-byte passwords and constant-time rejection of wrong/corrupt hashes.
  - PyJWT HS256 access/refresh token issuance & verification (`AuthService`), enforcing explicit algorithm allowlist (`HS256`/`HS384`/`HS512`), required claims, token-type isolation (`access` vs `refresh`), single-use refresh token rotation with replay rejection, and production insecure-secret guardrails.
  - Role-dependency guards (`require_roles`) and tenant/organization scoping (`require_tenant_union_access`, `filter_scoped_unions`) across `/api/v1/dashboard/overview`, `/api/v1/dashboard/lab-records`, `/api/v1/dashboard/unions/{union_id}/recalibrate`, `/api/v1/dashboard/alerts`, `/api/v1/verify/issue`, and `/api/v1/weather/refresh`.
  - Zero-friction anonymous farmer scan validation on `POST /api/v1/scans` and `POST /api/v1/scans/sync` (non-nil `device_client_id`, valid `union_id`, `extra="forbid"` zero-PII enforcement, and `SlidingWindowRateLimiter` per-device + per-IP `429 ERR_RATE_LIMITED`).
  - Deterministic dev/demo seed users (`processor@milkshield.bd`, `processor.chattogram@milkshield.bd`, `feedmill@milkshield.bd`, `coop@milkshield.bd`, `farmer@milkshield.bd`, `admin@milkshield.bd`) in `backend/app/db/seed_users.py`, with `import_all_models()` + `configure_mappers()` registering `DairyUnion` and all FK targets cleanly before session/mapper operations (preventing `NoReferencedTableError`).
- **Executed Commands:**
  - `./.venv/bin/pytest backend/tests -v` → **43 passed** (`16` auth/RBAC/tenant/rate-limit/mapper tests + `6` core scaffold + `8` kinetics + `13` weather tests) in `3.74s`.
  - `./.venv/bin/ruff check backend` → **All checks passed!** (`0` errors).
  - `../.venv/bin/alembic upgrade head --sql` (from `backend/`) → compiled `0001_initial_postgis -> 0002_auth_tenant_scoping` cleanly.

## Milestone 1 Verification Log — `backend/scans` (2026-11-28)
- **Implemented Files:** `backend/app/modules/scans/models.py`, `backend/app/modules/scans/schemas.py`, `backend/app/modules/scans/repository.py`, `backend/app/modules/scans/service.py`, `backend/app/modules/scans/router.py`, `backend/alembic/versions/0003_scans_postgis_persistence.py`, `backend/app/modules/weather/schemas.py` (`UnionCentroidCoordinates`), `backend/app/modules/weather/service.py` (`get_union_coordinates`), `backend/tests/test_scans.py`, `backend/tests/test_weather.py`, `backend/tests/test_kinetics.py`.
- **Behavior Verified:**
  - Full production scan pipeline wiring `WeatherService` → `KineticsService` → `AdvisoryService` (zero LLM calls) → `PostgresScanRepository` (PostgreSQL + PostGIS `snapped_geom` `POINT(lon lat)` SRID `4326` with GiST index `idx_feed_scans_snapped_geom`).
  - Strict ingress & privacy validation (`extra="forbid"` zero-PII enforcement, non-nil `device_client_id` and `client_scan_uuid`, valid `union_id`, kernel damage count consistency `damaged_kernel_count <= total_kernel_count`, and `opt_in_photo_b64` retention strictly gated on `share_photo_opt_in=True`).
  - Fail-safe abstention (`MS_ABSTAIN_PHOTO_01` / `MS_ABSTAIN_WEATHER_01`, never defaulting to `GREEN`) on `ABSTAIN` vision status, failed quality flag, blur (`laplacian_variance < 50.0`), darkness/glare (`mean_luminance < 40.0` or `> 235.0`), low confidence (`< 0.45`), or `incomplete_weather`.
  - Offline batch sync (`POST /api/v1/scans/sync`) with intra-batch deduplication, per-union weather/centroid batch caching, `client_scan_uuid` idempotency, `(device_client_id, union_id)` conflict rejection (`409 ERR_SCAN_CONFLICT`), and sliding-window rate limiting (`429 ERR_RATE_LIMITED`).
  - Strict module boundaries verified via AST/source checks (no raw SQL in `scans/router.py`, no cross-module repository imports).
- **Executed Commands:**
  - `./.venv/bin/pytest backend/tests -v` → **58 passed** (`15` scans unit/repository/PostGIS/safety/integration tests + `16` auth + `6` core scaffold + `8` kinetics + `13` weather tests) in `4.09s`.
  - `./.venv/bin/ruff check backend` → **All checks passed!** (`0` errors).
  - `../.venv/bin/alembic upgrade head --sql` (from `backend/`) → compiled `0001_initial_postgis -> 0002_auth_tenant_scoping -> 0003_scans_postgis_persistence` cleanly.

## Milestone 1 Verification Log — `backend/verification` (2026-11-28)
- **Implemented Files:** `backend/app/modules/verification/models.py`, `backend/app/modules/verification/schemas.py`, `backend/app/modules/verification/repository.py`, `backend/app/modules/verification/service.py`, `backend/app/modules/verification/router.py`, `backend/alembic/versions/0004_verification_lot_passports.py`, `backend/tests/test_verification.py`, `backend/tests/test_auth.py`, `backend/tests/test_core_scaffold.py`.
- **Behavior Verified:**
  - Strict JWT RBAC (`feed_mill`, `processor`, `admin`) + tenant union scoping on `POST /api/v1/verify/issue` and `POST /api/v1/verify/simulate` (`401` unauthenticated, `403` for `farmer`/`cooperative` or out-of-scope unions), with public QR verification lookup on `GET /api/v1/verify/{lot_id}`.
  - 64-bit DCT perceptual hashing (`ImageHash`) duplicate-tray detection (`Hamming distance <= 5`) blocking exact replays and resized/JPEG-recompressed tray photos with `409 ERR_PHASH_DUPLICATE` and appending `PHASH_BLOCKED` entries to `security_audit_logs`.
  - Live-camera (`attestation_mode == "live_camera"`), capture timestamp freshness (`<= 15m`), and GPS union-radius attestation (`<= 50 km` Haversine from `dairy_unions` centroid), snapping stored geometry to PostGIS `snapped_geom` (`POINT(lon lat)` SRID `4326`).
  - `PyNaCl` Ed25519 signing and verification over canonical JSON + SHA-256 ledger digest chaining (`prev_ledger_digest_sha256`), loading keys strictly from `MILKSHIELD_ED25519_PRIVATE_KEY_B64` / `MILKSHIELD_ED25519_PUBLIC_KEY_B64` (raising `RuntimeError` if missing in production or mismatched), and detecting altered `verdict_tier`, `damage_pct`, `canonical_payload_json`, or signature bytes as `INVALID_SIGNATURE` (`TAMPER_DETECTED`).
- **Executed Commands:**
  - `./.venv/bin/pytest backend/tests -v` → **67 passed** (`9` verification unit/security/pHash/Ed25519/PostGIS/RBAC tests + `15` scans + `16` auth + `6` core scaffold + `8` kinetics + `13` weather tests) in `4.52s`.
  - `./.venv/bin/ruff check backend` → **All checks passed!** (`0` errors).
  - `../.venv/bin/alembic upgrade head --sql` (from `backend/`) → compiled `0001_initial_postgis -> 0002_auth_tenant_scoping -> 0003_scans_postgis_persistence -> 0004_verification_lot_passports` cleanly.

## Milestone 1 Verification Log — `backend/dashboard` (2026-11-28)
- **Implemented Files:** `backend/app/modules/dashboard/models.py`, `backend/app/modules/dashboard/schemas.py`, `backend/app/modules/dashboard/repository.py`, `backend/app/modules/dashboard/service.py`, `backend/app/modules/dashboard/router.py`, `backend/alembic/versions/0005_dashboard_lab_org_calibration.py`, `backend/tests/test_dashboard.py`.
- **Behavior Verified:**
  - Strict JWT RBAC (`processor`, `cooperative`, `admin`) + tenant union & `org_id` isolation across `GET /api/v1/dashboard/overview`, `GET/POST /api/v1/dashboard/lab-records`, `POST /api/v1/dashboard/unions/{union_id}/recalibrate`, and `GET/POST /api/v1/dashboard/alerts` (`401` unauthenticated, `403` for `farmer`/`feed_mill` or out-of-scope unions).
  - PostGIS village-only aggregation (`PostgresDashboardRepository.get_union_aggregates`) computing `ST_Y`/`ST_X` over `COALESCE(ST_Centroid(ST_Collect(feed_scans.snapped_geom)), dairy_unions.centroid_geom)` with `GROUP BY dairy_unions.union_id`, excluding `ABSTAIN` (`projected_afm1_ng_l IS NULL`) scans from AFM1 averaging, ranking the collection-point testing queue descending by `projected_afm1_ng_l`, and exposing zero `device_client_id`, `client_scan_uuid`, `opt_in_photo_b64`, or smallholder PII.
  - Accredited lab ELISA/Strip/HPLC ingestion (`POST /api/v1/dashboard/lab-records`) and Bayesian/empirical union baseline recalibration (`POST /api/v1/dashboard/unions/{union_id}/recalibrate`) via `KineticsService.apply_lab_calibration` and assay reliability weighting (`HPLC=1.00`, `ELISA=0.92`, `Strip=0.75`), persisting cleanly to `lab_calibrations` with org isolation (and global `dairy_unions.calibration_factor` updates for `admin`).
  - Bulk monsoon warning dispatch (`POST /api/v1/dashboard/alerts`) with atomic tenant validation, union deduplication, fixed human-reviewed Bangla script resolution via `AdvisoryService` (zero generative LLM calls), and audit persistence to `alert_dispatches`.
  - Strict module boundaries verified via AST/source checks (no raw SQL or repository imports in `dashboard/router.py`, no cross-module `models` or `repository` imports).
- **Executed Commands:**
  - `./.venv/bin/pytest backend/tests -v` → **76 passed** (`9` dashboard unit/privacy/PostGIS/RBAC/integration tests + `9` verification + `15` scans + `16` auth + `6` core scaffold + `8` kinetics + `13` weather tests) in `4.32s`.
  - `./.venv/bin/ruff check backend` → **All checks passed!** (`0` errors).
  - `../.venv/bin/alembic upgrade head --sql` (from `backend/`) → compiled `0001_initial_postgis -> 0002_auth_tenant_scoping -> 0003_scans_postgis_persistence -> 0004_verification_lot_passports -> 0005_dashboard_lab_org_calibration` cleanly.

## Milestone 2 Verification Log — `frontend/farmer-pwa`
- **Implemented Files:** `frontend/src/app/farmer/page.tsx`, `frontend/src/components/farmer/FeedCanvas.tsx`, `frontend/src/components/farmer/Afm1TrajectoryChart.tsx`, `frontend/src/lib/vision/onnxVision.ts`, `frontend/src/lib/offline/db.ts`, `frontend/src/lib/api/scanSync.ts`, `frontend/src/lib/api/weather.ts`, `frontend/src/lib/audio/banglaPlayer.ts`, `frontend/src/lib/kinetics/localKinetics.ts`, `frontend/public/sw.js`, `frontend/public/models/manifest.json`, and focused tests in `frontend/tests/unit/`.
- **Behavior Verified:**
  - Responsive `/farmer` capture flow for rear-camera and gallery images, mobile-first layout, explicit loading/empty/offline/error/success states, and 52px minimum touch targets at 390x844.
  - Brightness/blur quality gate before local ONNX Runtime Web inference; low-quality, missing-weather, and uncalibrated-model cases abstain rather than defaulting to GREEN. Images remain in memory and are not included in scan submissions by default.
  - Deterministic advisory script/audio selection using the bundled Bangla OGG files, with Web Audio chime fallback; no generative LLM text or runtime calls.
  - Sun-Dry and Airtight PICS Bag What-If toggles, union weather cache, anonymous IndexedDB device identity and queued scan records, and foreground/service-worker sync paths targeting `POST /api/v1/scans` and batch `POST /api/v1/scans/sync` (`{items: [...]}`).
  - Browser validation at 390x844 and 1280x800 checked layout/overflow, touch targets, What-If controls, audio replay, weather caching, service-worker precache, and local ONNX execution/abstention.
- **Executed Commands:**
  - `npm --prefix frontend run typecheck` → passed (`tsc --noEmit`, 0 errors).
  - `npm --prefix frontend test` → **11 tests passed** across 3 files.
  - `npm --prefix frontend run build` → passed; Next.js compiled and generated all 9 routes.
  - `git diff --check` and `node --check frontend/public/sw.js` → passed.
- **Limitations:** The bundled 3.5 KB ONNX artifact is an untrained Phase 1 fixture and is marked `calibrated: false`; consequently live camera scans abstain and cannot sync as real predictions until calibrated weights are supplied. The supplied model does not expose gradients, so the UI activation preview is not gradient-based Grad-CAM and discloses that limitation. Successful real-backend scan synchronization remains to be verified against a running API.

## Milestone 3 Verification Log — `frontend/processor-web`
- **Implemented Files:** `frontend/src/app/{dashboard,login,verify}/`, `frontend/src/app/layout.tsx`, `frontend/src/app/globals.css`, `frontend/src/components/{auth,processor,verify}/`, `frontend/src/lib/api/`, `frontend/src/lib/verification/integrity.ts`, `frontend/src/lib/useNetworkStatus.ts`, `frontend/src/types/api.ts`, and `frontend/tests/unit/processor-web.test.ts`. `docs/ARCHITECTURE.md` records route boundaries, role/API contracts, offline map behavior, and the recalibration contract.
- **Behavior Verified:**
  - `/dashboard` requires a session with an allowed processor/cooperative/admin role; `/login` validates and stores short-lived auth tokens in tab-scoped session storage. Passport lookup and `/verify/[lotId]` remain public.
  - The Leaflet map loads and validates the bundled dairy-belt GeoJSON and displays union-level aggregate markers only. OpenStreetMap tiles are optional online decoration; the map layer remains available offline. Recharts shows the current union snapshot and tier distribution, not a fabricated historical trend.
  - The ranked queue, ELISA/strip/HPLC upload, saved-record-ID recalibration, and fixed human-reviewed Bangla warning dispatch are connected to the specified dashboard APIs. The assay is uploaded once; recalibration references its saved ID so it cannot create a duplicate record. The backend keeps its backward-compatible one-call recalibration payload.
  - Public passport views display signature, pHash, ledger-digest and audit status; `INVALID_SIGNATURE`, `TAMPER_DETECTED`, and blocked pHash outcomes receive integrity alerts. Demo fixture results are clearly labeled as non-cryptographic. Authorized issuance uses live camera capture only; it does not offer a gallery upload.
  - Loading, empty, offline, error, and success states are explicit. Interactive controls meet the 52px minimum at the 390x844 mobile viewport, including Leaflet zoom controls.
  - Browser checks at 390x844 and 1280x800 covered login, role redirect, dashboard data/map/charts/queue/forms, offline banner, public lookup/detail, demo-proof labeling, layout overflow, and console errors. No console errors or horizontal overflow were observed.
  - Safety audit confirmed deterministic fixed-script advisories with no LLM imports in farmer paths, fail-safe photo/weather abstention, RED Bangla/audio mapping, village-level PII exclusion, and pHash/Ed25519 tamper rejection. No user-facing toxin-free or absolute-safety claims were found.
- **Executed Commands:**
  - `./.venv/bin/pytest backend/tests/test_scans.py backend/tests/test_kinetics.py backend/tests/test_dashboard.py backend/tests/test_verification.py backend/tests/test_core_scaffold.py -q` → **48 passed** (1 deprecation warning).
  - `./.venv/bin/pytest backend/tests/test_dashboard.py -q` → **10 passed**; `./.venv/bin/ruff check backend/app/modules/dashboard backend/tests/test_dashboard.py` → all checks passed.
  - `npm --prefix frontend run typecheck` → passed (`tsc --noEmit`, 0 errors).
  - `npm --prefix frontend test` → **18 tests passed** across 4 files.
  - `npm --prefix frontend run build` → passed; Next.js 15.5.29 compiled and generated all 9 routes. The build ran from an isolated temporary source copy because an existing Next.js listener on port 3000 shares the workspace `.next` output.
  - `git diff --check` → passed.
- **Limitations:** Dashboard charts represent a current snapshot because the API does not provide historical observations. `NEXT_PUBLIC_USE_MOCK_API` defaults to mock mode: fixture data is visibly labeled and all write/issuance actions are disabled. Real JWT/API writes, camera permissions, and backend passport signatures require a configured live API. OSM tiles require connectivity; the bundled GeoJSON does not. A separate unfiltered `pytest backend/tests -q` run was stopped after more than four minutes without completing; the targeted safety suite above passed.

## Known Issues & Limitations
- Initial prototype (`docs/reference-ui/milkshield_demo.html`) uses simulated inference. The current runnable `yolov11n_maize_int8.onnx` is an untrained fixture for E2E `onnxruntime-web` verification; replace it with calibrated White Maize weights and update the manifest before enabling live scan sync. Gradient-based Grad-CAM also requires a model/export that exposes gradients or equivalent saliency support.
- **Docker Daemon Socket Permissions:** In the current dev host session, `/var/run/docker.sock` returned `permission denied` (`srw-rw---- 1 nobody nobody`), so live PostgreSQL+PostGIS container boot (`docker compose up --build`) could not be executed from this environment and remains pending host Docker group access (`docker compose up --build` + `alembic upgrade head` + `python -m app.db.seed_unions` + `python -m app.db.seed_users`). All services were verified via `docker compose config`, `alembic upgrade head --sql`, and live local `uvicorn` + `next start` runs.
- All Milestone 1 backend modules (`auth`, `weather`, `kinetics`, `advisory`, `scans`, `dashboard`, `verification`) now run production repositories/services wired to PostgreSQL+PostGIS (without Redis per `docker-compose.yml` and `pyproject.toml`), degrading gracefully to dev/test in-memory or seed adapters when Postgres is offline in non-production dev/test mode while failing closed in production. The farmer PWA and processor web surfaces are implemented; calibrated model weights and live production integrations remain pending.

## Test Harness Optimization — 2026-11-28
- Shared API tests now use deterministic in-memory weather, scan, dashboard, verification, and user repositories. The real `AuthService` password/JWT validation remains active; test-local weather overrides still flow through scan and verification service factories.
- `backend/alembic/versions/0001_initial_postgis_schema.py` widens the fresh `alembic_version.version_num` column from `VARCHAR(32)` to `VARCHAR(128)` before later revisions update it.
- **Executed Commands:** `./.venv/bin/pytest backend/tests -v` → **77 passed in 4.04s**; `./.venv/bin/ruff check backend` → all checks passed; `cd backend && ../.venv/bin/alembic upgrade head --sql` → compiled through revision `0005`, emitting `ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(128)`.

## Milestone 2 / Release Candidate Verification — 2026-11-27
- **Automated checks — PASS:** `./.venv/bin/pytest backend/tests` → **77 passed in 5.17s** (one Starlette deprecation warning); `./.venv/bin/pytest ml/vision/tests` → **3 passed in 0.47s** (one pytest-asyncio deprecation warning); `./.venv/bin/ruff check backend ml/vision` → all checks passed; `npm --prefix frontend run typecheck` → passed; `npm --prefix frontend test` → **18 passed across 4 files** (Vite CJS deprecation warning).
- **Safety audit — PASS:** `./.venv/bin/pytest backend/tests/test_scans.py backend/tests/test_weather.py backend/tests/test_verification.py -q` → **37 passed in 0.90s**, covering blurry/dark and missing-weather abstention, RED fixed-script mapping, pHash replay rejection, and Ed25519 tamper rejection. Source searches found no generative-model imports in farmer paths; the only prohibited-safety-claim phrase match was a backend comment stating that such claims must never be made. Live overview and alert audit responses contained no farmer/device/photo PII fields.
- **Production build — PASS:** `npm --prefix frontend run build` in an isolated source copy (to avoid sharing `.next` with the active Next.js process) compiled successfully and generated all 9 routes. Next.js also completed its lint and type-validity checks.
- **HTTP preflight — PASS:** Backend `/health`, `/api/v1/health`, and frontend `/api/health`, `/farmer`, `/dashboard`, `/verify`, `/login` returned HTTP 200. `docker compose config --quiet` passed.
- **Authenticated API smoke — PASS in development mock mode:** Processor and feed-mill login returned HTTP 200. Dashboard overview returned 6 village aggregates and no farmer/device/photo PII fields. Lab-record ingestion returned HTTP 201. Alert dispatch returned HTTP 200 and `MS_RED_01` matched the immutable Bangla text and audio path in the human-reviewed script registry; its audit response also contained no farmer/device/photo PII fields. The mock response listed 340 recipients.
- **Passport API smoke — PASS in development mock mode:** Issuance returned HTTP 201; the public verification endpoint returned `VALID` after checking the Ed25519 signature and SHA-256 ledger digest. Reposting the identical frame returned HTTP 409 with pHash Hamming distance 0 (threshold 5). The frame was generated for this API smoke and submitted with live-camera attestation metadata; it was not captured from a physical camera.
- **Browser checks — PASS / PARTIAL:** At 390x844, the Farmer PWA reached model `READY`, ran the clearly labeled synthetic RED demo, loaded `/audio/bn/red_01.ogg` with HTTP 200, and had no page errors during demo interaction. Sun-Dry and PICS controls toggled, the offline indicator appeared, and the service-worker-controlled `/farmer` route reloaded successfully while offline; the unavailable weather request produced the expected strip-test abstention rather than GREEN. The dashboard correctly redirected unauthenticated access to `/login`.
- **Not verified / blocked:** The backend health endpoint reports `environment=development`, `mock_services=true`, and `database=mocked`; the frontend health endpoint reports `mockMode=true`. Thus API writes, alerts, and passport records were in-memory smoke checks, not persistent PostgreSQL or external delivery verification. The browser's public lookup did not find the API-issued lot because the frontend uses its mock adapter, so real browser-to-API dashboard/passport flows remain unverified. The untrained, uncalibrated ONNX fixture intentionally marks demo scans as synthetic and ineligible for processor sync; no real camera scan or live `/api/v1/scans` → `/api/v1/scans/sync` queue cycle was claimed. Docker container status and clean boot/migrations could not be verified because access to `/var/run/docker.sock` is denied; only Compose configuration validation passed.
- **Secrets hygiene:** `.env` is ignored and not tracked. No credentials, tokens, private keys, or API keys were added to the development record.
