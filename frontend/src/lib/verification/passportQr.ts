import QRCode from "qrcode";

/** Absolute public verification URL a printed QR code should open. */
export function buildPassportVerifyUrl(origin: string, lotId: string): string {
  return `${origin.replace(/\/+$/, "")}/verify/${encodeURIComponent(lotId)}`;
}

/** True when a QR built from this origin cannot be opened from another device. */
export function isDeviceLocalOrigin(origin: string): boolean {
  try {
    const { hostname } = new URL(origin);
    return hostname === "localhost" || hostname === "127.0.0.1" || hostname === "[::1]";
  } catch {
    return false;
  }
}

const QR_OPTIONS = {
  errorCorrectionLevel: "M" as const,
  margin: 2,
  color: { dark: "#1f2a1f", light: "#ffffff" },
};

/** SVG markup for on-screen display (crisp at any size). */
export function passportQrSvg(url: string): Promise<string> {
  return QRCode.toString(url, { ...QR_OPTIONS, type: "svg" });
}

/** PNG data URL for downloading / printing on a sack label. */
export function passportQrPngDataUrl(url: string): Promise<string> {
  return QRCode.toDataURL(url, { ...QR_OPTIONS, width: 768 });
}
