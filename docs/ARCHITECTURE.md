# MilkShield — System Architecture & Engineering Specification

> **Status:** Approved Baseline (Phases 1–6 Locked; Ready for Phase 1 Implementation)  
> **Source of Truth:** Derived from `AGENTS.md`, `docs/DEV_RECORD.md`, `.agents/rules/*`, and `docs/reference-ui/milkshield_demo.html`.

---

## 0. Non-Negotiable Safety & Architectural Invariants

Every subsystem in MilkShield MUST uphold the five constitutional invariants defined in `AGENTS.md`:

1. **Risk, Not Measurement:** Never display or return text claiming feed or milk is `"toxin-free"` or `"100% safe"`. MilkShield outputs probabilistic/kinetic risk tiers and directs strip or accredited ELISA/HPLC testing.
2. **Zero Generative LLM Text to Farmers:** Farmer advisories MUST resolve deterministically to fixed, human-reviewed Bangla script IDs and pre-recorded `.mp3`/`.ogg` audio clips. No LLM calls exist in production runtime paths.
3. **Fail-Safe Abstention:**
   - Single-kernel scan caution: when a calibrated scan passes quality and weather checks with only one detected kernel (`detections.length === 1`) and would otherwise resolve to `GREEN`, route it to `AMBER` (`MS_AMBER_01`) for strip/collection-centre verification. Images failing the pre-inference quality gate (blur via Laplacian variance, under/overexposure), low model confidence, or missing/incomplete Open-Meteo weather history (`status: "incomplete_weather"`) MUST return `ABSTAIN` (retake prompt or strip-test directive). **NEVER default to `GREEN`.**
4. **Village-Level Privacy by Default:** Processor dashboards aggregate metrics at the union/village centroid (`GEOMETRY(Point, 4326)`). Individual smallholder coordinates are snapped to union centroids prior to aggregation; raw feed photos remain on-device in IndexedDB unless `share_photo_opt_in == True`.
5. **Zero-Hardware, Zero-Cloud-LLM Production Stack:** Edge vision runs locally via ONNX Runtime Web (`YOLOv11n` INT8); backend kinetics run deterministically in Python (`NumPy`/`SciPy`); climate data comes from Open-Meteo ERA5 + Forecast API; commercial trust uses `ImageHash` (`pHash`) and `PyNaCl` (`Ed25519`).

---

## 1. Phase 1 — Requirements & Locked Design Decisions

### 1.1 Functional Requirements

| ID | Surface / Domain | Requirement |
| :--- | :--- | :--- |
| **FR-01** | Farmer PWA (`/farmer`) | Capture feed-tray image via device rear camera (`capture="environment"`) or load test presets; run local pre-inference quality gate (blur/exposure) before inference. |
| **FR-02** | Farmer PWA (`/farmer`) | Run `YOLOv11n` INT8 ONNX locally in browser via ONNX Runtime Web; render kernel bounding boxes and Grad-CAM / activation heatmap toggles on HTML5 `<canvas>`. |
| **FR-03** | Farmer PWA (`/farmer`) | Combine detected physical kernel damage (`%` & defect classes) with union-level 14-day + 7-day Open-Meteo weather (cached locally or live) to compute `GREEN` / `AMBER` / `RED` / `ABSTAIN` tier, projected milk AFM1 (`ng/L`), and `days_to_high_risk` countdown. |
| **FR-04** | Farmer PWA (`/farmer`) | Support interactive "What-If" simulation (storage duration, RH%, ambient temp, and interventions: `none`, `sundry` `-35%`, `pics` `-55%`) with a 7-day projected AFM1 Recharts curve vs. EU Reg 2023/915 ceiling (`50 ng/L`). |
| **FR-05** | Farmer PWA (`/farmer`) | Play deterministic Bangla audio alert (precached `.ogg` drop-in files under `frontend/public/audio/bn/`, with Web Audio chime fallback) paired with fixed Bangla + English text. |
| **FR-06** | Farmer PWA (`/farmer`) | Queue unsynced scan payloads in IndexedDB (Dexie/idb) when offline; automatically flush to `POST /api/v1/scans` and `/api/v1/scans/sync` using an anonymous locally generated `device_client_id` scoped to `union_id` (rate-limited, village-snapped, zero PII). |
| **FR-07** | Processor Dashboard (`/dashboard`) | Display village-level KPI summary (active villages, high-risk hubs flagged, peak projected AFM1, targeted testing efficiency) and a Leaflet map rendered over bundled local `bd_dairy_belt.geojson` (with optional online OpenStreetMap tiles) and pulsing `RED` village-centroid markers. |
| **FR-08** | Processor Dashboard (`/dashboard`) | Render a ranked collection-point testing queue sorted by projected AFM1 risk so strip/ELISA testing budgets target hotspots first; support JWT-protected inline logging of accredited ELISA / Lateral Flow / HPLC lab results to recalibrate a village's risk baseline. |
| **FR-09** | Processor Dashboard (`/dashboard`) | Visualize the 3-step Feed-to-Milk Hepatic Carry-Over pipeline (`AFB1 µg/kg` -> `1.7%–2.5%` hepatic hydroxylation -> `AFM1 ng/L` vs. EU `50 ng/L` + EFSA Margin of Exposure) and dispatch targeted or bulk Bangla monsoon alerts (JWT RBAC required) with an audit log. |
| **FR-10** | Commercial Trust (`/verify`) | Issue `"MilkShield-checked"` lot passports for commercial feed mills (JWT `feed_mill` RBAC required) using live-camera attestation (`getUserMedia` live frame, gallery uploads blocked), 64-bit `pHash` duplicate-tray check (rejecting Hamming distance `<= 5`), and `Ed25519` canonical JSON signing. |
| **FR-11** | Commercial Trust (`/verify/[lotId]`) | Publicly verify QR passport URLs (`GET /api/v1/verify/{lot_id}`) by recomputing canonical payload digest and verifying the `Ed25519` signature, plus exposing an authorized red-team simulation mode (`pHash` replay & payload tampering) for audit/demo inspection. |
| **FR-12** | Backend Weather & Cron | Fetch hourly temperature (`°C`) and relative humidity (`%`) per dairy union from Open-Meteo ERA5 + Forecast API (`past_days` gap-stitching), cache in PostgreSQL for 6 hours, and run daily `06:00 BST` monsoon refresh + alert evaluation. |
| **FR-13** | Auth & RBAC | Issue JWT access/refresh tokens with strict RBAC (`farmer`, `cooperative`, `processor`, `feed_mill`, `admin`) protecting all `/dashboard/*`, lab ELISA uploads, bulk monsoon alerts, and commercial `/verify/issue` endpoints. |
| **FR-14 (Proposed)** | Institutional Auth & Navigation | Add Google ID-token sign-in for active registered `cooperative`, `processor`, `feed_mill`, and `admin` users only. Validate token audience and verified email on the backend, then issue the existing scoped MilkShield `TokenPair`; rehydrate `/api/v1/auth/me` in shared browser auth state and update the navbar immediately on login/logout. |

- **Alert Delivery Gateway Boundary:** Alert dispatch from `POST /api/v1/dashboard/alerts` delegates delivery to an adapter interface outside `app/modules/dashboard` (`app/core/alert_gateway.py`), recording provider identifier, request ID, delivery status, and attempt count while keeping Bangla scripts fixed and human-reviewed (zero LLM).

### 1.2 Non-Functional Requirements

| Category | Target / Constraint | Verification Method |
| :--- | :--- | :--- |
| **Budget Android Performance** | `YOLOv11n` INT8 inference `<= 150ms` (target `~60–90ms`) on mid/low-tier Android Chrome (e.g., 3–4 GB RAM, Snapdragon 665/Helio G85 class); initial precached PWA payload (shell + INT8 `.onnx` + Bangla audio clips) `<= 15 MB`. | ONNX Runtime Web benchmark + Lighthouse mobile throttling (`390x844`). |
| **Offline Reliability** | 100% of "Snap, Sense, Speak" core workflow (quality gate, ONNX inference, local fallback kinetics using last-cached 7-day union weather, Bangla `.ogg` playback, IndexedDB queueing) and `/dashboard` GeoJSON map function with network disabled. | Playwright `context.setOffline(true)` E2E test + Service Worker cache audit. |
| **Bangla Accessibility** | Fixed Bangla advisories in `Noto Sans Bengali` / `Hind Siliguri` (`>= 14px` body, `>= 52px` primary button height, WCAG AA `>= 4.5:1` daylight contrast); audio replay available in 1 tap without reading required. | Playwright accessibility & viewport audit (`390x844`) + manual audio verification. |
| **Anti-Spoofing Security** | `pHash` 64-bit perceptual hash comparison rejects Hamming distance `<= 5` across commercial lots; `Ed25519` private key loaded solely from env (`MILKSHIELD_ED25519_PRIVATE_KEY_B64`); canonical JSON sorting (`sort_keys=True, separators=(',', ':')`) prevents signature malleability; append-only SHA-256 ledger chaining. | `pytest` red-team suite (replay attack, flipped bit, mutated verdict, missing key). |
| **Privacy & Data Minimization** | All `scans` stored with `union_id` + snapped centroid `GEOMETRY(Point, 4326)` and anonymous `device_client_id` (no smallholder PII); raw farmer photos NEVER leave client IndexedDB unless `share_photo_opt_in=True`; `dashboard` SQL queries use `GROUP BY union_id`. | `pytest` privacy audit asserting zero farmer PII/coords in `/api/v1/dashboard/*` responses. |
| **Scientific Traceability** | All *Aspergillus flavus* growth cardinal constants and bovine AFM1 carry-over coefficients isolated in `backend/app/modules/kinetics/constants.py` with citations; strict monotonicity invariant verified across temp `25–37°C` and RH `>75%`. | `pytest` property & fixture tests (dry season vs. Sirajganj monsoon peak). |

