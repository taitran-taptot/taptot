import { apiFetch } from "./http";

export type SiteFaq = {
  id: number;
  question: string;
  answer: string;
  href: string | null;
  show_in_chat: boolean;
  action: string | null;
  sort_order: number;
};

export type SiteFaqInput = {
  question: string;
  answer: string;
  href: string | null;
  show_in_chat: boolean;
  action: string | null;
  sort_order: number;
};

export const FALLBACK_CHAT_FAQS: SiteFaq[] = [
  {
    id: -1,
    question: "Cách tham gia sự kiện giảm giá",
    answer: "",
    href: "/sukien",
    show_in_chat: true,
    action: null,
    sort_order: 1,
  },
  {
    id: -2,
    question: "Cách đặt hàng",
    answer: "",
    href: "/mua-dung-cu#danh-sach-san-pham",
    show_in_chat: true,
    action: null,
    sort_order: 2,
  },
  {
    id: -3,
    question: "Cách tra cứu đơn hàng",
    answer: "",
    href: null,
    show_in_chat: true,
    action: "order_track",
    sort_order: 3,
  },
  {
    id: -4,
    question: "Cách tạo lịch thử thách 100 ngày",
    answer: "",
    href: "/batdau",
    show_in_chat: true,
    action: null,
    sort_order: 4,
  },
];

export async function fetchSiteFaqs(): Promise<SiteFaq[]> {
  try {
    const data = await apiFetch<{ items?: SiteFaq[] }>("/site/faqs", {}, { auth: false, requireAuth: false });
    return Array.isArray(data.items) ? data.items : [];
  } catch {
    return [];
  }
}

const auth = { auth: true as const };

export const siteFaqsApi = {
  create: (body: SiteFaqInput) =>
    apiFetch<SiteFaq>("/admin/site/faqs", { method: "POST", body: JSON.stringify(body) }, auth),
  update: (id: number, body: SiteFaqInput) =>
    apiFetch<SiteFaq>(`/admin/site/faqs/${id}`, { method: "PUT", body: JSON.stringify(body) }, auth),
  remove: (id: number) =>
    apiFetch<{ ok: boolean }>(`/admin/site/faqs/${id}`, { method: "DELETE" }, auth),
};
