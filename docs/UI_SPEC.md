# MilkShield — UI/UX Design Specification

> **Status:** Approved Baseline (Phase 5 Locked; Derived from `docs/reference-ui/milkshield_demo.html`, `.agents/rules/01-frontend-ui.md`, and ADR-005..008)  
> **Primary Directive:** Preserve the fresh, young, clean clinical-agricultural minimalism of our prototype. **Zero generic corporate blue-and-white SaaS dashboards, zero heavy drop-shadow card grids, and zero cramped multi-column boxes.**

---

## 1. Visual Identity & Aesthetic Principles

1. **Clinical-Agricultural Clarity:** Crisp light canvases (`#f8fafc` / `#fafaf9`) with pure white cards (`#ffffff`), `1px` hairline borders (`#e2e8f0`), generous breathing room, and deep Forest Emerald (`#064e3b` / `#065f46`) brand anchors.
2. **High-Contrast Daylight Legibility:** Rural farmers inspect feed outdoors in bright sunlight; verdict banners use saturated semantic borders (`border-2`) and solid high-contrast badges (`>= 4.5:1` contrast).
3. **One Primary Action Per Mobile Step:** On `/farmer`, the workflow reads cleanly top-to-bottom: **Step 1 (Snap)** -> **Verdict & Bangla Voice (Speak)** -> **Sync** -> **Step 2 (Sense What-If & 7-Day Curve)**.
4. **Honest Telemetry Aesthetic:** Dark terminal panels (`#0f172a` `slate-900`) are reserved exclusively for cryptographic proofs (`pHash`, `Ed25519`, `SHA-256`) and timestamped dispatch/security logs, paired with `JetBrains Mono` tabular numerals.
5. **Production Library Transition (Prototype -> Next.js App Router):**
   - **Charting:** Prototype `Chart.js` -> Production **Recharts** (`ResponsiveContainer`, `AreaChart`/`LineChart`, `ReferenceLine` at `50 ng/L`).
   - **Geospatial Map (ADR-006):** Prototype inline SVG Bangladesh silhouette -> Production **Leaflet** (`react-leaflet`) rendered over a bundled local `public/geo/bd_dairy_belt.geojson` base layer (100% offline/congested-Wi-Fi safe) with OpenStreetMap raster tiles added strictly as an optional enhancement when `navigator.onLine` is true, and custom CSS pulsing markers matching the exact `mapPulse` animation and color semantics of the prototype.
   - **Icons:** Lucide React (`lucide-react`), matching the exact icon choices in `milkshield_demo.html`.

---

## 2. Design Tokens

### 2.1 Color Palette

| Token Role | Prototype Tailwind / Hex | Usage |
| :--- | :--- | :--- |
| **Canvas Background** | `slate-50` (`#f8fafc`) / Warm Stone (`#fafaf9`) | Main viewport background |
| **Card Surface** | `white` (`#ffffff`) | Primary content cards (`border border-slate-200`) |
| **Sub-Surface / Telemetry** | `slate-50` (`#f8fafc`) | Stat tiles, selected hub inspector, QR tile |
| **Hairline Border** | `slate-200` (`#e2e8f0`) | Card, divider, and table borders (`1px`) |
| **Primary Ink** | `slate-900` (`#0f172a`) | Headings, numeric readouts, active labels |
| **Secondary Ink** | `slate-600` (`#475569`) / `slate-500` (`#64748b`) | Subtitles, metadata captions, table headers |
| **Brand Emerald (Primary)** | `emerald-900` (`#064e3b`) / `emerald-800` (`#065f46`) | Brand logo shield, primary Sync CTA, verified passport header |
| **Phone Header Chrome** | `emerald-950` (`#022c22`) | Farmer PWA mobile status header |
| **Terminal / Crypto Log** | `slate-900` (`#0f172a`) | Security proofs table, dispatch & audit logs |

### 2.2 Colorblind-Safe Risk Semantics

