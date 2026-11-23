import PlanAiBuilder from "@/components/PlanAiBuilder";
import { BRAND_NAME } from "@/lib/brand";

export const metadata = { title: `Bắt đầu với ${BRAND_NAME}` };

export default async function PlanTaptotPage({
  searchParams,
}: {
  searchParams: Promise<{ code?: string; "nhap-ma"?: string }>;
}) {
  const params = await searchParams;
  const code = (params.code || "").trim();
  const openGiftPopup = params["nhap-ma"] === "1";
  if (openGiftPopup) {
    return <PlanAiBuilder initialGiftCode={code} />;
  }
  if (code) {
    return <PlanAiBuilder initialGiftCode={code} codeFromPath />;
  }
  return <PlanAiBuilder />;
}
