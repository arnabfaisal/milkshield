# MilkShield Development Record

## Current Status
- **Stage:** Milestone 0 / Phase 1 Core Scaffold Complete & Verified (Ready for Milestone 1 Parallel Module Implementation)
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
| `backend/scans` (Anonymous Sync + Privacy) | Dev B | Scaffold + Auth Guarded | Baseline | `FeedScan` model, `MockScanService` + anonymous `device_client_id` + `union_id` validation + sliding-window rate limiting + zero-PII `extra="forbid"` (`TODO(phase-2)` PostGIS persistence) |
| `backend/verification` (pHash + Ed25519) | Dev B | Scaffold + Auth Guarded | Baseline | `LotPassport`/`SecurityAuditLog` models, ephemeral `PyNaCl` `MockVerificationService` + JWT RBAC & tenant union guard (`TODO(phase-2)` ImageHash + DB) |
| `backend/dashboard` (PostGIS Map + Queue) | Dev B | Scaffold + Auth Guarded | Baseline | `LabCalibration`/`AlertDispatch` models, 6-hub `MockDashboardService` + JWT RBAC & org/union tenant scoping + `/lab-records` (`TODO(phase-2)` PostGIS `GROUP BY`) |
| `ml/vision` (YOLOv11n → ONNX INT8) | Dev C | Phase 1 Artifact Ready | Yes | `schemas.py`, `mock_vision_fixtures.json`, `build_phase1_onnx.py` (`yolov11n_maize_int8.onnx`), `generate_audio_fixtures.py` |
| `frontend/farmer-pwa` (Snap/Sense/Speak) | Dev D | Scaffold + Contracts | Baseline | Zod `api.ts`, `mockVisionAdapter.ts`, `.ogg` fixtures, `sw.js`, `/farmer` shell (`TODO(phase-2)` full UI) |
| `frontend/processor-web` (Leaflet/Recharts) | Dev D | Scaffold + Contracts | Baseline | `bd_dairy_belt.geojson`, `client.ts`/`mockAdapter.ts`, `/dashboard`, `/verify`, `/login` shells (`TODO(phase-2)` full UI) |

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
- **Implemented Files:** `backend/app/core/config.py`, `backend/app/main.py`, `backend/app/modules/auth/models.py`, `backend/app/modules/auth/schemas.py`, `backend/app/modules/auth/security.py`, `backend/app/modules/auth/rate_limit.py`, `backend/app/modules/auth/repository.py`, `backend/app/modules/auth/service.py`, `backend/app/modules/auth/router.py`, `backend/app/db/seed_users.py`, `backend/alembic/versions/0002_auth_tenant_scoping.py`, `backend/app/modules/weather/service.py` (`union_exists`), `backend/app/modules/scans/` (`schemas.py`, `service.py`, `router.py`), `backend/app/modules/dashboard/` (`schemas.py`, `service.py`, `router.py`), `backend/app/modules/verification/service.py`, `backend/tests/conftest.py`, `backend/tests/test_core_scaffold.py`, `backend/tests/test_auth.py`.
- **Behavior Verified:**
  - Bcrypt password hashing & verification (`security.py`), including SHA-256 pre-hash support for >72-byte passwords and constant-time rejection of wrong/corrupt hashes.
  - PyJWT HS256 access/refresh token issuance & verification (`AuthService`), enforcing explicit algorithm allowlist (`HS256`/`HS384`/`HS512`), required claims, token-type isolation (`access` vs `refresh`), single-use refresh token rotation with replay rejection, and production insecure-secret guardrails.
  - Role-dependency guards (`require_roles`) and tenant/organization scoping (`require_tenant_union_access`, `filter_scoped_unions`) across `/api/v1/dashboard/overview`, `/api/v1/dashboard/lab-records`, `/api/v1/dashboard/unions/{union_id}/recalibrate`, `/api/v1/dashboard/alerts`, `/api/v1/verify/issue`, and `/api/v1/weather/refresh`.
  - Zero-friction anonymous farmer scan validation on `POST /api/v1/scans` and `POST /api/v1/scans/sync` (non-nil `device_client_id`, valid `union_id`, `extra="forbid"` zero-PII enforcement, and `SlidingWindowRateLimiter` per-device + per-IP `429 ERR_RATE_LIMITED`).
  - Deterministic dev/demo seed users (`processor@milkshield.bd`, `processor.chattogram@milkshield.bd`, `feedmill@milkshield.bd`, `coop@milkshield.bd`, `farmer@milkshield.bd`, `admin@milkshield.bd`) in `backend/app/db/seed_users.py`.
- **Executed Commands:**
  - `./.venv/bin/pytest backend/tests -v` → **42 passed** (`15` auth/RBAC/tenant/rate-limit tests + `6` core scaffold + `8` kinetics + `13` weather tests) in `3.13s`.
  - `./.venv/bin/ruff check backend` → **All checks passed!** (`0` errors).
  - `../.venv/bin/alembic upgrade head --sql` (from `backend/`) → compiled `0001_initial_postgis -> 0002_auth_tenant_scoping` cleanly.

## Known Issues & Limitations
- Initial prototype (`docs/reference-ui/milkshield_demo.html`) uses simulated inference; Phase 1–2 ships a valid runnable `yolov11n_maize_int8.onnx` artifact for E2E `onnxruntime-web` verification, to be swapped with Colab/Kaggle-trained White Maize weights without code changes.
- **Docker Daemon Socket Permissions:** In the current dev host session, `/var/run/docker.sock` returned `permission denied` (`srw-rw---- 1 nobody nobody`), so live PostgreSQL+PostGIS container boot (`docker compose up --build`) could not be executed from this environment and remains pending host Docker group access (`docker compose up --build` + `alembic upgrade head` + `python -m app.db.seed_unions` + `python -m app.db.seed_users`). All services were verified via `docker compose config`, `alembic upgrade head --sql`, and live local `uvicorn` + `next start` runs.
- Remaining Phase 1 domain services (`scans`, `dashboard`, `verification`) still run their persistence/aggregation layers via deterministic `Mock*Service` adapters marked `TODO(phase-2)` (now wired to live `auth`, `weather`, `kinetics`, and `advisory`) until their Milestone 1 PostGIS persistence implementations are completed. (Weather caching uses PostgreSQL `weather_cache` without Redis per `docker-compose.yml` and `pyproject.toml`, and `weather` / `auth` degrade gracefully to seed data when Postgres is offline in non-production dev/test mode.)