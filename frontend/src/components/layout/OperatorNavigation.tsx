"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef } from "react";
import { BarChart3, ChevronDown, Info, LogIn, LogOut, QrCode, Sprout } from "lucide-react";
import { clearAuthSession } from "@/lib/api/auth";
import { useAuth } from "@/components/auth/AuthProvider";
import type { RoleEnum } from "@/types/api";

function roleLabel(role: RoleEnum): string {
  return role
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

const MENU_ITEM =
  "flex min-h-[52px] w-full items-center gap-3 rounded-md px-3 text-left text-sm font-semibold text-ink transition-colors hover:bg-paper";

/**
 * The farmer app is the home page and needs no login. Everything else (processor
 * dashboard, feed-mill passport, operator sign-in, about) sits in one "আরও" menu.
 */
export default function OperatorNavigation() {
  const { user, verification } = useAuth();
  const router = useRouter();
  const pathname = usePathname() ?? "";
  const menuRef = useRef<HTMLDetailsElement>(null);
  const onFarmerApp = pathname === "/" || pathname.startsWith("/farmer");

  // close the menu after navigating
  useEffect(() => {
    if (menuRef.current) menuRef.current.open = false;
  }, [pathname]);

  function signOut() {
    clearAuthSession();
    router.replace("/login");
  }

  return (
    <nav aria-label="MilkShield Surfaces" className="flex items-center gap-2">
      {!onFarmerApp && (
        <Link
          href="/"
          className="hidden min-h-[52px] items-center gap-2 rounded-md px-3 font-bengali text-[15px] font-semibold text-emerald-800 hover:bg-white sm:inline-flex"
        >
          <Sprout className="h-4 w-4" aria-hidden="true" />
          খামারির অ্যাপ
        </Link>
      )}

      <details ref={menuRef} className="group relative">
        <summary className="flex min-h-[52px] cursor-pointer list-none items-center gap-2 rounded-md border border-slate-300 bg-white px-4 font-bengali text-[15px] font-semibold text-ink transition hover:border-ink [&::-webkit-details-marker]:hidden">
          আরও
          <ChevronDown className="h-4 w-4 transition group-open:rotate-180" aria-hidden="true" />
        </summary>

        <div className="absolute right-0 z-50 mt-2 w-[min(88vw,300px)] rounded-lg border border-slate-200 bg-white p-2 shadow-xl">
          {onFarmerApp ? null : (
            <Link href="/" className={`${MENU_ITEM} sm:hidden`}>
              <Sprout className="h-5 w-5 text-emerald-800" aria-hidden="true" />
              <span className="font-bengali">খামারির অ্যাপ</span>
            </Link>
          )}
          <Link href="/dashboard" className={MENU_ITEM}>
            <BarChart3 className="h-5 w-5 text-emerald-800" aria-hidden="true" />
            <span>
              <span className="block font-bengali">ডেইরি কোম্পানির ড্যাশবোর্ড</span>
              <span className="block text-[11px] font-medium text-slate-500">Processor Dashboard</span>
            </span>
          </Link>
          <Link href="/verify" className={MENU_ITEM}>
            <QrCode className="h-5 w-5 text-emerald-800" aria-hidden="true" />
            <span>
              <span className="block font-bengali">ফিড মিলের সনদ যাচাই</span>
              <span className="block text-[11px] font-medium text-slate-500">Passport Verify</span>
            </span>
          </Link>
          <Link href="/about" className={MENU_ITEM}>
            <Info className="h-5 w-5 text-emerald-800" aria-hidden="true" />
            <span>
              <span className="block font-bengali">MilkShield সম্পর্কে</span>
              <span className="block text-[11px] font-medium text-slate-500">About the project</span>
            </span>
          </Link>

          <div className="my-2 border-t border-slate-200" />

          {user === null ? (
            <Link href="/login" className={MENU_ITEM}>
              <LogIn className="h-5 w-5 text-slate-600" aria-hidden="true" />
              <span>
                <span className="block font-bengali">কর্মকর্তা লগইন</span>
                <span className="block text-[11px] font-medium text-slate-500">Sign In</span>
              </span>
            </Link>
          ) : (
            <>
              <div className="px-3 py-2 text-xs">
                <span className="block truncate font-semibold text-slate-800">{user.identifier}</span>
                <span className="text-[11px] font-medium text-emerald-800">{roleLabel(user.role)}</span>
              </div>
              <button className={MENU_ITEM} onClick={signOut} type="button">
                <LogOut className="h-5 w-5 text-slate-600" aria-hidden="true" />
                <span>
                  <span className="block font-bengali">লগআউট</span>
                  <span className="block text-[11px] font-medium text-slate-500">Sign Out</span>
                </span>
              </button>
            </>
          )}
        </div>
      </details>

      {verification === "checking" && user !== null && (
        <span className="sr-only" role="status">
          Revalidating operator session.
        </span>
      )}
      {verification === "offline" && user !== null && (
        <span className="px-2 text-[11px] font-medium text-amber-800" role="status">
          Offline — cached session
        </span>
      )}
      {verification === "error" && user !== null && (
        <span className="px-2 text-[11px] font-medium text-red-800" role="status">
          Session check failed
        </span>
      )}
    </nav>
  );
}