### 1.3 Locked Decisions (From Gap Audit — ADR-005 through ADR-008)

| ADR | Decision Area | Locked Architecture Choice |
| :--- | :--- | :--- |
| **ADR-005** | Farmer PWA Auth (`/farmer`) | Zero-friction offline use and scan syncing via an anonymous locally generated `device_client_id` (UUID v4 in IndexedDB) scoped to a selected `union_id` — rate-limited per `device_client_id` + IP, snapped to union centroid, zero PII. Strict JWT RBAC remains mandatory on all `/dashboard` endpoints, lab ELISA uploads, bulk monsoon alerts, and commercial `"MilkShield-checked"` verification issuance (`/verify/issue`). |
| **ADR-006** | Offline Leaflet Map (`/dashboard`) | Render Leaflet over a bundled local `frontend/public/geo/bd_dairy_belt.geojson` base layer so `/dashboard` works 100% reliably in offline or congested venue Wi-Fi demos. OpenStreetMap raster tiles are loaded strictly as an optional enhancement when `navigator.onLine` is true. |
| **ADR-007** | Bangla Audio Clips (`frontend/public/audio/bn/`) | Phase 1 generates deterministic, valid `.ogg` audio fixtures for all 5 fixed scripts (`red_01.ogg`, `amber_01.ogg`, `green_01.ogg`, `abstain_photo_01.ogg`, `abstain_weather_01.ogg`) plus the Web Audio API chime fallback, structured as clean drop-in paths so studio-recorded or human-reviewed Bangla voice clips swap in without code changes. |
| **ADR-008** | ONNX Weights & PyTorch Training (`ml/vision`) | Phase 1–2 ships a valid, runnable `yolov11n_maize_int8.onnx` artifact + `mock_vision_fixtures.json` so `onnxruntime-web`, WASM headers, preprocessing, and the full end-to-end pipeline are verified immediately. Real White Maize Kernels fine-tuning and INT8 calibration/export live in a standalone script/notebook under `ml/vision/` for free cloud GPU (Colab/Kaggle) execution and drop-in `.onnx` replacement. |

---

### 1.4 Approved Google Auth & Navbar Extension

- Google Identity Services supplies an ID token only; the backend verifies its signature, issuer, expiration, and audience against `GOOGLE_CLIENT_ID`, then requires `email_verified is True`.
- No account provisioning or role/tenant claims from Google are trusted. Normalize the verified email with `strip().lower()`, find the existing user through the auth repository, require an active institutional role (`cooperative`, `processor`, `feed_mill`, or `admin`), and issue the same `TokenPair` used by password login. The user's MilkShield database role and union/org scopes remain authoritative.
- Contract: `POST /api/v1/auth/google` accepts `{ "id_token": "..." }`. Invalid token or unverified email returns `401`; an unknown, inactive, or non-institutional account returns `403`; missing backend client ID or Google verifier transport failure returns `503`.
- The public `NEXT_PUBLIC_GOOGLE_CLIENT_ID` must match the backend audience. If it is unset, the login page renders a disabled Google button with a configuration hint and does not load the GIS script.
- Confirmed post-login routing is role-aware: `processor`, `cooperative`, and `admin` go to `/dashboard`; `feed_mill` goes to `/verify`. Google OAuth rejects `farmer` accounts with `403`; the Farmer PWA remains zero-login and scan payloads remain anonymous with no farmer PII.
- MilkShield access/refresh tokens remain in tab-scoped `sessionStorage`. The transient Google ID token is never persisted. A shared auth provider observes a same-tab auth event plus the browser `storage` event, uses the cached user immediately, and hydrates `/api/v1/auth/me` when a token exists. `401` clears the session; a network failure must not silently fabricate a user or erase the valid cached session.
- The user confirmed these choices: unverified email `401`, missing server client ID `503`, institutional roles only, and role-aware destination.
- The user approved implementation of this extension as documented in [the implementation plan](./IMPLEMENTATION_PLAN_AUTH_GOOGLE_OAUTH.md).

### 1.5 Feed Type Selector (Farmer PWA, 2026-12-09)

Dairy cattle eat more than maize; oilcake and mixed concentrate carry equal or higher aflatoxin risk. The backend already accepts `feed_type ∈ {maize, oilcake, mixed}` with substrate susceptibility `1.00 / 1.42 / 1.12` (`backend/app/modules/kinetics/constants.py`); the PWA hard-coded `maize`.

```mermaid
flowchart LR
    Pick["Farmer picks feed<br/>ভুট্টা / খৈল / দানাদার মিশ্র"] -->|maize| Photo["Snap → ONNX vision<br/>(unchanged flow)"]
    Pick -->|oilcake / mixed| Ask["Ask: storage time? (4 / 14 / 28 d)<br/>how much looks bad? (none / little / ¼ / ½)"]
    Ask --> NoPhoto["No photo model:<br/>damage % (≥ 10% proxy) × susceptibility<br/>+ storage days + union weather"]
    NoPhoto --> Gate{"weather ready?"}
    Gate -->|no| AW["ABSTAIN · MS_ABSTAIN_WEATHER_01"]
    Gate -->|yes| Tier{"local kinetics tier"}
    Tier -->|RED| RF["RED · MS_RED_FEED_01<br/>(feed-agnostic wording)"]
    Tier -->|AMBER / GREEN| AM["AMBER · MS_AMBER_01<br/>(never GREEN without a photo)"]
```

- Module boundary: pure logic in `frontend/src/lib/kinetics/feedTypes.ts` (options, `UNVERIFIED_DAMAGE_PROXY_PCT = 10`, `resolveStorageOnlyTier`, `storageOnlyScriptId`); `localKinetics.computeLocalKinetics` gains an optional `feedSusceptibility` multiplier (default 1, so maize results are unchanged).
- Two questions gate the result for non-photo feeds; nothing is shown until both are answered. Storage time maps to 4 / 14 / 28 days (the slider can fine-tune it). Visible damage — mould, clumps, black/green spots, musty smell — maps to 10 / 15 / 25 / 50 %, shown with pie icons for low-literacy users (`STORAGE_ANSWERS`, `DAMAGE_ANSWERS`, `damagePctForAnswer`).
- Safety: a feed nobody has photographed is never shown GREEN; missing weather abstains. Aflatoxin is invisible, so "none visible" still uses the 10% caution proxy (the AMBER damage threshold), never zero. A quarter or more visibly bad is RED through the existing `damagedKernelPct >= 25` rule. These are farmer estimates, not measurements, and the UI says so.
- New fixed script `MS_RED_FEED_01` (`allow_sync: false`, `/audio/bn/red_feed_01.ogg`) because `MS_RED_01` names maize ("এই ভুট্টা"). Its Bangla wording still needs food-safety reviewer approval, like the other clips.
- Storage-only estimates stay on the device: `canSyncScan` requires a photo-checked maize scan. TODO(phase-3): sync non-photo feed checks once the backend kinetics path accepts a "no vision" input without abstaining.

## 2. Phase 2 — Independent Module Breakdown & Typed Contracts

All backend modules strictly follow:
`router.py` (HTTP / RBAC / status codes) -> `service.py` (pure business logic & cross-module orchestration) -> `repository.py` (SQLAlchemy 2.0 + GeoAlchemy2 PostGIS queries) + `schemas.py` (Pydantic v2 contracts).
**Hard Boundary Rule:** Modules NEVER import another module's `repository.py` or ORM models directly; cross-module calls go strictly through `service.py` or typed Pydantic DTOs.

### 2.1 `ml/vision` (Owner: Dev C)
- **Purpose:** Train/export `YOLOv11n` INT8 ONNX model for feed kernel defects (`cracked`, `insect_hole`, `mold_spot`, `discolored`), compute image quality gates (Laplacian blur variance, luminance under/overexposure), and generate Grad-CAM / spatial activation heatmaps.
- **Inputs:** RGB image tensor / `ImageData` (`640x640` or `320x320` mobile input), confidence threshold (`0.35`), IoU NMS (`0.45`).
- **Outputs (`VisionResult`):**
  ```typescript
  // Shared contract mirrored in Pydantic (ml/vision/schemas.py) & Zod (frontend/src/lib/vision/types.ts)
  export interface KernelBox {
    x: number; y: number; w: number; h: number; // normalized [0..1]
    label: "cracked" | "insect_hole" | "mold_spot" | "discolored" | "intact";
    confidence: number; // [0..1]
  }
  export interface QualityMetrics {
    laplacianVariance: number; // Abstain if < 40.0
    meanLuminance: number;     // Abstain if < 45.0 or > 235.0
    passed: boolean;
    rejectionReason: "BLUR" | "UNDEREXPOSED" | "OVEREXPOSED" | null;
  }
  export interface VisionResult {
    status: "OK" | "ABSTAIN";
    quality: QualityMetrics;
    damagedKernelPct: number; // 0..100
    detections: KernelBox[];
    heatmapGrid: number[][];  // 16x16 normalized activation grid [0..1] for Grad-CAM overlay
    inferenceMs: number;
    modelVersion: string;     // e.g. "yolov11n-maize-int8-v1.0"
  }
  ```
- **Dependencies:** Ultralytics YOLO11, PyTorch, OpenCV, ONNX/ONNXRuntime (offline training/export); zero runtime backend coupling.
- **Mock Adapter:** `ml/vision/fixtures/mock_vision_fixtures.json` + `frontend/src/lib/vision/mockVisionAdapter.ts` returning deterministic `VisionResult` payloads for `sirajganj` (34% damage), `savar` (14%), `bogura` (3%), and `blurry` (`status: "ABSTAIN"`, `laplacianVariance: 18.4`).
- **Tests:** `pytest` verifying INT8 vs. FP32 mAP delta `< 2%`, Laplacian blur gate rejecting synthetic blurred images, and deterministic fixture schema compliance.

