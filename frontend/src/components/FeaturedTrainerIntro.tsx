import { brandRichText } from "@/components/brandRichText";
import ContactTrainerForm from "@/components/ContactTrainerForm";
import { FEATURED_TRAINER } from "@/lib/trainers";
import { SITE_COPY_DEFAULTS, siteImageSrc, type SiteCopy } from "@/lib/sitePageMedia";

type Props = {
  photoSrc?: string | null;
  copy?: SiteCopy["contact"];
};

export default function FeaturedTrainerIntro({ photoSrc, copy = SITE_COPY_DEFAULTS.contact }: Props) {
  const src = siteImageSrc(photoSrc || FEATURED_TRAINER.imageSrc);

  return (
    <section className="grid items-center gap-8 lg:grid-cols-[0.9fr_1.1fr] lg:gap-12">
      <div className="mx-auto max-w-md text-center">
        {src ? (
          <div className="relative mx-auto mb-6 aspect-[3/4] w-full max-w-[16rem] overflow-hidden rounded-3xl bg-slate-100 shadow-soft">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={src} alt={copy.name} className="absolute inset-0 h-full w-full object-cover object-center" />
          </div>
        ) : null}
        <p className="type-kicker text-brand-600">{copy.kicker}</p>
        <h2 className="mt-2 type-display">{copy.name}</h2>
        <p className="mt-1.5 text-sm font-medium text-slate-600">{brandRichText(copy.role)}</p>
        <p className="mt-4 text-sm leading-relaxed text-slate-500 sm:text-base">{copy.bio}</p>
      </div>
      <ContactTrainerForm />
    </section>
  );
}
