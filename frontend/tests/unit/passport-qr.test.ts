import QRCode from "qrcode";
import { describe, expect, it } from "vitest";
import {
  buildPassportVerifyUrl,
  isDeviceLocalOrigin,
  passportQrPngDataUrl,
  passportQrSvg,
} from "@/lib/verification/passportQr";

describe("passport QR label", () => {
  it("builds the public verify URL for a lot", () => {
    expect(buildPassportVerifyUrl("https://milkshield.example/", "MS-BD-2026-8841")).toBe(
      "https://milkshield.example/verify/MS-BD-2026-8841"
    );
    expect(buildPassportVerifyUrl("http://localhost:3000", "LOT A/1")).toBe(
      "http://localhost:3000/verify/LOT%20A%2F1"
    );
  });

  it("flags localhost origins that phones cannot open", () => {
    expect(isDeviceLocalOrigin("http://localhost:3000")).toBe(true);
    expect(isDeviceLocalOrigin("http://127.0.0.1:3000")).toBe(true);
    expect(isDeviceLocalOrigin("http://192.168.0.12:3000")).toBe(false);
    expect(isDeviceLocalOrigin("https://milkshield.example")).toBe(false);
  });

  it("encodes the URL as a scannable QR (SVG for screen, PNG for print)", async () => {
    const url = "https://milkshield.example/verify/LOT-AI-TILE9";
    const svg = await passportQrSvg(url);
    expect(svg.startsWith("<svg")).toBe(true);
    const png = await passportQrPngDataUrl(url);
    expect(png.startsWith("data:image/png;base64,")).toBe(true);
    // the encoded payload is exactly the URL (byte segment)
    const qr = QRCode.create(url, { errorCorrectionLevel: "M" });
    const decoded = qr.segments
      .map((segment) => typeof segment.data === "string" ? segment.data : new TextDecoder().decode(Uint8Array.from(segment.data as ArrayLike<number>)))
      .join("");
    expect(decoded).toBe(url);
  });
});
