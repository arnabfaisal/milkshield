"use client";

import { useEffect, useState } from "react";
import { Download, Printer, QrCode } from "lucide-react";
import {
  buildPassportVerifyUrl,
  isDeviceLocalOrigin,
  passportQrPngDataUrl,
  passportQrSvg,
} from "@/lib/verification/passportQr";

interface PassportQrCodeProps {
  lotId: string;
}

export default function PassportQrCode({ lotId }: PassportQrCodeProps) {
  const [verifyUrl, setVerifyUrl] = useState("");
  const [svg, setSvg] = useState("");
  const [pngUrl, setPngUrl] = useState("");
  const [failed, setFailed] = useState(false);
  const [localOnly, setLocalOnly] = useState(false);

  useEffect(() => {
    let active = true;
    const origin = window.location.origin;
    const url = buildPassportVerifyUrl(origin, lotId);
    setVerifyUrl(url);
    setLocalOnly(isDeviceLocalOrigin(origin));
    Promise.all([passportQrSvg(url), passportQrPngDataUrl(url)])
      .then(([svgMarkup, png]) => {
        if (!active) return;
        setSvg(svgMarkup);
        setPngUrl(png);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, [lotId]);

  function printLabel() {
    if (!pngUrl) return;
    const label = window.open("", "_blank", "width=480,height=640");
    if (!label) return;
    const doc = label.document;
    doc.title = `MilkShield passport ${lotId}`;
    const wrap = doc.createElement("div");
    wrap.style.cssText = "font-family:sans-serif;text-align:center;padding:24px";
    const heading = doc.createElement("h2");
    heading.textContent = "MilkShield lot passport";
    const lot = doc.createElement("p");
    lot.textContent = `Lot ${lotId}`;
    lot.style.cssText = "font-family:monospace;font-size:18px;font-weight:bold";
    const img = doc.createElement("img");
    img.src = pngUrl;
    img.alt = `QR code for lot ${lotId}`;
    img.style.cssText = "width:320px;height:320px";
    const hint = doc.createElement("p");
    hint.textContent = "Scan to check the signed passport. Not a laboratory toxin measurement.";
    hint.style.cssText = "font-size:12px;color:#444";
    wrap.append(heading, lot, img, hint);
    doc.body.append(wrap);
    img.onload = () => label.print();
  }

  return (
    <section className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-center">
      {svg ? (
        <div
          aria-label={`QR code linking to the public passport for lot ${lotId}`}
          className="mx-auto h-40 w-40 shrink-0 sm:mx-0 [&>svg]:h-full [&>svg]:w-full"
          role="img"
          // SVG generated locally by the qrcode library from our own verify URL.
          dangerouslySetInnerHTML={{ __html: svg }}
        />
      ) : (
        <div className="mx-auto flex h-40 w-40 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-400 sm:mx-0">
          <QrCode aria-hidden="true" className="h-10 w-10" />
        </div>
      )}
      <div className="min-w-0 flex-1 space-y-2">
        <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-800">
          QR passport label
        </p>
        <p className="text-sm text-slate-700">
          Print this on the sack or delivery note. Anyone can scan it to open this
          signed passport, no login needed.
        </p>
        <p className="break-all font-mono text-[11px] text-slate-500">{verifyUrl}</p>
        {failed && (
          <p role="alert" className="text-sm text-red-800">
            The QR code could not be generated. Use the link above.
          </p>
        )}
        {localOnly && (
          <p className="rounded-lg border border-amber-300 bg-amber-50 p-2 text-xs text-amber-950">
            This app is open on <span className="font-mono">localhost</span>, so the QR
            only works on this computer. Phones can scan it once the app is deployed
            or opened through this computer&apos;s network address.
          </p>
        )}
        <div className="flex flex-wrap gap-2 pt-1">
          <a
            aria-disabled={!pngUrl}
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-slate-300 px-3 text-sm font-bold text-slate-800 ${pngUrl ? "" : "pointer-events-none opacity-50"}`}
            download={`milkshield-passport-${lotId}.png`}
            href={pngUrl || undefined}
          >
            <Download aria-hidden="true" className="h-4 w-4" />
            Download QR
          </a>
          <button
            className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-slate-300 px-3 text-sm font-bold text-slate-800 disabled:opacity-50"
            disabled={!pngUrl}
            onClick={printLabel}
            type="button"
          >
            <Printer aria-hidden="true" className="h-4 w-4" />
            Print label
          </button>
        </div>
      </div>
    </section>
  );
}
