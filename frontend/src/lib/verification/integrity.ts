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
  if (
    passport.status === "PHASH_BLOCKED" ||
    passport.audit_logs.some((entry) => entry.event_type === "PHASH_BLOCKED")
  ) {
    return "PHASH_BLOCKED";
  }
  return null;
}

export function isCryptographicallyVerified(
  passport: PassportVerifyResponse,
  mockMode: boolean
): boolean {
  return passport.status === "VALID" && !mockMode;
}
