"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { LoaderCircle, WifiOff } from "lucide-react";
import PhotoHeader from "@/components/layout/PhotoHeader";
import PassportProofCard from "@/components/verify/PassportProofCard";
import { apiClient } from "@/lib/api/client";
import { verifyLotPassport } from "@/lib/api/verification";
import { useNetworkStatus } from "@/lib/useNetworkStatus";
import type { PassportVerifyResponse } from "@/types/api";

type VerificationState = "loading" | "empty" | "offline" | "error" | "success";

export default function VerifyLotPage() {
  const params = useParams<{ lotId: string }>();
  const lotId = params.lotId;
  const isOnline = useNetworkStatus();
  const [state, setState] = useState<VerificationState>("loading");
  const [passport, setPassport] = useState<PassportVerifyResponse | null>(null);
  const [message, setMessage] = useState("");
  const [retryCount, setRetryCount] = useState(0);
  const isMockMode = apiClient.isMockMode();

  const loadPassport = useCallback(async () => {
    if (lotId.length < 4 || lotId.length > 64) {
      setState("empty");
      setMessage("The lot ID in this verification link is invalid.");
      return;
    }
    if (!isOnline && !isMockMode) {
      setState("offline");
      setMessage("A current cryptographic check requires an online ledger connection.");
      return;
    }

    setState("loading");
    setMessage("");
    try {
      setPassport(await verifyLotPassport(lotId));
      setState("success");
    } catch (error) {
      setState(navigator.onLine ? "error" : "offline");
      setMessage(
        error instanceof Error
          ? error.message
          : "The passport could not be verified."
      );
    }
  }, [isOnline, isMockMode, lotId]);

  useEffect(() => {
    void loadPassport();
  }, [loadPassport, retryCount]);

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <PhotoHeader
        eyebrow="Public QR passport check"
        title="Lot verification"
        subtitle={`Lot ${lotId} · checked against the signed MilkShield ledger. This is not a laboratory toxin measurement.`}
        photo="/images/feed-pellets.jpg"
        alt="Pelleted cattle feed"
        credit="Photo: Thamizhpparithi Maari / Wikimedia Commons, CC BY-SA 3.0"
      />

      {!isOnline && passport !== null && !isMockMode && (
        <p
          role="status"
          className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950"
        >
          <WifiOff aria-hidden="true" className="h-4 w-4" />
          Offline · the proof below is from the last successful online check, not a fresh ledger lookup.
        </p>
      )}
      {state === "loading" && (
        <div
          role="status"
          className="flex min-h-40 items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white text-sm font-semibold text-slate-600"
        >
          <LoaderCircle aria-hidden="true" className="h-5 w-5 animate-spin" />
          Checking lot {lotId} against the signed ledger…
        </div>
      )}
      {state === "empty" && (
        <div role="alert" className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="font-bold text-slate-900">Invalid verification link</h2>
          <p className="mt-1 text-sm text-slate-600">{message}</p>
        </div>
      )}
      {state === "offline" && (
        <div
          role="alert"
          className="rounded-lg border border-amber-300 bg-amber-50 p-5 text-amber-950"
        >
          <h2 className="font-bold">Offline verification unavailable</h2>
          <p className="mt-1 text-sm">{message}</p>
        </div>
      )}
      {state === "error" && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-5 text-red-900"
        >
          <h2 className="font-bold">Verification failed</h2>
          <p className="mt-1 text-sm">{message}</p>
          <button
            className="mt-4 min-h-11 rounded-xl border border-red-300 bg-white px-4 text-sm font-bold"
            onClick={() => setRetryCount((count) => count + 1)}
            type="button"
          >
            Retry online lookup
          </button>
        </div>
      )}
      {state === "success" && passport !== null && (
        <PassportProofCard passport={passport} mockMode={isMockMode} />
      )}
      <Link
        className="inline-flex min-h-11 items-center rounded-xl border border-slate-300 bg-white px-4 text-sm font-bold text-slate-800"
        href="/verify"
      >
        Back to passport search
      </Link>
    </div>
  );
}
