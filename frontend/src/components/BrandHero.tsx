import type { ReactNode } from "react";
import BrandWordmark from "@/components/BrandWordmark";
import { brandRichText } from "@/components/brandRichText";
import { siteImageSrc } from "@/lib/sitePageMedia";

type Props = {
  title: string;
  subtitle?: string;
  imageUrl?: string;
  children?: ReactNode;
  className?: string;
  /** Let the subtitle use the full hero width on large screens. */
  wide?: boolean;
};

export default function BrandHero({
  title,
  subtitle = "",
  imageUrl = "",
  children,
  className = "",
  wide = false,
}: Props) {
  const cover = siteImageSrc(imageUrl);
  return (
    <div
      className={`relative overflow-hidden rounded-3xl border border-slate-300 px-6 py-9 text-white shadow-soft sm:px-10 sm:py-12 ${
        cover ? "" : "bg-gradient-to-br from-slate-950 via-slate-900 to-brand-900"
      } ${className}`}
    >
      {cover ? (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={cover} alt="" aria-hidden className="absolute inset-0 h-full w-full object-cover object-center" />
          <div className="absolute inset-0 bg-[#0F172A]/75" />
          <div className="absolute inset-0 bg-brand-900/35" />
        </>
      ) : (
        <>
          <div className="pointer-events-none absolute -top-24 right-0 h-64 w-64 rounded-full bg-brand-500/20 blur-3xl" />
          <div className="pointer-events-none absolute -bottom-28 left-1/3 h-56 w-56 rounded-full bg-emerald-300/10 blur-3xl" />
        </>
      )}
      <div className={`relative mx-auto max-w-2xl text-center ${wide ? "lg:max-w-none" : ""}`}>
        <h1 className="type-display flex flex-col items-center gap-1">
          <BrandWordmark snow />
          <span>{title}</span>
        </h1>
        {subtitle ? (
          <p className="mt-4 text-sm leading-relaxed text-white/85">{brandRichText(subtitle, "font-serif font-semibold text-[1em] text-white")}</p>
        ) : null}
        {children}
      </div>
    </div>
  );
}
