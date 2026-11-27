"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { clearAuthSession } from "@/lib/api/auth";
import { useAuth } from "@/components/auth/AuthProvider";
import type { RoleEnum } from "@/types/api";

function roleLabel(role: RoleEnum): string {
  return role
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export default function OperatorNavigation() {
  const { user, verification } = useAuth();
  const router = useRouter();

  function signOut() {
    clearAuthSession();
    router.replace("/login");
  }

  return (
    <nav
      aria-label="MilkShield Surfaces"
      className="flex flex-wrap items-center bg-slate-100 p-1 rounded-xl border border-slate-200 gap-1"
    >
      <Link
        href="/farmer"
        className="inline-flex min-h-[52px] items-center rounded-lg px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-white hover:text-emerald-900"
      >
        Farmer PWA
      </Link>
      <Link
        href="/dashboard"
        className="inline-flex min-h-[52px] items-center rounded-lg px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-white hover:text-emerald-900"
      >
        Processor Dashboard
      </Link>
      <Link
        href="/verify"
        className="inline-flex min-h-[52px] items-center rounded-lg px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-white hover:text-emerald-900"
      >
        Passport Verify
      </Link>
      {user === null ? (
        <Link
          href="/login"
          className="inline-flex min-h-[52px] items-center whitespace-nowrap rounded-lg px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-white hover:text-emerald-900"
        >
          Sign In
        </Link>
      ) : (
        <>
          <div className="flex min-h-[52px] flex-col justify-center px-3 text-xs">
            <span className="max-w-48 truncate font-semibold text-slate-800">
              {user.identifier}
            </span>
            <span className="text-[11px] font-medium text-emerald-800">
              {roleLabel(user.role)}
            </span>
          </div>
          <button
            className="inline-flex min-h-[52px] items-center gap-2 whitespace-nowrap rounded-lg px-3 text-xs font-bold text-slate-700 transition-colors hover:bg-white hover:text-emerald-900"
            onClick={signOut}
            type="button"
          >
            <LogOut aria-hidden="true" className="h-4 w-4" />
            Sign Out
          </button>
        </>
      )}
      {verification === "checking" && user !== null && (
        <span className="sr-only" role="status">
          Revalidating operator session.
        </span>
      )}
      {verification === "offline" && user !== null && (
        <span
          className="px-2 text-[11px] font-medium text-amber-800"
          role="status"
        >
          Offline — cached session
        </span>
      )}
      {verification === "error" && user !== null && (
        <span
          className="px-2 text-[11px] font-medium text-red-800"
          role="status"
        >
          Session check failed
        </span>
      )}
    </nav>
  );
}
