"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { LoaderCircle, RefreshCw, WifiOff } from "lucide-react";
import DashboardState from "@/components/processor/DashboardState";
import KpiSummary from "@/components/processor/KpiSummary";
import LabCalibrationForm from "@/components/processor/LabCalibrationForm";
import MonsoonDispatchPanel from "@/components/processor/MonsoonDispatchPanel";
import RiskAnalyticsCharts from "@/components/processor/RiskAnalyticsCharts";
import TestingPriorityQueue from "@/components/processor/TestingPriorityQueue";
import { getDashboardOverview } from "@/lib/api/dashboard";
import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/http";
import { useNetworkStatus } from "@/lib/useNetworkStatus";
import type {
  DashboardOverviewResponse,
  VillageRiskSummary,
} from "@/types/api";

const DairyBeltMap = dynamic(
  () => import("@/components/processor/DairyBeltMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[22rem] animate-pulse items-center justify-center rounded-xl bg-slate-100 text-sm text-slate-500">
        Loading interactive map…
      </div>
    ),
  }
);

type DashboardLoadState = "loading" | "empty" | "offline" | "error" | "success";

export default function ProcessorDashboard() {
  const isOnline = useNetworkStatus();
  const [overview, setOverview] = useState<DashboardOverviewResponse | null>(
    null
  );
  const [loadState, setLoadState] = useState<DashboardLoadState>("loading");
  const [errorMessage, setErrorMessage] = useState("");
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [selectedLabUnion, setSelectedLabUnion] = useState("");
  const [selectedAlertUnions, setSelectedAlertUnions] = useState<string[]>([]);

  const unionIds = useMemo(
    () => overview?.villages.map((village) => village.union_id) ?? [],
    [overview]
  );

  const loadOverview = useCallback(
    async (backgroundRefresh = false) => {
      if (!isOnline && !apiClient.isMockMode()) {
        setLoadState("offline");
        setErrorMessage("Reconnect to load live village risk summaries.");
        return;
      }
      if (backgroundRefresh) {
        setIsRefreshing(true);
      } else {
        setLoadState("loading");
      }
      setErrorMessage("");
      try {
        const result = await getDashboardOverview();
        setOverview(result);
        setLoadState(result.villages.length === 0 ? "empty" : "success");
      } catch (error) {
        if (error instanceof ApiRequestError && error.status === 401) {
          window.location.assign("/login");
          return;
        }
        if (!navigator.onLine) {
          setLoadState("offline");
          setErrorMessage("Offline — live dashboard data is unavailable.");
        } else {
          setLoadState("error");
          setErrorMessage(
            error instanceof Error
              ? error.message
              : "Dashboard data could not be loaded."
          );
        }
      } finally {
        setIsRefreshing(false);
      }
    },
    [isOnline]
  );

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  function applyRecalibratedSummary(summary: VillageRiskSummary) {
    setOverview((current) => {
      if (current === null) return current;
      const villages = current.villages
        .map((village) =>
          village.union_id === summary.union_id ? summary : village
        )
        .sort(
          (left, right) =>
            right.projected_afm1_ng_l - left.projected_afm1_ng_l
        );
      return { ...current, villages };
    });
    void loadOverview(true);
  }

  function toggleAlertUnion(unionId: string) {
    setSelectedAlertUnions((current) =>
      current.includes(unionId)
        ? current.filter((value) => value !== unionId)
        : [...current, unionId]
    );
  }

  function selectLabUnion(unionId: string) {
    setSelectedLabUnion(unionId);
    document.getElementById("lab-calibration")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }

  if (overview === null && loadState !== "loading") {
    const state =
      loadState === "success" ? "empty" : loadState;
    return (
      <div className="space-y-4">
        <PageHeading />
        <DashboardState
          detail={
            state === "empty"
              ? "No dairy hub scans have been recorded for this operator scope."
              : errorMessage
          }
          onRetry={isOnline ? () => void loadOverview() : undefined}
          state={state}
          title={
            loadState === "offline"
              ? "Offline dashboard"
              : loadState === "empty"
                ? "No village data"
                : "Dashboard unavailable"
          }
        />
        {loadState === "empty" && (
          <Link className="inline-flex min-h-[52px] items-center text-sm font-bold text-emerald-800 underline" href="/farmer">
            Open the farmer scan workflow
          </Link>
        )}
      </div>
    );
  }

  if (overview === null) {
    return (
      <div className="space-y-4">
        <PageHeading />
        <DashboardState
          detail="Fetching the tenant-scoped village overview."
          state="loading"
          title="Loading processor dashboard"
        />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeading />

      {apiClient.isMockMode() && (
        <p
          role="status"
          className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950"
        >
          Demo snapshot · read-only fixture data. Lab uploads and dispatch are disabled.
        </p>
      )}
      {loadState === "success" && (
        <p
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-950"
        >
          Overview loaded · generated{" "}
          {new Date(overview.generated_at_utc).toLocaleString()}
        </p>
      )}
      {!isOnline && (
        <p
          role="status"
          className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-950"
        >
          <WifiOff aria-hidden="true" className="h-4 w-4" />
          Offline · showing the last loaded overview and bundled local map. Writes are paused.
        </p>
      )}
      {loadState === "error" && (
        <DashboardState
          detail={errorMessage}
          onRetry={() => void loadOverview(true)}
          state="error"
          title="Could not refresh dashboard data"
        />
      )}
      {overview.villages.length === 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-5">
          <DashboardState
            detail="No dairy hub scans have been recorded for this operator scope."
            state="empty"
            title="No village risk records yet"
          />
          <Link className="mt-4 inline-flex text-sm font-bold text-emerald-800 underline" href="/farmer">
            Open the farmer scan workflow
          </Link>
        </div>
      )}

      <KpiSummary kpis={overview.kpis} />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-5">
          <div className="mb-3 flex items-start justify-between gap-3">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
                Dairy belt · aggregated centroids
              </p>
              <h2 className="mt-1 text-base font-extrabold text-slate-900">
                Village risk map
              </h2>
            </div>
            <span className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[10px] font-bold text-slate-600">
              No smallholder points
            </span>
          </div>
          <DairyBeltMap villages={overview.villages} />
        </section>
        <RiskAnalyticsCharts villages={overview.villages} />
      </div>

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
            Processor command
          </p>
          <h2 className="mt-1 text-lg font-extrabold text-slate-900">
            Village testing &amp; interventions
          </h2>
        </div>
        <div className="flex items-center gap-3 text-xs text-slate-500">
          {isRefreshing && (
            <span className="inline-flex items-center gap-1.5" role="status">
              <LoaderCircle aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
              Refreshing
            </span>
          )}
          <span>
            Snapshot{" "}
            {new Date(overview.generated_at_utc).toLocaleString(undefined, {
              dateStyle: "medium",
              timeStyle: "short",
            })}
          </span>
          <button
            aria-label="Refresh dashboard data"
            className="inline-flex min-h-[52px] items-center gap-1.5 rounded-lg border border-slate-300 px-3 font-bold text-slate-700 disabled:opacity-50"
            disabled={!isOnline || isRefreshing}
            onClick={() => void loadOverview(true)}
            type="button"
          >
            <RefreshCw aria-hidden="true" className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      <TestingPriorityQueue
        onSelectUnion={selectLabUnion}
        onToggleAlertUnion={toggleAlertUnion}
        selectedAlertUnions={selectedAlertUnions}
        villages={overview.villages}
      />

      <div className="grid gap-4 xl:grid-cols-2">
        <div id="lab-calibration">
          <LabCalibrationForm
            initialUnionId={selectedLabUnion || unionIds[0] || ""}
            onRecalibrated={applyRecalibratedSummary}
            unionIds={unionIds}
          />
        </div>
        <MonsoonDispatchPanel
          onClearSelection={() => setSelectedAlertUnions([])}
          onToggleUnion={toggleAlertUnion}
          selectedUnionIds={selectedAlertUnions}
          unionIds={unionIds}
        />
      </div>
    </div>
  );
}

function PageHeading() {
  return (
    <header className="ms-hero-bg flex flex-wrap items-center justify-between gap-4 rounded-xl border border-emerald-100 p-5 sm:p-6">
      <div>
        <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
          Surface B · processor &amp; feed mill
        </p>
        <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
          Bangladesh dairy belt
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Village-level risk ranking · prioritize strip and accredited lab testing
        </p>
      </div>
      <div className="flex items-center gap-2 text-[11px] font-bold">
        {[
          ["bg-red-500", "RED"],
          ["bg-amber-500", "AMBER"],
          ["bg-emerald-500", "GREEN"],
        ].map(([color, label]) => (
          <span key={label} className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-slate-700">
            <span className={`h-2.5 w-2.5 rounded-full ${color}`} aria-hidden="true" />
            {label}
          </span>
        ))}
      </div>
    </header>
  );
}