| Tier | Card Bg | Card Border (`2px`) | Solid Badge Bg | Ink / Metric Color | Icon |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **GREEN (Low Risk)** | `#ecfdf5` (`emerald-50`) | `#6ee7b7` (`emerald-300`) | `#047857` (`emerald-700`) | `#047857` (`emerald-700`) | `check-circle-2` |
| **AMBER (Moderate)** | `#fffbeb` (`amber-50`) | `#fcd34d` (`amber-300`) | `#d97706` (`amber-600`) | `#b45309` (`amber-700`) | `alert-triangle` |
| **RED (High Risk)** | `#fef2f2` (`red-50`) | `#fca5a5` (`red-300`) | `#dc2626` (`red-600`) | `#b91c1c` (`red-700`) | `alert-octagon` |
| **ABSTAIN (Safety Gate)** | `#f5f3ff` (`violet-50`) | `#c4b5fd` (`violet-300`) | `#6d28d9` (`violet-700`) | `#6d28d9` (`violet-700`) | `eye-off` |

> **Safety Rule:** `ABSTAIN` MUST NEVER share green hues or positive icons. It always renders in **Safety Violet** with a disabled Sync CTA (`Retake Clear Photo Before Syncing`).

### 2.3 Typography Scale

| Role | Font Family | Weights | Size / Line-Height / Tracking |
| :--- | :--- | :--- | :--- |
| **Display / App Title** | `Inter` | `800` | `18px–20px`, `leading-none`, `tracking-tight` |
| **Section Heading** | `Inter` | `800` | `16px–18px`, `leading-tight` |
| **Micro Kicker** | `Inter` | `700` | `10px–11px`, `uppercase`, `tracking-wider` / `tracking-widest` |
| **UI Body / Buttons** | `Inter` | `500–700` | `12px–14px`, `leading-relaxed` |
| **Bangla Advisory** | `Noto Sans Bengali` / `Hind Siliguri` | `500–700` | `14px–16px` (mobile >= 14px), `leading-relaxed` (`1.65`) |
| **Telemetry & Crypto** | `JetBrains Mono` | `500–700` | `10px–24px`, `font-variant-numeric: tabular-nums` |

### 2.4 Spacing, Radius & Touch Targets

- **Container Width:** `max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6`.
- **Border Radius:**
  - Outer cards & tray frame: `rounded-2xl` (`16px`)
  - Smartphone preview bezel (desktop wrapper): `rounded-[2.4rem]` outer / `rounded-[1.85rem]` inner
  - Buttons, inner stat tiles, terminal boxes: `rounded-xl` (`12px`)
  - Badges & table rank chips: `rounded-lg` (`8px`) or `rounded-full`
- **Elevation:** Flat hairline (`border border-slate-200 shadow-sm`) — no heavy `shadow-xl` card grids.
- **Farmer PWA Touch Targets:** All interactive buttons on `/farmer` (Capture, Play Bangla Voice, Sync, Intervention selectors) MUST maintain `min-h-[52px]` on mobile viewports (`360px–430px`).

---

## 3. Global Navigation Shell (`TopNavbar`)

```text
+---------------------------------------------------------------------------------------------------+
| [Shield Icon] MilkShield  [FoodSphere AI • Food Safety Sentinel]                                  |
|               AI-Powered Aflatoxin Early Warning                                                  |
|                                                                                                   |
|  [ Farmer PWA (Snap, Sense, Speak) ]  [ Processor Dashboard (LIVE) ]  [ Anti-Spoofing Passport ]  |
|                                                                      [● Online / Offline (N queued)]
+---------------------------------------------------------------------------------------------------+
```

