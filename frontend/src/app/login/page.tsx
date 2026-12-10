"use client";

import Link from "next/link";
import Image from "next/image";
import { LogoMark } from "@/components/brand/Brand";
import Script from "next/script";
import { useRouter } from "next/navigation";
import {
  type FormEvent,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import {
  LoaderCircle,
  LogIn,
  WifiOff,
} from "lucide-react";
import { ApiRequestError } from "@/lib/api/http";
import {
  clearAuthSession,
  isRoleAllowed,
  loginOperator,
  loginOperatorWithGoogle,
} from "@/lib/api/auth";
import { useNetworkStatus } from "@/lib/useNetworkStatus";
import type { RoleEnum } from "@/types/api";

type LoginState = "idle" | "loading" | "offline" | "error" | "success";

const DASHBOARD_ROLES: readonly RoleEnum[] = [
  "processor",
  "cooperative",
  "admin",
];

interface GoogleCredentialResponse {
  credential: string;
}

interface GoogleIdentityServices {
  accounts: {
    id: {
      initialize(options: {
        client_id: string;
        callback: (response: GoogleCredentialResponse) => void;
      }): void;
      renderButton(
        parent: HTMLElement,
        options: {
          theme: "outline";
          size: "large";
          text: "signin_with";
          shape: "rectangular";
          width: number;
        }
      ): void;
    };
  };
}

declare global {
  interface Window {
    google?: GoogleIdentityServices;
  }
}

function getDestination(role: RoleEnum): string | null {
  if (isRoleAllowed(role, DASHBOARD_ROLES)) {
    return "/dashboard";
  }
  return role === "feed_mill" ? "/verify" : null;
}

type Audience = "dairy" | "mill" | null;

const AUDIENCE_COPY = {
  dairy: {
    title: "ডেইরি কোম্পানির লগইন",
    photo: "/images/milkman-cans.jpg",
    alt: "কুয়াশার ভোরে মোটরসাইকেলে দুধের ক্যান বাঁধছেন একজন দুধ সংগ্রাহক",
    credit: "Photo: Ayman Nakib Badhan / Wikimedia Commons, CC BY-SA 4.0",
    heading: "কোন গ্রামের দুধ আগে পরীক্ষা করবেন — জেনে নিন।",
    lines: ["গ্রামভিত্তিক ঝুঁকির ম্যাপ", "কোন কেন্দ্রে আগে টেস্ট করবেন তার তালিকা", "ল্যাবের ফল দিয়ে হিসাব ঠিক করা", "পুরো এলাকায় বাংলা সতর্কবার্তা"],
  },
  mill: {
    title: "ফিড মিলের লগইন",
    photo: "/images/feed-pellets.jpg",
    alt: "গরুর দানাদার খাবার",
    credit: "Photo: Thamizhpparithi Maari / Wikimedia Commons, CC BY-SA 3.0",
    heading: "আপনার খাবারের লট নিরাপদ — প্রমাণ দিন।",
    lines: ["লাইভ ক্যামেরায় লটের ছবি", "একই ছবি দুবার দিলে ধরা পড়ে", "সই-করা QR সনদ", "ক্রেতা নিজেই যাচাই করতে পারেন"],
  },
} as const;

export default function LoginPage() {
  const router = useRouter();
  const [audience, setAudience] = useState<Audience>(null);
  useEffect(() => {
    const as = new URLSearchParams(window.location.search).get("as");
    setAudience(as === "dairy" || as === "mill" ? as : null);
  }, []);
  const copy = AUDIENCE_COPY[audience ?? "dairy"];
  const isOnline = useNetworkStatus();
  const googleClientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID?.trim() ?? "";
  const googleButtonRef = useRef<HTMLDivElement>(null);
  const googleCredentialHandler = useRef<(credential: string) => void>(() => {});
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [state, setState] = useState<LoginState>("idle");
  const [message, setMessage] = useState("");
  const [destination, setDestination] = useState<string | null>(null);
  const [googleScriptLoaded, setGoogleScriptLoaded] = useState(false);
  const [googleScriptFailed, setGoogleScriptFailed] = useState(false);

  const handleGoogleCredential = useCallback(
    async (credential: string) => {
      if (state === "loading" || state === "success") {
        return;
      }
      setMessage("");
      if (!isOnline) {
        setState("offline");
        setMessage("Sign-in needs a live connection. Your credentials were not sent.");
        return;
      }

      setState("loading");
      try {
        const session = await loginOperatorWithGoogle(credential);
        const nextDestination = getDestination(session.user.role);
        if (nextDestination === null) {
          clearAuthSession();
          setState("error");
          setMessage("This account does not have operator access.");
          return;
        }
        setDestination(nextDestination);
        setState("success");
        setMessage(`Signed in as ${session.user.role}. Opening your workspace…`);
      } catch (error) {
        setState(navigator.onLine ? "error" : "offline");
        if (error instanceof ApiRequestError && error.status === 401) {
          setMessage("Google could not verify this sign-in. Please try again.");
        } else if (error instanceof ApiRequestError && error.status === 403) {
          setMessage("This Google account is not registered for operator access.");
        } else if (error instanceof Error) {
          setMessage(error.message);
        } else {
          setMessage("Google sign-in failed. Please try again.");
        }
      }
    },
    [isOnline, state]
  );

  useEffect(() => {
    googleCredentialHandler.current = handleGoogleCredential;
  }, [handleGoogleCredential]);

  useEffect(() => {
    if (!googleScriptLoaded || !googleClientId || !googleButtonRef.current) {
      return;
    }
    const google = window.google;
    if (!google) {
      setGoogleScriptFailed(true);
      return;
    }
    const button = googleButtonRef.current;
    button.replaceChildren();
    google.accounts.id.initialize({
      client_id: googleClientId,
      callback: (response) => {
        if (response.credential) {
          googleCredentialHandler.current(response.credential);
        }
      },
    });
    google.accounts.id.renderButton(button, {
      theme: "outline",
      size: "large",
      text: "signin_with",
      shape: "rectangular",
      width: Math.max(120, Math.min(400, Math.floor(button.clientWidth))),
    });
    return () => button.replaceChildren();
  }, [googleClientId, googleScriptLoaded]);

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
      const nextDestination = getDestination(session.user.role);
      if (nextDestination === null) {
        clearAuthSession();
        setState("error");
        setMessage("This account does not have operator access.");
        return;
      }
      setDestination(nextDestination);
      setState("success");
      setMessage(`Signed in as ${session.user.role}. Opening your workspace…`);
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
    <div className="mx-auto grid max-w-5xl items-stretch gap-6 lg:grid-cols-2">
      <aside className="relative hidden min-h-[560px] overflow-hidden rounded-lg text-paper lg:block">
        <Image src={copy.photo} alt={copy.alt} fill sizes="40vw" className="object-cover" />
        <div className="absolute inset-0 bg-gradient-to-t from-[#14130f]/90 via-[#14130f]/40 to-[#14130f]/10" />
        <div className="absolute inset-x-0 bottom-0 p-8 font-bengali">
          <LogoMark className="h-9 w-9" />
          <h2 className="mt-4 font-bengali text-3xl font-bold leading-tight text-paper">{copy.heading}</h2>
          <ul className="mt-5 space-y-2 text-base text-paper/90">
            {copy.lines.map((line) => (
              <li key={line} className="flex items-start gap-2">
                <span className="mt-2.5 h-1 w-3 shrink-0 bg-amber-400" />
                {line}
              </li>
            ))}
          </ul>
          <p className="mt-6 font-sans text-[10px] text-paper/60">{copy.credit}</p>
        </div>
      </aside>
      <div className="mx-auto w-full max-w-md space-y-4 lg:max-w-none">
      {!isOnline && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-900"
        >
          <WifiOff aria-hidden="true" className="h-4 w-4 shrink-0" />
          Offline — operator sign-in is unavailable.
        </div>
      )}
      {googleClientId && (
        <Script
          src="https://accounts.google.com/gsi/client"
          strategy="afterInteractive"
          onError={() => setGoogleScriptFailed(true)}
          onLoad={() => setGoogleScriptLoaded(true)}
        />
      )}

      <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <div className="ms-field-stripe h-1.5" aria-hidden="true" />
        <figure className="relative h-32 w-full lg:hidden">
          <Image src={copy.photo} alt={copy.alt} fill sizes="100vw" className="object-cover" />
          <figcaption className="absolute bottom-1.5 right-2 rounded bg-black/40 px-2 py-0.5 font-sans text-[10px] text-white/85">
            {copy.credit}
          </figcaption>
        </figure>
        <div className="p-6 sm:p-8">
        <div className="mb-6 flex items-start gap-3">
          <LogoMark className="h-11 w-11 shrink-0" />
          <div>
            <Link href="/" className="font-bengali text-sm font-semibold text-emerald-800 underline underline-offset-4">
              ← আপনি কে? পাতায় ফিরে যান
            </Link>
            <h1 className="mt-2 font-bengali text-2xl font-bold text-slate-900">
              {audience === "mill" ? AUDIENCE_COPY.mill.title : audience === "dairy" ? AUDIENCE_COPY.dairy.title : "কর্মকর্তা লগইন"}
            </h1>
            <p className="mt-1 text-sm leading-relaxed text-slate-600">
              Sign in to your workspace · processor, cooperative, feed mill and admin accounts
            </p>
          </div>
        </div>

        <form className="space-y-4" onSubmit={handleSubmit}>
          <label className="block space-y-1.5 text-sm font-semibold text-slate-800">
            <span className="font-bengali text-base">ফোন নম্বর বা ইমেইল</span>
            <input
              autoComplete="username"
              className="min-h-[52px] w-full rounded-xl border border-slate-300 px-3 text-base outline-none focus:border-emerald-700 focus:ring-2 focus:ring-emerald-100"
              onChange={(event) => setIdentifier(event.target.value)}
              required
              value={identifier}
            />
          </label>
          <label className="block space-y-1.5 text-sm font-semibold text-slate-800">
            <span className="font-bengali text-base">পাসওয়ার্ড</span>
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
            <span className="font-bengali text-base">{state === "loading" ? "ঢোকা হচ্ছে…" : "লগইন করুন"}</span>
          </button>
        </form>

        <div className="my-5 flex items-center gap-3" aria-hidden="true">
          <span className="h-px flex-1 bg-slate-200" />
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            or
          </span>
          <span className="h-px flex-1 bg-slate-200" />
        </div>

        {!googleClientId ? (
          <div>
            <button
              className="inline-flex min-h-[52px] w-full cursor-not-allowed items-center justify-center rounded-xl border border-slate-200 bg-slate-50 px-4 text-sm font-semibold text-slate-400"
              disabled
              type="button"
            >
              Sign in with Google
            </button>
            <p className="mt-2 text-xs leading-relaxed text-slate-500">
              Google sign-in is unavailable until{" "}
              <code className="font-mono">NEXT_PUBLIC_GOOGLE_CLIENT_ID</code>{" "}
              is configured.
            </p>
          </div>
        ) : googleScriptFailed ? (
          <p
            className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"
            role="status"
          >
            Google sign-in could not load. Check your connection and try again.
          </p>
        ) : googleScriptLoaded ? (
          <div
            aria-label="Sign in with Google"
            className="flex min-h-[52px] w-full items-center justify-center [&_iframe]:!h-[52px] [&_iframe]:!min-h-[52px]"
            ref={googleButtonRef}
          />
        ) : (
          <div
            className="flex min-h-[52px] items-center justify-center gap-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-500"
            role="status"
          >
            <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
            Loading Google sign-in…
          </div>
        )}

        <div className="mt-6 border-t border-slate-100 pt-4">
          <Link
            href="/farmer"
            className="inline-flex min-h-[52px] w-full items-center justify-center rounded-xl border border-slate-200 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            <span className="font-bengali text-base">আমি খামারি — লগইন ছাড়াই ঢুকুন</span>
          </Link>
        </div>
        </div>
      </section>
      </div>
    </div>
  );
}
