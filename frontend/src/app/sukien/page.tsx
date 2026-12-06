import { BRAND_TITLE_SUFFIX } from "@/lib/brand";
import FitnessTestHub from "@/components/fitness-test/FitnessTestHub";

export const metadata = {
  title: `Sự kiện${BRAND_TITLE_SUFFIX}`,
  description: "Sự kiện TAPTOT đang diễn ra — plank giảm giá.",
};

export default function SukienPage() {
  return (
    <section className="mx-auto w-full">
      <FitnessTestHub />
    </section>
  );
}
