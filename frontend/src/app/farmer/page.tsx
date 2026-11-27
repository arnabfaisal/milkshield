import { MOCK_ADVISORY_REGISTRY } from "@/lib/api/mockAdapter";
import { runMockVisionPreset } from "@/lib/vision/mockVisionAdapter";

export default function FarmerPwaScaffoldPage() {
  // TODO(phase-2): Replace scaffold shell with live ONNX Runtime Web, Dexie offline queue, and Recharts 7d curve.
  const preset = runMockVisionPreset("sirajganj");
  const advisory = MOCK_ADVISORY_REGISTRY.scripts.MS_RED_01;

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-2xl border border-slate-200 p-5">
        <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">
          Surface A • Farmer Mobile PWA (Phase 1 Scaffold)
        </p>
        <h1 className="text-lg font-extrabold text-slate-900 mt-1">
          Snap, Sense, Speak — Zero-Login Field Mode
        </h1>
        <p className="text-xs text-slate-600 mt-1">
          ONNX INT8 model ({preset.modelVersion}) and deterministic Bangla audio clips are staged for offline execution.
        </p>
      </div>

      <div className="bg-red-50 rounded-2xl border-2 border-red-300 p-5 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="px-2.5 py-1 rounded-lg bg-red-600 text-white text-xs font-bold">
            {advisory.badge_label}
          </span>
          <span className="font-mono text-xs font-bold text-red-700 tabular-nums">
            Sample Damage: {preset.damagedKernelPct}%
          </span>
        </div>
        <p className="font-bengali text-sm font-semibold text-slate-900 leading-relaxed">
          {advisory.bangla_text}
        </p>
        <p className="text-xs text-slate-700">{advisory.english_text}</p>
        <p className="text-[11px] text-slate-500 pt-1 border-t border-red-200">
          {advisory.disclaimer_text}
        </p>
      </div>
    </div>
  );
}
