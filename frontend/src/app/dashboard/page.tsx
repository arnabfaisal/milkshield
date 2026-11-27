import { mockApiAdapter } from "@/lib/api/mockAdapter";

export default async function ProcessorDashboardScaffoldPage() {
  // TODO(phase-2): Replace scaffold shell with JWT-gated Leaflet GeoJSON map, Recharts, and ELISA recalibration drawer.
  const overview = await mockApiAdapter.getDashboardOverview();

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-2xl border border-slate-200 p-5">
        <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">
          Surface B • Processor Command Dashboard (Phase 1 Scaffold)
        </p>
        <h1 className="text-lg font-extrabold text-slate-900 mt-1">
          Bangladesh Dairy Belt — Village-Level Aggregation Only
        </h1>
        <p className="text-xs text-slate-600 mt-1">
          Active hubs: {overview.kpis.active_villages} • High-risk flagged:{" "}
          {overview.kpis.high_risk_hubs} • Peak projected AFM1:{" "}
          <span className="font-mono font-bold tabular-nums">
            {overview.kpis.peak_projected_afm1_ng_l} ng/L
          </span>
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase text-[10px]">
            <tr>
              <th className="px-4 py-3">Union / Hub</th>
              <th className="px-4 py-3">Tier</th>
              <th className="px-4 py-3">Projected AFM1</th>
              <th className="px-4 py-3">Recommended Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {overview.villages.map((v) => (
              <tr key={v.union_id}>
                <td className="px-4 py-3 font-semibold text-slate-900">
                  {v.name_en} ({v.district})
                </td>
                <td className="px-4 py-3 font-mono font-bold">{v.risk_tier}</td>
                <td className="px-4 py-3 font-mono tabular-nums">
                  {v.projected_afm1_ng_l} ng/L
                </td>
                <td className="px-4 py-3 text-slate-600">{v.recommended_action}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
