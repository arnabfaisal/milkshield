"use client";

import { FormEvent, useState } from "react";
import { CheckCircle2, LoaderCircle, RotateCw, WifiOff } from "lucide-react";
import { apiClient } from "@/lib/api/client";
import {
  createLabRecord,
  recalibrateUnion,
} from "@/lib/api/dashboard";
import { ApiRequestError } from "@/lib/api/http";
import { useNetworkStatus } from "@/lib/useNetworkStatus";
import { AssayTypeSchema } from "@/types/api";
import type {
  AssayType,
  LabCalibrationRecord,
  VillageRiskSummary,
} from "@/types/api";

type FormState =
  | "idle"
  | "uploading"
  | "recalibrating"
  | "partial"
  | "offline"
  | "error"
  | "success";

interface LabCalibrationFormProps {
  unionIds: string[];
  initialUnionId: string;
  onRecalibrated: (summary: VillageRiskSummary) => void;
}

export default function LabCalibrationForm({
  unionIds,
  initialUnionId,
  onRecalibrated,
}: LabCalibrationFormProps) {
  const isOnline = useNetworkStatus();
  const [unionId, setUnionId] = useState(initialUnionId);
  const [assayType, setAssayType] = useState<AssayType>("ELISA");
  const [measuredValue, setMeasuredValue] = useState("");
  const [notes, setNotes] = useState("");
  const [state, setState] = useState<FormState>("idle");
  const [savedRecord, setSavedRecord] = useState<LabCalibrationRecord | null>(
    null
  );
  const [message, setMessage] = useState("");

  async function finishRecalibration(record: LabCalibrationRecord) {
    if (!isOnline) {
      setState("partial");
      setMessage(
        "Lab result is saved. Reconnect to recalculate the village projection."
      );
      return;
    }

    setState("recalibrating");
    setMessage("");
    try {
      const summary = await recalibrateUnion(record.union_id, {
        record_id: record.record_id,
      });
      onRecalibrated(summary);
      setState("success");
      setMessage(
        `Lab result saved once. ${record.assay_type} recalibration completed for ${record.union_id}.`
      );
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        window.location.assign("/login");
        return;
      }
      setState("partial");
      setMessage(
        error instanceof Error
          ? `Lab result is saved; recalibration needs retry. ${error.message}`
          : "Lab result is saved; recalibration needs retry."
      );
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    if (!isOnline) {
      setState("offline");
      setMessage("Lab records cannot be uploaded while offline.");
      return;
    }
    if (unionId.length === 0 || !Number.isFinite(Number(measuredValue))) {
      setState("error");
      setMessage("Choose a village and enter a valid AFM1 assay result.");
      return;
    }

    setState("uploading");
    try {
      const record = await createLabRecord({
        union_id: unionId,
        assay_type: assayType,
        measured_afm1_ng_l: Number(measuredValue),
        notes: notes.trim() || null,
      });
      setSavedRecord(record);
      await finishRecalibration(record);
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        window.location.assign("/login");
        return;
      }
      setState(navigator.onLine ? "error" : "offline");
      setMessage(
        error instanceof Error
          ? error.message
          : "The lab result could not be uploaded."
      );
    }
  }

  function resetForm() {
    setSavedRecord(null);
    setMeasuredValue("");
    setNotes("");
    setState("idle");
    setMessage("");
  }

  const isMockMode = apiClient.isMockMode();
  const isBusy = state === "uploading" || state === "recalibrating";

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <div className="mb-4">
        <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
          Accredited assay · Bayesian update
        </p>
        <h2 className="mt-1 text-base font-extrabold text-slate-900">
          Log lab result &amp; recalibrate
        </h2>
        <p className="mt-1 text-xs leading-relaxed text-slate-500">
          The assay is recorded once. Recalibration uses its saved record ID to avoid duplicate entries.
        </p>
      </div>

      {isMockMode && (
        <p
          role="status"
          className="mb-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs leading-relaxed text-amber-900"
        >
          Demo snapshot only. Live lab uploads are disabled while mock mode is enabled.
        </p>
      )}
      {!isOnline && (
        <p
          role="status"
          className="mb-4 flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-semibold text-amber-900"
        >
          <WifiOff aria-hidden="true" className="h-4 w-4" />
          Offline — saved lab records are not queued locally.
        </p>
      )}

      {savedRecord !== null && state === "partial" ? (
        <div className="space-y-3">
          <p className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
            {message}
          </p>
          <p className="font-mono text-[11px] text-slate-500">
            Saved record · {savedRecord.record_id}
          </p>
          <button
            className="inline-flex min-h-[52px] items-center gap-2 rounded-xl bg-emerald-900 px-4 text-sm font-bold text-white disabled:opacity-50"
            disabled={isMockMode || !isOnline || isBusy}
            onClick={() => void finishRecalibration(savedRecord)}
            type="button"
          >
            <RotateCw aria-hidden="true" className="h-4 w-4" />
            Retry recalibration only
          </button>
        </div>
      ) : state === "success" ? (
        <div className="space-y-3">
          <p
            role="status"
            className="flex items-start gap-2 rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-950"
          >
            <CheckCircle2 aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
            {message}
          </p>
          <button
            className="min-h-[52px] rounded-xl border border-slate-300 px-4 text-sm font-bold text-slate-800"
            onClick={resetForm}
            type="button"
          >
            Log another result
          </button>
        </div>
      ) : (
        <form className="grid gap-3 sm:grid-cols-2" onSubmit={handleSubmit}>
          <label className="space-y-1 text-xs font-semibold text-slate-700">
            Village / union
            <select
              className="min-h-[52px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"
              disabled={isMockMode || isBusy}
              onChange={(event) => setUnionId(event.target.value)}
              required
              value={unionId}
            >
              {unionIds.map((id) => (
                <option key={id} value={id}>
                  {id}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1 text-xs font-semibold text-slate-700">
            Assay method
            <select
              className="min-h-[52px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"
              disabled={isMockMode || isBusy}
              onChange={(event) => {
                const parsed = AssayTypeSchema.safeParse(event.target.value);
                if (parsed.success) setAssayType(parsed.data);
              }}
              value={assayType}
            >
              <option value="ELISA">ELISA</option>
              <option value="Strip">Lateral-flow strip</option>
              <option value="HPLC">HPLC</option>
            </select>
          </label>
          <label className="space-y-1 text-xs font-semibold text-slate-700 sm:col-span-2">
            Measured AFM1 (ng/L)
            <input
              className="min-h-[52px] w-full rounded-xl border border-slate-300 px-3 font-mono text-sm tabular-nums"
              disabled={isMockMode || isBusy}
              max="5000"
              min="0"
              onChange={(event) => setMeasuredValue(event.target.value)}
              required
              step="0.1"
              type="number"
              value={measuredValue}
            />
          </label>
          <label className="space-y-1 text-xs font-semibold text-slate-700 sm:col-span-2">
            Lab note <span className="font-normal text-slate-500">(optional)</span>
            <textarea
              className="min-h-20 w-full resize-y rounded-xl border border-slate-300 p-3 text-sm"
              disabled={isMockMode || isBusy}
              maxLength={280}
              onChange={(event) => setNotes(event.target.value)}
              value={notes}
            />
          </label>

          {(state === "error" || state === "offline") && (
            <p
              className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800 sm:col-span-2"
              role="alert"
            >
              {message}
            </p>
          )}
          {isBusy && (
            <p className="flex items-center gap-2 text-sm text-slate-600 sm:col-span-2" role="status">
              <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
              {state === "uploading"
                ? "Saving lab result…"
                : "Recalculating village projection…"}
            </p>
          )}
          <button
            className="inline-flex min-h-[52px] items-center justify-center gap-2 rounded-xl bg-emerald-900 px-4 text-sm font-bold text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50 sm:col-span-2"
            disabled={isMockMode || !isOnline || isBusy || unionIds.length === 0}
            type="submit"
          >
            {isBusy && <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />}
            {state === "uploading"
              ? "Saving result…"
              : state === "recalibrating"
                ? "Recalibrating…"
                : "Save assay & recalculate"}
          </button>
        </form>
      )}
    </section>
  );
}