### 2.2 `backend/auth` (Owner: Dev A)
- **Purpose:** JWT authentication, password hashing (Argon2/bcrypt), role-based access control (`farmer`, `cooperative`, `processor`, `feed_mill`, `admin`), and tenant/union scoping.
- **Public Interface (`AuthService`):**
  - `authenticate_user(phone_or_email: str, password: str) -> TokenPair`
  - `authenticate_google_user(verified_email: str) -> TokenPair` (proposed; registered active institutional accounts only)
  - `verify_access_token(token: str) -> AuthenticatedUser`
  - `require_roles(*roles: RoleEnum)` FastAPI dependency
- **Typed Contracts (`backend/app/modules/auth/schemas.py`):**
  - `RoleEnum`: `"farmer" | "cooperative" | "processor" | "feed_mill" | "admin"`
  - `AuthenticatedUser`: `user_id: UUID, role: RoleEnum, union_id: str | None, org_id: UUID | None`
  - `TokenPair`: `access_token: str, refresh_token: str, token_type: Literal["bearer"], expires_in: int`
- **Proposed Google Contract:** `GoogleLoginRequest(id_token: str)` at `POST /api/v1/auth/google`; Google signature/audience validation is isolated behind a mockable verifier dependency. The endpoint returns the existing `TokenPair` with database-derived role and tenant scope.
- **Dependencies:** PostgreSQL (`users`, `dairy_unions` tables), PyJWT + passlib[bcrypt], and `google-auth` for Google ID-token verification. Google is an explicitly requested identity provider; it does not provision users or replace local RBAC.
- **Mock Adapter:** `MockAuthDependency` in `tests/conftest.py` injecting deterministic `AuthenticatedUser` per role for parallel module testing.
- **Tests:** `pytest` covers password and Google login, Google invalid/unverified token `401`, unregistered/inactive/non-institutional user `403`, unconfigured verifier `503`, `/me` claims, expired/forged JWT `401`, and cross-role forbidden `403`. Google tests override the verifier and make no external network calls.

### 2.3 `backend/weather` (Owner: Dev A)
- **Purpose:** Union-level microclimate ingestion from Open-Meteo ERA5 reanalysis + Forecast API (`past_days` seamless gap stitching), 6-hour PostgreSQL caching, and daily `06:00 BST` refresh scheduler.
- **Inputs:** `union_id: str`, `lookback_days: int = 14`, `forecast_days: int = 7`.
- **Public Interface (`WeatherService`):**
  - `async def get_union_weather_series(union_id: str, lookback_days: int = 14, forecast_days: int = 7) -> UnionWeatherSeries`
  - `async def refresh_all_unions() -> WeatherRefreshSummary`
- **Typed Contract (`backend/app/modules/weather/schemas.py`):**
  ```python
  class HourlyClimatePoint(BaseModel):
      timestamp_utc: datetime
      temp_c: float
      relative_humidity_pct: float
      source: Literal["era5", "forecast"]

  class UnionWeatherSeries(BaseModel):
      union_id: str
      status: Literal["ok", "stale_cache", "incomplete_weather"]
      fetched_at_utc: datetime | None
      mean_temp_c: float | None
      mean_rh_pct: float | None
      hourly_series: list[HourlyClimatePoint] # zero-gap hourly series when status == "ok"
  ```
- **Dependencies:** `httpx.AsyncClient` (Open-Meteo endpoints), PostgreSQL (`dairy_unions`, `weather_cache`).
- **Mock Adapter:** `MockWeatherService` returning `sirajganj_monsoon` (`32°C / 86% RH`), `bogura_dry` (`24°C / 54% RH`), and `weather_outage` (`status="incomplete_weather"`).
- **Tests:** `pytest` with `httpx.MockTransport` testing ERA5-to-Forecast stitching with zero timestamp gaps, 6h cache hit, and complete API failure returning `status="incomplete_weather"`.

### 2.4 `backend/kinetics` (Owner: Dev A)
- **Purpose:** Pure deterministic *Aspergillus flavus* spore growth, water-activity (`aw`) modeling, feed AFB1 accumulation, and bovine hepatic AFB1-to-AFM1 milk carry-over estimation + lab ELISA recalibration offset.
- **Constants Isolation:** All biological & regulatory constants in `backend/app/modules/kinetics/constants.py` with peer-reviewed citations (e.g., *A. flavus* cardinal temps `T_min=10°C, T_opt=32.5°C, T_max=42°C`, `aw` threshold `0.78`, hepatic transfer `1.7%–2.5%`, EU Reg 2023/915 `50 ng/L` AFM1 ceiling).
- **Public Interface (`KineticsService`):**
  - `def simulate_risk(inp: KineticsInput, weather: UnionWeatherSeries) -> KineticsResult`
  - `def apply_lab_calibration(union_id: str, measured_afm1_ng_l: float, assay_type: AssayType) -> CalibrationFactor`
- **Typed Contracts (`backend/app/modules/kinetics/schemas.py`):**
  - `KineticsInput`: `union_id: str, feed_type: Literal["maize", "oilcake", "mixed"], damaged_kernel_pct: float, days_stored: int, intervention: Literal["none", "sundry", "pics"], calibration_factor: float = 1.0`
  - `KineticsResult`: `status: Literal["OK", "ABSTAIN"], abstention_reason: str | None, estimated_feed_afb1_ug_kg: float | None, projected_milk_afm1_ng_l: float | None, days_to_high_risk: int | None, trajectory_7d: list[DailyProjection], eu_limit_ng_l: float`
- **Dependencies:** `NumPy`, `SciPy`, `backend/weather` (`UnionWeatherSeries` DTO only).
- **Mock Adapter:** `MockKineticsService` providing exact deterministic outputs matching `sirajganj`, `savar`, `bogura`, and `incomplete_weather` abstention.
- **Tests:** `pytest` verifying monotonicity (`T` up from 25->34°C or `RH` up from 70->90% never reduces risk or increases `days_to_high_risk`), intervention reductions (`pics` < `sundry` < `none`), and `status="incomplete_weather"` -> `status="ABSTAIN"`.

### 2.5 `backend/advisory` (Owner: Dev B)
- **Purpose:** Deterministic rule engine mapping `VisionResult` + `KineticsResult` to fixed, human-reviewed Bangla safety scripts, pre-recorded audio clip IDs, and clinical disclaimers. **Zero generative AI.**
- **Public Interface (`AdvisoryService`):**
  - `def resolve_advisory(vision_status: Literal["OK", "ABSTAIN"], quality_reason: str | None, kinetics: KineticsResult) -> AdvisoryVerdict`
- **Typed Contract (`backend/app/modules/advisory/schemas.py`):**
  ```python
  class AdvisoryVerdict(BaseModel):
      tier: Literal["GREEN", "AMBER", "RED", "ABSTAIN"]
      script_id: Literal["MS_GREEN_01", "MS_AMBER_01", "MS_RED_01", "MS_ABSTAIN_PHOTO_01", "MS_ABSTAIN_WEATHER_01"]
      audio_asset_path: str # e.g. "/audio/bn/red_01.ogg"
      bangla_text: str      # Immutable human-reviewed constant
      english_text: str     # Immutable human-reviewed constant
      disclaimer_text: str  # "Risk level, not lab measurement..."
      allow_sync: bool      # False when ABSTAIN due to photo blur/darkness
  ```
- **Dependencies:** None (pure Python lookup & threshold rules; `constants_scripts.py`).
- **Mock Adapter:** Shared static JSON table (`docs/contracts/advisories.v1.json`) consumed by both backend and `farmer-pwa` for offline parity.
- **Tests:** `pytest` exhaustive matrix confirming: (1) `ABSTAIN` never resolves to `GREEN`, (2) `RED` always forbids feeding milking cows, (3) zero `"toxin-free"` or `"100% safe"` substrings in any output.

### 2.6 `backend/scans` (Owner: Dev B)
- **Purpose:** Ingest online and queued-offline farmer feed scans using anonymous locally generated `device_client_id` (UUID v4) scoped to `union_id` (rate-limited, village-snapped, zero PII), orchestrate `weather` -> `kinetics` -> `advisory`, and enforce photo opt-in privacy (`share_photo_opt_in`).
- **Public Interface (`ScanService`):**
  - `async def process_scan(payload: ScanCreateRequest, client_ip: str) -> ScanResponse`
  - `async def batch_sync_offline_scans(items: list[ScanCreateRequest], client_ip: str) -> BatchSyncResponse`
- **Typed Contracts:** `ScanCreateRequest` (`client_scan_uuid`, `device_client_id`, `union_id`, `feed_type`, `vision_summary`, `days_stored`, `intervention`, `share_photo_opt_in: bool = False`, optional `photo_b64` ONLY if opt-in is true).
- **Dependencies:** `weather.service`, `kinetics.service`, `advisory.service`, rate-limiter middleware, PostgreSQL (`feed_scans`, `dairy_unions`).
- **Mock Adapter:** `MockScanService` returning deterministic `ScanResponse` for frontend integration tests.
- **Tests:** `pytest` testing idempotent duplicate `client_scan_uuid` handling, per-`device_client_id` rate limiting, privacy enforcement (dropping photo bytes when `share_photo_opt_in=False`), and blurry/incomplete weather abstention.

