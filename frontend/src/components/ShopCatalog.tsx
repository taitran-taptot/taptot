"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  WIZARD_EQUIPMENT_GROUPS,
  equipmentImageFitClass,
  isWizardEquipmentSlug,
  shopSortIndex,
} from "@/lib/equipmentCatalog";
import {
  EQUIPMENT_GROUP_UI,
  shopGroupForSlug,
} from "@/lib/equipmentGroupUi";
import BrandWordmark from "@/components/BrandWordmark";
import CartAddedToast from "@/components/CartAddedToast";
import { brandRichText } from "@/components/brandRichText";
import { formatVnd, mediaUrl } from "@/lib/labels";
import { addShopLine, shopApi } from "@/lib/shopApi";
import { isShopDumbbellSlug, shopProductHref } from "@/lib/shopRoutes";
import { formatDiscountPercent, loadPushupDiscount, priceAfterDiscount } from "@/lib/fitness-tracker";
import type { ShopProduct } from "@/lib/types";
import { SITE_PAGE_MEDIA_DEFAULTS, youtubeEmbedSrc, type SitePageMedia } from "@/lib/sitePageMedia";

function sortShopProducts(items: ShopProduct[]): ShopProduct[] {
  return [...items].sort((a, b) => {
    const ia = shopSortIndex(a.slug);
    const ib = shopSortIndex(b.slug);
    return ia - ib || a.slug.localeCompare(b.slug);
  });
}

function withHighlight(items: ShopProduct[], highlightSlug: string): ShopProduct[] {
  if (!highlightSlug) return items;
  return [...items].sort((a, b) => Number(b.slug === highlightSlug) - Number(a.slug === highlightSlug));
}


const HOW_STEPS = [
  {
    title: "Tham gia sự kiện nhận ưu đãi giảm giá",
    description: "Thực hiện chống đẩy, plank để nhận ưu đãi",
    href: "/sukien",
    cta: "Thử sức",
  },
  {
    title: "Chọn dụng cụ",
    description: "Chọn món phù hợp với cách bạn muốn tập.",
    scrollToCatalog: true,
    cta: "Chọn ngay",
  },
  {
    title: "Nhận mã tạo lịch tập",
    description: "Mỗi sản phẩm được giao kèm một mã TAPTOT.",
    href: "/batdau?nhap-ma=1",
    cta: "Nhập / Quét mã",
  },
] as const;

type ShopCatalogProps = {
  initialProduct?: string;
  /** Preferred: wizard group id */
  initialGroup?: string;
  /** Legacy shop category; mapped when initialGroup empty */
  initialCategory?: string;
  media?: SitePageMedia;
  scrollToOffer?: boolean;
};

