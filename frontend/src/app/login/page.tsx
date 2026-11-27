"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { LoaderCircle, LogIn, ShieldCheck, WifiOff } from "lucide-react";
import { ApiRequestError } from "@/lib/api/http";
import {
  clearAuthSession,
  isRoleAllowed,
  loginOperator,
} from "@/lib/api/auth";
import { useNetworkStatus } from "@/lib/useNetworkStatus";
import type { RoleEnum } from "@/types/api";

type LoginState = "idle" | "loading" | "offline" | "error" | "success";

const DASHBOARD_ROLES: readonly RoleEnum[] = [
  "processor",
  "cooperative",
  "admin",
];
const VERIFY_ROLES: readonly RoleEnum[] = ["feed_mill", "processor", "admin"];

export default function LoginPage() {
  const router = useRouter();
  const isOnline = useNetworkStatus();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [state, setState] = useState<LoginState>("idle");
  const [message, setMessage] = useState("");
  const [destination, setDestination] = useState<string | null>(null);

  useEffect(() => {
    if (state !== "success" || destination === null) {
      return;
    }
    const timer = window.setTimeout(() => router.replace(destination), 650);
    return () => window.clearTimeout(timer);
  }, [destination, router, state]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    if (identifier.trim().length < 3 || password.length < 6) {
      setState("error");
      setMessage("Enter a valid phone/email and password.");
      return;
    }
    if (!isOnline) {
      setState("offline");
      setMessage("Sign-in needs a live connection. Your credentials were not sent.");
      return;
    }

    setState("loading");
    try {
      const session = await loginOperator(identifier.trim(), password);
      const role = session.user.role;
      if (isRoleAllowed(role, DASHBOARD_ROLES)) {
        setDestination("/dashboard");
      } else if (isRoleAllowed(role, VERIFY_ROLES)) {
        setDestination("/verify");
      } else {
        clearAuthSession();
        setState("error");
        setMessage("This account does not have operator access.");
        return;
      }
      setState("success");
      setMessage(`Signed in as ${role}. Opening your workspace…`);
    } catch (error) {
      setState(navigator.onLine ? "error" : "offline");
      if (error instanceof ApiRequestError && error.status === 401) {
        setMessage("These sign-in details were not accepted.");
      } else if (error instanceof Error) {
        setMessage(error.message);
      } else {
        setMessage("Sign-in failed. Please try again.");
      }
    }
  }

  return (
    <div className="mx-auto max-w-md space-y-4">
      {!isOnline && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-900"
        >
          <WifiOff aria-hidden="true" className="h-4 w-4 shrink-0" />
          Offline — operator sign-in is unavailable.
        </div>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="mb-6 flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-emerald-900 text-white">
            <ShieldCheck aria-hidden="true" className="h-6 w-6" />
          </span>
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">
              MilkShield Operator Access
            </p>
            <h1 className="mt-1 text-xl font-extrabold tracking-tight text-slate-900">
              Sign in to your workspace
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              Processor, cooperative, feed mill, and administrator accounts.
            </p>
          </div>
        </div>

        <form className="space-y-4" onSubmit={handleSubmit}>
          <label className="block space-y-1.5 text-sm font-semibold text-slate-800">
            Phone or email
            <input
              autoComplete="username"
              className="min-h-[52px] w-full rounded-xl border border-slate-300 px-3 text-base outline-none focus:border-emerald-700 focus:ring-2 focus:ring-emerald-100"
              onChange={(event) => setIdentifier(event.target.value)}
              required
              value={identifier}
            />
          </label>
          <label className="block space-y-1.5 text-sm font-semibold text-slate-800">
            Password
            <input
              autoComplete="current-password"
              className="min-h-[52px] w-full rounded-xl border border-slate-300 px-3 text-base outline-none focus:border-emerald-700 focus:ring-2 focus:ring-emerald-100"
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
          </label>

          {state === "loading" && (
            <p role="status" className="flex items-center gap-2 text-sm text-slate-600">
              <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
              Checking operator credentials…
            </p>
          )}
          {(state === "error" || state === "offline") && (
            <p
              role="alert"
              className={`rounded-xl border p-3 text-sm ${
                state === "offline"
                  ? "border-amber-300 bg-amber-50 text-amber-900"
                  : "border-red-300 bg-red-50 text-red-800"
              }`}
            >
              {message}
            </p>
          )}
          {state === "success" && (
            <p
              role="status"
              className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900"
            >
              {message}
            </p>
          )}

          <button
            className="inline-flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-emerald-900 px-4 text-sm font-bold text-white transition-colors hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-60"
            disabled={state === "loading" || !isOnline}
            type="submit"
          >
            {state === "loading" ? (
              <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
            ) : (
              <LogIn aria-hidden="true" className="h-4 w-4" />
            )}
            {state === "loading" ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <div className="mt-6 border-t border-slate-100 pt-4">
          <Link
            href="/farmer"
            className="inline-flex min-h-[52px] w-full items-center justify-center rounded-xl border border-slate-200 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Open Farmer PWA (Zero-Login Field Mode)
          </Link>
        </div>
      </section>
    </div>
  );
}