### 2.7 `backend/dashboard` (Owner: Dev B)
- **Purpose:** JWT-RBAC-protected village-level spatial aggregation over PostGIS (`dairy_unions` + `feed_scans`), ranked collection-point testing queue, accredited lab ELISA/strip recalibration workflow, and bulk monsoon alert dispatch log.
- **Public Interface (`DashboardService`):**
  - `async def get_village_overview(actor: AuthenticatedUser) -> DashboardOverviewResponse`
  - `async def record_lab_recalibration(union_id: str, payload: LabResultCreate, actor: AuthenticatedUser) -> VillageRiskSummary`
  - `async def dispatch_monsoon_alerts(payload: AlertDispatchRequest, actor: AuthenticatedUser) -> AlertDispatchResponse`
- **Security & Privacy Guarantee:** All `/dashboard/*`, lab ELISA upload, and bulk monsoon alert endpoints enforce strict JWT RBAC (`processor`, `cooperative`, `admin`). Every SQL query aggregates `GROUP BY dairy_unions.union_id`; zero smallholder names, phone numbers, `device_client_id`s, or raw GPS coordinates appear in any `DashboardOverviewResponse` field.
- **Dependencies:** `auth.service` (`require_roles`), `kinetics.service`, `weather.service`, PostgreSQL + PostGIS (`dairy_unions`, `feed_scans`, `lab_calibrations`, `alert_dispatches`).
- **Mock Adapter:** `MockDashboardService` seeded with the 6 Bangladesh dairy hubs (`Shahjadpur`, `Bera`, `Savar`, `Sirajdikhan`, `Patiya`, `Sherpur`).
- **Tests:** `pytest` verifying `401/403` without valid processor/cooperative/admin JWT, descending AFM1 queue sort, lab ELISA recalibration updating village risk & dispatch log, and strict absence of farmer PII / `device_client_id` in JSON payload.

### 2.8 `backend/verification` (Owner: Dev B)
- **Purpose:** `"MilkShield-checked"` commercial feed-mill passport issuance (strict `feed_mill` / `admin` JWT RBAC) & public QR verification using live-camera attestation metadata, 64-bit `pHash` duplicate-tray detection (`Hamming distance <= 5`), and `Ed25519` (`PyNaCl`) cryptographic signing + append-only SHA-256 ledger digest.
- **Public Interface (`VerificationService`):**
  - `async def issue_lot_passport(payload: PassportIssueRequest, image_bytes: bytes, actor: AuthenticatedUser) -> LotPassportResponse`
  - `async def verify_lot_passport(lot_id: str) -> PassportVerifyResponse`
  - `async def simulate_redteam_check(lot_id: str, mode: Literal["phash_replay", "tamper_payload"], actor: AuthenticatedUser) -> PassportVerifyResponse` (authorized inspector/demo endpoint; non-destructive read-only simulation)
- **Security Rules:**
  - Compute 64-bit DCT `pHash` via `imagehash.phash(Image.open(...))`; query `lot_passports` for Hamming distance `<= 5`. If matched on a different `lot_id`, reject with HTTP `409 Conflict` (`ERR_PHASH_DUPLICATE`) and log audit event.
  - **YOLO kernel check (2026-12-10):** `kernel_inspector.py` runs the served FP32 YOLOv11n model (`frontend/public/models`, via `VISION_MODEL_DIR`) on the issuance photo with the PWA's preprocessing and decoding. 0 kernels → `400 ERR_NO_KERNELS_DETECTED`; < 5 → `400 ERR_TOO_FEW_KERNELS`; model unavailable → `503 ERR_VISION_MODEL_UNAVAILABLE`. `damage_pct` = model unhealthy share (the request field is ignored); `verdict_tier` = stricter of the operator tier and the model minimum (< 5 % GREEN, 5–20 % AMBER, ≥ 20 % RED; provisional). The inspector is injected into `VerificationService` (`KernelInspectorProtocol`) so tests use a stub.
  - Canonicalize signed JSON payload (`lot_id`, `union_id`, `feed_mill_id`, `verdict_tier`, `damage_pct`, `phash_hex`, `gps_snapped`, `issued_at_utc`, `prev_ledger_digest`) with `json.dumps(..., sort_keys=True, separators=(",", ":"))` and sign via `nacl.signing.SigningKey(base64.b64decode(settings.ED25519_PRIVATE_KEY_B64))`.
- **Dependencies:** `auth.service` (`require_roles`), `ImageHash`, `Pillow`, `PyNaCl`, `onnxruntime` (kernel check), `advisory.service`, PostgreSQL (`lot_passports`, `security_audit_logs`).
- **Mock Adapter:** `MockVerificationService` using ephemeral test keypair in `tests/` (never committed to repo).
- **Tests:** `pytest` testing: (1) `401/403` on `/verify/issue` without `feed_mill`/`admin` JWT, (2) valid issue + verify round-trip, (3) near-identical resized/recompressed photo rejected (`Hamming <= 5`), (4) single-character DB mutation caught as `INVALID_SIGNATURE`, (5) gallery-upload attestation rejected (`capture_source != "live_camera"`).

### 2.9 `frontend/farmer-pwa` & `frontend/processor-web` (Owner: Dev D)
- **Purpose:**
  - `farmer-pwa` (`/farmer`): Zero-login offline-first Next.js App Router mobile experience ("Snap, Sense, Speak") using an anonymous locally generated `device_client_id`, ONNX Runtime Web inference (`frontend/src/lib/vision/`), Dexie IndexedDB queue + cached union weather (`frontend/src/lib/offline/`), drop-in Bangla `.ogg` audio player + Web Audio chime fallback, and What-If Recharts trajectory.
  - `processor-web` (`/dashboard`, `/verify`, `/verify/[lotId]`, `/login`): JWT-authenticated clinical-analytics dashboard with Leaflet rendered over bundled `bd_dairy_belt.geojson` (plus optional online OSM tiles), Recharts/tables, ELISA recalibration drawer, bulk alert dispatch, and Ed25519/pHash QR passport verifier.
- **Typed API Boundary (`frontend/src/lib/api/`):** All HTTP calls isolated in typed modules validated via **Zod** schemas mirroring backend Pydantic contracts. UI components NEVER embed raw `fetch()` or kinetic formulas.
- **Farmer PWA integration contract:** Camera/gallery images remain in browser memory by default and are never persisted or transmitted unless a distinct explicit opt-in is implemented. Scan submissions contain the anonymous device and union IDs, stable `client_scan_uuid`, quality-gated vision summary, storage duration, and selected intervention. A single queued record posts to `/api/v1/scans`; batches post as `{ "items": [...] }` to `/api/v1/scans/sync`. Validate successful responses before marking queue entries synced; retain and surface failures for retry. Retry on reconnect and through Background Sync where supported, with page-lifecycle retry as the cross-browser fallback. Local vision must abstain on failed quality, uncalibrated model weights, or invalid model output rather than presenting a heuristic estimate as YOLO inference.
- **Mock Adapter:** `NEXT_PUBLIC_USE_MOCK_API=true` switches `frontend/src/lib/api/client.ts` to deterministic fixture adapters so Dev D can build and test all UI states independently of backend completion.
- **Tests:** Vitest (Zod contract parsing, offline queue state machine, abstention UI logic) + Playwright E2E (`390x844` mobile offline scan -> reconnect sync -> dashboard re-rank, offline Leaflet GeoJSON verification, and `/verify` tamper check).

#### Processor-Web Implementation Contract (`/dashboard`, `/verify`, `/verify/[lotId]`, `/login`)
- **UI boundary:** Route components own presentation and interaction state only. Typed API modules under `frontend/src/lib/api/` own HTTP, bearer-token attachment, error mapping, and Zod validation. `frontend/src/components/processor/` owns village map, snapshot analytics, priority queue, lab recalibration, and alert dispatch; `frontend/src/components/verify/` owns public passport proof display and live-camera issuance.
- **Auth boundary:** Password and Google login responses are validated against `TokenPairSchema`. Store only MilkShield access/refresh tokens in the current tab's `sessionStorage`; never persist the Google ID token. The proposed auth provider listens for a same-tab auth event and `storage`, exposes the cached identity immediately, and hydrates `/api/v1/auth/me` when a token exists. Navbar sign-out clears the session and routes to `/login`. Gate `/dashboard` to `processor`, `cooperative`, or `admin`, and passport issuance to `feed_mill`, `processor`, or `admin`. Public `/verify/[lotId]` and the public lot lookup stay accessible without a token. Handle `401` by clearing the local session and routing to `/login`; never treat mock responses as cryptographic proof.
- **Google institutional sign-in:** `POST /api/v1/auth/google` verifies Google ID-token audience/signature, requires a verified email, lowercases it, and looks up an active registered institutional account. Unknown, inactive, or `farmer` accounts are forbidden; the JWT's role and union/org scope are sourced only from the MilkShield user record. Route `feed_mill` to `/verify` and dashboard roles to `/dashboard`. A missing `GOOGLE_CLIENT_ID` disables the backend route with `503`; a missing frontend public client ID shows a disabled button and hint without loading GIS.
- **Dashboard contracts:** Use `GET /api/v1/dashboard/overview`, `POST /api/v1/dashboard/lab-records`, `POST /api/v1/dashboard/unions/{union_id}/recalibrate`, and `POST /api/v1/dashboard/alerts`; all require a bearer token. Validate all payloads and responses with Zod. Map and queue data contain village/union aggregates only; never render smallholder-level records. The local GeoJSON is the offline basemap; OSM tiles are optional online decoration.
- **Non-duplicating lab workflow:** `POST /api/v1/dashboard/lab-records` creates the assay record and returns its existing UUID `record_id`. The UI then calls `POST /api/v1/dashboard/unions/{union_id}/recalibrate` with `{ "record_id": "<saved UUID>" }`. The backend resolves that record within the requested union and the actor's current tenant scope, then recalculates and returns the village summary without inserting a second lab record. Keep the existing `{assay_type, measured_afm1_ng_l, notes}` body as a backward-compatible legacy mode that creates one record. When the second request fails, retain the successful record ID and retry only recalibration.
- **Analytics boundary:** The current overview schema contains one generated timestamp and one risk summary per union, not historical observations. Until an explicit historical endpoint is added, charts may compare current union projections and count/mark values above `50 ng/L`; they must not present fabricated temporal trends.
- **Verification contracts:** Public `GET /api/v1/verify/{lot_id}` requires no token. `POST /api/v1/verify/issue` and `/simulate` require an authorized bearer token. Issuance must use `getUserMedia` live-camera capture (no gallery path), serialize a captured image as the backend's `image_b64`, and show server-returned Ed25519 signature, pHash, and ledger digest. Render `PHASH_BLOCKED`, `INVALID_SIGNATURE`, and `TAMPER_DETECTED` as explicit integrity warnings; never synthesize a `VALID` status on client failure or in mock mode.
- **Explicit UI states:** Dashboard overview, each form submission, login, and public passport lookup expose loading, empty, offline, error, and success states. Offline mode keeps the bundled GeoJSON available but pauses API-backed actions and does not imply a successful verification or dispatch.
- **Tests:** Vitest covers request/response schema validation, bearer/role gating, rejection of unauthorized or malformed form payloads, and visible integrity-warning mapping. Browser checks cover public verification, login redirects/roles, dashboard actions, camera permissions, and mobile/desktop layouts.

