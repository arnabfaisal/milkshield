---
name: verify-release
description: Runs Phase 12–13 final production readiness and release verification across Docker, API contracts, database migrations, offline PWA behavior, documentation, and secrets hygiene. Use before demos, PR merges to main, or deployment.
---

# Final Release Verification Protocol

1. **Clean Environment Boot:** Verify `docker compose up --build` starts PostgreSQL/PostGIS, FastAPI, and Next.js cleanly with `.env.example` documented.
2. **Full Test & Lint Pass:** Run backend `pytest`, frontend typecheck (`tsc --noEmit`), lint, build (`npm run build`), and `/safety-audit`.
3. **End-to-End Browser Walkthrough:** Using the Browser Agent, verify:
   - Farmer PWA loads offline (toggle Offline), runs scan, plays Bangla alert, queues in IndexedDB, and syncs upon reconnect.
   - Processor Dashboard reflects synced Red scan on the Leaflet village map and updates testing priority queue.
   - Verification page validates a genuine Ed25519 QR passport and rejects a tampered payload.
4. **Secrets & Hygiene Scan:** Verify `.env` is untracked, no API keys/private keys appear in git diff, and `README.md` setup commands match reality.
5. **Honest Final Report:** Output a structured report separating:
   - Fully implemented & verified features
   - Partially implemented features
   - Known limitations & outstanding bugs
   - Untested assumptions & next improvements