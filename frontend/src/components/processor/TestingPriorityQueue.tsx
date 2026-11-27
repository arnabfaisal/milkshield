import { FlaskConical } from "lucide-react";
import type { VillageRiskSummary } from "@/types/api";

interface TestingPriorityQueueProps {
  villages: VillageRiskSummary[];
  onSelectUnion: (unionId: string) => void;
  selectedAlertUnions: string[];
  onToggleAlertUnion: (unionId: string) => void;
}

const TIER_STYLES = {
  RED: "bg-red-700 text-white",
  AMBER: "bg-amber-600 text-white",
  GREEN: "bg-emerald-700 text-white",
  ABSTAIN: "bg-violet-700 text-white",
} as const;

export default function TestingPriorityQueue({
  villages,
  onSelectUnion,
  selectedAlertUnions,
  onToggleAlertUnion,
}: TestingPriorityQueueProps) {
  const rankedVillages = [...villages].sort(
    (left, right) => right.projected_afm1_ng_l - left.projected_afm1_ng_l
  );

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-200 p-4 sm:p-5">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
            Village-level · privacy protected
          </p>
          <h2 className="mt-1 text-base font-extrabold text-slate-900">
            Ranked testing priority
          </h2>
        </div>
        <span className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 font-mono text-xs font-bold text-red-800">
          EU reference · 50 ng/L
        </span>
      </div>

      {rankedVillages.length === 0 ? (
        <p className="p-6 text-sm text-slate-500">
          No village risk summaries are available for this account.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-slate-50 text-[10px] uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">Rank</th>
                <th className="px-4 py-3">Union / village</th>
                <th className="px-4 py-3">Tier</th>
                <th className="px-4 py-3">Projected AFM1</th>
                <th className="px-4 py-3">Testing priority</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rankedVillages.map((village, index) => {
                const checked = selectedAlertUnions.includes(village.union_id);
                return (
                  <tr className="align-top" key={village.union_id}>
                    <td className="px-4 py-4 font-mono text-slate-500">
                      {String(index + 1).padStart(2, "0")}
                    </td>
                    <td className="px-4 py-4">
                      <p className="font-bold text-slate-900">{village.name_en}</p>
                      <p className="mt-0.5 text-xs text-slate-500">{village.district}</p>
                    </td>
                    <td className="px-4 py-4">
                      <span
                        className={`inline-flex rounded-lg px-2.5 py-1 font-mono text-[10px] font-bold ${TIER_STYLES[village.risk_tier]}`}
                      >
                        {village.risk_tier}
                      </span>
                    </td>
                    <td className="px-4 py-4 font-mono font-bold tabular-nums text-slate-900">
                      {village.projected_afm1_ng_l.toFixed(1)} ng/L
                    </td>
                    <td className="max-w-64 px-4 py-4 text-xs leading-relaxed text-slate-600">
                      {village.recommended_action}
                    </td>
                    <td className="space-y-2 px-4 py-3">
                      <button
                        className="inline-flex min-h-[52px] items-center gap-1.5 rounded-lg border border-slate-300 px-2.5 text-xs font-bold text-slate-800 hover:bg-slate-50"
                        onClick={() => onSelectUnion(village.union_id)}
                        type="button"
                      >
                        <FlaskConical aria-hidden="true" className="h-3.5 w-3.5" />
                        Log lab
                      </button>
                      <label className="flex min-h-[52px] cursor-pointer items-center gap-2 whitespace-nowrap text-xs text-slate-600">
                        <input
                          checked={checked}
                          onChange={() => onToggleAlertUnion(village.union_id)}
                          type="checkbox"
                        />
                        Alert list
                      </label>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="border-t border-slate-100 px-4 py-3 text-[11px] leading-relaxed text-slate-500">
        Aggregate village risk ranking only; confirm projections with strip or accredited lab testing.
      </p>
    </section>
  );
}
