"use client";

import Link from "next/link";
import BrandHero from "@/components/BrandHero";
import { usePageHeader } from "@/lib/usePageHeader";
import { useEventCards } from "@/lib/useSiteCopy";

type EventCard = {
  href: string;
  title: string;
  summary: string;
  reward: string;
  tone: "orange" | "emerald";
};

const EVENT_LINKS: Array<{ href: string; tone: EventCard["tone"]; cardIndex: number }> = [
  { href: "/sukien/plank-giamgia", tone: "emerald", cardIndex: 1 },
];

const TONE = {
  orange: {
    banner: "bg-gradient-to-br from-orange-400 via-orange-500 to-orange-500",
    reward: "bg-orange-50 text-orange-950 ring-orange-100",
    button: "bg-orange-500 group-hover:bg-orange-600",
  },
  emerald: {
    banner: "bg-gradient-to-br from-emerald-400 via-emerald-500 to-emerald-500",
    reward: "bg-emerald-50 text-emerald-950 ring-emerald-100",
    button: "bg-emerald-500 group-hover:bg-emerald-600",
  },
} as const;

export default function FitnessTestHub() {
  const eventHeader = usePageHeader("events");
  const cards = useEventCards();
  return (
    <div className="space-y-6">
      <BrandHero title={eventHeader.title} subtitle={eventHeader.subtitle} imageUrl={eventHeader.image_url} />

      {cards == null ? null : EVENT_LINKS.every((link) => cards[link.cardIndex]?.visible === false) ? (
        <p className="rounded-3xl bg-white px-6 py-8 text-center text-sm font-semibold text-slate-600 shadow-soft ring-1 ring-slate-200">
          Hiện chưa có sự kiện.
        </p>
      ) : (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 sm:gap-5">
        {EVENT_LINKS.map((link) => {
          const event = cards[link.cardIndex];
          if (!event || event.visible === false) return null;
          const tone = TONE[link.tone];
          return (
            <Link
              key={link.href}
              href={link.href}
              className="group flex h-full flex-col overflow-hidden rounded-3xl bg-white shadow-soft ring-1 ring-slate-200 transition hover:-translate-y-0.5 hover:shadow-md"
            >
              <div className={`relative px-5 py-5 text-white sm:px-6 sm:py-6 ${tone.banner}`}>
                <h2 className="text-2xl font-black leading-tight">{event.title}</h2>
                <p className="mt-2 text-sm leading-relaxed text-white/90">{event.summary}</p>
              </div>

              <div className="flex flex-1 flex-col gap-4 px-5 py-5 sm:px-6">
                <div className={`rounded-2xl px-4 py-3 ring-1 ${tone.reward}`}>
                  <p className="text-[11px] font-bold uppercase tracking-wide opacity-70">Phần thưởng</p>
                  <p className="mt-1 text-lg font-black leading-none">{event.reward}</p>
                </div>
                <span
                  className={`mt-auto inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-bold text-white transition ${tone.button}`}
                >
                  Tham gia ngay
                  <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden>
                    <path d="M5 12h14M13 6l6 6-6 6" />
                  </svg>
                </span>
              </div>
            </Link>
          );
        })}
      </div>
      )}
    </div>
  );
}
