import Image from "next/image";
import Link from "next/link";
import { ArrowRight, LockKeyhole } from "lucide-react";
import Reveal from "@/components/effects/Reveal";

/**
 * Start page: "আপনি কে?" — farmers go straight to the feed check with no login;
 * dairy companies and feed mills sign in and land on their own dashboard
 * (the login page routes processors to /dashboard and feed mills to /verify).
 */
const OTHERS = [
  {
    href: "/login?as=dairy",
    photo: "/images/milkman-cans.jpg",
    alt: "কুয়াশার ভোরে মোটরসাইকেলে দুধের ক্যান বাঁধছেন একজন দুধ সংগ্রাহক",
    title: "ডেইরি কোম্পানি",
    text: "কোন গ্রামের দুধ আগে পরীক্ষা করবেন, ম্যাপে দেখুন",
    credit: "Photo: Ayman Nakib Badhan / Wikimedia Commons, CC BY-SA 4.0",
    card: "border-sky-200 bg-sky-50 hover:border-sky-600",
    link: "text-sky-800",
  },
  {
    href: "/login?as=mill",
    photo: "/images/feed-pellets.jpg",
    alt: "গরুর দানাদার খাবার",
    title: "ফিড মিল",
    text: "খাবারের লটের সনদ দিন ও যাচাই করুন",
    credit: "Photo: Thamizhpparithi Maari / Wikimedia Commons, CC BY-SA 3.0",
    card: "border-amber-200 bg-amber-50 hover:border-amber-600",
    link: "text-amber-800",
  },
];

/** Field → cowshed → milk: the chain MilkShield watches, in real photos. */
const STORY = [
  {
    photo: "/images/mustard-field.jpg",
    alt: "বাংলাদেশের একটি বিস্তীর্ণ সরিষা ক্ষেত",
    step: "মাঠ",
    text: "সরিষার খৈল, ভুট্টা আর দানাদার খাবার আসে মাঠ থেকে। ভেজা গুদামে এতে ছত্রাক জন্মায়।",
    credit: "Kafasae / Wikimedia Commons, CC BY-SA 4.0",
    tone: "bg-amber-400 text-ink",
  },
  {
    photo: "/images/char-village-cattle.jpg",
    alt: "চরের গ্রামে টিনের ঘরের সামনে খাবার খাচ্ছে গরু",
    step: "গোয়াল",
    text: "ছত্রাকের বিষ মেশানো খাবার খেলে গরুর শরীর থেকে সেই বিষ দুধে যায়।",
    credit: "David Stanley / Wikimedia Commons, CC BY 2.0",
    tone: "bg-emerald-700 text-white",
  },
  {
    photo: "/images/monsoon-woman-cows.jpg",
    alt: "বর্ষার মেঘলা দিনে ছাতা হাতে গরু নিয়ে কাঁচা রাস্তায় হাঁটছেন একজন নারী",
    step: "বর্ষা",
    text: "গরম আর ভেজা আবহাওয়ায় বিপদ সবচেয়ে বেশি। MilkShield আগেই সতর্ক করে।",
    credit: "Jayedju149 / Wikimedia Commons, CC BY-SA 4.0",
    tone: "bg-sky-700 text-white",
  },
];

export default function StartPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-6 pb-6 font-bengali">
      {/* Dark hero */}
      <section className="ms-blockprint-dark -mx-4 -mt-6 space-y-6 px-4 pb-6 pt-8 sm:mx-0 sm:mt-0 sm:rounded-2xl sm:px-6 sm:pb-6">
      <div className="text-center">
        <p className="font-sans text-xs font-bold uppercase tracking-[0.25em] text-amber-400">
          MilkShield · Snap · Sense · Speak
        </p>
        <h1 className="mt-3 font-bengali text-4xl font-bold text-white sm:text-6xl">
          আপনি <span className="text-amber-400">কে?</span>
        </h1>
        <p className="mt-2 text-lg text-white/75">নিচের ছবিতে চাপ দিন</p>
      </div>

      {/* Farmer — the main path, no login */}
      <Link
        href="/farmer"
        className="group relative block overflow-hidden rounded-xl ring-1 ring-white/15 shadow-2xl shadow-black/40 transition hover:-translate-y-0.5"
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
          <span className="inline-flex min-h-[64px] shrink-0 items-center justify-center gap-3 rounded-lg bg-amber-400 px-8 text-2xl font-bold text-ink transition group-hover:bg-amber-300">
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
            className={`ms-lift ms-zoom group grid grid-cols-[120px_1fr] overflow-hidden rounded-xl border-2 transition sm:grid-cols-[160px_1fr] ${item.card}`}
          >
            <span className="relative block min-h-[128px]">
              <Image src={item.photo} alt={item.alt} fill sizes="160px" className="object-cover" />
            </span>
            <span className="flex flex-col justify-center gap-1 p-4">
              <span className="text-2xl font-bold text-ink">{item.title}</span>
              <span className="text-base leading-snug text-slate-600">{item.text}</span>
              <span className={`mt-1 inline-flex items-center gap-1.5 text-base font-semibold ${item.link}`}>
                <LockKeyhole className="h-4 w-4" aria-hidden="true" />
                লগইন করে ঢুকুন
                <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" aria-hidden="true" />
              </span>
            </span>
          </Link>
        ))}
      </div>
      </section>

      <div className="ms-blockprint -mx-4 sm:mx-0 sm:rounded" aria-hidden="true" />

      {/* Field → cowshed → milk, in real photos */}
      <section aria-labelledby="story-heading">
        <div className="py-2">
          <h2 id="story-heading" className="font-bengali text-3xl font-bold text-ink sm:text-4xl">
            বিষ কীভাবে <span className="text-red-600">দুধে</span> আসে
          </h2>
          <p className="mt-1 text-base text-slate-600">
            খালি চোখে দেখা যায় না, তাই আগে থেকে জানা দরকার।
          </p>
          <ol className="mt-5 grid gap-4 sm:grid-cols-3">
            {STORY.map((item, index) => (
              <li key={item.step}>
                <Reveal delay={index * 140} className="h-full">
                <figure className="ms-lift ms-zoom h-full overflow-hidden rounded-xl border border-slate-200 bg-white">
                  <span className="relative block aspect-[4/3] w-full">
                    <Image
                      src={item.photo}
                      alt={item.alt}
                      fill
                      sizes="(min-width: 640px) 320px, 100vw"
                      className="object-cover"
                    />
                    <span
                      className={`absolute left-3 top-3 rounded-full px-3 py-1 text-base font-bold shadow ${item.tone}`}
                    >
                      {["১", "২", "৩"][index]} · {item.step}
                    </span>
                  </span>
                  <figcaption className="space-y-2 p-4">
                    <p className="text-lg leading-snug text-ink">{item.text}</p>
                    <p className="font-sans text-[10px] text-slate-500">Photo: {item.credit}</p>
                  </figcaption>
                </figure>
                </Reveal>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <p className="text-center text-base text-slate-600">
        MilkShield কী এবং কেন?{" "}
        <Link href="/about" className="font-semibold text-emerald-800 underline underline-offset-4">
          বিস্তারিত পড়ুন
        </Link>
      </p>
    </div>
  );
}
