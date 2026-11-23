/** Public food library routes — Vietnamese paths only. */
export const FOODS_HREF = "/thuc-an";
export const COOK_HREF = "/cach-nau";

/** Subtitle under the cooking hub. */
export const FOOD_AI_REFERENCE_NOTE =
  "Ảnh, công thức và mẹo nấu từ kho thực phẩm TAPTOT chỉ mang tính tham khảo. Không thay thế tư vấn dinh dưỡng hay y tế.";

/** Subtitle under the food warehouse. */
export const FOOD_LIBRARY_REFERENCE_NOTE =
  "Công thức và mẹo nấu từ kho thực phẩm TAPTOT chỉ mang tính tham khảo. Không thay thế tư vấn dinh dưỡng hay y tế.";

/** Detail URL for a cooking post (query form — avoids broken Next dynamic `/cach-nau/[slug]` in dev). */
export function foodHref(slug: string): string {
  const s = (slug || "").trim();
  if (!s) return FOODS_HREF;
  return `${FOODS_HREF}?slug=${encodeURIComponent(s)}`;
}

/** One aisle per URL so that page only loads its own photos. */
export function foodAisleHref(slug: string): string {
  const s = (slug || "").trim();
  if (!s) return FOODS_HREF;
  return `${FOODS_HREF}?quay=${encodeURIComponent(s)}`;
}

export function cookPostHref(slug: string): string {
  const s = (slug || "").trim();
  if (!s) return COOK_HREF;
  return `${COOK_HREF}?mon=${encodeURIComponent(s)}`;
}
