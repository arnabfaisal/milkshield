import { mockApiAdapter } from "@/lib/api/mockAdapter";

export default async function VerifyScaffoldPage() {
  // TODO(phase-2): Wire live-camera getUserMedia attestation and interactive red-team audit controls.
  const passport = await mockApiAdapter.verifyLotPassport("MS-BD-2026-8841");

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">
              Surface C • Commercial Trust Layer (Phase 1 Scaffold)
            </p>
            <h1 className="text-lg font-extrabold text-slate-900 mt-1">
              Lot #{passport.lot_id}
            </h1>
          </div>
          <span className="px-3 py-1 rounded-lg bg-emerald-700 text-white font-mono text-xs font-bold">
            {passport.status} Ed25519
          </span>
        </div>
        <div className="rounded-xl bg-slate-900 text-slate-100 p-4 font-mono text-xs space-y-1.5">
          <p>pHash (64-bit): {passport.phash_hex}</p>
          <p className="break-all">Ed25519 Sig: {passport.ed25519_signature_b64}</p>
          <p className="break-all">Ledger Digest: sha256:{passport.ledger_digest_sha256}</p>
        </div>
      </div>
    </div>
  );
}
