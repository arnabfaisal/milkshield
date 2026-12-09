"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TrajectoryPoint } from "@/lib/kinetics/localKinetics";
import type { InterventionType } from "@/types/api";

interface Afm1TrajectoryChartProps {
  trajectory: TrajectoryPoint[];
  intervention: InterventionType;
  reductionPct: number;
  onSelectIntervention: (mode: InterventionType) => void;
  disabled?: boolean;
}

const INTERVENTIONS: {
  id: InterventionType;
  label: string;
  badge: string;
}[] = [
  { id: "none", label: "কিছু না করলে", badge: "এখন যেমন" },
  { id: "sundry", label: "২ দিন রোদে শুকালে", badge: "−৩৫%" },
  { id: "pics", label: "বায়ুরোধী বস্তায় রাখলে", badge: "−৫৫%" },
];

export function Afm1TrajectoryChart({
  trajectory,
  intervention,
  reductionPct,
  onSelectIntervention,
  disabled = false,
}: Afm1TrajectoryChartProps) {
  return (
    <div className="bg-white rounded-lg border border-slate-200 p-4 sm:p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-bengali text-xl font-bold text-ink">
            দুধে বিষের আন্দাজ — আগামী ৭ দিন
          </h3>
          <p className="font-bengali text-base text-slate-600">
            নিচের যেকোনো একটি চাপুন — দেখুন বিপদ কতটা কমে
          </p>
        </div>
        {reductionPct > 0 && (
          <span className="px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 font-mono text-xs font-bold tabular-nums">
            {reductionPct}% কম
          </span>
        )}
      </div>

      {/* What-If Storage Toggles (>=52px touch target) */}
      <div
        className="grid grid-cols-1 sm:grid-cols-3 gap-2"
        role="group"
        aria-label="What-If Salvage Intervention Toggles"
      >
        {INTERVENTIONS.map((item) => {
          const active = intervention === item.id;
          return (
            <button
              key={item.id}
              type="button"
              disabled={disabled}
              onClick={() => onSelectIntervention(item.id)}
              aria-pressed={active}
              className={`min-h-[52px] px-3 py-2 rounded-xl border text-left transition-all flex items-center justify-between gap-2 ${
                active
                  ? "bg-emerald-700 border-emerald-700 text-white shadow-sm"
                  : "bg-slate-50 border-slate-200 text-slate-800 hover:bg-slate-100"
              } disabled:opacity-50`}
            >
              <span className="font-bengali text-base font-bold leading-tight">{item.label}</span>
              <span
                className={`font-mono text-[11px] font-bold px-1.5 py-0.5 rounded ${
                  active
                    ? "bg-emerald-900/50 text-emerald-100"
                    : "bg-white text-slate-600 border border-slate-200"
                }`}
              >
                {item.badge}
              </span>
            </button>
          );
        })}
      </div>

      {/* Recharts 7-day curve */}
      <div className="h-52 w-full">
        {trajectory.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart
              data={trajectory}
              margin={{ top: 10, right: 12, left: -12, bottom: 0 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#E2DACB" />
              <XAxis
                dataKey="day"
                tick={{ fontSize: 11, fill: "#7C7363" }}
                axisLine={{ stroke: "#CEC3AF" }}
              />
              <YAxis
                tick={{ fontSize: 11, fill: "#7C7363" }}
                axisLine={{ stroke: "#CEC3AF" }}
              />
              <Tooltip
                contentStyle={{
                  borderRadius: "12px",
                  borderColor: "#E2DACB",
                  fontSize: "12px",
                }}
              />
              <ReferenceLine
                y={50}
                stroke="#B4452A"
                strokeDasharray="4 4"
                label={{
                  value: "নিরাপদ সীমা (৫০)",
                  position: "insideTopRight",
                  fill: "#B4452A",
                  fontSize: 10,
                }}
              />
              {intervention !== "none" && (
                <Line
                  type="monotone"
                  dataKey="baselineAfm1"
                  name="কিছু না করলে"
                  stroke="#A69C88"
                  strokeWidth={2}
                  strokeDasharray="4 4"
                  dot={false}
                />
              )}
              <Line
                type="monotone"
                dataKey="projectedAfm1"
                name="দুধে বিষের আন্দাজ (ng/L)"
                stroke="#3A6342"
                strokeWidth={3}
                dot={{ r: 3.5, fill: "#3A6342" }}
                activeDot={{ r: 5 }}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-full flex items-center justify-center rounded-xl bg-slate-50 border border-dashed border-slate-200 text-xs text-slate-500">
            <span className="font-bengali text-base">আগে উপরের ধাপগুলো শেষ করুন — তারপর এখানে হিসাব দেখাবে</span>
          </div>
        )}
      </div>

      <p className="text-[11px] text-slate-500">
        <span className="font-bengali text-sm">
          লাল দাগের উপরে গেলে দুধ নিরাপদ নয়। এটি আন্দাজ — নিশ্চিত হতে স্ট্রিপ টেস্ট করান।
        </span>
      </p>
    </div>
  );
}
