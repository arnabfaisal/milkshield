import type { Metadata } from "next";
import Link from "next/link";
import { Fraunces, Hind_Siliguri, IBM_Plex_Mono, Instrument_Sans } from "next/font/google";
import { AuthProvider } from "@/components/auth/AuthProvider";
import { LogoMark } from "@/components/brand/Brand";
import OperatorNavigation from "@/components/layout/OperatorNavigation";
import "leaflet/dist/leaflet.css";
import "./globals.css";

const display = Fraunces({
  subsets: ["latin"],
  weight: ["500", "600", "700", "800"],
  variable: "--font-display",
  display: "swap",
});
const sans = Instrument_Sans({ subsets: ["latin"], variable: "--font-sans", display: "swap" });
const bengali = Hind_Siliguri({
  subsets: ["bengali"],
  weight: ["500", "600", "700"],
  variable: "--font-bengali",
  display: "swap",
});
const mono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["500", "600"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "MilkShield — Aflatoxin early warning for Bangladesh's dairy farmers",
  description:
    "Offline-first aflatoxin early warning for cattle feed: Snap a photo, Sense the weather risk, Speak a fixed Bangla alert.",
  manifest: "/manifest.json",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${display.variable} ${sans.variable} ${bengali.variable} ${mono.variable}`}
    >
      <body className="min-h-screen overflow-x-hidden bg-paper text-ink antialiased">
        <AuthProvider>
          <header className="sticky top-0 z-40 border-b border-slate-200 bg-paper/90 backdrop-blur">
            <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-2 sm:px-6 lg:px-8">
              <Link href="/" className="flex min-h-[52px] items-center gap-2.5">
                <LogoMark className="h-9 w-9" />
                <span className="leading-none">
                  <span className="block font-display text-[22px] font-semibold tracking-tight text-ink">
                    MilkShield
                  </span>
                  <span className="mt-1 block font-bengali text-[12px] font-medium text-slate-600">
                    দুধের খামারির আগাম সতর্কতা
                  </span>
                </span>
              </Link>
              <OperatorNavigation />
            </div>
          </header>
          <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</main>
          <footer className="mt-12 border-t border-slate-200">
            <div className="mx-auto grid max-w-7xl gap-6 px-4 py-8 text-sm text-slate-600 sm:grid-cols-[1fr_2fr] sm:px-6 lg:px-8">
              <div className="flex items-start gap-2.5">
                <LogoMark className="h-7 w-7" />
                <div>
                  <p className="font-display text-lg font-semibold text-ink">MilkShield</p>
                  <p className="text-xs">Snap · Sense · Speak</p>
                </div>
              </div>
              <div className="max-w-2xl space-y-2 text-xs leading-relaxed">
                <p className="font-bengali text-sm text-slate-700">
                  MilkShield ঝুঁকির আন্দাজ দেয় — বিষ মাপে না। সন্দেহ হলে সংগ্রহ কেন্দ্রে স্ট্রিপ বা
                  ল্যাব টেস্ট করান।
                </p>
                <p>
                  Photos: Frameofashik, Afifa Afrin, Ayman Nakib Badhan, Jayedju149, Kafasae
                  (CC BY-SA 4.0), Thamizhpparithi Maari (CC BY-SA 3.0), David Stanley (CC BY 2.0)
                  and Water Alternatives Photos (CC0) via Wikimedia Commons;
                  Jaman Asad, Monoar Rahman Rony and Fareed Akhyear Chowdhury via Unsplash; kernel
                  images from the White Maize Kernels dataset (Kiwoli et al., 2026, CC0).
                </p>
              </div>
            </div>
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
