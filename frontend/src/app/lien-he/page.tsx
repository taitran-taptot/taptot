import BrandHero from "@/components/BrandHero";
import FeaturedTrainerIntro from "@/components/FeaturedTrainerIntro";
import { fetchSitePageMedia } from "@/lib/sitePageMedia";

export const metadata = {
  title: "HLV - TAPTOT",
  description:
    "Đăng ký tư vấn huấn luyện viên TAPTOT — để lại thông tin hoặc liên hệ Facebook, email, Zalo.",
};

export default async function ContactPage() {
  const media = await fetchSitePageMedia();
  const contact = media.page_headers.contact;
  return (
    <section className="mx-auto w-full space-y-10 py-2 sm:py-4">
      <BrandHero title={contact.title} subtitle={contact.subtitle} imageUrl={contact.image_url} />
      <FeaturedTrainerIntro photoSrc={media.contact_trainer_image_url} copy={media.site_copy.contact} />
    </section>
  );
}
