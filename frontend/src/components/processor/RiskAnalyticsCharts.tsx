"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { VillageRiskSummary } from "@/types/api";

interface RiskAnalyticsChartsProps {
  villages: VillageRiskSummary[];
}

const TIER_COLORS = {
  RED: "#B4452A",
  AMBER: "#C98A1B",
  GREEN: "#3A6342",
  ABSTAIN: "#6B5B8A",
} as const;

export default function RiskAnalyticsCharts({
  villages,
}: RiskAnalyticsChartsProps) {
  const rankedVillages = [...villages].sort(
    (left, right) => right.projected_afm1_ng_l - left.projected_afm1_ng_l
  );
  const riskTierCounts = (["RED", "AMBER", "GREEN", "ABSTAIN"] as const)
    .map((tier) => ({
      name: tier,
      value: villages.filter((village) => village.risk_tier === tier).length,
      color: TIER_COLORS[tier],
    }))
    .filter((tier) => tier.value > 0);

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1.7fr)_minmax(15rem,0.8fr)]">
      <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-5">
        <div className="mb-3">
          <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
            Current union snapshot
          </p>
          <h2 className="mt-1 text-base font-extrabold text-slate-900">
            Projected AFM1 &amp; exceedance
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Village comparison, not a historical time series · reference at 50 ng/L
          </p>
        </div>
        {rankedVillages.length === 0 ? (
          <div className="flex h-[18rem] items-center justify-center rounded-xl bg-slate-50 text-sm text-slate-500">
            No village projections to chart yet.
          </div>
        ) : (
          <div className="h-[18rem] w-full" role="img" aria-label="Village AFM1 projection chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={rankedVillages}
                margin={{ top: 16, right: 12, bottom: 4, left: -12 }}
              >
                <CartesianGrid stroke="#E2DACB" strokeDasharray="3 3" vertical={false} />
                <XAxis
                  axisLine={false}
                  dataKey="name_en"
                  interval={0}
                  tick={{ fill: "#5E574B", fontSize: 10 }}
                  tickFormatter={(name: string) => name.replace(/ District$/, "")}
                  angle={-35}
                  textAnchor="end"
                  height={52}
                  tickLine={false}
                  tickMargin={4}
                />
                <YAxis
                  axisLine={false}
                  tick={{ fill: "#7C7363", fontSize: 10 }}
                  tickLine={false}
                  unit=" "
                />
                <Tooltip
                  formatter={(value) => [`${Number(value).toFixed(1)} ng/L`, "Projected AFM1"]}
                  labelFormatter={(label) => `Village: ${label}`}
                />
                <ReferenceLine
                  y={50}
                  label={{ value: "50 ng/L", fill: "#B4452A", fontSize: 10 }}
                  stroke="#B4452A"
                  strokeDasharray="5 4"
                />
                <Bar
                  dataKey="projected_afm1_ng_l"
                  maxBarSize={44}
                  name="Projected AFM1"
                  radius={[5, 5, 0, 0]}
                >
                  {rankedVillages.map((village) => (
                    <Cell
                      fill={TIER_COLORS[village.risk_tier]}
                      key={village.union_id}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
        <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
          Risk ranking only, not a lab measurement. Confirm concerns with an accredited lab test.
        </p>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-5">
        <div className="mb-3">
          <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
            Village distribution
          </p>
          <h2 className="mt-1 text-base font-extrabold text-slate-900">
            Current risk tiers
          </h2>
        </div>
        {riskTierCounts.length === 0 ? (
          <div className="flex h-[18rem] items-center justify-center rounded-xl bg-slate-50 text-sm text-slate-500">
            No risk tiers to summarize.
          </div>
        ) : (
          <>
            <div className="h-[15rem] w-full" role="img" aria-label="Current village risk tier distribution">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={riskTierCounts}
                    dataKey="value"
                    innerRadius={54}
                    nameKey="name"
                    outerRadius={88}
                    paddingAngle={3}
                  >
                    {riskTierCounts.map((tier) => (
                      <Cell fill={tier.color} key={tier.name} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="flex flex-wrap gap-x-4 gap-y-2 text-xs">
              {riskTierCounts.map((tier) => (
                <li className="flex items-center gap-1.5" key={tier.name}>
                  <span
                    aria-hidden="true"
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: tier.color }}
                  />
                  <span className="font-semibold text-slate-700">
                    {tier.name}
                  </span>
                  <span className="font-mono tabular-nums text-slate-500">
                    {tier.value}
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </div>
  );
}