```mermaid
sequenceDiagram
  actor Operator
  participant UI as Next.js routes
  participant Auth as /api/v1/auth
  participant API as Dashboard / Verification APIs
  participant Map as Local GeoJSON + Leaflet

  Operator->>UI: Sign in
  UI->>Auth: POST /login
  Auth-->>UI: Zod-validated JWT pair + role
  UI->>UI: Store session-scoped tokens
  UI->>API: GET overview / POST lab, recalibration, alerts (Bearer)
  UI->>API: Recalibrate using returned lab record_id (Bearer)
  API-->>UI: Pydantic response validated with Zod
  UI->>Map: Render local village geometry + aggregated risk markers
  Operator->>UI: Open public lot QR URL
  UI->>API: GET /verify/{lot_id} (no token)
  API-->>UI: Signature, pHash, digest, status, audit log
  Operator->>UI: Capture new lot with live camera
  UI->>API: POST /verify/issue (authorized Bearer)
  API-->>UI: Signed passport + QR verification URL
```

---

## 3. Phase 3 — Complete Folder & File Tree

### 3.1 Shared-File Lock Matrix
Per `.agents/rules/04-testing-git-docs.md`, the following **Shared Lock Files** require Tech Lead review / team coordination before editing:
- `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/UI_SPEC.md`, `docs/DEV_RECORD.md`
- `docker-compose.yml`, `.env.example`, `.github/workflows/ci.yml`
- `backend/app/core/config.py`, `backend/app/main.py`, `backend/alembic/env.py`
- `frontend/package.json`, `frontend/src/types/api.ts`

### 3.2 Repository Structure