export default function ShopCatalog({
  initialProduct = "",
  media = SITE_PAGE_MEDIA_DEFAULTS,
  scrollToOffer = false,
}: ShopCatalogProps) {
  const pathname = usePathname();
  const isAccount = pathname.startsWith("/tai-khoan");
  const exerciseBase = isAccount ? "/tai-khoan/bai-tap" : "/bai-tap";
  const [items, setItems] = useState<ShopProduct[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [addError, setAddError] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [addedId, setAddedId] = useState<number | null>(null);
  const [toast, setToast] = useState("");
  const [highlightSlug] = useState(initialProduct);
  const [pushupDiscount, setPushupDiscount] = useState<ReturnType<typeof loadPushupDiscount>>(null);

  useEffect(() => {
    setPushupDiscount(loadPushupDiscount());
  }, []);

  useEffect(() => {
    if (loading || window.location.hash !== "#danh-sach-san-pham") return;
    document.getElementById("danh-sach-san-pham")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }, [loading]);

  useEffect(() => {
    if (loading || !scrollToOffer) return;
    document.getElementById("uu-dai")?.scrollIntoView({ behavior: "smooth", block: "start" });
    const url = new URL(window.location.href);
    if (url.searchParams.has("uu-dai") || url.hash) {
      url.searchParams.delete("uu-dai");
      url.hash = "";
      const next = `${url.pathname}${url.search}`;
      window.history.replaceState(window.history.state, "", next);
    }
  }, [loading, scrollToOffer]);

  useEffect(() => {
    shopApi
      .listProducts(1, 48)
      .then((d) =>
        setItems(sortShopProducts((d.items || []).filter((p) => isWizardEquipmentSlug(p.slug)))),
      )
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false));
  }, []);

  async function add(product: ShopProduct) {
    setBusyId(product.id);
    setAddError("");
    try {
      await addShopLine(product.id, product.stock_qty);
      setAddedId(product.id);
      setToast(`Đã thêm ${product.name_vi} vào giỏ`);
      window.setTimeout(() => {
        setToast("");
        setAddedId((id) => (id === product.id ? null : id));
      }, 4000);
    } catch (e) {
      setAddError((e as Error).message);
    } finally {
      setBusyId(null);
    }
  }

  function scrollToCatalog() {
    document.getElementById("danh-sach-san-pham")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }

  const displaySections = useMemo(() => {
    return WIZARD_EQUIPMENT_GROUPS.map((g) => ({
      id: g.id,
      label: g.label_vi,
      difficulty: EQUIPMENT_GROUP_UI[g.id].difficulty,
      badge: EQUIPMENT_GROUP_UI[g.id].badge,
      products: withHighlight(
        items.filter((p) => shopGroupForSlug(p.slug) === g.id),
        highlightSlug,
      ),
    })).filter((s) => s.products.length > 0);
  }, [highlightSlug, items]);

  function productThumb(product: ShopProduct, className: string) {
    const image = mediaUrl(product.image_url);
    return (
      <div
        key={product.id}
        className={`overflow-hidden bg-slate-50 ${className} ${
          isShopDumbbellSlug(product.slug) ? "grid place-items-center" : ""
        }`}
      >
        {image ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={image}
            alt={product.name_vi}
            loading="lazy"
            className={
              product.slug === "gymnastic-rings"
                ? `h-full w-full ${equipmentImageFitClass(product.slug)} p-1`
                : isShopDumbbellSlug(product.slug)
                  ? "max-h-[92%] max-w-[86%] object-contain object-center sm:max-h-[82%] sm:max-w-[78%]"
                  : "h-full w-full object-contain p-2"
            }
          />
        ) : (
          <div className="grid h-full place-items-center text-slate-400" aria-label="Chưa có ảnh sản phẩm">
            <svg className="h-8 w-8" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.4} aria-hidden>
              <path d="M6 6h15l-1.5 9h-12zM6 6 5 3H2" />
              <circle cx="9" cy="20" r="1" />
              <circle cx="18" cy="20" r="1" />
            </svg>
          </div>
        )}
      </div>
    );
  }

  function renderOfferCard({
    offerKey,
    products,
    title,
    stockLabel,
    outOfStock,
    priceLabel,
    priceVnd,
    discountPercent,
    pricePending,
    highlighted,
    href,
    disabled,
    busy,
    added,
    onAdd,
    groupBadge,
    groupDifficulty,
  }: {
    offerKey: string | number;
    products: ShopProduct[];
    href: string;
    title: string;
    stockLabel: string;
    outOfStock: boolean;
    priceLabel: string;
    priceVnd: number;
    discountPercent: number;
    pricePending: boolean;
    highlighted: boolean;
    disabled: boolean;
    busy: boolean;
    added: boolean;
    onAdd: () => void;
    groupBadge: string;
    groupDifficulty: string;
  }) {
    const thumbs = products.map((p) => p);
    return (
      <article
        key={offerKey}
        className={`flex h-full flex-col overflow-hidden rounded-2xl border bg-white transition hover:border-brand-200 ${
          highlighted ? "border-brand-400 ring-2 ring-brand-100" : "border-slate-200"
        }`}
      >
        {thumbs.map((product) => productThumb(product, "aspect-[4/3]"))}
        <div className="flex flex-1 flex-col items-center p-5 text-center">
          <span className={`badge ${groupBadge}`}>{groupDifficulty}</span>
          <h3 className="mt-2 text-balance text-lg font-bold leading-snug text-slate-900">
            <Link href={href} className="hover:text-slate-700">
              {title}
            </Link>
          </h3>
          <p className={`mt-2 text-sm font-medium ${outOfStock ? "text-slate-900" : "text-slate-700"}`}>
            {stockLabel}
          </p>
          {highlighted ? (
            <p className="mt-1 text-xs font-bold text-slate-900">Bạn đang xem</p>
          ) : null}
          <p className={`mt-3 font-bold text-slate-900 ${pricePending ? "text-base" : "text-xl"}`}>
            {pricePending ? (
              "Giá đang cập nhật"
            ) : discountPercent > 0 ? (
              <span className="inline-flex flex-wrap items-baseline justify-center gap-2">
                <span className="text-sm font-medium text-slate-400 line-through">{priceLabel}</span>
                <span>{formatVnd(priceAfterDiscount(priceVnd, discountPercent))}</span>
              </span>
            ) : (
              priceLabel
            )}
          </p>
          <div className="mt-auto flex w-full flex-col items-center gap-2.5 pt-4">
            <button
              type="button"
              disabled={disabled}
              onClick={onAdd}
              className="min-h-11 w-full rounded-xl bg-brand-500 px-4 py-2.5 text-base font-bold text-white transition hover:bg-brand-600 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
            >
              {outOfStock
                ? "Tạm hết hàng"
                : pricePending
                  ? "Chưa mở bán"
                  : busy
                    ? "Đang thêm…"
                    : added
                      ? "Đã thêm"
                      : "Thêm vào giỏ"}
            </button>
            <Link
              href={href}
              className="inline-flex min-h-10 items-center font-serif text-base font-medium text-slate-900 underline underline-offset-4"
            >
              Xem chi tiết
            </Link>
          </div>
        </div>
      </article>
    );
  }

  function renderProductRow(product: ShopProduct, section: { badge: string; difficulty: string }) {
    const outOfStock = product.stock_qty < 1;
    const pricePending = product.price_vnd < 1;
    const thumbs = [product];
    const percent = pushupDiscount && pushupDiscount.percent > 0 ? pushupDiscount.percent : 0;
    return renderOfferCard({
      offerKey: product.id,
      href: shopProductHref(product.slug),
      products: thumbs,
      title: product.name_vi,
      stockLabel: outOfStock ? "Tạm hết hàng" : `Còn ${product.stock_qty} sản phẩm`,
      outOfStock,
      priceLabel: formatVnd(product.price_vnd),
      priceVnd: product.price_vnd,
      discountPercent: percent,
      pricePending,
      highlighted: product.slug === highlightSlug,
      disabled: outOfStock || pricePending || busyId === product.id,
      busy: busyId === product.id,
      added: addedId === product.id,
      onAdd: () => void add(product),
      groupBadge: section.badge,
      groupDifficulty: section.difficulty,
    });
  }

  return (
    <section className="shop-brand-copy space-y-8 pb-8">
      <CartAddedToast message={toast} />
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-slate-900 to-brand-900 px-6 py-9 text-white shadow-soft sm:px-10 sm:py-12">
        <div className="pointer-events-none absolute -top-24 right-0 h-64 w-64 rounded-full bg-brand-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-28 left-1/3 h-56 w-56 rounded-full bg-emerald-300/10 blur-3xl" />
        <div className="relative mx-auto max-w-2xl text-center">
            <h1 className="type-display flex flex-col items-center gap-1">
              <BrandWordmark snow />
              <span className="text-white">DỤNG CỤ</span>
            </h1>
            <div className="mt-6 flex flex-col items-stretch justify-center gap-2.5 sm:flex-row sm:items-center sm:gap-3">
              <button
                type="button"
                onClick={scrollToCatalog}
                className="inline-flex min-h-11 items-center justify-center rounded-xl bg-brand-500 px-5 py-3 text-sm font-bold text-white transition hover:bg-brand-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
              >
                Chọn dụng cụ
              </button>
              <Link
                href={exerciseBase}
                className="inline-flex min-h-11 items-center justify-center rounded-xl border border-white/20 bg-white/10 px-5 py-3 text-sm font-bold text-white transition hover:bg-white/15"
              >
                Xem kho bài tập
              </Link>
            </div>
          </div>
      </div>

      <section className="relative overflow-hidden rounded-[2rem] border border-brand-100 bg-gradient-to-br from-brand-50 via-white to-emerald-50 px-6 py-8 shadow-soft sm:px-10 sm:py-10">
        <div
          className="pointer-events-none absolute -right-16 -top-28 h-72 w-72 rounded-full bg-brand-200/45 blur-3xl"
          aria-hidden
        />
        <h2 className="type-display relative text-center text-slate-900 lg:whitespace-nowrap">
          Hướng dẫn tạo lịch tập 100 ngày khi sử dụng dụng cụ của <BrandWordmark />
        </h2>
        <div className="relative mt-8 grid items-center gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:gap-12">
          <div>
            <ol className="space-y-5">
              {HOW_STEPS.map((step, index) => (
                <li key={step.title} className="flex gap-4">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-600 text-xs font-bold text-white">
                    {index + 1}
                  </span>
                  <div className="flex min-w-0 flex-1 flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-3">
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-bold text-slate-900 sm:text-base">{step.title}</p>
                      <p className="mt-0.5 whitespace-pre-line text-sm leading-relaxed text-slate-800">
                        {brandRichText(step.description)}
                      </p>
                    </div>
                    {"href" in step && step.href ? (
                      <Link
                        href={step.href}
                        scroll
                        className="inline-flex min-h-10 w-full shrink-0 items-center justify-center whitespace-nowrap rounded-xl bg-brand-500 px-3 py-2 text-sm font-bold text-white transition hover:bg-brand-600 sm:w-auto sm:min-w-[8.5rem]"
                      >
                        {step.cta}
                      </Link>
                    ) : "scrollToCatalog" in step ? (
                      <button
                        type="button"
                        onClick={scrollToCatalog}
                        className="inline-flex min-h-10 w-full shrink-0 items-center justify-center whitespace-nowrap rounded-xl bg-brand-500 px-3 py-2 text-sm font-bold text-white transition hover:bg-brand-600 sm:w-auto sm:min-w-[8.5rem]"
                      >
                        {step.cta}
                      </button>
                    ) : null}
                  </div>
                </li>
              ))}
            </ol>
          </div>
          <div className="overflow-hidden rounded-2xl border border-brand-100 bg-white/90 shadow-sm">
            <div className="relative aspect-video w-full bg-slate-900">
              <iframe
                className="absolute inset-0 h-full w-full"
                src={youtubeEmbedSrc(media.shop_guide_youtube_id)}
                title="Hướng dẫn tạo lịch tập 100 ngày khi sử dụng dụng cụ của TAPTOT"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                allowFullScreen
                loading="lazy"
                referrerPolicy="strict-origin-when-cross-origin"
              />
            </div>
            <p className="px-4 py-3 text-center text-sm font-semibold text-slate-900">
              Cách tạo lịch khi nhận dụng cụ của <BrandWordmark />
            </p>
          </div>
        </div>
      </section>

      <div id="danh-sach-san-pham" className="scroll-mt-24">
        <div id="uu-dai" className="scroll-mt-24">
          <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
            <h2 className="type-title text-slate-900">Chọn dụng cụ phù hợp</h2>
            <Link
              href="/gio-hang"
              className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-900 transition hover:bg-slate-50 sm:w-auto"
            >
              <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden>
                <path d="M6 6h15l-1.5 9h-12zM6 6 5 3H2" />
                <circle cx="9" cy="20" r="1" />
                <circle cx="18" cy="20" r="1" />
              </svg>
              Xem giỏ hàng
            </Link>
          </div>
          {pushupDiscount && pushupDiscount.percent > 0 ? (
            <div className="mb-5 overflow-hidden rounded-2xl bg-gradient-to-br from-amber-400 via-orange-500 to-amber-600 px-5 py-4 text-white shadow-md ring-1 ring-amber-300">
              <p className="text-xs font-bold uppercase tracking-wider text-amber-50">Phần thưởng của bạn</p>
              <p className="mt-1 text-lg font-black leading-snug sm:text-2xl">
                {pushupDiscount.kind === "plank"
                  ? `Bạn được giảm ${formatDiscountPercent(pushupDiscount.percent)}% từ sự kiện plank.`
                  : `Bạn được giảm ${formatDiscountPercent(pushupDiscount.percent)}% từ sự kiện chống đẩy.`}
              </p>
            </div>
          ) : null}
        </div>

        {error && (
          <div role="alert" className="mb-4 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            Không tải được cửa hàng: {error}
          </div>
        )}
        {addError && (
          <div role="alert" className="mb-4 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {addError}
          </div>
        )}

        {loading ? (
          <div className="space-y-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="flex items-center gap-3 rounded-2xl border border-slate-100 bg-white p-3">
                <div className="h-[88px] w-[88px] animate-pulse rounded-xl bg-slate-100" />
                <div className="flex-1 space-y-2">
                  <div className="h-4 w-1/3 animate-pulse rounded bg-slate-100" />
                  <div className="h-3 w-1/4 animate-pulse rounded bg-slate-100" />
                </div>
              </div>
            ))}
          </div>
        ) : items.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-brand-200 bg-white py-16 text-center">
            <p className="font-bold text-slate-900">Cửa hàng đang cập nhật sản phẩm</p>
            <p className="mt-1 text-sm text-slate-700">Quay lại sau để xem các dụng cụ mới.</p>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-3">
            {displaySections.map((section) => (
              <div key={section.id} className="h-full">
                {section.products.map((product) => renderProductRow(product, section))}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
