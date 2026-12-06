"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import BrandMark from "@/components/BrandMark";
import BrandWordmark from "@/components/BrandWordmark";
import { brandRichText } from "@/components/brandRichText";
import { askAssistant, type AssistantHit } from "@/lib/assistantApi";
import { formatVnd } from "@/lib/labels";
import { orderPayableVnd } from "@/lib/shopMoney";
import { shopApi } from "@/lib/shopApi";
import { FALLBACK_CHAT_FAQS, fetchSiteFaqs, type SiteFaq } from "@/lib/siteFaqs";

const GAP_MS = 2000;
const PHONE_RE = /^0\d{9}$/;

type ChatChip = { label: string; text: string; action: string | null };

function chipsFrom(items: SiteFaq[]): ChatChip[] {
  return items
    .filter((item) => item.show_in_chat)
    .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
    .map((item, index) => ({
      label: `${index + 1}. ${item.question}`,
      text: item.question,
      action: item.action,
    }));
}

function AnswerBody({ body }: { body: string }) {
  const lines = body.split("\n").map((line) => line.trim()).filter(Boolean);
  const bullets = lines.every((line) => line.startsWith("• "));
  if (bullets && lines.length > 0) {
    return (
      <ul className="list-disc space-y-1 pl-4">
        {lines.map((line) => (
          <li key={line}>{line.slice(2)}</li>
        ))}
      </ul>
    );
  }
  return <p className="whitespace-pre-wrap">{body}</p>;
}

const STATUS_LABEL: Record<string, string> = {
  awaiting_confirm: "Chờ xác nhận",
  packing: "Đang đóng gói",
  shipping: "Đang giao",
  completed: "Hoàn thành",
  cancelled: "Đã hủy",
  returned: "Khách trả hàng",
  placed: "Chờ xác nhận",
};

type Bubble =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "bot"; hits: AssistantHit[] };

function newId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `chat-${Date.now()}`;
}

function guide(body: string): AssistantHit {
  return { kind: "guide", title: "", body };
}

