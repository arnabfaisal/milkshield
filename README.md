# MilkShield

**Snap, Sense, Speak** — an offline-first, software-only early-warning platform for
aflatoxin risk across Bangladesh's dairy supply chain. MilkShield helps identify
possible Aflatoxin B1 (AFB1) risk in cattle feed and the resulting Aflatoxin M1
(AFM1) risk in milk, then directs people toward strip or accredited laboratory
testing. It is a risk-ranking and early-warning system, not a toxin measurement
device.

## What the product contains

- **Start page (`/`)** — "আপনি কে?": farmers open the app with no login; dairy
  companies and feed mills sign in and are routed to `/dashboard` or `/verify`.
  The project overview for judges is at `/about`.
- **Farmer PWA (`/farmer`)** — a Bangla-first, mobile-first Next.js Progressive
  Web App. The farmer picks the feed (maize, oilcake, mixed feed) and their area
  (64 districts plus six dairy-belt unions). For maize it photographs the kernels,
  gates poor-quality images, and runs the trained YOLOv11n model locally with ONNX
  Runtime Web; oilcake and mixed feed use storage-time and visible-damage picture
  questions instead. It calculates deterministic risk projections from live
  weather, plays fixed Bangla advisory audio, and queues anonymous scans in
  IndexedDB for sync when connectivity returns.
