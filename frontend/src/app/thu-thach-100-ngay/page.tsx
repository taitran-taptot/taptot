import Challenge100Landing from "@/components/Challenge100Landing";
import { BRAND_TITLE_SUFFIX } from "@/lib/brand";
import { fetchSitePageMedia } from "@/lib/sitePageMedia";

export const metadata = {
  title: `Thử thách 100 ngày${BRAND_TITLE_SUFFIX}`,
  description:
    "Cam kết 14 tuần với TAPTOT: lịch tập và ăn đổi theo ba giai đoạn, tuần nhẹ để hồi phục.",
};

export default async function Challenge100Page() {
  const media = await fetchSitePageMedia();
  return (
    <section className="mx-auto w-full py-2 sm:py-4">
      <Challenge100Landing header={media.page_headers.challenge} copy={media.site_copy.challenge} />
    </section>
  );
}