export default function TaptotChat() {
  const [open, setOpen] = useState(false);
  const [menu, setMenu] = useState<ChatChip[]>(() => chipsFrom(FALLBACK_CHAT_FAQS));
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [trackOpen, setTrackOpen] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);
  const lastText = useRef("");
  const lastAt = useRef(0);
  const chatId = useRef("");

  useEffect(() => {
    const list = listRef.current;
    if (!list) return;
    list.scrollTop = list.scrollHeight;
  }, [bubbles, trackOpen]);

  useEffect(() => {
    let cancelled = false;
    void fetchSiteFaqs().then((rows) => {
      if (cancelled) return;
      const chips = chipsFrom(rows);
      if (chips.length) setMenu(chips);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  function pushBot(hits: AssistantHit[]) {
    setBubbles((prev) => [...prev, { id: newId(), role: "bot", hits }]);
  }

  function openPanel() {
    chatId.current = newId();
    lastText.current = "";
    lastAt.current = 0;
    setBubbles([]);
    setNote("");
    setTrackOpen(false);
    setBusy(false);
    setOpen(true);
  }

  async function send(raw: string, shown = raw) {
    const text = raw.trim();
    const label = shown.trim() || text;
    if (!text || busy) return;
    if (text === lastText.current) {
      setNote("Bạn vừa gửi câu này.");
      return;
    }
    if (Date.now() - lastAt.current < GAP_MS) {
      setNote("Đợi một chút rồi gửi tiếp.");
      return;
    }
    setNote("");
    setBusy(true);
    setBubbles((prev) => [...prev, { id: newId(), role: "user", text: label }]);
    try {
      if (!chatId.current) chatId.current = newId();
      const reply = await askAssistant(chatId.current, text);
      lastText.current = text;
      lastAt.current = Date.now();
      if (reply.hits.some((hit) => hit.action === "order_track")) setTrackOpen(true);
      pushBot(reply.hits);
    } catch (err) {
      const error = err as Error;
      pushBot([guide(error.message || "Không gửi được câu hỏi.")]);
    } finally {
      setBusy(false);
    }
  }

  function ask(text: string, shown = text, action?: string | null) {
    if (action === "order_track") setTrackOpen(true);
    void send(text, shown);
  }

  function linkLabel(hit: AssistantHit): string {
    if (hit.href === "/sukien") return "Mở sự kiện";
    if (hit.href === "/batdau") return "Mở trang bắt đầu";
    if (hit.href?.startsWith("/mua-dung-cu")) return "Xem dụng cụ";
    return "Xem thêm";
  }

  return (
    <>
      {open ? (
        <section
          className="fixed inset-x-3 bottom-40 z-[70] flex max-h-[min(32rem,calc(100vh-11rem))] flex-col overflow-hidden rounded-[2rem] border border-emerald-100 bg-[#FBFCFB] shadow-xl sm:inset-x-auto sm:right-4 sm:w-[24rem]"
          aria-label="Chat TAPTOT"
        >
          <div className="pointer-events-none absolute -left-16 top-10 h-40 w-40 rounded-full bg-brand-50 blur-3xl" />
          <div className="pointer-events-none absolute -right-10 bottom-8 h-44 w-44 rounded-full bg-emerald-50/80 blur-3xl" />
          <header className="relative flex items-center justify-between gap-3 border-b border-emerald-100/80 px-4 py-3">
            <BrandWordmark className="font-serif text-sm font-semibold" />
            <button
              type="button"
              className="grid h-8 w-8 place-items-center rounded-full text-slate-500 hover:bg-white"
              aria-label="Đóng chat"
              onClick={() => setOpen(false)}
            >
              ×
            </button>
          </header>

          <div ref={listRef} className="relative flex min-h-0 flex-1 flex-col overflow-y-auto px-3 py-3">
            <div className="mt-auto space-y-3">
            {bubbles.length === 0 ? (
              <p className="px-1 text-sm font-bold text-slate-800">Bạn cần hỏi gì?</p>
            ) : null}
            {bubbles.map((bubble) =>
              bubble.role === "user" ? (
                <p key={bubble.id} className="ml-8 rounded-2xl bg-emerald-50 px-3 py-2 text-sm text-emerald-950 ring-1 ring-emerald-100">
                  {bubble.text}
                </p>
              ) : (
                <div key={bubble.id} className="mr-6 space-y-2">
                  {bubble.hits.map((hit, index) => (
                    <article key={`${bubble.id}-${index}`} className="rounded-2xl border border-emerald-100 bg-white/90 px-3 py-2 text-sm text-slate-800">
                      {hit.title ? <p className="mb-1 font-semibold text-slate-900">{hit.title}</p> : null}
                      <AnswerBody body={hit.body} />
                      <div className="mt-2 flex flex-wrap gap-2">
                        {hit.href ? (
                          <Link
                            href={hit.href}
                            className="text-xs font-semibold text-brand-700"
                            onClick={(event) => {
                              const href = hit.href || "";
                              const hash = href.includes("#") ? href.slice(href.indexOf("#") + 1) : "";
                              const path = href.split("#")[0] || window.location.pathname;
                              if (hash && window.location.pathname === path) {
                                const target = document.getElementById(hash);
                                if (target) {
                                  event.preventDefault();
                                  target.scrollIntoView({ behavior: "smooth", block: "start" });
                                }
                              }
                              setOpen(false);
                            }}
                          >
                            {linkLabel(hit)}
                          </Link>
                        ) : null}
                      </div>
                    </article>
                  ))}
                </div>
              ),
            )}
            {trackOpen ? (
              <TrackPanel
                onClose={() => setTrackOpen(false)}
                onDone={(text) => {
                  setTrackOpen(false);
                  pushBot([guide(text)]);
                }}
              />
            ) : null}
            </div>
          </div>

          <div className="relative border-t border-emerald-100/80 px-3 py-3">
            {note ? <p className="mb-2 text-xs text-rose-600">{note}</p> : null}
            <div className="flex flex-col gap-1.5">
              {menu.map((chip) => (
                <button
                  key={chip.text}
                  type="button"
                  disabled={busy}
                  className="rounded-xl border border-emerald-100 bg-white px-3 py-2 text-left text-xs font-semibold text-slate-700 hover:border-brand-300 hover:text-brand-700 disabled:opacity-50"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => ask(chip.text, chip.label, chip.action)}
                >
                  {chip.label}
                </button>
              ))}
            </div>
          </div>
        </section>
      ) : null}

      <button
        type="button"
        className="fixed bottom-24 right-4 z-[70] flex items-center gap-2 md:bottom-6"
        aria-label={open ? "Đóng chat TAPTOT" : "Trao đổi với TAPTOT"}
        aria-expanded={open}
        onClick={() => (open ? setOpen(false) : openPanel())}
      >
        {open ? null : (
          <span className="chat-invite rounded-xl border border-emerald-100 bg-white/95 px-3 py-1.5 text-xs font-semibold text-slate-800 shadow-md">
            {brandRichText("Trao đổi với TAPTOT")}
          </span>
        )}
        <span className="chat-fab grid h-14 w-14 place-items-center overflow-hidden rounded-full bg-white shadow-md ring-1 ring-emerald-100">
          <BrandMark className="h-14 w-14" />
        </span>
      </button>
    </>
  );
}

function TrackPanel({ onClose, onDone }: { onClose: () => void; onDone: (text: string) => void }) {
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function track() {
    const normalized = phone.replace(/\D/g, "");
    const publicCode = code.trim().toUpperCase();
    if (!PHONE_RE.test(normalized) || !publicCode.startsWith("TAPTOT-")) {
      setError("Nhập số điện thoại và mã đơn dạng TAPTOT-…");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const order = await shopApi.trackOrder(normalized, publicCode);
      const status = STATUS_LABEL[order.order_status] || order.order_status;
      onDone(`Đơn ${order.public_code || publicCode}: ${status}. Tổng ${formatVnd(orderPayableVnd(order))}.`);
    } catch (err) {
      setError((err as Error).message || "Không thấy đơn.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-2xl border border-emerald-100 bg-white p-3 text-sm">
      <div className="mb-2 flex items-center justify-between">
        <p className="font-semibold text-slate-900">Xem đơn</p>
        <button type="button" className="text-xs text-slate-500" onClick={onClose}>
          Đóng
        </button>
      </div>
      <div className="space-y-2">
        <input className="w-full rounded-xl border border-slate-200 px-3 py-2" placeholder="Số điện thoại" value={phone} onChange={(event) => setPhone(event.target.value)} />
        <input className="w-full rounded-xl border border-slate-200 px-3 py-2" placeholder="Mã TAPTOT-…" value={code} onChange={(event) => setCode(event.target.value)} />
      </div>
      {error ? <p className="mt-2 text-xs text-rose-600">{error}</p> : null}
      <button type="button" disabled={busy} className="mt-3 rounded-xl bg-brand-600 px-3 py-2 text-xs font-bold text-white disabled:opacity-50" onClick={() => void track()}>
        Tra cứu
      </button>
    </div>
  );
}
