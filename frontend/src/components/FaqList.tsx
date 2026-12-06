import Link from "next/link";
import { brandRichText } from "@/components/brandRichText";
import type { SiteFaq } from "@/lib/siteFaqs";

function AnswerBody({ body }: { body: string }) {
  const lines = body.split("\n").map((line) => line.trim()).filter(Boolean);
  const bullets = lines.length > 0 && lines.every((line) => line.startsWith("• "));
  if (bullets) {
    return (
      <ul className="list-disc space-y-1 pl-4">
        {lines.map((line) => (
          <li key={line}>{brandRichText(line.slice(2))}</li>
        ))}
      </ul>
    );
  }
  return <p className="whitespace-pre-wrap">{brandRichText(body)}</p>;
}

function FaqItems({ items }: { items: SiteFaq[] }) {
  if (items.length === 0) {
    return <p className="text-center text-sm text-slate-500">Chưa có câu hỏi.</p>;
  }
  return (
    <div className="space-y-3">
      {items.map((item) => (
        <details
          key={item.id}
          className="group rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-soft open:border-brand-200 open:bg-brand-50/40"
        >
          <summary className="cursor-pointer list-none font-semibold text-slate-900 marker:content-none [&::-webkit-details-marker]:hidden">
            <span className="flex items-start justify-between gap-4">
              <span>{item.question}</span>
              <svg
                className="mt-1 h-4 w-4 shrink-0 text-slate-400 transition group-open:rotate-180 group-open:text-brand-700"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                aria-hidden
              >
                <path d="m6 9 6 6 6-6" />
              </svg>
            </span>
          </summary>
          <div className="mt-3 border-t border-brand-100 pt-3 text-sm leading-relaxed text-slate-600">
            <AnswerBody body={item.answer} />
            {item.href ? (
              <Link
                href={item.href}
                className="mt-4 inline-flex min-h-10 items-center rounded-xl bg-brand-600 px-4 text-sm font-bold text-white transition hover:bg-brand-700"
              >
                Xem thêm
              </Link>
            ) : null}
          </div>
        </details>
      ))}
    </div>
  );
}

export default function FaqList({ items, plain = false }: { items: SiteFaq[]; plain?: boolean }) {
  if (plain) return <FaqItems items={items} />;
  return (
    <section id="cau-hoi-thuong-gap" className="rounded-[2rem] border border-slate-100 bg-white px-6 py-8 shadow-soft sm:px-10 sm:py-10">
      <div className="mb-6 text-center sm:mb-8">
        <h2 className="type-display text-slate-900">Câu hỏi thường gặp</h2>
      </div>
      <div className="mx-auto max-w-3xl">
        <FaqItems items={items} />
      </div>
    </section>
  );
}
