---
trigger: glob
globs: "frontend/**, apps/web/**"
description: Visual identity, offline-first PWA architecture, Bangla voice accessibility, and React/Next.js standards for MilkShield.
---

# Frontend & UI/UX Standards (MilkShield)

## Visual Direction — Preserve the Fresh, Young Aesthetic
- Inspect `docs/reference-ui/` before creating or refactoring any screen so visual DNA stays consistent.
- **Anti-Generic Constraint:** Do NOT generate generic corporate blue-and-white SaaS dashboards, heavy drop-shadow card grids, or cramped multi-column boxes.
- **Intentional Palette:** Warm agricultural neutrals (stone/oatmeal canvas, deep charcoal ink) paired with crisp, colorblind-safe risk semantics (Forest Emerald = Low/Green, Harvest Amber = Caution/Amber, Crimson = High Risk/Red).
- **Typography & Hierarchy:** Pair a modern geometric/editorial sans-serif for English headings with crisp Bengali web typography (`Hind Siliguri` or `Noto Sans Bengali`) for Bangla alerts and monospace tabular numerals (`tabular-nums`) for AFM1 ng/L values, countdown days, and cryptographic hashes.

## Dual-Surface UX Requirements
1. **Farmer PWA (`/farmer`):**
   - Mobile-first (`360px–430px` primary viewport), oversized `>=52px` touch targets, high daylight contrast, one primary action per screen.
   - Offline-first: Service Worker precaches app shell, YOLOv11n INT8 ONNX weights, and fixed Bangla `.mp3`/`.ogg` audio clips; scans queue in IndexedDB and sync automatically on reconnect.
   - Every alert screen MUST render: (a) traffic-light status + Bangla voice replay button, (b) kernel Grad-CAM highlight toggle, (c) days-until-high-risk countdown, (d) clear "Risk level, not lab measurement" disclaimer.
2. **Processor & Feed Mill Dashboard (`/dashboard`, `/verify`):**
   - Clean clinical-analytics layout with generous whitespace, hairline borders, Leaflet village-level risk map, Recharts 7-day curves, ranked testing table, and QR passport verification view.
   - Always include explicit Loading, Empty, Offline, and Error states on every data-fetching component.

## Code Quality
- Strict TypeScript (`noImplicitAny`, no `any`). Validate all API responses and IndexedDB records with Zod.
- Isolate API calls inside `frontend/src/lib/api/` and ONNX inference inside `frontend/src/lib/vision/`. UI components must not embed raw `fetch()` calls or business formulas.