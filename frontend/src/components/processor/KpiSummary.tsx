import { Activity, MapPinned, ShieldAlert, TrendingUp } from "lucide-react";
import CountUp from "@/components/effects/CountUp";
import type { DashboardKpis } from "@/types/api";

interface KpiSummaryProps {
  kpis: DashboardKpis;
}

const KPI_ITEMS = [
  {
    key: "active_villages",
    label: "Active villages",
    icon: MapPinned,
    format: (value: number) => Math.round(value).toLocaleString(),
  },
  {
    key: "high_risk_hubs",
    label: "High-risk flagged",
    icon: ShieldAlert,
    format: (value: number) => Math.round(value).toLocaleString(),
  },
  {
    key: "peak_projected_afm1_ng_l",
    label: "Peak projection",
    icon: Activity,
    format: (value: number) => `${value.toFixed(1)} ng/L`,
  },
  {
    key: "testing_efficiency_multiplier",
    label: "Testing efficiency",
    icon: TrendingUp,
    format: (value: number) => `${value.toFixed(1)}×`,
  },
] as const;

export default function KpiSummary({ kpis }: KpiSummaryProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {KPI_ITEMS.map((item) => {
        const Icon = item.icon;
        const value = kpis[item.key];
        return (
          <section
            className="ms-lift rounded-lg border border-slate-200 border-t-4 border-t-amber-400 bg-white p-4"
            key={item.key}
          >
            <div className="flex items-center justify-between gap-3">
              <p className="text-xs font-semibold text-slate-500">{item.label}</p>
              <Icon aria-hidden="true" className="h-4 w-4 text-emerald-800" />
            </div>
            <p className="mt-3 font-mono text-2xl font-bold tabular-nums text-slate-900">
              <CountUp value={value} format={item.format} />
            </p>
          </section>
        );
      })}
    </div>
  );
}