```text
milkshield/
├── AGENTS.md                                      # [LOCKED] Engineering constitution & safety invariants
├── README.md                                      # [Tech Lead] Setup, architecture summary, run commands
├── docker-compose.yml                             # [LOCKED] Postgres+PostGIS, FastAPI, Next.js services
├── .env.example                                   # [LOCKED] Required env vars (no secrets committed)
├── .github/
│   └── workflows/
│       └── ci.yml                                 # [LOCKED] pytest + Vitest + Playwright + lint gates
├── docs/
│   ├── ARCHITECTURE.md                            # [LOCKED] This document (Phases 1-4, 6)
│   ├── UI_SPEC.md                                 # [LOCKED] Visual tokens, wireframes & UI states (Phase 5)
│   ├── DEV_RECORD.md                              # [All Devs] Living milestone & ADR log
│   ├── contracts/
│   │   └── advisories.v1.json                     # [Dev B] Canonical Bangla/English script registry
│   └── reference-ui/
│       └── milkshield_demo.html                   # [Read-Only Reference] Original visual prototype
│
├── ml/                                            # [Owner: Dev C]
│   └── vision/
│       ├── README.md                              # Dataset provenance (Kiwoli et al., 2026; CC BY 4.0) + Colab guide
│       ├── pyproject.toml                         # PyTorch, Ultralytics, OpenCV, ONNX deps
│       ├── train_export_colab.ipynb               # Standalone Colab/Kaggle GPU White Maize YOLOv11n + INT8 notebook
│       ├── train_yolov11n.py                      # Standalone CLI script to fine-tune YOLOv11n on White Maize defects
│       ├── export_int8_onnx.py                    # Static INT8 calibration & ONNX export (generates drop-in .onnx)
│       ├── build_phase1_onnx.py                   # Generates valid runnable Phase 1-2 yolov11n_maize_int8.onnx
│       ├── generate_audio_fixtures.py             # Generates deterministic valid .ogg fixtures for 5 Bangla scripts
│       ├── quality_gate.py                        # Laplacian blur + luminance thresholds (reference parity)
│       ├── gradcam_utils.py                       # Activation heatmap grid extraction
│       ├── schemas.py                             # VisionResult Pydantic contract
│       ├── fixtures/
│       │   ├── mock_vision_fixtures.json          # Deterministic sirajganj/savar/bogura/blurry fixtures
│       │   └── sample_trays/                      # Synthetic/CC-BY test tray images
│       ├── weights/
│       │   └── yolov11n_maize_int8.onnx           # Exported INT8 artifact (copied to frontend/public/models/)
│       └── tests/
│           └── test_vision_pipeline.py            # Quality gate, ONNX forward pass, INT8 parity & schema tests
│
├── backend/
│   ├── pyproject.toml                             # [LOCKED] Python 3.12, FastAPI, SQLAlchemy, PyNaCl, etc.
│   ├── Dockerfile                                 # [Tech Lead] Multi-stage FastAPI container
│   ├── alembic.ini                                # [LOCKED] Alembic configuration
│   ├── alembic/
│   │   ├── env.py                                 # [LOCKED] GeoAlchemy2 PostGIS type registration
│   │   └── versions/
│   │       └── 0001_initial_postgis_schema.py     # [Dev A + Tech Lead] Initial tables & GiST indexes
│   ├── app/
│   │   ├── main.py                                # [LOCKED] FastAPI app factory, CORS, router mounts
│   │   ├── core/
│   │   │   ├── config.py                          # [LOCKED] Pydantic BaseSettings (env vars)
│   │   │   ├── database.py                        # [LOCKED] Async SQLAlchemy 2.0 engine & session
│   │   │   ├── scheduler.py                       # [Dev A] Daily 06:00 BST Open-Meteo cron job
│   │   │   └── exceptions.py                      # [Dev B] Structured domain error handlers
│   │   ├── db/
│   │   │   ├── base.py                            # [LOCKED] DeclarativeBase metadata
│   │   │   └── seed_unions.py                     # [Dev A] Seed 6 Bangladesh dairy belt unions + centroids
│   │   └── modules/
│   │       ├── auth/                              # [Owner: Dev A]
│   │       │   ├── models.py                      # User ORM model
│   │       │   ├── schemas.py                     # TokenPair, AuthenticatedUser, GoogleLoginRequest
│   │       │   ├── repository.py                  # Case-normalized user lookup
│   │       │   ├── service.py                     # Password/Google login, JWT issue/verify, RBAC
│   │       │   ├── google_identity.py             # [Proposed] Mockable Google ID-token verifier
│   │       │   └── router.py                      # POST /login, /google, /refresh; GET /me
│   │       ├── weather/                           # [Owner: Dev A]
│   │       │   ├── models.py                      # DairyUnion, WeatherCache ORM models
│   │       │   ├── schemas.py                     # UnionWeatherSeries, HourlyClimatePoint
│   │       │   ├── client.py                      # Open-Meteo ERA5 + Forecast httpx client
│   │       │   ├── repository.py                  # 6h cache & PostGIS union centroid lookup
│   │       │   ├── service.py                     # Gap-stitching & fallback incomplete_weather logic
│   │       │   └── router.py                      # GET /api/v1/weather/{union_id}
│   │       ├── kinetics/                          # [Owner: Dev A]
│   │       │   ├── constants.py                   # Peer-reviewed A. flavus & AFM1 constants (zero magic numbers)
│   │       │   ├── schemas.py                     # KineticsInput, KineticsResult, DailyProjection
│   │       │   ├── service.py                     # Fungal growth, carry-over & ELISA calibration math
│   │       │   └── router.py                      # POST /api/v1/kinetics/simulate (for What-If parity)
│   │       ├── advisory/                          # [Owner: Dev B]
│   │       │   ├── constants_scripts.py           # Fixed human-reviewed Bangla & English advisories
│   │       │   ├── schemas.py                     # AdvisoryVerdict
│   │       │   ├── service.py                     # Deterministic tiering & fail-safe abstention rules
│   │       │   └── router.py                      # GET /api/v1/advisories/registry
│   │       ├── scans/                             # [Owner: Dev B]
│   │       │   ├── models.py                      # FeedScan ORM model (union-snapped, no raw photo default)
│   │       │   ├── schemas.py                     # ScanCreateRequest, ScanResponse, BatchSyncResponse
│   │       │   ├── repository.py                  # Idempotent scan persistence
│   │       │   ├── service.py                     # Orchestrates weather -> kinetics -> advisory
│   │       │   └── router.py                      # POST /api/v1/scans, POST /api/v1/scans/sync
│   │       ├── dashboard/                         # [Owner: Dev B]
│   │       │   ├── models.py                      # LabCalibration, AlertDispatch ORM models
│   │       │   ├── schemas.py                     # DashboardOverviewResponse, VillageRiskSummary, LabResultCreate
│   │       │   ├── repository.py                  # PostGIS village-only GROUP BY aggregations
│   │       │   ├── service.py                     # Queue ranking, ELISA recalibration, bulk alerts
│   │       │   └── router.py                      # GET /api/v1/dashboard/overview, POST /recalibrate, POST /alerts
│   │       └── verification/                      # [Owner: Dev B]
│   │           ├── models.py                      # LotPassport, SecurityAuditLog ORM models
│   │           ├── schemas.py                     # PassportIssueRequest, LotPassportResponse, PassportVerifyResponse
│   │           ├── crypto.py                      # Canonical JSON + PyNaCl Ed25519 sign/verify + SHA-256 digest
│   │           ├── phash.py                       # 64-bit ImageHash pHash + Hamming distance <= 5 check
│   │           ├── repository.py                  # Passport & append-only audit log persistence
│   │           ├── service.py                     # Attestation, pHash collision block, signing & verify
│   │           └── router.py                      # POST /api/v1/verify/issue, GET /verify/{lot_id}, POST /verify/simulate
│   └── tests/
│       ├── conftest.py                            # [Tech Lead] Test DB, mock adapters, ephemeral Ed25519 keys
│       ├── test_auth.py                           # [Dev A] Password, Google ID-token, and JWT/RBAC tests
│       ├── test_weather.py                        # [Dev A]
│       ├── test_kinetics.py                       # [Dev A]
│       ├── test_advisory.py                       # [Dev B]
│       ├── test_scans.py                          # [Dev B]
│       ├── test_dashboard.py                      # [Dev B]
│       ├── test_verification.py                   # [Dev B]
│       └── test_safety_audit.py                   # [Tech Lead / Dev B] Constitutional invariants suite
│
└── frontend/                                      # [Owner: Dev D]
    ├── package.json                               # [LOCKED] Next.js, React, Tailwind, Zod, Dexie, ONNX, Leaflet, Recharts
    ├── tsconfig.json                              # [LOCKED] strict: true, noImplicitAny: true
    ├── next.config.ts                             # [Dev D] PWA headers, WASM/ONNX static asset config
    ├── public/
    │   ├── manifest.json                          # [Dev D] PWA manifest (name, icons, start_url: /farmer)
    │   ├── sw.js                                  # [Dev D] Service Worker precaching shell + ONNX + audio
    │   ├── models/
    │   │   └── yolov11n_maize_int8.onnx           # [Dev C -> Dev D] Copied from ml/vision/weights/
    │   ├── audio/bn/                              # [Dev C / Tech Lead -> Dev D] Pre-recorded Bangla clips
    │   │   ├── green_01.ogg
    │   │   ├── amber_01.ogg
    │   │   ├── red_01.ogg
    │   │   ├── abstain_photo_01.ogg
    │   │   └── abstain_weather_01.ogg
    │   └── geo/
    │       └── bd_dairy_belt.geojson              # [Dev D] Lightweight Bangladesh boundary for offline-safe Leaflet
    ├── src/
    │   ├── types/
    │   │   └── api.ts                             # [LOCKED] Zod schemas & inferred TS types, including Google login
    │   ├── app/
    │   │   ├── layout.tsx                         # [Dev D] Inter + Noto Sans Bengali + JetBrains Mono fonts; shared auth shell
    │   │   ├── page.tsx                           # [Dev D] Redirect or role-aware landing to /farmer
    │   │   ├── login/page.tsx                     # [Dev D] Password + optional Google institutional sign-in
    │   │   ├── farmer/page.tsx                    # [Dev D] Surface A: Farmer PWA (Snap, Sense, Speak)
    │   │   ├── dashboard/page.tsx                 # [Dev D] Surface B: Processor Command Dashboard
    │   │   └── verify/
    │   │       ├── page.tsx                       # [Dev D] Surface C: Commercial Lot Passport & Audit
    │   │       └── [lotId]/page.tsx               # [Dev D] Public QR scan landing verification page
    │   ├── components/
    │   │   ├── layout/
    │   │   │   ├── OperatorNavigation.tsx         # [Proposed] Auth-aware role badge + Sign In / Sign Out
    │   │   │   └── ToastProvider.tsx              # Non-blocking clinical toast notifications
    │   │   ├── auth/
    │   │   │   ├── AuthProvider.tsx               # [Proposed] Auth event, storage listener, /me hydration
    │   │   │   └── OperatorRouteGuard.tsx          # Existing operator-role route guard
    │   │   ├── farmer/                            # [Surface A Components]
    │   │   │   ├── PresetSelectorBar.tsx          # Sirajganj / Savar / Bogura / Blurry quick-test bar
    │   │   │   ├── GrainTrayCanvas.tsx            # Camera/upload + YOLOv11n boxes + Grad-CAM canvas overlay
    │   │   │   ├── VerdictAudioCard.tsx           # Traffic-light badge + Bangla script + audio equalizer player
    │   │   │   ├── KineticSimulatorPanel.tsx      # Ambient telemetry + sliders + Sun-Dry/PICS buttons
    │   │   │   ├── Afm1TrajectoryChart.tsx        # Recharts 7-day curve vs. 50 ng/L EU ceiling
    │   │   │   └── OfflineQueueBanner.tsx         # IndexedDB pending sync indicator
    │   │   ├── processor/                         # [Surface B Components]
    │   │   │   ├── KpiSummaryRow.tsx              # 4 clinical KPI cards
    │   │   │   ├── DairyBeltLeafletMap.tsx        # Leaflet village-centroid risk map + SelectedHubCard
    │   │   │   ├── TestingQueueTable.tsx          # Ranked hotspot table + Live Sync highlight
    │   │   │   ├── LabRecalibrationDrawer.tsx     # ELISA / Strip / HPLC input drawer
    │   │   │   ├── HepaticCarryOverPanel.tsx      # 3-step AFB1 -> Liver -> AFM1 flow + Dispatch log
    │   │   │   └── StateFeedback.tsx              # Loading / Empty / Offline / Error state blocks
    │   │   └── verify/                            # [Surface C Components]
    │   │       ├── LotPassportCard.tsx            # Certificate banner, QR SVG, pHash/Ed25519 proofs
    │   │       ├── LiveCameraCaptureModal.tsx     # WebRTC getUserMedia live-frame attestation
    │   │       └── RedTeamAuditPanel.tsx          # Authorized pHash replay & tamper verification triggers
    │   └── lib/
    │       ├── api/
    │       │   ├── client.ts                      # Typed fetch wrapper + JWT refresh + Mock toggle
    │       │   ├── auth.ts                        # Session storage, login, Google token exchange, auth event
    │       │   ├── mockAdapter.ts                 # Parallel dev mocks matching Zod schemas
    │       │   ├── scansApi.ts
    │       │   ├── dashboardApi.ts
    │       │   └── verifyApi.ts
    │       ├── vision/
    │       │   ├── qualityGate.ts                 # Canvas Laplacian blur + luminance check
    │       │   ├── onnxRunner.ts                  # ONNX Runtime Web session & NMS decoder
    │       │   └── mockVisionAdapter.ts           # Deterministic fallback for headless/preset tests
    │       ├── kinetics/
    │       │   └── clientFallback.ts              # Offline 7-day preview matching backend constants
    │       ├── offline/
    │       │   ├── db.ts                          # Dexie IndexedDB (pending_scans, weather_cache, raw_photos)
    │       │   └── syncManager.ts                 # Online event listener & idempotent batch flush
    │       └── audio/
    │           └── banglaPlayer.ts                # Pre-recorded .ogg/.mp3 player + WebAudio cue fallback
    └── tests/
        ├── unit/                                  # Vitest unit tests (auth navigation, Zod, queue, quality gate)
        │   └── auth-navigation.test.tsx           # [Proposed] Login/logout navbar state and role badge
        └── e2e/                                   # Playwright tests (390x844 mobile offline -> sync -> verify)
```

---

## 4. Phase 4 — Architecture & Protocol Diagrams

### 4.1 Overall System Architecture

```mermaid
flowchart TB
    subgraph Device["Farmer / Field Device (Offline-First Next.js PWA)"]
        CAM["Camera / Live Stream"]
        QG["Pre-Inference Quality Gate\n(Laplacian Blur & Exposure)"]
        ORT["ONNX Runtime Web\n(YOLOv11n INT8)"]
        IDB[("IndexedDB\nScans Queue + Photos + Weather Cache")]
        BN["Precached Bangla Audio\n(.ogg/.mp3 Fixed Scripts)"]
        CAM --> QG
        QG -->|Pass| ORT
        QG -->|Fail| ABST["Fail-Safe ABSTAIN\n(Retake / Strip Test)"]
        ORT --> IDB
        ORT --> BN
    end

    subgraph Cloud["MilkShield Backend (FastAPI + Python 3.12)"]
        GW["API Router Layer\n(JWT RBAC + Pydantic v2)"]
        SCANS["scans Service"]
        WX["weather Service\n(6h Cache + Gap Stitch)"]
        KIN["kinetics Service\n(A. flavus + AFM1 Carry-Over)"]
        ADV["advisory Service\n(Deterministic Bangla Rules)"]
        DASH["dashboard Service\n(Village-Only Aggregation)"]
        VER["verification Service\n(pHash + PyNaCl Ed25519)"]
        GW --> SCANS
        GW --> DASH
        GW --> VER
        SCANS --> WX
        SCANS --> KIN
        SCANS --> ADV
        DASH --> KIN
        VER --> ADV
    end

    subgraph Data["Persistence & External Services"]
        PG[("PostgreSQL 16 + PostGIS\n(Union Centroids, GiST Index)")]
        OM["Open-Meteo API\n(ERA5 Reanalysis + 7d Forecast)"]
        CRON["Daily 06:00 BST Cron\n(Monsoon Refresh)"]
    end

    subgraph Web["Processor & Commercial Surfaces (Next.js)"]
        PROC["Processor Cockpit (/dashboard)\nLeaflet Map + Recharts + Queue"]
        PASSPORT["Trust Verifier (/verify)\nQR + Ed25519 + pHash Audit"]
    end

    IDB -->|"Sync on Reconnect\n(No Raw Photos by Default)"| GW
    WX -->|httpx| OM
    CRON --> WX
    SCANS --> PG
    WX --> PG
    DASH --> PG
    VER --> PG
    PROC -->|HTTPS JSON| GW
    PASSPORT -->|HTTPS JSON| GW
```

