---
name: architect-phase
description: "Runs Phases 1-6 of the MilkShield Master Engineering workflow: requirements analysis, modular architecture, interface contracts, full folder tree, Mermaid diagrams, UI/UX design spec, and team task breakdown. Use before writing production code or refactoring major subsystems."
---

# MilkShield Architecture & Design Protocol

Execute in **Plan** mode. Do NOT generate production application code during this skill.

## Required Deliverables (Write to `docs/ARCHITECTURE.md` and `docs/UI_SPEC.md`)
1. **Requirements & Gap Audit:** Functional + non-functional requirements (performance on budget Android, offline reliability, Bangla accessibility, pHash/Ed25519 security, village-level privacy). List any ambiguities or missing inputs and ask focused questions before locking assumptions.
2. **Module Breakdown & Ownership Boundaries:** Define independent modules (`vision`, `weather`, `kinetics`, `advisory`, `dashboard`, `verification`, `auth`, `farmer-pwa`, `processor-web`) with purpose, inputs/outputs, public interfaces, dependencies, mock adapters for parallel team dev, and test expectations.
3. **Complete Folder & File Tree:** Every file mapped to its owning module, interactions, and whether teammates modify it.
4. **Mermaid Diagrams (Separate, Focused Diagrams):**
   - Overall System Architecture
   - Module Dependency Graph
   - "Snap, Sense, Speak" Offline-to-Online Data Flow
   - API Request/Response & Error Recovery Lifecycle
   - Database ER + PostGIS Schema
   - Authentication, RBAC & Ed25519/pHash Anti-Spoofing Flow
   - Daily Weather Cron & Monsoon Alert Pipeline
   - Git Branching & Docker Deployment Workflow
5. **UI/UX Design Specification (`docs/UI_SPEC.md`):** Inspect `docs/reference-ui/` first. Document the exact color tokens, English + Bangla typography scale, spacing/radius system, page-level wireframes, and Loading/Empty/Offline/Error/Success states.
6. **Phased Implementation Roadmap & Team Assignment:** Split modules cleanly across 3–4 teammates with integration order and shared-file lock rules.

Stop after generating these documents and ask the user for explicit approval before implementing Phase 1 code.