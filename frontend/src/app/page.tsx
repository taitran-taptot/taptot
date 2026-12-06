import Landing from "@/components/Landing";
import TaptotIntro from "@/components/TaptotIntro";
import { fetchSiteFaqs } from "@/lib/siteFaqs";
import { fetchSitePageMedia } from "@/lib/sitePageMedia";

export default async function Home() {
  const [media, faqs] = await Promise.all([fetchSitePageMedia(), fetchSiteFaqs()]);
  return (
    <>
      <TaptotIntro />
      <Landing media={media} faqs={faqs} />
    </>
  );
}