### 4.2 Module Dependency Graph

```mermaid
flowchart LR
    ML["ml/vision\n(YOLOv11n INT8 + Quality Gate)"]
    FPWA["frontend/farmer-pwa\n(/farmer)"]
    PWEB["frontend/processor-web\n(/dashboard, /verify)"]

    AUTH["backend/auth\n(JWT + RBAC)"]
    WX["backend/weather\n(Open-Meteo + Cache)"]
    KIN["backend/kinetics\n(A. flavus + AFM1)"]
    ADV["backend/advisory\n(Bangla Rule Engine)"]
    SCANS["backend/scans\n(Scan Ingestion & Sync)"]
    DASH["backend/dashboard\n(PostGIS Map & Queue)"]
    VER["backend/verification\n(pHash + Ed25519)"]

    ML -.->|"ONNX Artifact + Fixtures"| FPWA
    FPWA -->|"POST /scans, /scans/sync"| SCANS
    FPWA -->|"GET /weather"| WX
    PWEB -->|"GET/POST /dashboard"| DASH
    PWEB -->|"POST/GET /verify"| VER
    PWEB -->|"POST /auth"| AUTH

    SCANS --> AUTH
    SCANS --> WX
    SCANS --> KIN
    SCANS --> ADV
    KIN --> WX
    DASH --> AUTH
    DASH --> KIN
    DASH --> WX
    VER --> AUTH
    VER --> ADV
```

### 4.3 "Snap, Sense, Speak" Offline-to-Online Data Flow

```mermaid
sequenceDiagram
    autonumber
    actor F as Smallholder Farmer
    participant UI as Farmer PWA (/farmer)
    participant QG as Quality Gate & ONNX Web
    participant IDB as IndexedDB + SW Cache
    participant API as FastAPI (/api/v1/scans)
    participant DB as PostGIS & Dashboard

    F->>UI: Tap Capture Feed Tray
    UI->>QG: Run Laplacian Blur & Luminance Gate
    alt Image Blurry or Dark/Overexposed
        QG-->>UI: Quality Gate FAILED (status: ABSTAIN)
        UI->>IDB: Load precached abstain_photo_01.ogg
        UI-->>F: Show Violet Abstain Card + Play Bangla Retake Audio
    else Image Clear
        QG->>QG: Run YOLOv11n INT8 + Grad-CAM Heatmap
        QG-->>UI: Damage % + Kernel Boxes + Heatmap
        UI->>IDB: Read cached 14d+7d union weather
        alt Cached Weather Missing
            UI-->>F: Abstain (incomplete_weather) - Strip Test Prompt
        else Weather Present
            UI->>UI: Compute local kinetic risk tier (GREEN/AMBER/RED)
            UI->>IDB: Load deterministic Bangla .ogg script
            UI-->>F: Display Traffic Light + Countdown + Play Bangla Voice
            alt Device is Offline
                UI->>IDB: Enqueue scan payload (without raw photo)
                Note over UI,IDB: Wait for navigator.onLine / reconnect
            end
            UI->>API: POST /api/v1/scans/sync (idempotent UUID)
            API->>API: Re-verify live weather + kinetics + advisory
            API->>DB: Save snapped union_id scan (zero farmer PII)
            DB-->>API: Updated village rank
            API-->>UI: 201 Synced (clear IndexedDB item)
        end
    end
```

### 4.4 API Request/Response & Error Recovery Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant C as Next.js Client (Zod)
    participant R as FastAPI Router (RBAC)
    participant S as Domain Service
    participant EXT as Open-Meteo / PostGIS

    C->>R: HTTP Request + Bearer JWT
    alt Invalid JWT or Insufficient Role
        R-->>C: 401 Unauthorized / 403 Forbidden (JSON Error)
    else Authorized
        R->>R: Validate body via Pydantic v2
        alt Schema Validation Error
            R-->>C: 422 Unprocessable Entity
        else Valid DTO
            R->>S: Invoke service.py method
            S->>EXT: Query PostGIS / Fetch Open-Meteo (5s timeout)
            alt Open-Meteo Timeout & No Valid Cache
                EXT-->>S: Error / Timeout
                S-->>R: status = "incomplete_weather" -> ABSTAIN
                R-->>C: 200 OK (Fail-Safe ABSTAIN Verdict; Never Green)
            else pHash Replay or Signature Violation
                S-->>R: Raise DomainConflict / IntegrityError
                R-->>C: 409 Conflict / 422 Integrity Failure
            else Success
                EXT-->>S: Data OK
                S-->>R: Typed Pydantic Response
                R-->>C: 200 / 201 JSON
                C->>C: Parse via Zod (.safeParse)
            end
        end
    end
