import { mockApiAdapter } from "@/lib/api/mockAdapter";

export default async function VerifyLotByIdPage({
  params,
}: {
  params: Promise<{ lotId: string }>;
}) {
  const { lotId } = await params;
  const passport = await mockApiAdapter.verifyLotPassport(lotId);

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-2">
      <p className="text-xs font-mono text-slate-500">QR Verification Lookup</p>
      <h1 className="text-lg font-extrabold text-slate-900">Lot #{passport.lot_id}</h1>
      <p className="font-mono text-xs font-bold text-emerald-800">
        Status: {passport.status}
      </p>
    </div>
  );
}
