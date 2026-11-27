import Link from "next/link";

export default function LoginScaffoldPage() {
  // TODO(phase-2): Wire POST /api/v1/auth/login JWT RBAC session storage.
  return (
    <div className="max-w-md mx-auto bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
      <div>
        <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">
          MilkShield Operator Access
        </p>
        <h1 className="text-lg font-extrabold text-slate-900 mt-1">
          Processor &amp; Feed Mill Sign-In
        </h1>
        <p className="text-xs text-slate-600 mt-1">
          RBAC roles: processor, cooperative, feed_mill, admin.
        </p>
      </div>
      <div className="pt-2 border-t border-slate-100">
        <Link
          href="/farmer"
          className="inline-flex w-full items-center justify-center rounded-xl bg-emerald-900 px-4 py-3 text-xs font-bold text-white"
        >
          Open Farmer PWA (Zero-Login Field Mode)
        </Link>
      </div>
    </div>
  );
}
