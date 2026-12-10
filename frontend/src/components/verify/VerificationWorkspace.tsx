"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { KeyRound } from "lucide-react";
import PassportIssueForm from "@/components/verify/PassportIssueForm";
import PassportLookupForm from "@/components/verify/PassportLookupForm";
import PassportProofCard from "@/components/verify/PassportProofCard";
import { readAuthSession } from "@/lib/api/auth";
import { apiClient } from "@/lib/api/client";
import type {
  LotPassportResponse,
  PassportVerifyResponse,
  RoleEnum,
} from "@/types/api";

type SessionState = "loading" | "signed_in" | "guest";

const ISSUER_ROLES: readonly RoleEnum[] = ["feed_mill", "processor", "admin"];

export default function VerificationWorkspace() {
  const [sessionState, setSessionState] = useState<SessionState>("loading");
  const [role, setRole] = useState<RoleEnum | null>(null);
  const [issuedPassport, setIssuedPassport] =
    useState<LotPassportResponse | null>(null);
  const [issuedVerification, setIssuedVerification] =
    useState<PassportVerifyResponse | null>(null);

  useEffect(() => {
    const session = readAuthSession();
    if (session === null) {
      setSessionState("guest");
      return;
    }
    setRole(session.user.role);
    setSessionState("signed_in");
  }, []);

  const canIssue = role !== null && ISSUER_ROLES.includes(role);
  const hasVerifiedIssuedPassport =
    issuedPassport !== null && issuedVerification !== null;

  return (
    <div className="space-y-5">
      <header className="ms-hero-bg rounded-xl border border-emerald-100 p-5 sm:p-6">
        <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
          Surface C · commercial trust
        </p>
        <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-slate-900">
          Passport verification
        </h1>
        <p className="mt-1 max-w-2xl text-sm leading-relaxed text-slate-600">
          Check the server-verified Ed25519 signature, pHash link, and SHA-256 ledger digest for a feed lot.
        </p>
      </header>

      <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-5">
        <div className="mb-4">
          <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
            Public QR lookup
          </p>
          <h2 className="mt-1 text-base font-extrabold text-slate-900">
            Verify a lot passport
          </h2>
        </div>
        <PassportLookupForm />
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-5">
        <div className="mb-4 flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-800">
            <KeyRound aria-hidden="true" className="h-5 w-5" />
          </span>
          <div>
            <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
              Authorized issuance
            </p>
            <h2 className="mt-1 text-base font-extrabold text-slate-900">
              Commercial lot attestation
            </h2>
          </div>
        </div>

        {sessionState === "loading" && (
          <p className="text-sm text-slate-500" role="status">
            Checking operator session…
          </p>
        )}
        {sessionState === "guest" && (
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <p className="text-sm text-slate-700">
              Public verification is open. Sign in with an authorized feed-mill or processor account to issue a passport.
            </p>
            <Link
              className="mt-3 inline-flex min-h-[52px] items-center rounded-xl bg-emerald-900 px-4 text-sm font-bold text-white"
              href="/login"
            >
              Operator sign-in
            </Link>
          </div>
        )}
        {sessionState === "signed_in" && !canIssue && (
          <p
            role="status"
            className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700"
          >
            Signed in as {role}. This role can verify lots but cannot issue passports.
          </p>
        )}
        {sessionState === "signed_in" && canIssue && role !== null && (
          <PassportIssueForm
            onIssued={(passport) => {
              setIssuedPassport(passport);
              setIssuedVerification(null);
            }}
            onVerified={setIssuedVerification}
            role={role}
          />
        )}
      </section>

      {issuedPassport !== null && !hasVerifiedIssuedPassport && (
        <section
          role="status"
          className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-950"
        >
          Passport {issuedPassport.lot_id} was issued. Public integrity verification is still pending.
          <Link
            className="ml-1 font-bold underline"
            href={issuedPassport.qr_verify_url}
          >
            Open verification route
          </Link>
        </section>
      )}
      {hasVerifiedIssuedPassport && issuedVerification !== null && (
        <PassportProofCard
          mockMode={apiClient.isMockMode()}
          passport={issuedVerification}
        />
      )}
    </div>
  );
}
