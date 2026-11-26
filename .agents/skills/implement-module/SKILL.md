---
name: implement-module
description: "Implements one MilkShield module incrementally (Phases 7-9): prerequisites check, typed contracts, complete production code, unit/integration tests, live verification, and DEV_RECORD update. Use when building or extending a single module."
---

# Incremental Module Implementation Protocol

When invoked for a specific module (e.g. `/implement-module kinetics`):

1. **Read First:** Inspect `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/DEV_RECORD.md`, and any existing contract schemas.
2. **State Plan Before Coding:** Output objective, files to create/modify, upstream dependencies (or mocks needed), and exact test cases to prove correctness.
3. **Write Complete, Production-Quality Code:**
   - Complete files (no truncated snippets or placeholder TODOs disguised as finished logic).
   - Strict typing (Pydantic v2 / TypeScript + Zod), structured error handling, zero hardcoded secrets.
   - Preserve unrelated functionality when editing existing files.
4. **Write & Run Real Tests:**
   - Run `pytest` (backend) or `npm test` / Playwright (frontend) inside the terminal sandbox.
   - If UI changed, open the running app in the Antigravity Browser Agent at desktop (`1280x800`) and mobile (`390x844`) viewports, verify interactions and console errors, and attach screenshots.
   - Fix every failure before reporting completion.
5. **Update Development Record:** Append completed files, executed commands, test pass/fail output, and any remaining limitations to `docs/DEV_RECORD.md`.