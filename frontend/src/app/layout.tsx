import type { Metadata } from "next";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { AuthProvider } from "@/components/auth/AuthProvider";
import OperatorNavigation from "@/components/layout/OperatorNavigation";
import "leaflet/dist/leaflet.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "MilkShield — AI-Powered Aflatoxin Early Warning",
  description:
    "100% software, offline-first aflatoxin early-warning platform (Snap, Sense, Speak).",
  manifest: "/manifest.json",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased overflow-x-hidden">
        <AuthProvider>
          <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-slate-200">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3 flex flex-wrap items-center justify-between gap-3">
              <Link
                href="/farmer"
                className="flex min-h-[52px] items-center gap-2.5"
              >
                <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-900 text-white">
                  <ShieldCheck className="h-5 w-5" />
                </span>
                <div>
                  <p className="text-base font-extrabold tracking-tight text-slate-900 leading-none">
                    MilkShield
                  </p>
                  <p className="text-[11px] font-medium text-slate-500 mt-0.5">
                    AI-Powered Aflatoxin Early Warning
                  </p>
                </div>
              </Link>
              <OperatorNavigation />
            </div>
          </header>
          <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
            {children}
          </main>
        </AuthProvider>
      </body>
    </html>
  );
}
