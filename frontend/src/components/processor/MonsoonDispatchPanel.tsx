"use client";

import { FormEvent, useState } from "react";
import { CheckCircle2, LoaderCircle, Send, WifiOff } from "lucide-react";
import { MOCK_ADVISORY_REGISTRY } from "@/lib/api/mockAdapter";
import { apiClient } from "@/lib/api/client";
import { dispatchMonsoonAlerts } from "@/lib/api/dashboard";
import { ApiRequestError } from "@/lib/api/http";
import { useNetworkStatus } from "@/lib/useNetworkStatus";
import type {
  AlertDispatchResponse,
  ScriptId,
} from "@/types/api";

type DispatchState = "idle" | "loading" | "offline" | "error" | "success";
type DispatchScriptId = Extract<ScriptId, "MS_RED_01" | "MS_AMBER_01">;

interface MonsoonDispatchPanelProps {
  unionIds: string[];
  selectedUnionIds: string[];
  onToggleUnion: (unionId: string) => void;
  onClearSelection: () => void;
}

export default function MonsoonDispatchPanel({
  unionIds,
  selectedUnionIds,
  onToggleUnion,
  onClearSelection,
}: MonsoonDispatchPanelProps) {
  const isOnline = useNetworkStatus();
  const [scriptId, setScriptId] = useState<DispatchScriptId>("MS_AMBER_01");
  const [state, setState] = useState<DispatchState>("idle");
  const [result, setResult] = useState<AlertDispatchResponse | null>(null);
  const [message, setMessage] = useState("");

  const fixedScript = MOCK_ADVISORY_REGISTRY.scripts[scriptId];

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setResult(null);
    if (selectedUnionIds.length === 0) {
      setState("error");
      setMessage("Select at least one village before dispatch.");
      return;
    }
    if (!isOnline) {
      setState("offline");
      setMessage("Alert dispatch requires a live connection.");
      return;
    }

    setState("loading");
    try {
      const response = await dispatchMonsoonAlerts({
        union_ids: selectedUnionIds,
        script_id: scriptId,
      });
      setResult(response);
      setState("success");
      setMessage(
        `Dispatch recorded for ${response.dispatches.length} village(s).`
      );
      onClearSelection();
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        window.location.assign("/login");
        return;
      }
      setState(navigator.onLine ? "error" : "offline");
      setMessage(
        error instanceof Error
          ? error.message
          : "The alert could not be dispatched."
      );
    }
  }

  const isMockMode = apiClient.isMockMode();

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
            Human-reviewed · deterministic Bangla
          </p>
          <h2 className="mt-1 text-base font-extrabold text-slate-900">
            Monsoon warning dispatch
          </h2>
        </div>
        <Send aria-hidden="true" className="mt-1 h-5 w-5 text-emerald-800" />
      </div>

      {isMockMode && (
        <p
          role="status"
          className="mb-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs leading-relaxed text-amber-900"
        >
          Demo data is read-only. Live dispatch is disabled while mock mode is enabled.
        </p>
      )}
      {!isOnline && (
        <p
          role="status"
          className="mb-4 flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-semibold text-amber-900"
        >
          <WifiOff aria-hidden="true" className="h-4 w-4" />
          Offline — dispatch is paused.
        </p>
      )}

      <form className="space-y-4" onSubmit={handleSubmit}>
        <fieldset className="space-y-2">
          <legend className="text-xs font-bold text-slate-700">
            Choose the approved warning script
          </legend>
          {(["MS_AMBER_01", "MS_RED_01"] as const).map((id) => {
            const script = MOCK_ADVISORY_REGISTRY.scripts[id];
            return (
              <label
                className={`flex min-h-[52px] cursor-pointer items-start gap-3 rounded-xl border p-3 ${
                  scriptId === id
                    ? "border-emerald-700 bg-emerald-50"
                    : "border-slate-200"
                }`}
                key={id}
              >
                <input
                  checked={scriptId === id}
                  disabled={isMockMode || state === "loading"}
                  name="scriptId"
                  onChange={() => setScriptId(id)}
                  type="radio"
                  value={id}
                />
                <span>
                  <span className="block text-xs font-bold text-slate-900">
                    {script.badge_label} · {id}
                  </span>
                  <span className="mt-1 block font-[var(--font-bengali)] text-sm leading-relaxed text-slate-800">
                    {script.bangla_text}
                  </span>
                </span>
              </label>
            );
          })}
        </fieldset>

        <fieldset className="space-y-2">
          <legend className="text-xs font-bold text-slate-700">
            Recipient villages ({selectedUnionIds.length} selected)
          </legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {unionIds.map((id) => (
              <label
                className="flex min-h-[52px] items-center gap-2 rounded-lg border border-slate-200 px-3 text-sm text-slate-700"
                key={id}
              >
                <input
                  checked={selectedUnionIds.includes(id)}
                  disabled={isMockMode || state === "loading"}
                  onChange={() => onToggleUnion(id)}
                  type="checkbox"
                />
                {id}
              </label>
            ))}
          </div>
        </fieldset>

        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
            Fixed script preview
          </p>
          <p className="mt-1 font-[var(--font-bengali)] text-sm leading-relaxed text-slate-900">
            {fixedScript.bangla_text}
          </p>
          <p className="mt-1 text-xs leading-relaxed text-slate-600">
            {fixedScript.english_text}
          </p>
        </div>

        {state === "error" || state === "offline" ? (
          <p
            className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800"
            role="alert"
          >
            {message}
          </p>
        ) : null}
        {state === "success" && result !== null && (
          <p
            className="flex items-start gap-2 rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-950"
            role="status"
          >
            <CheckCircle2 aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
            {message} {result.total_recipients.toLocaleString()} recipients.
          </p>
        )}
        {state === "loading" && (
          <p className="flex items-center gap-2 text-sm text-slate-600" role="status">
            <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
            Submitting approved script IDs…
          </p>
        )}

        <button
          className="inline-flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-emerald-900 px-4 text-sm font-bold text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50"
          disabled={
            isMockMode ||
            !isOnline ||
            state === "loading" ||
            selectedUnionIds.length === 0
          }
          type="submit"
        >
          {state === "loading" && (
            <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
          )}
          Dispatch fixed Bangla warning
        </button>
      </form>
    </section>
  );
}
