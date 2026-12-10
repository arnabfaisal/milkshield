"use client";

import { FormEvent, useEffect, useState } from "react";
import { CheckCircle2, LoaderCircle, WifiOff } from "lucide-react";
import LiveCameraCapture, {
  CapturedCameraFrame,
} from "@/components/verify/LiveCameraCapture";
import { getBundledDairyBeltGeoJson } from "@/lib/api/mapData";
import { apiClient } from "@/lib/api/client";
import {
  issueLotPassport,
  verifyLotPassport,
} from "@/lib/api/verification";
import { ApiRequestError } from "@/lib/api/http";
import { useNetworkStatus } from "@/lib/useNetworkStatus";
import type {
  LotPassportResponse,
  PassportVerifyResponse,
  RoleEnum,
} from "@/types/api";

type IssueState = "idle" | "loading" | "offline" | "error" | "success";
type PassportTier = "GREEN" | "AMBER" | "RED" | "ABSTAIN";

function parsePassportTier(value: string): PassportTier | null {
  switch (value) {
    case "GREEN":
    case "AMBER":
    case "RED":
    case "ABSTAIN":
      return value;
    default:
      return null;
  }
}

interface PassportIssueFormProps {
  role: RoleEnum;
  onIssued: (passport: LotPassportResponse) => void;
  onVerified: (passport: PassportVerifyResponse) => void;
}

