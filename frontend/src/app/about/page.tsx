import Image from "next/image";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, Volume2 } from "lucide-react";

const FIGURES = [
  {
    value: "83%",
    text: "of milk samples tested across Bangladesh were above the EU limit for aflatoxin M1.",
    note: "Fattah & Habib, 2026 · meta-analysis",
  },
  {
    value: "100°C",
    text: "Boiling does not remove it. Neither does pasteurising or UHT.",
    note: "AFM1 is heat-stable",
  },
  {
    value: "0.95",
    text: "mAP50 of the on-phone kernel model, measured on 515 photos it never saw in training.",
    note: "MilkShield YOLOv11n",
  },
];

const CHAIN = [
  ["Monsoon storage", "Heat and humidity let Aspergillus mould grow on stored maize and oilcake."],
  ["Aflatoxin B1", "The mould releases AFB1 — a Group 1 carcinogen — into the feed."],
  ["The dairy cow", "Her liver converts AFB1 into aflatoxin M1, which passes into her milk."],
  ["A child's glass", "AFM1 survives the kitchen. The only cheap place to stop it is the feed."],
];

const USERS = [
  {
    who: "Farmers",
    bangla: "খামারি",
    text: "Free, no account, works offline on a basic Android phone. One photo, one answer in Bangla.",
    href: "/farmer",
    cta: "Check a feed sample",
  },
  {
    who: "Dairy processors",
    bangla: "ডেইরি কোম্পানি",
    text: "A village risk map from anonymous scans tells collection centres which milk to test first.",
    href: "/dashboard",
    cta: "Open the dashboard",
  },
  {
    who: "Feed mills",
    bangla: "ফিড মিল",
    text: "Live-camera lot photos, duplicate detection and a signed QR passport buyers can check.",
    href: "/verify",
    cta: "Verify a lot",
  },
];

const PRINCIPLES = [
  ["A risk, never a guarantee", "MilkShield ranks risk and sends people to a strip or lab test. It never says “toxin-free”."],
  ["No green by default", "A blurry photo, missing weather or a feed nobody has looked at never shows GREEN."],
  ["Written by people, not a chatbot", "Every alert is a fixed, human-written Bangla script. Nothing is generated."],
  ["Villages, not names", "Dashboards add scans up by union, so no smallholder can be singled out."],
];

function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <p className="font-mono text-[11px] font-semibold uppercase tracking-[0.18em] text-emerald-800">
      {children}
    </p>
  );
}

