import Image from "next/image";
import type { ReactNode } from "react";

interface PhotoHeaderProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  photo: string;
  alt: string;
  credit: string;
  children?: ReactNode;
}

/** Dark page header with a real field photo beside the title and a block-print edge. */
export default function PhotoHeader({
  eyebrow,
  title,
  subtitle,
  photo,
  alt,
  credit,
  children,
}: PhotoHeaderProps) {
  return (
    <header className="overflow-hidden rounded-xl shadow-xl shadow-black/20">
      <div className="ms-blockprint-dark grid sm:grid-cols-[1fr_240px] lg:grid-cols-[1fr_340px]">
        <div className="flex flex-col justify-center gap-3 p-5 sm:p-7">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-amber-400">{eyebrow}</p>
            <h1 className="mt-1.5 text-2xl font-extrabold tracking-tight text-white sm:text-4xl">{title}</h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-white/75">{subtitle}</p>
          </div>
          {children}
        </div>
        <figure className="ms-zoom relative hidden min-h-[170px] overflow-hidden sm:block">
          <Image src={photo} alt={alt} fill sizes="(min-width: 1024px) 340px, 240px" className="object-cover" />
          <div className="absolute inset-y-0 left-0 w-16 bg-gradient-to-r from-[#121410] to-transparent" aria-hidden="true" />
          <figcaption className="absolute bottom-1.5 right-2 rounded bg-black/40 px-2 py-0.5 font-sans text-[10px] text-white/85">
            {credit}
          </figcaption>
        </figure>
      </div>
      <div className="ms-blockprint" aria-hidden="true" />
    </header>
  );
}