export default function PassportIssueForm({
  role,
  onIssued,
  onVerified,
}: PassportIssueFormProps) {
  const isOnline = useNetworkStatus();
  const [unions, setUnions] = useState<{ id: string; name: string }[]>([]);
  const [unionState, setUnionState] = useState<"loading" | "ready" | "error">(
    "loading"
  );
  const [unionError, setUnionError] = useState("");
  const [lotId, setLotId] = useState("");
  const [unionId, setUnionId] = useState("");
  const [feedMillId, setFeedMillId] = useState("");
  const [tier, setTier] = useState<PassportTier>("AMBER");
  const [capturedFrame, setCapturedFrame] =
    useState<CapturedCameraFrame | null>(null);
  const [state, setState] = useState<IssueState>("idle");
  const [message, setMessage] = useState("");
  const [issuedPassport, setIssuedPassport] =
    useState<LotPassportResponse | null>(null);

  useEffect(() => {
    let active = true;
    async function loadUnions() {
      try {
        const geoJson = await getBundledDairyBeltGeoJson();
        const options = geoJson.features.flatMap((feature) => {
          if (
            feature.properties.feature_kind !== "dairy_union" ||
            feature.properties.union_id === undefined
          ) {
            return [];
          }
          return [
            {
              id: feature.properties.union_id,
              name: `${feature.properties.name_en}, ${feature.properties.district ?? ""}`,
            },
          ];
        });
        if (active) {
          setUnions(options);
          setUnionId(options[0]?.id ?? "");
          setUnionState("ready");
        }
      } catch (error) {
        if (active) {
          setUnionState("error");
          setUnionError(
            error instanceof Error
              ? error.message
              : "Bundled union options could not be loaded."
          );
        }
      }
    }
    void loadUnions();
    return () => {
      active = false;
    };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setIssuedPassport(null);
    if (!isOnline) {
      setState("offline");
      setMessage("Passport issuance requires a live connection.");
      return;
    }
    if (capturedFrame === null || capturedFrame.imageB64.length < 8) {
      setState("error");
      setMessage("Capture a fresh frame using the live camera.");
      return;
    }

    setState("loading");
    try {
      const issued = await issueLotPassport({
        lot_id: lotId.trim(),
        union_id: unionId,
        feed_mill_id: feedMillId.trim(),
        verdict_tier: tier,
        attestation_mode: "live_camera",
        image_b64: capturedFrame.imageB64,
        captured_at_utc: capturedFrame.capturedAtUtc,
      });
      setIssuedPassport(issued);
      onIssued(issued);
      try {
        const verification = await verifyLotPassport(issued.lot_id);
        onVerified(verification);
        setState("success");
        setMessage("Passport issued and public signature verification completed.");
      } catch {
        setState("success");
        setMessage(
          "Passport was issued. Automatic public verification lookup failed; use the lot link to retry."
        );
      }
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        window.location.assign("/login");
        return;
      }
      setState(navigator.onLine ? "error" : "offline");
      setMessage(
        error instanceof ApiRequestError && error.errorCode
          ? describeIssueError(error.errorCode, error.message)
          : error instanceof Error
            ? error.message
            : "The passport could not be issued."
      );
    }
  }

  const isMockMode = apiClient.isMockMode();
  const canIssue = role === "feed_mill" || role === "processor" || role === "admin";

  return (
    <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-4 sm:p-5">
      <header>
        <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
          Authorized commercial issuance · {role}
        </p>
        <h2 className="mt-1 text-base font-extrabold text-slate-900">
          Issue a signed lot passport
        </h2>
        <p className="mt-1 text-xs leading-relaxed text-slate-500">
          The backend calculates pHash, signs the canonical record, and appends the ledger digest.
        </p>
      </header>

      {isMockMode && (
        <p
          role="alert"
          className="rounded-xl border-2 border-amber-400 bg-amber-50 p-3 text-sm font-bold text-amber-950"
        >
          Issuance is disabled in mock mode. Demo data cannot create a signed passport.
        </p>
      )}
      {!isOnline && (
        <p
          role="status"
          className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-900"
        >
          <WifiOff aria-hidden="true" className="h-4 w-4" />
          Offline — live-camera capture is local, but passport signing is paused.
        </p>
      )}
      {unionState === "loading" && (
        <p role="status" className="flex items-center gap-2 text-sm text-slate-600">
          <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
          Loading bundled union list…
        </p>
      )}
      {unionState === "error" && (
        <p role="alert" className="text-sm text-red-800">
          Union list error: {unionError}
        </p>
      )}
      {!canIssue && (
        <p
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900"
        >
          This account role may verify passports but cannot issue them.
        </p>
      )}

      <form className="space-y-4" onSubmit={handleSubmit}>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1 text-xs font-semibold text-slate-700">
            Lot ID
            <input
              className="min-h-[52px] w-full rounded-xl border border-slate-300 px-3 text-sm"
              disabled={isMockMode || !canIssue || state === "loading"}
              minLength={4}
              onChange={(event) => setLotId(event.target.value)}
              required
              value={lotId}
            />
          </label>
          <label className="space-y-1 text-xs font-semibold text-slate-700">
            Feed mill ID
            <input
              className="min-h-[52px] w-full rounded-xl border border-slate-300 px-3 text-sm"
              disabled={isMockMode || !canIssue || state === "loading"}
              minLength={2}
              onChange={(event) => setFeedMillId(event.target.value)}
              required
              value={feedMillId}
            />
          </label>
          <label className="space-y-1 text-xs font-semibold text-slate-700">
            Dairy union
            <select
              className="min-h-[52px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"
              disabled={isMockMode || !canIssue || state === "loading" || unionState !== "ready"}
              onChange={(event) => setUnionId(event.target.value)}
              required
              value={unionId}
            >
              {unions.map((union) => (
                <option key={union.id} value={union.id}>
                  {union.name}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1 text-xs font-semibold text-slate-700">
            Operator risk tier (the AI kernel check can raise it, never lower it)
            <select
              className="min-h-[52px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"
              disabled={isMockMode || !canIssue || state === "loading"}
              onChange={(event) => {
                const parsed = parsePassportTier(event.target.value);
                if (parsed !== null) setTier(parsed);
              }}
              value={tier}
            >
              <option value="RED">RED · High risk</option>
              <option value="AMBER">AMBER · Caution</option>
              <option value="GREEN">GREEN · Lower risk</option>
              <option value="ABSTAIN">ABSTAIN · Test required</option>
            </select>
          </label>
          
        </div>

        <LiveCameraCapture
          capturedFrame={capturedFrame}
          onCapture={setCapturedFrame}
          onRetake={() => setCapturedFrame(null)}
        />
        <p className="text-[11px] leading-relaxed text-slate-500">
          The kernel damage share is measured by the YOLO model from this photo, so photograph a
          handful (5+) of kernels from the lot on a plain background. Risk tier and damage are recorded observations, not a toxin measurement. Confirm concerns with accredited testing.
        </p>

        {(state === "error" || state === "offline") && (
          <p
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800"
          >
            {message}
          </p>
        )}
        {state === "success" && (
          <p
            role="status"
            className="flex items-start gap-2 rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-950"
          >
            <CheckCircle2 aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
            {message}
          </p>
        )}
        {state === "loading" && (
          <p role="status" className="flex items-center gap-2 text-sm text-slate-600">
            <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
            Sending live-camera attestation for server signing…
          </p>
        )}
        <button
          className="inline-flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-emerald-900 px-4 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-50"
          disabled={
            isMockMode ||
            !isOnline ||
            !canIssue ||
            unionState !== "ready" ||
            capturedFrame === null ||
            state === "loading"
          }
          type="submit"
        >
          {state === "loading" && (
            <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
          )}
          {state === "loading" ? "Issuing passport…" : "Issue signed passport"}
        </button>
      </form>

      {issuedPassport !== null && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-950">
          Passport issued ·{" "}
          <a
            className="font-bold underline"
            href={issuedPassport.qr_verify_url}
          >
            Open public verification
          </a>
          {issuedPassport.kernel_count != null && (
            <p className="mt-2 rounded-lg border border-emerald-300 bg-white p-2 text-sm">
              <span className="font-bold">AI kernel check:</span>{" "}
              {issuedPassport.kernel_count} kernels,{" "}
              {issuedPassport.unhealthy_kernel_count ?? 0} unhealthy (
              {issuedPassport.damage_pct.toFixed(1)}% damaged) · issued tier{" "}
              <span className="font-bold">{issuedPassport.verdict_tier}</span>
              {issuedPassport.requested_tier != null &&
                issuedPassport.requested_tier !== issuedPassport.verdict_tier && (
                  <span className="mt-1 block font-bold text-amber-800">
                    Your tier {issuedPassport.requested_tier} was raised to{" "}
                    {issuedPassport.verdict_tier} because of the detected damage.
                  </span>
                )}
            </p>
          )}
          <p className="mt-1 break-all font-mono text-[11px]">
            Ed25519 · pHash {issuedPassport.phash_hex} · SHA-256{" "}
            {issuedPassport.ledger_digest_sha256}
          </p>
        </div>
      )}
    </section>
  );
}

function describeIssueError(errorCode: string, message: string): string {
  switch (errorCode) {
    case "ERR_NO_KERNELS_DETECTED":
      return "No maize kernels found in this photo. The AI kernel check needs a photo of kernels from this lot, not another object.";
    case "ERR_TOO_FEW_KERNELS":
      return `${message}`;
    case "ERR_PHASH_DUPLICATE":
      return `This photo was already used for another lot. ${message}`;
    default:
      return `${errorCode}: ${message}`;
  }
}
