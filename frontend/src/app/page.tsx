import Image from "next/image";
import Link from "next/link";
import { ArrowRight, LockKeyhole } from "lucide-react";

/**
 * Start page: "আপনি কে?" — farmers go straight to the feed check with no login;
 * dairy companies and feed mills sign in and land on their own dashboard
 * (the login page routes processors to /dashboard and feed mills to /verify).
 */
const OTHERS = [
  {
    href: "/login?as=dairy",
    photo: "/images/calf-nursing.jpg",
    alt: "দুধ খাচ্ছে একটি বাছুর",
    title: "ডেইরি কোম্পানি",
    text: "কোন গ্রামের দুধ আগে পরীক্ষা করবেন, ম্যাপে দেখুন",
    credit: "Photo: Fareed Akhyear Chowdhury / Unsplash",
  },
  {
    href: "/login?as=mill",
    photo: "/images/feed-pellets.jpg",
    alt: "গরুর দানাদার খাবার",
    title: "ফিড মিল",
    text: "খাবারের লটের সনদ দিন ও যাচাই করুন",
    credit: "Photo: Thamizhpparithi Maari / Wikimedia Commons, CC BY-SA 3.0",
  },
];

export default function StartPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-6 pb-6 font-bengali">
      <div className="pt-2 text-center">
        <h1 className="font-bengali text-4xl font-bold text-ink sm:text-5xl">আপনি কে?</h1>
        <p className="mt-2 text-lg text-slate-600">নিচের ছবিতে চাপ দিন</p>
      </div>

      {/* Farmer — the main path, no login */}
      <Link
        href="/farmer"
        className="group relative block overflow-hidden rounded-xl border-4 border-emerald-700 shadow-xl shadow-emerald-900/10 transition hover:-translate-y-0.5"
      >
        <div className="relative h-[52vh] min-h-[320px] w-full">
          <Image
            src="/images/feed-woman.jpg"
            alt="গরুর জন্য খাবার তৈরি করছেন একজন খামারি"
            fill
            priority
            sizes="(min-width: 1024px) 1024px, 100vw"
            className="object-cover object-[center_35%] transition duration-500 group-hover:scale-[1.03]"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-[#14130f]/90 via-[#14130f]/30 to-transparent" />
        </div>
        <div className="absolute inset-x-0 bottom-0 flex flex-col gap-4 p-6 sm:flex-row sm:items-end sm:justify-between sm:p-8">
          <div>
            <span className="inline-block rounded-full bg-amber-400 px-3 py-1 text-base font-bold text-ink">
              লগইন লাগবে না
            </span>
            <p className="mt-3 text-4xl font-bold leading-tight text-white sm:text-5xl">আমি খামারি</p>
            <p className="mt-2 max-w-lg text-lg text-white/90">
              গরুকে খাবার দেওয়ার আগে দেখে নিন খাবারটা নিরাপদ কিনা।
            </p>
          </div>
          <span className="inline-flex min-h-[64px] shrink-0 items-center justify-center gap-3 rounded-lg bg-emerald-700 px-8 text-2xl font-bold text-white transition group-hover:bg-emerald-600">
            শুরু করুন <ArrowRight className="h-7 w-7" />
          </span>
        </div>
        <p className="absolute right-2 top-2 rounded bg-black/40 px-2 py-0.5 font-sans text-[10px] text-white/80">
          Photo: Frameofashik / Wikimedia Commons, CC BY-SA 4.0
        </p>
      </Link>

      {/* Companies — sign in, then their dashboard */}
      <div className="grid gap-4 sm:grid-cols-2">
        {OTHERS.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="group grid grid-cols-[120px_1fr] overflow-hidden rounded-xl border-2 border-slate-200 bg-white transition hover:border-emerald-600 sm:grid-cols-[160px_1fr]"
          >
            <span className="relative block min-h-[128px]">
              <Image src={item.photo} alt={item.alt} fill sizes="160px" className="object-cover" />
            </span>
            <span className="flex flex-col justify-center gap-1 p-4">
              <span className="text-2xl font-bold text-ink">{item.title}</span>
              <span className="text-base leading-snug text-slate-600">{item.text}</span>
              <span className="mt-1 inline-flex items-center gap-1.5 text-base font-semibold text-emerald-800">
                <LockKeyhole className="h-4 w-4" aria-hidden="true" />
                লগইন করে ঢুকুন
                <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" aria-hidden="true" />
              </span>
            </span>
          </Link>
        ))}
      </div>

      <p className="text-center text-base text-slate-600">
        MilkShield কী এবং কেন?{" "}
        <Link href="/about" className="font-semibold text-emerald-800 underline underline-offset-4">
          বিস্তারিত পড়ুন
        </Link>
      </p>
    </div>
  );
}