- **Sticky Header:** `sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-slate-200`.
- **3-Surface Tab Switcher:** Segmented pill bar (`bg-slate-100 p-1 rounded-xl border border-slate-200`) routing between `/farmer`, `/dashboard`, and `/verify`.
- **Operator Auth State:** Anonymous visitors see the existing `Sign-In` link. An authenticated operator sees their MilkShield identifier and a compact role badge, plus a `Sign Out` action; all navigation and auth actions retain `min-h-[52px]` touch targets and the existing slate/emerald styling. A cached session identity appears immediately after login while `/api/v1/auth/me` revalidates it. Sign out clears tab-scoped MilkShield tokens and returns to `/login`.
- **Network & Queue Pill:** Reflects real `navigator.onLine` state + IndexedDB queue count (`0 queued` hidden; `>0` shown in `amber-600` mono pill), plus a demo-friendly **Offline Simulator Toggle** when running in demo/test mode.

---

## 4. Page-Level Wireframes

### 4.1 Surface A — Farmer Mobile PWA (`/farmer`)

Zero-login field operation (ADR-005): `/farmer` generates an anonymous `device_client_id` (UUID v4 in IndexedDB) scoped to the farmer's selected `union_id` so scans run offline and sync automatically with zero PII.

On mobile (`360px–430px`), renders full-bleed inside the mobile PWA shell. On desktop (`>= lg`), renders in the signature 2-column layout (`5 cols` Smartphone Frame + `7 cols` Sense Kinetic Engine & 7-Day Curve) with the quick-test preset strip above.

```text
[ Quick-Test Presets Bar (Demo/QA Mode): Sirajganj RED | Savar AMBER | Bogura GREEN | Blurry ABSTAIN ]

+------------------------------------+  +---------------------------------------------------------+
| [●] MilkShield Farmer [PWA] [READY]|  | STEP 2 • SENSE (ZERO-HARDWARE MICROCLIMATE)             |
| (Amber Banner if Offline Queue >0) |  | Open-Meteo ERA5 Kinetic Engine & What-If Simulator      |
+------------------------------------+  | +------------+ +------------+ +------------+ +----------+ |
| STEP 1 • SNAP (EDGE VISION)        |  | | Temp: 32°C | | RH: 86%    | | AFM1: 148  | | Breach:  | |
| Damaged Monsoon Maize  [CameraBtn] |  | | ERA5 Mean  | | Dew Index  | | ng/L       | | 4 Days   | |
| +--------------------------------+ |  | +------------+ +------------+ +------------+ +----------+ |
| | YOLOv11n-INT8 • 62ms • Dmg 34% | |  | Storage Days: [====|---] 21d | RH: [======|-] 86%         |
| |   [Canvas: Feed Tray + Boxes   | |  | Temp: [======|-] 32°C                                     |
| |    + Grad-CAM Heatmap Overlay] | |  | Simulate Salvage Intervention:                            |
| +--------------------------------+ |  | [ No Action ]  [ Sun-Dry 2 Days (-35%) ] [ PICS (-55%) ]  |
| [x] YOLOv11n Boxes  [x] Grad-CAM   |  +---------------------------------------------------------+
|                                    |  +---------------------------------------------------------+
| +--------------------------------+ |  | 7-Day Projected Milk AFM1 Trajectory (ng/L)  [-55% Pill]  |
| | [HIGH RISK • DO NOT FEED]  4d  | |  |  200 |                                    .-''           |
| | সতর্কতা! এই ভুট্টা দুধের গরুকে...| |  |  100 |            _.-''                 (Baseline)     |
| | Danger: Do not feed to cows... | |  |   50 | - - - - - - - - - - - - - - - - - (EU Ceiling)   |
| | [▶ Play Bangla Voice (বাংলায়) ] | |  |    0 |  Today  +1   +2   +3   +4   +5   +6   +7         |
| | 🔒 Deterministic • Zero LLM    | |  | [i] Risk ranking, not lab measurement.                  |
| +--------------------------------+ |  +---------------------------------------------------------+
| [ ☁ Sync Scan to Processor (>=52px)]|
+------------------------------------+
```

