"use client";

import Link from "next/link";
import { ReactNode, useEffect, useState } from "react";
import { LoaderCircle, ShieldAlert } from "lucide-react";
import { readAuthSession, isRoleAllowed } from "@/lib/api/auth";
import type { RoleEnum } from "@/types/api";

interface OperatorRouteGuardProps {
  allowedRoles: readonly RoleEnum[];
  children: ReactNode;
}

type GuardState = "checking" | "allowed" | "forbidden";

export default function OperatorRouteGuard({
  allowedRoles,
  children,
}: OperatorRouteGuardProps) {
  const [state, setState] = useState<GuardState>("checking");

  useEffect(() => {
    const session = readAuthSession();
    if (session === null) {
      window.location.replace("/login");
      return;
    }
    setState(
      isRoleAllowed(session.user.role, allowedRoles) ? "allowed" : "forbidden"
    );
  }, [allowedRoles]);

  if (state === "checking") {
    return (
      <div
        role="status"
        className="flex min-h-[50vh] items-center justify-center gap-2 text-sm font-semibold text-slate-600"
      >
        <LoaderCircle aria-hidden="true" className="h-5 w-5 animate-spin" />
        Checking operator access…
      </div>
    );
  }

  if (state === "forbidden") {
    return (
      <div
        role="alert"
        className="mx-auto max-w-xl rounded-2xl border border-red-200 bg-red-50 p-6"
      >
        <ShieldAlert aria-hidden="true" className="h-6 w-6 text-red-700" />
        <h1 className="mt-3 text-lg font-extrabold text-red-900">
          This role cannot open the dashboard.
        </h1>
        <p className="mt-2 text-sm text-red-800">
          Access is restricted by the authenticated account role.
        </p>
        <Link
          className="mt-4 inline-flex min-h-11 items-center rounded-xl border border-red-300 bg-white px-4 text-sm font-bold text-red-900"
          href="/verify"
        >
          Open passport verification
        </Link>
      </div>
    );
  }

  return children;
}