- **Processor and feed-mill web app (`/dashboard`, `/verify`)** — a
  JWT-protected dashboard with village-level aggregates, maps, testing priorities,
  lab-result recalibration, and fixed-script warning audit records. Public passport
  lookup and authenticated passport issuance are also available (see
  [Lot passports](#lot-passports-verify) below).
- **FastAPI backend** — typed REST contracts, authentication/RBAC, weather and
  kinetics services, scan sync, dashboard operations, and signed passport
  verification.
- **PostgreSQL + PostGIS** — persistence for users, unions, scans, lab records,
  dashboard audit records, and lot passports. Spatial data is stored/queried at
  village or union level so smallholder identity is not exposed to dashboard
  users.
- **Vision and trust components** — a trained YOLOv11n maize-kernel detector
  (ONNX FP32, served to the browser and used by the backend for passports), plus
  Ed25519 passport signatures and perceptual-hash (pHash) duplicate-image
  detection.

## Vision model

YOLOv11n trained on the White Maize Kernels dataset (Kiwoli et al. 2026,
[doi:10.7910/DVN/IWAUTS](https://doi.org/10.7910/DVN/IWAUTS)): 5,143 phone photos,
two classes (`healthy`, `unhealthy`). Results on the held-out test split
(515 images, 1,254 kernels), from
[ml/vision/reports/metrics.json](ml/vision/reports/metrics.json):

| Model | mAP50 | mAP50-95 | Precision | Recall |
|---|---|---|---|---|
| ONNX FP32 (**served**) | 0.954 | 0.903 | 0.897 | 0.900 |
| ONNX INT8 (not served) | 0.939 | 0.853 | 0.816 | 0.862 |

INT8 loses about 4 points of recall, and a missed unhealthy kernel is the unsafe
error, so the app serves the FP32 model (`frontend/public/models/`, 10 MB). The
training notebook and details are in [ml/vision/README.md](ml/vision/README.md).

> **Current model/audio status:** the model is trained on **white** maize photographed
> on a plain background; accuracy on Bangladeshi yellow maize and field photos has
> not been measured. The Bangla advisory clips are text-to-speech of the fixed,
> human-authored scripts — an interim until human recordings are reviewed. See
> [the project status](docs/PROJECT_STATUS_AND_ROADMAP.md) for open items.

## Lot passports (`/verify`)

A feed mill issues a signed passport for each feed lot; anyone can check it by
lot ID or QR link without signing in. Issuance requires a feed-mill, processor
or admin account and a **live-camera** photo of kernels from the lot (gallery
uploads are rejected). The server then:

1. **Rejects reused photos** — a 64-bit pHash within Hamming distance 5 of an
   earlier lot's photo returns `409 ERR_PHASH_DUPLICATE`. The attempt is logged
   on the earlier lot, which stays `VALID`.
2. **Checks the photo with the YOLO model** — no kernels returns
   `400 ERR_NO_KERNELS_DETECTED`, fewer than 5 returns `400 ERR_TOO_FEW_KERNELS`.
   The damaged-kernel share is measured by the model, not typed by the operator.
3. **Sets the risk tier** — the minimum tier follows the measured damage
   (< 5 % GREEN, 5–20 % AMBER, ≥ 20 % RED; provisional thresholds pending
   food-safety review). The operator may choose a stricter tier, never a more
   lenient one.
4. **Signs the record** with Ed25519 and chains it into a SHA-256 ledger. Any
   later change to the tier, damage or photo hash shows as `INVALID_SIGNATURE`.

A passport is evidence about a photographed sample, not a laboratory
measurement of the whole lot; buyers should still sample and test.

Every `VALID` passport card shows a **QR label** that opens
`<app origin>/verify/<lot id>`, with **Download QR** (PNG) and **Print label**
buttons for the sack or delivery note. The QR is generated in the browser with
the `qrcode` package. When the app is opened on `localhost` the QR only works on
that computer, and the card says so; phones can scan it once the app is deployed
or opened through the computer's network address.

## Architecture and request flow

```mermaid
flowchart LR
    Farmer["Farmer phone\nNext.js PWA :3000\nONNX Runtime Web + IndexedDB"]
    Operator["Processor browser\nNext.js :3000\nLeaflet + Recharts"]
    API["FastAPI :8000\nAuth, scans, weather,\nkinetics, dashboard, verify"]
    DB[("PostgreSQL + PostGIS :5432")]
    Meteo["Open-Meteo\narchive + forecast"]
    GIS["Google Identity Services\noptional institutional login"]

    Farmer -->|"REST / scan sync when online"| API
    Operator -->|"REST + MilkShield JWT"| API
    API -->|"repositories / migrations"| DB
    API -->|"weather requests"| Meteo
    Operator -. "optional GIS ID token" .-> API
    Farmer -. "local inference; photos stay on device by default" .-> Farmer
```

In the Docker network, the API connects to the database at `db:5432`. The browser
uses `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`) to reach the API.
Weather enrichment calls Open-Meteo; missing/incomplete weather is handled as an
abstention, not a low-risk result. Farmer image inference is local; scan requests
contain anonymous device/union identifiers and do not upload photos unless the
user explicitly opts in.

### Repository layout

```text
.
├── backend/
│   ├── app/
│   │   ├── core/                 # settings, database, error handling
│   │   ├── db/                   # model registration and demo seeds
│   │   └── modules/              # auth, weather, kinetics, advisory, scans,
│   │                             # dashboard, verification (incl. YOLO kernel check)
│   ├── alembic/versions/         # migrations 0001 through 0005
│   └── tests/                    # API, service, privacy, and RBAC tests
├── frontend/
│   ├── src/app/                  # /, /farmer, /about, /dashboard, /login, /verify
│   ├── src/components/           # farmer, processor, auth, passport UI
│   ├── src/lib/                  # API, offline queue, vision, audio, kinetics
│   ├── public/                   # ONNX model + manifest, Bangla audio, GeoJSON, photos, SW
│   └── tests/unit/               # Vitest contracts and UI/service tests
├── ml/vision/
│   ├── train_export_colab.ipynb  # training + ONNX export notebook
│   ├── weights/                  # trained FP32 (served) and INT8 ONNX
│   ├── reports/                  # held-out metrics and plots
│   ├── fixtures/                 # deterministic vision fixtures
│   └── tests/                    # ONNX/manifest/metric checks
├── docs/                         # architecture, UI, dev record, handover
└── .agents/                      # repository rules and engineering skills
```

The primary technical decisions and module contracts are in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md); UI tokens and route states are in
[docs/UI_SPEC.md](docs/UI_SPEC.md); verified work and limitations are tracked in
[docs/DEV_RECORD.md](docs/DEV_RECORD.md).

## Prerequisites

- Docker Engine and Docker Compose **v2**.
- Node.js 20 or newer and npm.
- Python 3.12 or newer for local tests, linting, and model/audio fixture tools.
- Git and `curl`.
- On Linux, permission to access Docker. If your account is not in the `docker`
  group:

  ```bash
  sudo usermod -aG docker $USER
  newgrp docker
  ```

  Then sign out/in if needed. If policy requires `sudo` to run Docker, use the
  host's approved procedure instead; do not make the Docker socket world-writable.

## Recommended setup: Docker full stack

Run these commands from the repository root.

### 1. Clone and create a private environment file

```bash
git clone <repository-url> milkshield
cd milkshield
cp .env.example .env
chmod 600 .env
```

Edit `.env` locally. Never commit it. The Compose backend loads `.env`; Compose
uses its values for the database, API, and frontend build arguments.

### 2. Configure development secrets and runtime modes

At minimum, replace the local database password, `JWT_SECRET_KEY`,
`DEV_SEED_PASSWORD`, and Ed25519 key pair. Keep `ENVIRONMENT=development` for
local development. Set:

```dotenv
USE_MOCK_SERVICES=false
NEXT_PUBLIC_USE_MOCK_API=false
```

Generate a JWT secret, then copy the output into `JWT_SECRET_KEY` in `.env`:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Generate an Ed25519 raw key pair using a Python environment with PyNaCl installed
(PyNaCl is a backend dependency). Copy each printed value into the corresponding
empty setting in `.env`:

```bash
python3 -c 'import base64; from nacl.signing import SigningKey; key=SigningKey.generate(); print("MILKSHIELD_ED25519_PRIVATE_KEY_B64="+base64.b64encode(bytes(key)).decode()); print("MILKSHIELD_ED25519_PUBLIC_KEY_B64="+base64.b64encode(bytes(key.verify_key)).decode())'
```

The private key is a signing secret; do not paste it into source files, issues, or
chat, and do not reuse a development key in production. For optional Google
institutional sign-in, set `GOOGLE_CLIENT_ID` and
`NEXT_PUBLIC_GOOGLE_CLIENT_ID` to the same OAuth client ID and authorize the
frontend origin (normally `http://localhost:3000`) in Google Identity Services.
Leave both blank to keep the Google button disabled.

### 3. Build and start services

```bash
docker compose up -d --build
docker compose ps
```

The services are:

| Service | Host URL / port | Purpose |
|---|---|---|
| `frontend` | `http://localhost:3000` | Next.js Farmer PWA and Processor Web |
| `backend` | `http://localhost:8000` | FastAPI |
| `db` | `localhost:5432` | PostgreSQL 16 + PostGIS 3.4 |

### 4. Apply migrations and seed development data

Use `-T` so the commands also work in CI or other non-interactive shells:

```bash
docker compose exec -T backend alembic upgrade head
docker compose exec -T backend python -m app.db.seed_unions
docker compose exec -T backend python -m app.db.seed_users
```

The union and user seeds are idempotent and only insert missing rows. Seed users
share the password configured by `DEV_SEED_PASSWORD` **when first inserted**;
changing that setting does not rewrite existing password hashes.

### 5. Check health and open the apps

```bash
curl --fail http://localhost:8000/api/v1/health
curl --fail http://localhost:3000/api/health
```

- Start page: [http://localhost:3000](http://localhost:3000)
- API documentation: [http://localhost:8000/docs](http://localhost:8000/docs)
- Farmer PWA: [http://localhost:3000/farmer](http://localhost:3000/farmer)
- Processor dashboard: [http://localhost:3000/dashboard](http://localhost:3000/dashboard)
- Passport verification: [http://localhost:3000/verify](http://localhost:3000/verify)
- Operator sign-in: [http://localhost:3000/login](http://localhost:3000/login)
- Project overview: [http://localhost:3000/about](http://localhost:3000/about)

The backend reads the served YOLO model for passport checks from
`VISION_MODEL_DIR`; Compose mounts `./frontend/public/models` there read-only.
A host-run backend finds it in the repository automatically.

The API health payload should report `mock_services: false` and
`database: "connected"` for this setup. The frontend health payload should report
`mockMode: false`.

The Postgres data volume is named `pgdata`. `docker compose down` stops services
but retains data; `docker compose down -v` **deletes the database volume**.

## Demo accounts and RBAC

The seed data is defined in
[backend/app/db/seed_users.py](backend/app/db/seed_users.py). Each account's
tenant scope comes from that record, not from Google claims or client input.
Check `DEV_SEED_PASSWORD` in your private `.env`; the fallback development value
is defined as `Settings.dev_seed_password` in
[backend/app/core/config.py](backend/app/core/config.py). Use a private local
value, and never use demo accounts/defaults in production.

| Identifier | Role | Organization scope | Union scope |
|---|---|---|---|
| `processor@milkshield.bd` | `processor` | National Dairy | `shahjadpur`, `bera`, `savar`, `sirajdikhan`, `patiya`, `sherpur` |
| `processor.chattogram@milkshield.bd` | `processor` | Chattogram Dairy | `patiya` |
| `feedmill@milkshield.bd` | `feed_mill` | Sirajganj Mill | `shahjadpur`, `bera` |
| `coop@milkshield.bd` | `cooperative` | Shahjadpur Cooperative | `shahjadpur`, `bera` |
| `farmer@milkshield.bd` | `farmer` | No organization | `shahjadpur` |
| `admin@milkshield.bd` | `admin` | Global admin | Global access; no explicit union list |

Dashboard access is restricted to dashboard roles. Feed-mill accounts are routed
to passport verification. Farmer scans remain anonymous and do not require a
login. These are development seed identities, not deployable customer accounts.

### Google sign-in for a real Gmail

Google sign-in admits only an email that already exists as an active
institutional user. To let a Gmail sign in:

1. In Google Cloud Console (Google Auth Platform), add the Gmail under
   **Audience → Test users** while the app is in Testing, and list the frontend
   origin (for example `http://localhost:3000`) under the Web client's
   **Authorized JavaScript origins**.
2. Register it in MilkShield, copying role and scope from a demo account:

   ```bash
   docker compose exec -T backend python -m app.db.register_google_operator \
     --email someone@gmail.com --like feedmill@milkshield.bd
   ```

   Use `--like processor@milkshield.bd` for a dairy-company dashboard account.
   The account gets a random password hash, so it can only sign in with Google.
   Running the command again updates the role and scope.

## Local development and tests (without a Docker app stack)

The tests use deterministic in-memory service adapters and do not require a
running PostgreSQL server. A full local API run with
`USE_MOCK_SERVICES=false` does require a reachable PostgreSQL/PostGIS database.
When running the API directly on the host, use `localhost` rather than the
Compose-only database hostname `db` in the local database URLs.

### Install dependencies

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install -e 'backend[dev]' -e 'ml/vision[dev]'
npm --prefix frontend ci
cp .env.example .env   # if you have not created it already
```

Run the backend from the repository root so its settings load the root `.env`:

```bash
./.venv/bin/uvicorn --app-dir backend app.main:app --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
npm --prefix frontend run dev
```

Without a database, keep `USE_MOCK_SERVICES=true` for a development-only API
fallback. This mode is useful for UI work but does not demonstrate database
persistence. The frontend `NEXT_PUBLIC_USE_MOCK_API` also controls fixture-backed
dashboard/passport reads and is baked into the Next.js build; login still uses
the auth API.

### Verification commands

Run from the repository root:

```bash
./.venv/bin/pytest backend/tests -v
./.venv/bin/ruff check backend
./.venv/bin/pytest ml/vision/tests -v
./.venv/bin/ruff check backend ml/vision
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
```

Last full run (2026-12-10): **104 backend tests**, **4 ML vision tests** and
**46 frontend Vitest tests** passed; `ruff check backend ml/vision` and the
TypeScript check were clean. Backend tests replace the YOLO model with a stub
except for one real-model smoke test.

## Common setup issues

| Symptom | Likely cause and remedy |
|---|---|
| `permission denied` on `/var/run/docker.sock` | Your user lacks Docker socket access. Apply the Linux group steps above (`sudo usermod -aG docker $USER`, then `newgrp docker`) or use the host-approved Docker procedure. Do not chmod the socket to make it world-writable. |
| Containers still show mock data after editing `.env` | Rebuild/recreate the frontend because `NEXT_PUBLIC_*` values are baked into the Next.js build: `docker compose up -d --build --force-recreate frontend`. Confirm `.env` contains `NEXT_PUBLIC_USE_MOCK_API=false`. |
| API says DB is degraded or cannot resolve `db` | Wait for the `db` health check; then inspect `docker compose logs db backend`. Inside Compose, the API uses hostname `db`; a host-run backend needs `localhost` in its database URLs. |
| `alembic` or seed command fails in a script/CI shell | Use `docker compose exec -T backend ...`; `-T` disables pseudo-TTY allocation. Apply migrations before seeding. |
| Google sign-in is disabled | Configure the same `GOOGLE_CLIENT_ID` and `NEXT_PUBLIC_GOOGLE_CLIENT_ID`, rebuild the frontend, and register the browser origin with Google. No Google account is provisioned automatically. |
| Seed login stops working after changing `DEV_SEED_PASSWORD` | The seed command does not overwrite existing users. Use a disposable dev database and seed before first login, or perform a deliberate password reset. |
| Farmer scan abstains | The photo failed the blur/brightness gate or no kernel was found. Photograph a handful of kernels on plain paper in daylight. Abstention is intentional; do not bypass it. |
| Passport issue returns `503 ERR_VISION_MODEL_UNAVAILABLE` | The backend cannot find `yolov11n_maize_fp32.onnx` and `manifest.json`. Check `VISION_MODEL_DIR` (Compose mounts `./frontend/public/models` at `/app/models`). |
| Passport issue returns `ERR_NO_KERNELS_DETECTED` / `ERR_TOO_FEW_KERNELS` | The photo must show at least 5 maize kernels. The model is trained on white maize; other photos may not be recognised. |
