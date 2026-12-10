import { describe, expect, it } from "vitest";
import {
  countBlockedReplayAttempts,
  getPassportIntegrityAlert,
} from "@/lib/verification/integrity";
import type { AuditLogItem, PassportVerifyResponse } from "@/types/api";

const replayEntry: AuditLogItem = {
  event_type: "PHASH_BLOCKED",
  hamming_distance: 0,
  detail: "Blocked lot 'LOT-2': 64-bit pHash collision with prior lot 'LOT-1'.",
  created_at_utc: "2026-12-10T00:00:00Z",
};

function passport(
  status: PassportVerifyResponse["status"],
  audit_logs: AuditLogItem[] = []
): PassportVerifyResponse {
  return { lot_id: "LOT-1", status, phash_hex: "9f4c82e1a7b03d55", audit_logs };
}

describe("passport integrity alert", () => {
  it("keeps a VALID original lot valid when another lot's replay was blocked against it", () => {
    const p = passport("VALID", [replayEntry]);
    expect(getPassportIntegrityAlert(p)).toBeNull();
    expect(countBlockedReplayAttempts(p)).toBe(1);
  });

  it("flags PHASH_BLOCKED when the server status says so", () => {
    const p = passport("PHASH_BLOCKED", [replayEntry]);
    expect(getPassportIntegrityAlert(p)).toBe("PHASH_BLOCKED");
    expect(countBlockedReplayAttempts(p)).toBe(0);
  });

  it("flags TAMPER_DETECTED for an invalid signature", () => {
    expect(getPassportIntegrityAlert(passport("INVALID_SIGNATURE"))).toBe(
      "TAMPER_DETECTED"
    );
  });

  it("returns no alert for a clean VALID lot", () => {
    const p = passport("VALID");
    expect(getPassportIntegrityAlert(p)).toBeNull();
    expect(countBlockedReplayAttempts(p)).toBe(0);
  });
});
