import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  AlertDispatchRequestSchema,
  DairyBeltGeoJsonSchema,
  LabRecalibrationRequestSchema,
  PassportIssueRequestSchema,
  PassportVerifyResponseSchema,
} from "@/types/api";
import { isRoleAllowed } from "@/lib/api/auth";
import {
  getPassportIntegrityAlert,
  isCryptographicallyVerified,
} from "@/lib/verification/integrity";

const VALID_ISSUE_REQUEST = {
  lot_id: "MS-BD-2026-8841",
  union_id: "shahjadpur",
  feed_mill_id: "sirajganj-mill-01",
  verdict_tier: "AMBER",
  damage_pct: 18.5,
  attestation_mode: "live_camera",
  image_b64: "aGVsbG8td29ybGQ=",
  captured_at_utc: "2026-11-28T00:00:00Z",
};

function passportResponse(
  status: "VALID" | "PHASH_BLOCKED" | "INVALID_SIGNATURE" | "NOT_FOUND",
  eventType?: "PASS" | "PHASH_BLOCKED" | "TAMPER_DETECTED"
) {
  return PassportVerifyResponseSchema.parse({
    lot_id: "MS-BD-2026-8841",
    status,
    phash_hex: "9f4c82e1a7b03d55",
    ed25519_signature_b64: "c2lnbmF0dXJlLXN0cmluZw==",
    ledger_digest_sha256: "a".repeat(64),
    audit_logs: eventType
      ? [
          {
            event_type: eventType,
            detail: "Server verification result",
            created_at_utc: "2026-11-28T00:00:00Z",
          },
        ]
      : [],
  });
}

describe("processor-web API contracts", () => {
  it("validates the bundled offline map geometry", () => {
    const raw: unknown = JSON.parse(
      readFileSync(
        new URL("../../public/geo/bd_dairy_belt.geojson", import.meta.url),
        "utf8"
      )
    );
    const parsed = DairyBeltGeoJsonSchema.parse(raw);
    expect(
      parsed.features.filter(
        (feature) => feature.properties.feature_kind === "dairy_union"
      )
    ).toHaveLength(6);
  });

  it("accepts saved-record recalibration and legacy single-call input, but not both", () => {
    expect(
      LabRecalibrationRequestSchema.safeParse({
        record_id: "f5f4b334-bce1-42b8-8aa8-36f0f8e98f62",
      }).success
    ).toBe(true);
    expect(
      LabRecalibrationRequestSchema.safeParse({
        assay_type: "ELISA",
        measured_afm1_ng_l: 75,
        notes: "Accredited sample",
      }).success
    ).toBe(true);
    expect(
      LabRecalibrationRequestSchema.safeParse({
        record_id: "f5f4b334-bce1-42b8-8aa8-36f0f8e98f62",
        assay_type: "ELISA",
        measured_afm1_ng_l: 75,
      }).success
    ).toBe(false);
  });

  it("restricts alert payloads to approved Bangla script IDs", () => {
    expect(
      AlertDispatchRequestSchema.safeParse({
        union_ids: ["shahjadpur"],
        script_id: "MS_RED_01",
      }).success
    ).toBe(true);
    expect(
      AlertDispatchRequestSchema.safeParse({
        union_ids: ["shahjadpur"],
        script_id: "generated_warning",
        text: "unreviewed copy",
      }).success
    ).toBe(false);
  });

  it("requires live-camera passport attestation and paired GPS coordinates", () => {
    expect(PassportIssueRequestSchema.safeParse(VALID_ISSUE_REQUEST).success).toBe(
      true
    );
    expect(
      PassportIssueRequestSchema.safeParse({
        ...VALID_ISSUE_REQUEST,
        attestation_mode: "gallery_upload",
      }).success
    ).toBe(false);
    expect(
      PassportIssueRequestSchema.safeParse({
        ...VALID_ISSUE_REQUEST,
        capture_latitude: 24.17,
      }).success
    ).toBe(false);
  });
});

describe("processor-web access and passport integrity", () => {
  it("limits dashboard and passport issuance by backend role", () => {
    expect(isRoleAllowed("processor", ["processor", "cooperative", "admin"])).toBe(
      true
    );
    expect(isRoleAllowed("feed_mill", ["processor", "cooperative", "admin"])).toBe(
      false
    );
    expect(isRoleAllowed("feed_mill", ["feed_mill", "processor", "admin"])).toBe(
      true
    );
  });

  it("maps tampering and pHash replay to prominent integrity alerts", () => {
    expect(
      getPassportIntegrityAlert(
        passportResponse("INVALID_SIGNATURE", "TAMPER_DETECTED")
      )
    ).toBe("TAMPER_DETECTED");
    expect(
      getPassportIntegrityAlert(passportResponse("PHASH_BLOCKED"))
    ).toBe("PHASH_BLOCKED");
    expect(getPassportIntegrityAlert(passportResponse("VALID", "PASS"))).toBe(
      null
    );
  });

  it("never treats a mock VALID fixture as cryptographic verification", () => {
    const valid = passportResponse("VALID");
    expect(isCryptographicallyVerified(valid, false)).toBe(true);
    expect(isCryptographicallyVerified(valid, true)).toBe(false);
  });
});