```

### 4.5 Database ER + PostGIS Schema

```mermaid
erDiagram
    DAIRY_UNIONS ||--o{ USERS : "scopes"
    DAIRY_UNIONS ||--|| WEATHER_CACHE : "caches_6h"
    DAIRY_UNIONS ||--o{ FEED_SCANS : "aggregates_by_centroid"
    DAIRY_UNIONS ||--o{ LAB_CALIBRATIONS : "recalibrates"
    DAIRY_UNIONS ||--o{ ALERT_DISPATCHES : "targets"
    DAIRY_UNIONS ||--o{ LOT_PASSPORTS : "originates"
    USERS ||--o{ LAB_CALIBRATIONS : "logs"
    USERS ||--o{ LOT_PASSPORTS : "submits"
    LOT_PASSPORTS ||--o{ SECURITY_AUDIT_LOGS : "audits"

    DAIRY_UNIONS {
        varchar union_id PK
        varchar name_en
        varchar district
        int smallholder_count
        geometry centroid_geom "GEOMETRY(Point, 4326) GiST"
        float calibration_factor
    }

    USERS {
        uuid id PK
        varchar identifier UK
        varchar password_hash
        varchar role "farmer|cooperative|processor|feed_mill|admin"
        varchar union_id FK
        timestamp created_at
    }

    WEATHER_CACHE {
        varchar union_id PK_FK
        varchar status "ok|stale_cache|incomplete_weather"
        jsonb hourly_series
        float mean_temp_c
        float mean_rh_pct
        timestamp fetched_at_utc
    }

    FEED_SCANS {
        uuid id PK
        uuid client_scan_uuid UK
        uuid device_client_id "Indexed anonymous client UUID"
        varchar union_id FK
        date risk_date "Indexed (union_id, risk_date)"
        varchar feed_type
        float damaged_kernel_pct
        int days_stored
        varchar intervention
        float projected_afm1_ng_l
        varchar risk_tier "GREEN|AMBER|RED|ABSTAIN"
        varchar advisory_script_id
        boolean share_photo_opt_in
        timestamp created_at
    }

    LAB_CALIBRATIONS {
        uuid id PK
        varchar union_id FK
        uuid recorded_by FK
        varchar assay_type "ELISA|Strip|HPLC"
        float measured_afm1_ng_l
        timestamp recorded_at
    }

    ALERT_DISPATCHES {
        uuid id PK
        varchar union_id FK
        uuid dispatched_by FK
        varchar script_id
        int recipients_count
        timestamp dispatched_at
    }

    LOT_PASSPORTS {
        varchar lot_id PK
        varchar union_id FK
        uuid submitted_by FK
        varchar phash_hex "64-bit DCT pHash"
        varchar verdict_tier
        float damage_pct
        varchar attestation_mode "live_camera"
        text canonical_payload_json
        text ed25519_signature_b64
        varchar ledger_digest_sha256
        varchar prev_ledger_digest_sha256
        timestamp issued_at_utc
    }

    SECURITY_AUDIT_LOGS {
        uuid id PK
        varchar lot_id FK
        varchar event_type "PASS|PHASH_BLOCKED|TAMPER_DETECTED"
        int hamming_distance
        text detail
        timestamp created_at
    }
```

### 4.6 Authentication, RBAC & Ed25519/pHash Anti-Spoofing Flow

```mermaid
sequenceDiagram
    autonumber
    actor Mill as Feed Mill Inspector
    participant Web as Trust UI (/verify)
    participant Auth as Auth & RBAC (JWT)
    participant Ver as Verification Service
    participant PH as pHash Engine (ImageHash)
    participant Sig as Ed25519 Signer (PyNaCl)
    participant DB as PostGIS + Audit Log

    Mill->>Web: Capture live feed-tray frame (getUserMedia)
    Note over Web: Gallery uploads disabled in commercial mode
    Web->>Auth: POST /api/v1/verify/issue (Bearer JWT: feed_mill)
    Auth-->>Ver: AuthenticatedUser (role == feed_mill)
    Ver->>Ver: Verify attestation_mode == "live_camera"
    Ver->>PH: Compute 64-bit pHash of tray image
    PH->>DB: Scan prior lot pHashes for Hamming distance <= 5
    alt Duplicate Tray Detected (Hamming <= 5)
        DB-->>Ver: Collision with existing lot_id
        Ver->>DB: Append PHASH_BLOCKED to security_audit_logs
        Ver-->>Web: 409 Conflict (BLOCKED: Reused Tray Photo)
    else Unique Feed Tray
        Ver->>Ver: Build canonical JSON payload + prev_ledger_digest
        Ver->>Sig: Sign canonical JSON with env ED25519_PRIVATE_KEY_B64
        Sig-->>Ver: Base64 signature + SHA-256 ledger digest
        Ver->>DB: Persist LotPassport + PASS audit log
        Ver-->>Web: 201 Created + QR Passport URL
    end
    Note over Mill,DB: Public Verification (GET /api/v1/verify/{lot_id})
    Web->>Ver: Request passport verification
    Ver->>Sig: Verify Ed25519 signature against public key
    alt Signature Valid
        Ver-->>Web: 200 OK (VALID Ed25519)
    else Payload Mutated / Tampered
        Ver->>DB: Log TAMPER_DETECTED
        Ver-->>Web: 200 OK with status="INVALID_SIGNATURE" (Red Banner)
    end
```

### 4.6.1 Approved Institutional Google Sign-In & Reactive Navbar

```mermaid
sequenceDiagram
    autonumber
    actor Operator
    participant Login as Login UI / Google Identity Services
    participant Auth as MilkShield Auth API
    participant Verify as Google ID-token verifier
    participant Users as MilkShield user repository
    participant Store as Tab sessionStorage + auth event
    participant Nav as Shared operator navbar

    Operator->>Login: Choose "Sign in with Google"
    Login->>Login: Load GIS only when public client ID is configured
    Login->>Auth: POST /api/v1/auth/google {id_token}
    Auth->>Verify: Verify signature, issuer, expiry, audience
    alt Invalid token or email_verified is not true
        Verify-->>Auth: Invalid identity
        Auth-->>Login: 401 Unauthorized
    else Verified email
        Verify-->>Auth: verified email claim
        Auth->>Users: Lookup email.strip().lower()
        alt Missing, inactive, or non-institutional account
            Users-->>Auth: no eligible active operator
            Auth-->>Login: 403 Forbidden
        else Active institutional account
            Users-->>Auth: MilkShield role + tenant scopes
            Auth-->>Login: Standard TokenPair with database-derived user
            Login->>Store: Store MilkShield tokens only
            Store-->>Nav: Dispatch same-tab auth-state change
            Nav-->>Operator: Show identifier + role + Sign Out
            Nav->>Auth: GET /api/v1/auth/me with access token
            Auth-->>Nav: Revalidated user and scopes
            Operator->>Nav: Sign Out
            Nav->>Store: Clear tokens and dispatch auth-state change
            Store-->>Nav: Anonymous state
            Nav-->>Operator: Show Sign In; route to /login
        end
    end
```

### 4.7 Daily Weather Cron & Monsoon Alert Pipeline

```mermaid
flowchart LR
    CRON["Daily Cron Trigger\n(06:00 BST)"] --> LOAD["Load Active Dairy Unions\n(PostGIS Centroids)"]
    LOAD --> FETCH["Fetch Open-Meteo\nERA5 + Forecast (past_days=14)"]
    FETCH -->|HTTP 200 & Zero Gaps| CACHE["Update weather_cache\n(6h TTL, status='ok')"]
    FETCH -->|Timeout / Gap| STALE["Mark status='incomplete_weather'\n(Safe Abstention Mode)"]
    CACHE --> EVAL["Run Kinetics Baseline\nfor Each Union"]
    EVAL -->|"projected_afm1 >= 85 ng/L"| FLAG["Flag Union RED\n& Rank #1 in Queue"]
    FLAG --> NOTIFY["Push Pre-Recorded Bangla\nMonsoon Alert Log"]
    EVAL -->|"< 85 ng/L"| LOG["Record Routine Refresh\nin Dispatch Log"]
```

### 4.8 Git Branching & Docker Deployment Workflow

```mermaid
flowchart LR
    MAIN["main\n(Protected, Release-Ready)"]
    DEV["develop\n(Integration Branch)"]
    FA["feat/weather-era5\nfeat/kinetics-model\n(Dev A)"]
    FB["feat/advisory-rules\nfeat/verify-ed25519\n(Dev B)"]
    FC["feat/vision-yolov11n\n(Dev C)"]
    FD["feat/pwa-offline\nfeat/processor-ui\n(Dev D)"]

    FA -->|"PR + pytest Gate"| DEV
    FB -->|"PR + pytest Gate"| DEV
    FC -->|"PR + ONNX Parity Gate"| DEV
    FD -->|"PR + Vitest + Playwright"| DEV
    DEV -->|"verify-release Skill\n& Safety Audit"| MAIN
    MAIN -->|"docker compose up --build"| PROD["Docker Stack:\npostgis:16-3.4 + fastapi + nextjs"]
```

---

## 5. Phase 6 — Phased Implementation Roadmap & Team Assignment

### 5.1 Team Split (4 Teammates)

| Teammate | Owned Modules | Primary Deliverables | Mock / Fixture Responsibility |
| :--- | :--- | :--- | :--- |
| **Tech Lead** | Shared infra, `docs/*`, `docker-compose.yml`, `ci.yml`, `test_safety_audit.py` | Scaffold repo, PostGIS Docker stack, Alembic base, CI gates, final integration & release audit. | Shared env template & `conftest.py` test harness. |
| **Dev A** | `backend/auth`, `backend/weather`, `backend/kinetics` | JWT RBAC, Open-Meteo ERA5/Forecast gap-stitcher + 6h cache + 06:00 BST cron, *A. flavus* + AFM1 kinetic constants & service. | `MockAuthDependency`, `MockWeatherService`, `MockKineticsService`. |
| **Dev B** | `backend/advisory`, `backend/scans`, `backend/dashboard`, `backend/verification` | Deterministic Bangla script engine, idempotent offline scan sync, PostGIS village-only queue + ELISA recalibration, `pHash` + `Ed25519` passport API. | `docs/contracts/advisories.v1.json`, `MockDashboardService`, `MockVerificationService`. |
| **Dev C** | `ml/vision`, `frontend/public/models/`, `frontend/public/audio/bn/` | Phase 1 runnable `yolov11n_maize_int8.onnx` + `generate_audio_fixtures.py` (5 `.ogg` scripts), standalone Colab/Kaggle `train_export_colab.ipynb` + `train_yolov11n.py` + `export_int8_onnx.py`, Laplacian/luminance quality gate parity, Grad-CAM heatmap extractor. | `mock_vision_fixtures.json`, test tray images, runnable Phase 1 INT8 `.onnx` + `.ogg` fixtures. |
| **Dev D** | `frontend/farmer-pwa`, `frontend/processor-web`, `frontend/src/lib/` | Next.js App Router UI preserving `docs/reference-ui/`, ONNX Runtime Web runner, Dexie IndexedDB offline queue (`device_client_id`), Service Worker, Leaflet (`bd_dairy_belt.geojson` + optional OSM tiles) + Recharts dashboard, QR passport UI. | `frontend/src/lib/api/mockAdapter.ts` (enables full frontend testing before backend completes). |

### 5.2 Integration Order & Gates

1. **Milestone 0 — Scaffold & Contracts (Tech Lead):** Merge folder structure, `docker-compose.yml` (PostgreSQL 16 + PostGIS 3.4, FastAPI, Next.js), Alembic `0001_initial_postgis_schema.py`, and shared Zod/Pydantic contract definitions.
2. **Milestone 1 — Parallel Core Modules (Devs A, B, C, D):**
   - Dev A implements `auth` -> `weather` -> `kinetics` with `pytest`.
   - Dev B implements `advisory` -> `verification` -> `scans` (with `device_client_id` rate limiting) -> `dashboard` against Dev A's mocks first, then switches to Dev A's live `service.py`.
   - Dev C delivers `quality_gate.py`, `mock_vision_fixtures.json`, valid `.ogg` fixtures (`generate_audio_fixtures.py`), runnable Phase 1 `yolov11n_maize_int8.onnx` (`build_phase1_onnx.py`), and standalone Colab/Kaggle `train_export_colab.ipynb`.
   - Dev D builds `/farmer`, `/dashboard`, `/verify`, `/login` using `mockAdapter.ts`, `mockVisionAdapter.ts`, and bundled `bd_dairy_belt.geojson`.
3. **Milestone 2 — Live Wiring & Offline Sync E2E:** Disable `NEXT_PUBLIC_USE_MOCK_API`, connect Next.js `lib/api/*` to FastAPI, verify `390x844` offline scan -> IndexedDB queue -> reconnect sync -> PostGIS -> Leaflet GeoJSON queue re-ranking.
4. **Milestone 3 — Safety Audit & Release Gate:** Run `/safety-audit` (`test_safety_audit.py`) and `/verify-release` across Docker Compose, migrations, offline PWA, and secret hygiene.

### 5.3 Shared-File Lock Rules
1. Never edit `backend/app/core/config.py`, `docker-compose.yml`, `backend/app/main.py`, or `frontend/src/types/api.ts` directly inside a module feature branch without coordinating in PR notes.
2. Every module PR MUST include updated `pytest` or `Vitest`/`Playwright` pass counts and an entry in `docs/DEV_RECORD.md`.
3. Cross-module dependencies in Python MUST import only `app.modules.<name>.service` and `app.modules.<name>.schemas`.