**Mandatory Elements on Every Alert Screen (`01-frontend-ui.md`):**
1. Traffic-light badge + deterministic Bangla text + `>=52px` Bangla audio replay button with animated 5-bar equalizer.
2. Independent `YOLOv11n Boxes` and `Grad-CAM Map` visibility toggles.
3. `Days until high-risk` countdown (`Threshold Countdown`).
4. Explicit `"MilkShield ranks risk and directs strip/lab testing. It never claims to measure toxin concentration from a photo."` disclaimer.

### 4.2 Surface B — Processor & Feed Mill Command Dashboard (`/dashboard`)

Protected by strict JWT RBAC (`processor`, `cooperative`, `admin` — redirects unauthenticated users to `/login`).

```text
[ Live Field Sync Banner (Dismissible Red Alert when new scan arrives) ]

+------------------+  +------------------+  +------------------+  +------------------+
| Active Villages  |  | High-Risk Flagged|  | Peak Proj. AFM1  |  | Testing Effic.   |
| 6                |  | 2                |  | 148 ng/L         |  | +2.8x            |
+------------------+  +------------------+  +------------------+  +------------------+

+------------------------------------+  +---------------------------------------------------------+
| Bangladesh Dairy Belt Risk Map     |  | Ranked Collection-Point Testing Queue     [EU: 50 ng/L] |
| [🔒 Village-Level Aggregation Only]|  | # | Village              | Tier | AFM1    | Action      |
| +--------------------------------+ |  | 1 | Shahjadpur (Sirajg.) | RED  | 136ng/L | [Alert][Lab]|
| |   Leaflet Map (Bundled GeoJSON | |  | 2 | Bera (Pabna)         | RED  | 112ng/L | [Alert][Lab]|
| |   + Optional OSM Tiles +       | |  | 3 | Sirajdikhan          | AMB  |  71ng/L | [Alert][Lab]|
| |   Pulsing Village Centroids)   | |  | 4 | Savar (Dhaka)        | AMB  |  62ng/L | [Alert][Lab]|
| +--------------------------------+ |  | 5 | Patiya (Chattogram)  | GRN  |  44ng/L | [Alert][Lab]|
| | Selected Hub Inspector Card    | |  | 6 | Sherpur (Bogura)     | GRN  |  14ng/L | [Alert][Lab]|
| | Herds: 340 | ERA5: 32°C / 86%  | |  | [Inline Lab ELISA / Strip Recalibration Drawer]         |
| +--------------------------------+ |  +---------------------------------------------------------+

+---------------------------------------------------------------------------------------------------+
| Feed-to-Milk Hepatic Carry-Over Simulator                  [ 📡 Send Bulk Monsoon Alert (RED) ]  |
| [1. Stored Feed AFB1: ~29.6 µg/kg]  --->  [2. Liver Conversion: 1.7%–2.5%]  --->  [3. AFM1: 148] |
| [ Terminal Log: DISPATCH & RECALIBRATION LOG (Bangla Voice / PWA Push timestamps) ]               |
+---------------------------------------------------------------------------------------------------+
```

### 4.3 Surface C — Commercial Trust Layer (`/verify` and `/verify/[lotId]`)

Public QR inspection (`GET /api/v1/verify/{lot_id}`) is accessible without login; commercial lot issuance (`/verify/issue`) requires `feed_mill` / `admin` JWT RBAC.

