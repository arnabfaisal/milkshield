import type { PassportVerifyResponse } from "@/types/api";

export type PassportIntegrityAlert =
  | "TAMPER_DETECTED"
  | "PHASH_BLOCKED"
  | null;

export function getPassportIntegrityAlert(
  passport: PassportVerifyResponse
): PassportIntegrityAlert {
  if (
    passport.status === "INVALID_SIGNATURE" ||
    passport.audit_logs.some((entry) => entry.event_type === "TAMPER_DETECTED")
  ) {
    return "TAMPER_DETECTED";
  }
  // Only the server status decides whether THIS lot is blocked. A PHASH_BLOCKED
  // audit entry on a VALID passport records a later lot that tried to reuse this
  // lot's tray photo and was rejected; the original lot stays valid.
  if (passport.status === "PHASH_BLOCKED") {
    return "PHASH_BLOCKED";
  }
  return null;
}

/** Replay attempts by other lots that were blocked against this (valid) lot. */
export function countBlockedReplayAttempts(
  passport: PassportVerifyResponse
): number {
  if (passport.status !== "VALID") return 0;
  return passport.audit_logs.filter(
    (entry) => entry.event_type === "PHASH_BLOCKED"
  ).length;
}

export function isCryptographicallyVerified(
  passport: PassportVerifyResponse,
  mockMode: boolean
): boolean {
  return passport.status === "VALID" && !mockMode;
}