export default function HomePage() {
  return (
    <div className="-mt-6 pb-4">
      {/* Hero — full-bleed photograph */}
      <section className="relative -mx-4 overflow-hidden sm:-mx-6 lg:-mx-8">
        <div className="relative h-[78vh] min-h-[520px] w-full">
          <Image
            src="/images/monsoon-cows.jpg"
            alt="A farmer with an umbrella walking two cows along a village embankment in Bangladesh"
            fill
            priority
            sizes="100vw"
            className="object-cover object-center"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-[#14130f]/90 via-[#14130f]/35 to-transparent" />
        </div>
        <div className="absolute inset-x-0 bottom-0">
          <div className="mx-auto max-w-7xl px-4 pb-10 sm:px-6 lg:px-8 lg:pb-14">
            <p className="font-bengali text-base font-semibold text-amber-200">
              বর্ষার গুদামে লুকিয়ে থাকা বিপদ
            </p>
            <h1 className="mt-3 max-w-3xl text-4xl leading-[1.05] text-white sm:text-6xl">
              Catch aflatoxin in the feed, before it reaches a child&apos;s milk.
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-white/85">
              A phone photo, the week&apos;s weather and a spoken Bangla alert — so a farmer knows
              whether to feed, dry or test, while it still makes a difference.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link
                href="/farmer"
                className="inline-flex min-h-[52px] items-center gap-2 rounded-md bg-amber-400 px-6 text-sm font-semibold text-ink transition hover:bg-amber-300"
              >
                Check a feed sample <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/dashboard"
                className="inline-flex min-h-[52px] items-center gap-2 rounded-md border border-white/50 px-6 text-sm font-semibold text-white transition hover:bg-white/10"
              >
                Processor dashboard
              </Link>
            </div>
          </div>
        </div>
        <p className="absolute right-3 top-3 rounded bg-black/40 px-2 py-1 text-[10px] text-white/80">
          Photo: Jaman Asad / Unsplash
        </p>
      </section>

      {/* Figures */}
      <section className="border-b border-slate-200 py-14">
        <div className="grid gap-10 lg:grid-cols-[1fr_2fr]">
          <div>
            <Eyebrow>Why it matters</Eyebrow>
            <h2 className="mt-3 text-3xl leading-tight text-ink">
              The problem is invisible, and it is already in the milk.
            </h2>
          </div>
          <dl className="grid gap-px overflow-hidden rounded-lg border border-slate-200 bg-slate-200 sm:grid-cols-3">
            {FIGURES.map((figure) => (
              <div key={figure.value} className="bg-paper p-6">
                <dt className="font-display text-5xl font-semibold text-emerald-800">
                  {figure.value}
                </dt>
                <dd className="mt-3 text-sm leading-relaxed text-ink">{figure.text}</dd>
                <dd className="mt-3 font-mono text-[11px] text-slate-500">{figure.note}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* The chain */}
      <section className="grid items-center gap-10 border-b border-slate-200 py-14 lg:grid-cols-2">
        <figure className="relative">
          <Image
            src="/images/cow-hay.jpg"
            alt="A water buffalo standing beside a stack of stored straw"
            width={1600}
            height={1002}
            sizes="(min-width: 1024px) 50vw, 100vw"
            className="h-auto w-full rounded-lg object-cover"
          />
          <figcaption className="mt-2 text-[11px] text-slate-500">
            Stored fodder in the monsoon · Photo: Monoar Rahman Rony / Unsplash
          </figcaption>
        </figure>
        <div>
          <Eyebrow>How feed becomes poison</Eyebrow>
          <h2 className="mt-3 text-3xl leading-tight text-ink">
            Four steps from a damp storeroom to a glass of milk.
          </h2>
          <ol className="mt-8 divide-y divide-slate-200 border-y border-slate-200">
            {CHAIN.map(([title, text], index) => (
              <li key={title} className="grid grid-cols-[3rem_1fr] gap-2 py-4">
                <span className="font-mono text-sm font-semibold text-amber-700">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <span>
                  <span className="block font-semibold text-ink">{title}</span>
                  <span className="mt-1 block text-sm leading-relaxed text-slate-600">{text}</span>
                </span>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* Snap · Sense · Speak */}
      <section className="border-b border-slate-200 py-14">
        <div className="max-w-2xl">
          <Eyebrow>How MilkShield works</Eyebrow>
          <h2 className="mt-3 text-3xl leading-tight text-ink">
            Snap. Sense. Speak. <span className="font-bengali text-2xl text-slate-600">ছবি · ঝুঁকি · বার্তা</span>
          </h2>
        </div>

        <div className="mt-12 space-y-16">
          {/* Snap */}
          <article className="grid items-center gap-8 lg:grid-cols-[1.1fr_1fr]">
            <div className="grid grid-cols-3 gap-3">
              <div className="relative col-span-1 row-span-2 overflow-hidden rounded-lg">
                <Image
                  src="/images/maize-pile.jpg"
                  alt="A maize cob on a pile of loose kernels"
                  fill
                  sizes="(min-width: 1024px) 18vw, 33vw"
                  className="object-cover"
                />
              </div>
              {[
                ["/images/maize-healthy.jpg", "Marked healthy", "text-emerald-800"],
                ["/images/maize-unhealthy.jpg", "Marked unhealthy", "text-red-700"],
              ].map(([src, label, color]) => (
                <figure key={src} className="col-span-2 grid grid-cols-[96px_1fr] items-center gap-3 rounded-lg border border-slate-200 bg-white p-2 sm:grid-cols-[120px_1fr]">
                  <Image src={src} alt={label} width={240} height={240} className="h-auto w-full rounded-md" />
                  <figcaption className="text-sm">
                    <span className={`block font-semibold ${color}`}>{label}</span>
                    <span className="mt-1 block text-xs leading-relaxed text-slate-600">
                      Real test photo from the White Maize Kernels dataset, boxed by the model.
                    </span>
                  </figcaption>
                </figure>
              ))}
            </div>
            <div>
              <p className="font-mono text-sm font-semibold text-amber-700">01 · Snap</p>
              <h3 className="mt-2 font-display text-2xl font-semibold text-ink">
                A photo of a handful of feed
              </h3>
              <p className="mt-3 leading-relaxed text-slate-700">
                A YOLOv11n model runs inside the phone and marks each kernel healthy or unhealthy.
                No upload, no signal needed. Blurry or dark photos are rejected and the farmer is
                asked to retake or get a strip test. For oilcake and mixed feed, two quick questions
                replace the photo.
              </p>
            </div>
          </article>

          {/* Sense */}
          <article className="grid items-center gap-8 lg:grid-cols-[1fr_1.1fr]">
            <div className="lg:order-2">
              <div className="rounded-lg border border-slate-200 bg-white p-6">
                <p className="text-xs font-semibold text-slate-600">
                  Projected milk AFM1 in 7 days · Shahjadpur, 21 days stored
                </p>
                <div className="mt-5 space-y-4">
                  {[
                    ["Feed as it is", 100, "bg-red-500", "baseline"],
                    ["Sun-dry for 2 days", 65, "bg-amber-500", "−35%"],
                    ["Airtight PICS bag", 45, "bg-emerald-600", "−55%"],
                  ].map(([label, width, color, delta]) => (
                    <div key={label as string}>
                      <div className="flex justify-between text-sm">
                        <span className="text-ink">{label}</span>
                        <span className="font-mono text-slate-600">{delta}</span>
                      </div>
                      <div className="mt-1.5 h-2 rounded-sm bg-slate-100">
                        <div className={`h-2 rounded-sm ${color}`} style={{ width: `${width}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
                <p className="mt-5 border-t border-slate-200 pt-3 text-[11px] text-slate-500">
                  Dashed line in the app marks the EU limit of 50 ng/L.
                </p>
              </div>
            </div>
            <div className="lg:order-1">
              <p className="font-mono text-sm font-semibold text-amber-700">02 · Sense</p>
              <h3 className="mt-2 font-display text-2xl font-semibold text-ink">
                The weather does the rest of the work
              </h3>
              <p className="mt-3 leading-relaxed text-slate-700">
                Fourteen days of local temperature and humidity, the coming week&apos;s forecast,
                how long the feed has been stored and what kind of feed it is drive a mould-growth
                model. The farmer sees the risk for the week ahead — and how much drying or an
                airtight bag would cut it.
              </p>
            </div>
          </article>

          {/* Speak */}
          <article className="grid items-center gap-8 lg:grid-cols-[1.1fr_1fr]">
            <div className="relative overflow-hidden rounded-lg">
              <Image
                src="/images/calf-nursing.jpg"
                alt="A calf drinking milk from its mother"
                width={1600}
                height={1067}
                sizes="(min-width: 1024px) 50vw, 100vw"
                className="h-auto w-full object-cover"
              />
              <div className="absolute bottom-4 left-4 right-4 rounded-md border border-red-200 bg-red-50/95 p-4 shadow-lg sm:right-auto sm:max-w-sm">
                <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-red-700">
                  High risk · do not feed
                </p>
                <p className="mt-1.5 flex gap-2 font-bengali text-[15px] font-semibold leading-snug text-red-900">
                  <Volume2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  সতর্কতা! এই খাদ্য দুধের গরুকে খাওয়াবেন না।
                </p>
              </div>
              <p className="absolute right-2 top-2 rounded bg-black/40 px-2 py-1 text-[10px] text-white/80">
                Photo: Fareed Akhyear Chowdhury / Unsplash
              </p>
            </div>
            <div>
              <p className="font-mono text-sm font-semibold text-amber-700">03 · Speak</p>
              <h3 className="mt-2 font-display text-2xl font-semibold text-ink">
                Told in Bangla, out loud
              </h3>
              <p className="mt-3 leading-relaxed text-slate-700">
                Green, amber or red — each with one clear instruction, read aloud for farmers who
                prefer to listen. Every message is a fixed script written by people; nothing is
                generated on the fly.
              </p>
            </div>
          </article>
        </div>
      </section>

      {/* Who it's for */}
      <section className="border-b border-slate-200 py-14">
        <Eyebrow>One system, three users</Eyebrow>
        <div className="mt-8 grid divide-y divide-slate-200 border-y border-slate-200 md:grid-cols-3 md:divide-x md:divide-y-0">
          {USERS.map((user) => (
            <Link key={user.who} href={user.href} className="group flex flex-col p-6 transition hover:bg-white">
              <p className="font-display text-2xl font-semibold text-ink">{user.who}</p>
              <p className="font-bengali text-sm font-semibold text-emerald-800">{user.bangla}</p>
              <p className="mt-3 flex-1 text-sm leading-relaxed text-slate-600">{user.text}</p>
              <span className="mt-6 inline-flex items-center gap-1 text-sm font-semibold text-ink">
                {user.cta}
                <ArrowUpRight className="h-4 w-4 transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
              </span>
            </Link>
          ))}
        </div>
      </section>

      {/* Principles */}
      <section className="grid gap-10 py-14 lg:grid-cols-[1fr_2fr]">
        <div>
          <Eyebrow>What we promise</Eyebrow>
          <h2 className="mt-3 text-3xl leading-tight text-ink">Built to be safe before it is clever.</h2>
        </div>
        <ul className="grid gap-x-10 gap-y-8 sm:grid-cols-2">
          {PRINCIPLES.map(([title, text]) => (
            <li key={title} className="border-t-2 border-ink pt-4">
              <p className="font-semibold text-ink">{title}</p>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{text}</p>
            </li>
          ))}
        </ul>
      </section>

      {/* Closing */}
      <section className="-mx-4 bg-emerald-900 px-4 py-16 text-paper sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-8 md:flex-row md:items-end md:justify-between">
          <div>
            <h2 className="max-w-2xl text-4xl leading-tight text-paper">
              One photo. One warning. Safer milk for every child.
            </h2>
            <p className="mt-3 font-bengali text-lg text-amber-200">
              একটি ছবি, একটি সতর্কবার্তা, প্রতিটি শিশুর জন্য নিরাপদ দুধ।
            </p>
          </div>
          <Link
            href="/farmer"
            className="inline-flex min-h-[52px] shrink-0 items-center gap-2 self-start rounded-md bg-amber-400 px-6 text-sm font-semibold text-ink transition hover:bg-amber-300 md:self-auto"
          >
            Check a feed sample <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>
    </div>
  );
}
