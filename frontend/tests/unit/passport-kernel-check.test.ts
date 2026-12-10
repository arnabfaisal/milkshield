import { describe, expect, it } from "vitest";
import {
  LotPassportResponseSchema,
  PassportIssueRequestSchema,
} from "@/types/api";

const digest = "a".repeat(64);

describe("passport YOLO kernel-check contract", () => {
  it("accepts an issue request without an operator-typed damage_pct", () => {
    const parsed = PassportIssueRequestSchema.safeParse({
      lot_id: "LOT-TEST-01",
      union_id: "shahjadpur",
      feed_mill_id: "mill-01",
      verdict_tier: "GREEN",
      attestation_mode: "live_camera",
      image_b64: "iVBORw0KGgo=",
    });
    expect(parsed.success).toBe(true);
  });

  it("parses the model-derived kernel counts and raised tier", () => {
    const passport = LotPassportResponseSchema.parse({
      lot_id: "LOT-TEST-01",
      union_id: "shahjadpur",
      feed_mill_id: "mill-01",
      verdict_tier: "RED",
      damage_pct: 50,
      attestation_mode: "live_camera",
      phash_hex: "9f4c82e1a7b03d55",
      ed25519_signature_b64: "c2lnbmF0dXJlLWJ5dGVz",
      ledger_digest_sha256: digest,
      prev_ledger_digest_sha256: digest,
      issued_at_utc: "2026-12-10T16:00:00+00:00",
      qr_verify_url: "/verify/LOT-TEST-01",
      requested_tier: "GREEN",
      kernel_count: 20,
      unhealthy_kernel_count: 10,
      model_minimum_tier: "RED",
      vision_model_version: "yolov11n-maize-2class-fp32-2026.11.28",
    });
    expect(passport.requested_tier).toBe("GREEN");
    expect(passport.verdict_tier).toBe("RED");
    expect(passport.kernel_count).toBe(20);
  });
});
