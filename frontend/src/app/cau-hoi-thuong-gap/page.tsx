import BrandHero from "@/components/BrandHero";
import FaqList from "@/components/FaqList";
import { fetchSiteFaqs } from "@/lib/siteFaqs";
import { fetchSitePageMedia } from "@/lib/sitePageMedia";

export const metadata = {
  title: "Câu hỏi thường gặp — TAPTOT",
  description: "Câu trả lời cho sự kiện, đặt hàng, tra cứu đơn và lịch thử thách 100 ngày của TAPTOT.",
};

export default async function FaqPage() {
  const [items, media] = await Promise.all([fetchSiteFaqs(), fetchSitePageMedia()]);
  const faq = media.page_headers.faq;
  return (
    <section className="mx-auto w-full space-y-6 py-2 sm:py-4">
      <BrandHero title={faq.title} subtitle={faq.subtitle} imageUrl={faq.image_url} />
      <FaqList items={items} plain />
    </section>
  );
}
