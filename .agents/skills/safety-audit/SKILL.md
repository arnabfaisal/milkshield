---
name: safety-audit
description: Executes MilkShield's adversarial, food-safety, privacy, and anti-spoofing verification suite. Use after modifying vision, kinetics, Bangla advisory rules, dashboard queries, or QR passport verification.
---

# MilkShield Safety, Privacy & Anti-Spoofing Audit

Verify all 6 non-negotiable guarantees by running automated tests and inspecting code paths:

1. **No False Safety Claims:** Grep frontend and backend strings to confirm the app never claims feed or milk is "toxin-free" or "guaranteed safe."
2. **Zero LLM in Farmer Path:** Verify farmer advisory endpoints and UI read exclusively from fixed, versioned Bangla rule tables and audio assets—zero LLM SDK imports in farmer advisory paths.
3. **Fail-Safe Abstention Test:** Run automated tests with (a) blurry image, (b) dark image, (c) missing Open-Meteo response, and confirm every case returns a Retake or Strip-Test status—never Green.
4. **Red-Tier Bangla Safety Assertion:** Confirm every Red risk calculation explicitly triggers the "do not feed to milking cows" Bangla script/audio ID.
5. **Smallholder Privacy Check:** Inspect processor dashboard API responses to confirm farm rows are aggregated to village/union centroids by default with no individual farmer PII or raw photo URLs leaked.
6. **Anti-Spoofing Integrity Test:** Run tests verifying (a) duplicate tray image triggers pHash rejection, and (b) altering any field in a signed `"MilkShield-checked"` lot record causes Ed25519 verification to fail immediately.

Output a pass/fail scorecard table citing exact test commands and results.