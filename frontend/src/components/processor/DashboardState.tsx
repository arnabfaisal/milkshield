"use client";

import { AlertCircle, LoaderCircle, WifiOff } from "lucide-react";

interface DashboardStateProps {
  state: "loading" | "empty" | "offline" | "error";
  title: string;
  detail: string;
  onRetry?: () => void;
}

export default function DashboardState({
  state,
  title,
  detail,
  onRetry,
}: DashboardStateProps) {
  const Icon =
    state === "loading"
      ? LoaderCircle
      : state === "offline"
        ? WifiOff
        : AlertCircle;

  return (
    <div
      aria-live="polite"
      className={`rounded-2xl border p-6 ${
        state === "offline"
          ? "border-amber-300 bg-amber-50 text-amber-950"
          : state === "error"
            ? "border-red-200 bg-red-50 text-red-900"
            : "border-slate-200 bg-white text-slate-800"
      }`}
      role={state === "error" ? "alert" : "status"}
    >
      <Icon
        aria-hidden="true"
        className={`h-5 w-5 ${state === "loading" ? "animate-spin" : ""}`}
      />
      <h2 className="mt-3 text-base font-extrabold">{title}</h2>
      <p className="mt-1 text-sm leading-relaxed">{detail}</p>
      {onRetry && (
        <button
          className="mt-4 inline-flex min-h-[52px] items-center rounded-xl border border-current bg-white px-4 text-sm font-bold"
          onClick={onRetry}
          type="button"
        >
          Retry fetch
        </button>
      )}
    </div>
  );
}