```text
+-------------------------------------------------------+  +--------------------------------------+
| [🛡] Cryptographically Verified • MilkShield-Checked  |  | INTERACTIVE RED-TEAM / AUDIT         |
| Lot #MS-BD-2026-8841          [● VALID Ed25519]       |  | Live Anti-Spoofing Security Audit    |
| (Red Alert Banner if BLOCKED pHash or INVALID SIG)    |  |                                      |
+-------------------------------------------------------+  | [1. Simulate Reused Photo (pHash)]   |
| +---------------+  [📷 Live-Camera Attestation Only]  |  | [2. Simulate Record Tampering (Sig)] |
| |               |  Recorded Verdict: HIGH RISK (34%)  |  | [3. Reset to Verified State]         |
| |   QR SVG      |  GPS & Monotonic Time:              |  |                                      |
| |               |  24.1721°N, 89.5912°E               |  | +----------------------------------+ |
| +---------------+                                     |  | | SECURITY VERIFICATION LOG        | |
| +---------------------------------------------------+ |  | | [PASS] Ed25519 verified          | |
| | pHash (64-bit): 9f4c82e1a7b03d55                  | |  | | [PASS] pHash unique /14,820 lots | |
| | Ed25519 Sig:    ed25519:7a91c4e0...d219           | |  | +----------------------------------+ |
| | Ledger Digest:  sha256:4e8a9c12...c91f            | |  +--------------------------------------+
| +---------------------------------------------------+ |
+-------------------------------------------------------+
```
- **Feed Mill Issuance Mode (`/verify` when signed in as `feed_mill`):** Includes `"Issue New MilkShield-Checked Lot"` button opening `LiveCameraCaptureModal` (`getUserMedia({ video: { facingMode: 'environment' } })`) with file-picker gallery uploads strictly disabled.

### 4.4 Auth Page (`/login`)
- Keep the minimalist centered `max-w-md` card, MilkShield shield emblem, phone/email identifier, password, and `"Open Farmer PWA (Zero-Login Field Mode)"` link. Add a hairline divider and a full-width `Sign in with Google` button using the same white surface, slate border, emerald focus ring, and `min-h-[52px]` target as existing controls.
- Google sign-in is for registered institutional accounts only (`cooperative`, `processor`, `feed_mill`, `admin`); it must not provision users. Backend-validated MilkShield roles decide the destination: dashboard roles go to `/dashboard`, `feed_mill` goes to `/verify`. Farmer accounts remain on the zero-login PWA path.
- Load Google Identity Services only when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is set. Otherwise keep the Google button visibly disabled and show a concise configuration hint; the password flow remains usable. Never render, log, or persist the Google ID token.
- Preserve explicit login `Loading`, `Offline`, `Error`, and `Success` feedback. Google token validation errors use the existing red error treatment; missing client configuration uses a neutral/slate hint, not a success or error state.
- The session provider listens to same-tab auth changes and the browser `storage` event, displays the cached user immediately, and hydrates `/api/v1/auth/me` when a token exists. `401` clears the session; network errors preserve only the cached identity and never invent an authenticated identity.

---

## 5. Deterministic Bangla & English Advisory Copy Matrix

All farmer-facing scripts are static constants stored in `docs/contracts/advisories.v1.json` and precached in `frontend/public/audio/bn/`. Phase 1 ships deterministic valid `.ogg` audio fixtures under the exact drop-in paths below (plus the Web Audio chime fallback) so studio-recorded or human-reviewed Bangla voice clips can be swapped in without touching application code (ADR-007).

