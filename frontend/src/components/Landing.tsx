import Link from "next/link";
import type { SiteFaq } from "@/lib/siteFaqs";
import type { SitePageMedia } from "@/lib/sitePageMedia";
import { SITE_PAGE_MEDIA_DEFAULTS, siteImageSrc, youtubeEmbedSrc } from "@/lib/sitePageMedia";
import BrandWordmark from "./BrandWordmark";
import FaqList from "./FaqList";
import HomeProductMockup from "./HomeProductMockup";
import RevealOnScroll from "./RevealOnScroll";
import SuccessStories from "./SuccessStories";
import { brandRichText } from "./brandRichText";

const STEP_LAYOUT = [
  {
    n: "01",
    href: "/batdau?moi=1",
    visual: "bg-slate-50",
    image: "/home-lo-trinh.jpg",
    alt: "Các bước trên lộ trình",
    fit: "object-cover object-center",
    flip: false,
  },
  {
    n: "02",
    href: "/mua-dung-cu",
    visual: "bg-slate-50",
    image: "/home-dung-cu.jpg",
    alt: "Dụng cụ tập luyện",
    fit: "object-cover object-center",
    flip: true,
  },
  {
    n: "03",
    href: "/lien-he",
    visual: "bg-slate-100",
    image: "/home-hlv.jpg",
    alt: "Huấn luyện viên hướng dẫn buổi tập",
    fit: "object-cover object-center",
    flip: false,
  },
] as const;

const WHY_HREFS = ["/thuc-an", "/bai-tap", "/kien-thuc"] as const;

function StepVisual({ step, src }: { step: (typeof STEP_LAYOUT)[number]; src: string }) {
  const order = step.flip ? "lg:order-1" : "";
  return (
    <div
      className={`card-media-zoom relative aspect-[4/3] min-h-[14rem] overflow-hidden rounded-2xl ${step.visual} ${order}`}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={src}
        alt={step.alt}
        className={`absolute inset-0 h-full w-full ${step.fit}`}
      />
    </div>
  );
}

