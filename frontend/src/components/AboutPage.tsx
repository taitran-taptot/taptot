import type { ReactNode } from "react";
import Link from "next/link";
import BrandWordmark from "./BrandWordmark";
import { brandRichText } from "@/components/brandRichText";
import { CONTACT_HREF } from "@/lib/trainers";
import { SITE_PAGE_MEDIA_DEFAULTS, siteImageSrc, type SitePageMedia } from "@/lib/sitePageMedia";

const SOURCE_TOP10 =
  "https://dantri.com.vn/suc-khoe/viet-nam-nam-trong-top-10-nuoc-luoi-van-dong-nhat-the-gioi-20240910124547968.htm";
const SOURCE_ADOLESCENTS =
  "https://www.thelancet.com/journals/lanchi/article/PIIS2352-4642(19)30323-2/fulltext";

function BeatLabel({ n, children }: { n: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline gap-3">
      <span className="type-stat text-sm text-brand-600">{n}</span>
      <h2 className="text-sm font-semibold text-slate-900">{children}</h2>
    </div>
  );
}

function SourceLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="transition hover:text-brand-700"
    >
      {children}
    </a>
  );
}

function PersonPortrait({
  src,
  alt,
  position = "object-center",
}: {
  src?: string | null;
  alt: string;
  position?: string;
}) {
  return (
    <div className="relative mx-auto aspect-[3/4] w-full max-w-[13rem] overflow-hidden rounded-2xl bg-gradient-to-br from-brand-50 to-brand-100">
      {src ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={src}
          alt={alt}
          className={`absolute inset-0 h-full w-full object-cover ${position}`}
        />
      ) : (
        <span className="sr-only">{alt}</span>
      )}
    </div>
  );
}

export default function AboutPage({ media = SITE_PAGE_MEDIA_DEFAULTS }: { media?: SitePageMedia }) {
  const about = media.page_headers.about;
  const copy = media.site_copy.about;
  const [seen, belief, method, peopleHeading] = copy.sections;
  const aboutCover = siteImageSrc(about.image_url || media.about_hero_image_url);
  return (
    <div className="space-y-12 pb-8">
      <header className="relative overflow-hidden rounded-3xl border border-slate-300 px-6 py-16 text-white shadow-soft sm:px-10 sm:py-20">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={aboutCover}
          alt=""
          aria-hidden
          className="absolute inset-0 h-full w-full object-cover object-center"
        />
        <div className="absolute inset-0 bg-[#0F172A]/75" />
        <div className="absolute inset-0 bg-brand-900/35" />
        <div className="relative max-w-2xl">
          <h1 className="type-display text-4xl sm:text-5xl">
            <BrandWordmark snow />
          </h1>
          <p className="mt-4 type-display">{about.title}</p>
          <p className="mt-3 max-w-xl text-base text-white/90 sm:text-lg">
            {brandRichText(about.subtitle)}
          </p>
        </div>
      </header>

      <section className="rounded-3xl border border-slate-300 bg-white p-6 shadow-soft sm:p-10">
        <div className="mx-auto max-w-3xl divide-y divide-slate-100">
          <article className="pb-10">
            <BeatLabel n="01">{brandRichText(seen.title)}</BeatLabel>
            <p className="mt-6 text-base leading-relaxed text-slate-600">{seen.body}</p>
            <p className="mt-3 text-xs text-slate-400">
              Nguồn:{" "}
              <SourceLink href={SOURCE_TOP10}>Dân trí</SourceLink>
              {" · "}
              <SourceLink href={SOURCE_ADOLESCENTS}>The Lancet / WHO</SourceLink>
            </p>
          </article>

          <article className="py-10">
            <BeatLabel n="02">{brandRichText(belief.title)}</BeatLabel>
            <p className="mt-6 text-lg leading-8 text-slate-600">{brandRichText(belief.body)}</p>
          </article>

          <article className="py-10">
            <BeatLabel n="03">{brandRichText(method.title)}</BeatLabel>
            <p className="mt-6 text-lg leading-8 text-slate-600">{brandRichText(method.body)}</p>
          </article>

          <article className="pt-10">
            <BeatLabel n="04">{brandRichText(peopleHeading.title)}</BeatLabel>
            {peopleHeading.body ? (
              <p className="mt-6 text-lg leading-8 text-slate-600">{brandRichText(peopleHeading.body)}</p>
            ) : null}
            <div className="mt-6 grid gap-8 sm:grid-cols-2">
              {copy.people.map((person, index) => (
                <div key={person.name} className="mx-auto w-full max-w-[13rem] text-center">
                  <PersonPortrait
                    src={
                      siteImageSrc(index === 0 ? media.about_founder_image_url : media.about_trainer_image_url) ||
                      undefined
                    }
                    alt={person.name}
                    position={index === 0 ? "object-[center_28%]" : "object-center"}
                  />
                  <p className="type-kicker mt-4 text-brand-600">{person.role}</p>
                  <p className="mt-1 font-semibold text-slate-900">{person.name}</p>
                  <p className="mt-1 text-sm leading-relaxed text-slate-600">{person.bio}</p>
                </div>
              ))}
            </div>
          </article>
        </div>
      </section>

      <section className="relative overflow-hidden rounded-[2rem] border border-brand-300 bg-gradient-to-br from-brand-50 via-white to-emerald-50 px-6 py-10 text-center shadow-soft sm:px-10 sm:py-12">
        <div
          className="pointer-events-none absolute -right-16 -top-28 h-72 w-72 rounded-full bg-brand-200/45 blur-3xl"
          aria-hidden
        />
        <div className="relative mx-auto max-w-2xl">
          <h2 className="type-display text-slate-900">
            Bắt đầu ngay với <BrandWordmark />
          </h2>
          <div className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link
              href="/batdau?moi=1"
              className="inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-brand-500 px-6 py-3 text-sm font-bold text-white shadow-soft transition hover:-translate-y-0.5 hover:bg-brand-600 sm:w-auto"
            >
              Bắt đầu
            </Link>
            <Link
              href={CONTACT_HREF}
              className="inline-flex min-h-12 w-full items-center justify-center rounded-xl border border-slate-200 bg-white px-6 py-3 text-sm font-bold text-slate-700 transition hover:border-brand-300 hover:text-brand-700 sm:w-auto"
            >
              Gặp HLV
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
