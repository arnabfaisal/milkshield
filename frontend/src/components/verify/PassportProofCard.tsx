"use client";

import Link from "next/link";
import { AlertOctagon, CheckCircle2, Fingerprint, ShieldCheck } from "lucide-react";
import PassportQrCode from "@/components/verify/PassportQrCode";
import type { PassportVerifyResponse } from "@/types/api";
import {
  countBlockedReplayAttempts,
  getPassportIntegrityAlert,
  isCryptographicallyVerified,
} from "@/lib/verification/integrity";

interface PassportProofCardProps {
  passport: PassportVerifyResponse;
  mockMode: boolean;
}

export default function PassportProofCard({
  passport,
  mockMode,
}: PassportProofCardProps) {
  const integrityAlert = getPassportIntegrityAlert(passport);
  const tamperDetected = integrityAlert === "TAMPER_DETECTED";
  const phashBlocked = integrityAlert === "PHASH_BLOCKED";
  const notFound = passport.status === "NOT_FOUND";
  const verified = isCryptographicallyVerified(passport, mockMode);
  const blockedReplays = countBlockedReplayAttempts(passport);

  if (notFound) {
    return (
      <div
        role="status"
        className="rounded-lg border border-slate-200 bg-white p-5"
      >
        <p className="text-[10px] font-bold uppercase tracking-widest text-slate-500">
          Public passport lookup
        </p>
        <h2 className="mt-2 text-lg font-extrabold text-slate-900">
          Lot not found
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          No public verification record exists for lot {passport.lot_id}.
        </p>
        <Link
          className="mt-4 inline-flex min-h-[52px] items-center rounded-xl border border-slate-300 px-4 text-sm font-bold text-slate-800"
          href="/verify"
        >
          Return to passport lookup
        </Link>
      </div>
    );
  }

  return (
    <article className="space-y-4 rounded-lg border border-slate-200 bg-white p-4 sm:p-6">
      {tamperDetected && (
        <div
          className="flex items-start gap-3 rounded-xl border-2 border-red-500 bg-red-50 p-4 text-red-950"
          role="alert"
        >
          <AlertOctagon aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="font-mono text-sm font-extrabold">
              TAMPER_DETECTED · INVALID_SIGNATURE
            </p>
            <p className="mt-1 text-sm leading-relaxed">
              The signed passport payload failed integrity verification. Do not rely on this record.
            </p>
          </div>
        </div>
      )}
      {!tamperDetected && phashBlocked && (
        <div
          className="flex items-start gap-3 rounded-xl border-2 border-red-500 bg-red-50 p-4 text-red-950"
          role="alert"
        >
          <Fingerprint aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="font-mono text-sm font-extrabold">PHASH_BLOCKED</p>
            <p className="mt-1 text-sm leading-relaxed">
              Duplicate-tray attestation was blocked. This lot is not verified.
            </p>
          </div>
        </div>
      )}
      {blockedReplays > 0 && (
        <div
          className="flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-amber-950"
          role="status"
        >
          <Fingerprint aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="text-sm font-extrabold">
              Photo reuse blocked · this lot is still valid
            </p>
            <p className="mt-1 text-sm leading-relaxed">
              {blockedReplays === 1
                ? "Another lot tried to reuse this lot's tray photo and was rejected."
                : `${blockedReplays} other lots tried to reuse this lot's tray photo and were rejected.`}{" "}
              This passport's own signature and pHash are unaffected.
            </p>
          </div>
        </div>
      )}
      {mockMode && (
        <div
          role="alert"
          className="rounded-xl border-2 border-amber-400 bg-amber-50 p-4 text-sm font-bold text-amber-950"
        >
          DEMO FIXTURE · NOT CRYPTOGRAPHIC VERIFICATION
          <p className="mt-1 font-normal leading-relaxed">
            The status below is sample data and is not proof of an Ed25519 signature or ledger record.
          </p>
        </div>
      )}

      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
            Commercial trust layer
          </p>
          <h2 className="mt-1 text-xl font-extrabold text-slate-900">
            Lot #{passport.lot_id}
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            {passport.union_id ?? "Union unavailable"} ·{" "}
            {passport.issued_at_utc
              ? new Date(passport.issued_at_utc).toLocaleString()
              : "Issue time unavailable"}
          </p>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 font-mono text-xs font-bold ${
            verified
              ? "bg-emerald-800 text-white"
              : tamperDetected || phashBlocked
                ? "bg-red-700 text-white"
                : "bg-slate-700 text-white"
          }`}
        >
          {verified ? (
            <CheckCircle2 aria-hidden="true" className="h-4 w-4" />
          ) : (
            <ShieldCheck aria-hidden="true" className="h-4 w-4" />
          )}
          {mockMode ? `Fixture · ${passport.status}` : `Ed25519 · ${passport.status}`}
        </span>
      </header>

      {passport.verdict_tier != null && (
        <div
          className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3 ${TIER_STYLES[passport.verdict_tier]}`}
        >
          <div>
            <p className="text-[10px] font-bold uppercase tracking-wider">
              Signed lot risk tier
            </p>
            <p className="text-lg font-extrabold">{passport.verdict_tier}</p>
          </div>
          {passport.damage_pct != null && (
            <div className="text-right">
              <p className="text-[10px] font-bold uppercase tracking-wider">
                Damaged kernels
              </p>
              <p className="text-lg font-extrabold">
                {passport.damage_pct.toFixed(1)}%
              </p>
            </div>
          )}
        </div>
      )}

      {passport.status !== "VALID" && !tamperDetected && !phashBlocked && (
        <div
          role="alert"
          className="rounded-xl border border-slate-300 bg-slate-50 p-3 text-sm text-slate-800"
        >
          Verification status: {passport.status}. No valid certificate is shown.
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-3">
        <ProofBadge
          label="Ed25519 signature"
          value={mockMode ? "Fixture only" : verified ? "Verified" : "Not valid"}
          tone={verified ? "green" : tamperDetected ? "red" : "neutral"}
        />
        <ProofBadge
          label="pHash attestation"
          value={
            phashBlocked
              ? "Duplicate blocked"
              : passport.phash_hex
                ? verified
                  ? "Bound to signed payload"
                  : "Hash recorded"
                : "Unavailable"
          }
          tone={phashBlocked ? "red" : verified ? "green" : "neutral"}
        />
        <ProofBadge
          label="SHA-256 ledger"
          value={passport.ledger_digest_sha256 ? "Digest present" : "Unavailable"}
          tone={verified ? "green" : "neutral"}
        />
      </div>

      {passport.status === "VALID" && !mockMode && (
        <PassportQrCode lotId={passport.lot_id} />
      )}

      <div className="overflow-hidden rounded-xl bg-slate-900 p-4 font-mono text-[11px] leading-relaxed text-slate-100">
        <p className="text-slate-400">CRYPTOGRAPHIC RECORD</p>
        <p className="mt-2 break-all">
          pHash (64-bit): {passport.phash_hex ?? "not provided"}
        </p>
        <p className="mt-2 break-all">
          Ed25519 signature: {passport.ed25519_signature_b64 ?? "not provided"}
        </p>
        <p className="mt-2 break-all">
          SHA-256 ledger digest: {passport.ledger_digest_sha256 ?? "not provided"}
        </p>
      </div>

      {passport.audit_logs.length > 0 && (
        <section>
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
            Verification audit
          </h3>
          <ul className="mt-2 space-y-2">
            {passport.audit_logs.map((entry, index) => (
              <li
                className={`rounded-lg border p-3 text-xs ${
                  entry.event_type === "TAMPER_DETECTED" ||
                  (entry.event_type === "PHASH_BLOCKED" && phashBlocked)
                    ? "border-red-300 bg-red-50 text-red-900"
                    : entry.event_type === "PHASH_BLOCKED"
                      ? "border-amber-300 bg-amber-50 text-amber-900"
                      : "border-slate-200 bg-slate-50 text-slate-700"
                }`}
                key={`${entry.event_type}-${entry.created_at_utc}-${index}`}
              >
                <span className="font-mono font-bold">[{entry.event_type}]</span>{" "}
                {entry.detail}
              </li>
            ))}
          </ul>
        </section>
      )}
      <p className="text-xs leading-relaxed text-slate-500">
        Passport integrity is not a laboratory measurement of toxin concentration. Verify with accredited testing when required.
      </p>
    </article>
  );
}

function ProofBadge({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone: "green" | "red" | "neutral";
}) {
  const styles =
    tone === "green"
      ? "border-emerald-300 bg-emerald-50 text-emerald-950"
      : tone === "red"
        ? "border-red-300 bg-red-50 text-red-950"
        : "border-slate-200 bg-slate-50 text-slate-700";
  return (
    <div className={`rounded-xl border p-3 ${styles}`}>
      <p className="text-[10px] font-bold uppercase tracking-wider">{label}</p>
      <p className="mt-1 text-sm font-extrabold">{value}</p>
    </div>
  );
}

const TIER_STYLES: Record<string, string> = {
  GREEN: "border-emerald-300 bg-emerald-50 text-emerald-950",
  AMBER: "border-amber-300 bg-amber-50 text-amber-950",
  RED: "border-red-300 bg-red-50 text-red-950",
  ABSTAIN: "border-slate-300 bg-slate-50 text-slate-800",
};