export default function Landing({
  media = SITE_PAGE_MEDIA_DEFAULTS,
  faqs = [],
}: {
  media?: SitePageMedia;
  faqs?: SiteFaq[];
}) {
  const homeHeader = media.page_headers.home;
  const home = media.site_copy.home;
  const homeCover = siteImageSrc(homeHeader.image_url);
  const stepImages = [
    media.service_lo_trinh_image_url,
    media.service_dung_cu_image_url,
    media.service_hlv_image_url,
  ];
  return (
    <div className="space-y-14 sm:space-y-16">
      <div className="space-y-5">
        <section className="home-product-hero relative isolate overflow-hidden rounded-[2rem] border border-slate-100 bg-[#FBFCFB] px-5 pb-8 pt-10 sm:px-9 sm:pb-10 sm:pt-14 lg:min-h-[520px] lg:px-14 lg:py-10">
          {homeCover ? (
            <>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={homeCover} alt="" aria-hidden className="absolute inset-0 h-full w-full object-cover object-center" />
              <div className="absolute inset-0 bg-[#0F172A]/75" />
              <div className="absolute inset-0 bg-brand-900/35" />
            </>
          ) : (
            <>
              <div className="pointer-events-none absolute -left-24 top-20 -z-10 h-72 w-72 rounded-full bg-brand-50 blur-3xl" />
              <div className="pointer-events-none absolute -right-20 bottom-0 -z-10 h-80 w-80 rounded-full bg-emerald-50/80 blur-3xl" />
            </>
          )}
          <div className={`relative grid items-center gap-8 lg:gap-4 ${homeCover ? "" : "lg:grid-cols-[0.9fr_1.1fr]"}`}>
            <div className="home-hero-copy max-w-xl lg:py-10">
              <h1 className={`type-display mt-0 max-w-md ${homeCover ? "text-white" : "text-slate-900"}`}>
                <BrandWordmark snow={Boolean(homeCover)} />{" "}
                <span>{homeHeader.title}</span>
              </h1>
              <p className={`mt-6 max-w-lg text-base leading-7 sm:text-lg ${homeCover ? "text-white/90" : "text-slate-600"}`}>
                {brandRichText(homeHeader.subtitle)}
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link
                  href="/batdau?moi=1"
                  className="inline-flex min-h-12 items-center justify-center rounded-full bg-brand-600 px-6 text-sm font-bold text-white shadow-[0_12px_28px_-14px_rgba(22,163,74,0.75)] transition hover:-translate-y-0.5 hover:bg-brand-700"
                >
                  Bắt đầu
                </Link>
                <Link
                  href="/ve-taptot"
                  className="inline-flex min-h-12 items-center justify-center gap-1.5 rounded-full border border-slate-200 bg-white px-6 text-sm font-bold text-slate-700 transition hover:border-brand-300 hover:text-brand-700"
                >
                  <span>Về</span>
                  <BrandWordmark />
                </Link>
              </div>
            </div>
            {homeCover ? null : (
            <div className="home-hero-visual min-w-0">
              <HomeProductMockup />
            </div>
            )}
          </div>
        </section>

        <RevealOnScroll>
          <section className="relative overflow-hidden rounded-[2rem] border border-brand-100 bg-gradient-to-br from-brand-50 via-white to-emerald-50 px-6 py-8 shadow-soft sm:px-10 sm:py-10 lg:px-12">
            <div
              className="pointer-events-none absolute -right-16 -top-28 h-72 w-72 rounded-full bg-brand-200/45 blur-3xl"
              aria-hidden
            />
            <div className="relative grid items-center gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:gap-12">
              <div className="max-w-2xl">
                <h2 className="type-display text-slate-900">{home.offer_title}</h2>
                <Link
                  href="/mua-dung-cu?from=challenge"
                  className="mt-5 inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-brand-500 px-6 py-3 text-sm font-bold text-white transition hover:-translate-y-0.5 hover:bg-brand-400 sm:w-auto"
                >
                  {home.offer_primary}
                </Link>
                <div className="mt-5 rounded-2xl border border-orange-200 bg-orange-50/70 px-5 py-4">
                  <p className="type-kicker inline-flex rounded-full bg-orange-500 px-3.5 py-1 text-white shadow-sm">
                    {home.offer_badge}
                  </p>
                  <p className="mt-2 text-[11px] font-bold leading-normal text-orange-900 sm:text-xs">
                    {home.offer_blurb}
                  </p>
                  <Link
                    href="/sukien"
                    className="mt-3 inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-orange-300 bg-white px-5 py-2.5 text-sm font-bold text-orange-700 transition hover:bg-orange-100 sm:w-auto"
                  >
                    {home.offer_secondary}
                  </Link>
                </div>
              </div>

              <div>
                <div className="overflow-hidden rounded-2xl border border-brand-100 bg-white/90 shadow-sm">
                  <div className="relative aspect-video w-full bg-slate-900">
                    <iframe
                      className="absolute inset-0 h-full w-full"
                      src={youtubeEmbedSrc(media.home_challenge_youtube_id)}
                      title="Hướng dẫn tạo lịch tập khi nhận dụng cụ của TAPTOT"
                      allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                      allowFullScreen
                      loading="lazy"
                      referrerPolicy="strict-origin-when-cross-origin"
                    />
                  </div>
                </div>
              </div>
            </div>
          </section>
        </RevealOnScroll>

        {media.success_stories_visible ? <SuccessStories stories={media.success_stories} /> : null}

        <section className="rounded-[2rem] border border-slate-100 bg-white px-6 py-8 shadow-soft sm:px-10 sm:py-10">
          <div className="mb-6 text-center sm:mb-10">
            <h2 className="type-display text-slate-900">
              <BrandWordmark /> mang lại cho bạn
            </h2>
          </div>
          <ol className="space-y-8 sm:space-y-12">
            {STEP_LAYOUT.map((step, i) => {
              const copy = home.steps[i];
              return (
              <li key={step.n}>
                <RevealOnScroll delayMs={i * 80}>
                  <div className="grid items-center gap-5 lg:grid-cols-2 lg:gap-10">
                    <div className={step.flip ? "lg:order-2" : undefined}>
                      <div className="flex items-center gap-3">
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-600 text-xs font-bold text-white">
                          {step.n}
                        </span>
                        <h3 className="text-xl font-bold text-slate-900">{copy.title}</h3>
                      </div>
                      <p className="mt-2 max-w-lg text-sm leading-relaxed text-slate-500 sm:text-base">
                        {brandRichText(copy.description)}
                      </p>
                      <Link
                        href={step.href}
                        className="mt-4 inline-flex w-fit items-center gap-1.5 text-sm font-bold text-brand-700 transition hover:text-brand-800"
                      >
                        {copy.cta}
                        <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                          <path d="M5 12h14M13 6l6 6-6 6" />
                        </svg>
                      </Link>
                    </div>
                    <StepVisual step={step} src={siteImageSrc(stepImages[i] || step.image)} />
                  </div>
                </RevealOnScroll>
              </li>
              );
            })}
          </ol>
        </section>
      </div>

      <section>
        <div className="mb-8 text-center">
          <h2 className="type-display">Vì sao chọn <BrandWordmark />?</h2>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {home.why.map((w, i) => (
            <RevealOnScroll key={WHY_HREFS[i]} delayMs={i * 80} className="h-full">
              <Link
                href={WHY_HREFS[i]}
                className="group flex h-full flex-col rounded-2xl bg-white p-5 shadow-soft transition hover:-translate-y-0.5 hover:shadow-lg hover:ring-1 hover:ring-brand-100"
              >
                <h3 className="font-bold text-slate-900 group-hover:text-brand-700">{w.title}</h3>
                <p className="mt-1 flex-1 text-sm leading-relaxed text-slate-500">{brandRichText(w.description)}</p>
                <span className="mt-4 inline-flex w-fit max-w-full items-center gap-1.5 whitespace-nowrap rounded-xl bg-brand-50 px-3 py-2 text-sm font-bold text-brand-700 transition group-hover:bg-brand-500 group-hover:text-white">
                  {w.cta}
                  <svg className="h-4 w-4 transition group-hover:translate-x-0.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
                    <path d="M5 12h14M13 6l6 6-6 6" />
                  </svg>
                </span>
              </Link>
            </RevealOnScroll>
          ))}
        </div>
      </section>

      <FaqList items={faqs} />

      <RevealOnScroll>
        <section className="relative overflow-hidden rounded-[2rem] border border-brand-100 bg-gradient-to-br from-brand-50 via-white to-emerald-50 px-6 py-10 text-center shadow-soft sm:px-10 sm:py-12">
          <div
            className="pointer-events-none absolute -right-16 -top-28 h-72 w-72 rounded-full bg-brand-200/45 blur-3xl"
            aria-hidden
          />
          <div className="relative mx-auto max-w-2xl">
            <h2 className="type-display text-slate-900">
              {home.closing_title} <BrandWordmark />
            </h2>
            <Link
              href="/mua-dung-cu?from=challenge"
              className="mt-5 inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-brand-500 px-6 py-3 text-sm font-bold text-white transition hover:-translate-y-0.5 hover:bg-brand-400 sm:w-auto"
            >
              {home.closing_cta}
            </Link>
          </div>
        </section>
      </RevealOnScroll>
    </div>
  );
}