| Script ID | Tier | Bangla Text | English Meaning | Drop-In Audio Asset |
| :--- | :--- | :--- | :--- | :--- |
| `MS_RED_01` | `RED` | সতর্কতা! এই ভুট্টা দুধের গরুকে খাওয়াবেন না। ২ দিন রোদে শুকান এবং নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান। | Danger: Do not feed to milking cows. Sun-dry for 2 days and get a strip test at the nearest collection centre. | `/audio/bn/red_01.ogg` |
| `MS_AMBER_01` | `AMBER` | সাবধান! আর্দ্রতার কারণে ছত্রাকের ঝুঁকি বাড়ছে। ১ দিন রোদে শুকিয়ে বায়ুরোধী বস্তায় রাখুন এবং পরীক্ষা করান। | Caution: Fungal risk rising with humidity. Sun-dry for 1 day, move to airtight bags, and verify at collection hub. | `/audio/bn/amber_01.ogg` |
| `MS_GREEN_01` | `GREEN` | বর্তমানে ঝুঁকি কম। খাবার শুকনো ও বাতাস চলাচলযুক্ত স্থানে সংরক্ষণ করুন এবং ৫ দিন পর পুনরায় স্ক্যান করুন। | Currently low risk. Store feed in a dry, aerated area and re-scan after 5 days. | `/audio/bn/green_01.ogg` |
| `MS_ABSTAIN_PHOTO_01` | `ABSTAIN` | ছবিটি ঝাপসা বা অন্ধকার। পর্যাপ্ত আলোয় পুনরায় ছবি তুলুন অথবা নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান। | Photo Unclear — Retake in bright daylight or Strip Test Required. MilkShield never defaults to Green. | `/audio/bn/abstain_photo_01.ogg` |
| `MS_ABSTAIN_WEATHER_01` | `ABSTAIN` | আবহাওয়ার তথ্য পাওয়া যায়নি। ঝুঁকি নিশ্চিত করতে নিকটস্থ সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান। | Weather History Unavailable — Strip test required at nearest collection hub. MilkShield never defaults to Green. | `/audio/bn/abstain_weather_01.ogg` |

---

## 6. Mandatory UI State Matrix (All Routes & Widgets)

| Surface / Component | Loading State | Empty State | Offline State | Error State | Success State |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Farmer PWA (`/farmer`)** | ONNX session warm-up skeleton pill (`Loading YOLOv11n INT8...`, controls disabled until ready). | First-load guidance tray: `"Tap Camera or select a field preset to inspect feed."` | Amber header badge (`OFFLINE • EDGE ONLY`), local ONNX + cached weather runs normally, Sync button turns Amber (`Save to Offline IndexedDB Queue`). | Blurry/dark photo or `incomplete_weather` -> **Safety Violet `ABSTAIN`** card (`Retake / Strip Test`), Sync disabled on blurry photo. | Traffic-light card + Bangla voice equalizer + Emerald toast (`Synced to Processor Dashboard`). |
| **Processor Dashboard (`/dashboard`)** | Skeleton KPI cards (`animate-pulse`), map & queue shimmer rows matching table geometry. | `"No dairy hub scans recorded yet for this region."` with link to `/farmer`. | Amber offline banner: `"Offline mode: rendering bundled Bangladesh dairy-belt GeoJSON & last cached snapshot; live recalibration paused."` | Inline clinical error banner with `"Retry Fetch"` button (`GET /api/v1/dashboard/overview`). | Ranked table, pulsing Leaflet GeoJSON markers, inline ELISA recalibration updating village tier + dispatch log. |
| **Anti-Spoofing Passport (`/verify`)** | Verification spinner inside header pill (`VERIFYING Ed25519...`). | Lot lookup input prompt (`Enter Lot ID or scan QR code`). | Clear banner: `"Cryptographic signature verification requires online ledger check."` | **Crimson Alert Banner**: `BLOCKED pHash` (`409` duplicate tray) or `INVALID SIG` (Ed25519 mismatch). | Emerald certificate header (`VALID Ed25519`) + QR + matching pHash/SHA-256 ledger digest. |

---

## 7. Mobile Viewport & Accessibility Checklist

- **Target Mobile Viewport:** Verified at `390x844` (and `360px` minimum width) with zero horizontal scroll (`overflow-x-hidden`).
- **Keyboard & Screen Reader:** Tablist uses `role="tablist"` / `role="tab"` / `aria-selected`; SVG QR & maps carry `role="img"` and `aria-label`; custom toasts use `aria-live="polite"`.
- **Audio Resilience:** Clicking `Play Bangla Voice Alert` plays precached `.ogg` via `HTMLAudioElement`; if blocked or unavailable in headless/constrained browsers, triggers a deterministic Web Audio API semantic chime fallback so feedback is never silent.
