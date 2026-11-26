---
trigger: model_decision
description: Apply when writing tests, creating Git branches/commits, reviewing PRs, setting up Docker/CI, or updating project documentation.
---

# QA, Git Workflow & Documentation Standards

## Mandatory Testing Gates
- Every new backend module requires `pytest` unit + API tests covering: (1) happy path, (2) invalid schema input, (3) missing weather/dependency failure, (4) safety boundary cases (Red always warns against feeding milking cows; blurry/incomplete input never returns Green), and (5) tampering/duplicate-pHash rejection.
- Every new frontend workflow requires Vitest unit tests + Playwright or Antigravity Browser verification (including mobile viewport `390x844` and DevTools Offline toggle).
- Always run the relevant test command and report exact pass/fail counts—never assume code passes without execution.

## Git & Team Collaboration Conventions
- Branch naming: `feat/<module>-<short-name>`, `fix/<module>-<short-name>`, `docs/<topic>`.
- Commit messages: Conventional Commits (`feat(kinetics): add ERA5 gap stitching`, `test(safety): verify blurry capture abstention`).
- Shared files (`AGENTS.md`, `docker-compose.yml`, `backend/app/core/config.py`, `frontend/src/types/api.ts`) require explicit coordination before editing to avoid merge conflicts.
- Keep `README.md`, `docs/ARCHITECTURE.md`, and `docs/DEV_RECORD.md` synchronized whenever endpoints, env vars, or schemas change.