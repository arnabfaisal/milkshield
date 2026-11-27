"use client";

import { FormEvent, useState } from "react";
import { LoaderCircle, Search, WifiOff } from "lucide-react";
import PassportProofCard from "@/components/verify/PassportProofCard";
import { apiClient } from "@/lib/api/client";
import { verifyLotPassport } from "@/lib/api/verification";
import { useNetworkStatus } from "@/lib/useNetworkStatus";
import type { PassportVerifyResponse } from "@/types/api";

type LookupState = "empty" | "loading" | "offline" | "error" | "success";

interface PassportLookupFormProps {
  onVerified?: (passport: PassportVerifyResponse) => void;
}

export default function PassportLookupForm({
  onVerified,
}: PassportLookupFormProps) {
  const isOnline = useNetworkStatus();
  const [lotId, setLotId] = useState("");
  const [state, setState] = useState<LookupState>("empty");
  const [passport, setPassport] = useState<PassportVerifyResponse | null>(null);
  const [message, setMessage] = useState("");
  const isMockMode = apiClient.isMockMode();

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPassport(null);
    setMessage("");
    const trimmedLotId = lotId.trim();
    if (trimmedLotId.length < 4 || trimmedLotId.length > 64) {
      setState("error");
      setMessage("Enter a lot ID between 4 and 64 characters.");
      return;
    }
    if (!isOnline && !isMockMode) {
      setState("offline");
      setMessage("Public signature verification requires an online ledger check.");
      return;
    }

    setState("loading");
    try {
      const result = await verifyLotPassport(trimmedLotId);
      setPassport(result);
      setState("success");
      onVerified?.(result);
    } catch (error) {
      setState(navigator.onLine ? "error" : "offline");
      setMessage(
        error instanceof Error
          ? error.message
          : "The passport could not be checked."
      );
    }
  }

  return (
    <div className="space-y-4">
      {isMockMode && (
        <p
          role="alert"
          className="rounded-xl border-2 border-amber-400 bg-amber-50 p-3 text-sm font-bold text-amber-950"
        >
          Demo lookup is fixture data and is not cryptographic proof.
        </p>
      )}
      {!isOnline && !isMockMode && (
        <p
          role="status"
          className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-900"
        >
          <WifiOff aria-hidden="true" className="h-4 w-4" />
          Offline — online ledger verification is unavailable.
        </p>
      )}

      <form
        className="flex flex-col gap-2 sm:flex-row"
        onSubmit={handleSubmit}
      >
        <label className="sr-only" htmlFor="passport-lot-id">
          Lot ID
        </label>
        <input
          autoComplete="off"
          className="min-h-[52px] min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-3 text-base outline-none focus:border-emerald-700 focus:ring-2 focus:ring-emerald-100"
          id="passport-lot-id"
          maxLength={64}
          minLength={4}
          onChange={(event) => setLotId(event.target.value)}
          placeholder="Enter lot ID (for example MS-BD-2026-8841)"
          required
          value={lotId}
        />
        <button
          className="inline-flex min-h-[52px] items-center justify-center gap-2 rounded-xl bg-emerald-900 px-5 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-50"
          disabled={state === "loading" || (!isOnline && !isMockMode)}
          type="submit"
        >
          {state === "loading" ? (
            <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
          ) : (
            <Search aria-hidden="true" className="h-4 w-4" />
          )}
          {state === "loading" ? "Verifying…" : "Verify passport"}
        </button>
      </form>

      {state === "empty" && (
        <p className="rounded-xl border border-dashed border-slate-300 bg-white p-5 text-sm text-slate-600">
          Enter a lot ID or open a QR link to check its public passport record.
        </p>
      )}
      {state === "loading" && (
        <p role="status" className="flex items-center gap-2 text-sm text-slate-600">
          <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
          Checking the signed ledger record…
        </p>
      )}
      {(state === "error" || state === "offline") && (
        <p
          role="alert"
          className={`rounded-xl border p-3 text-sm ${
            state === "offline"
              ? "border-amber-300 bg-amber-50 text-amber-900"
              : "border-red-200 bg-red-50 text-red-800"
          }`}
        >
          {message}
        </p>
      )}
      {state === "success" && passport !== null && (
        <PassportProofCard passport={passport} mockMode={isMockMode} />
      )}
    </div>
  );
}
