"use client";

import type { SiteCopy } from "@/lib/sitePageMedia";

type Pane = "home" | "about" | "contact" | "shop" | "events" | "challenge" | "nav" | "footer";

function Field({
  label,
  value,
  onChange,
  rows,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  rows?: number;
}) {
  const className = "mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm font-normal";
  return (
    <label className="block text-sm font-semibold">
      {label}
      {rows ? (
        <textarea className={className} rows={rows} value={value} onChange={(e) => onChange(e.target.value)} />
      ) : (
        <input className={className} value={value} onChange={(e) => onChange(e.target.value)} />
      )}
    </label>
  );
}

export default function SiteCopyEditor({
  pane,
  copy,
  onChange,
}: {
  pane: Pane;
  copy: SiteCopy;
  onChange: (copy: SiteCopy) => void;
}) {
  function patch<K extends keyof SiteCopy>(key: K, value: SiteCopy[K]) {
    onChange({ ...copy, [key]: value });
  }

  if (pane === "home") {
    const home = copy.home;
    return (
      <section className="mt-4 space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold">Chữ trang chủ</h2>
        <Field label="Tiêu đề khối 999k" value={home.offer_title} rows={2} onChange={(offer_title) => patch("home", { ...home, offer_title })} />
        <Field label="Nút xem dụng cụ" value={home.offer_primary} onChange={(offer_primary) => patch("home", { ...home, offer_primary })} />
        <Field label="Nhãn sự kiện" value={home.offer_badge} onChange={(offer_badge) => patch("home", { ...home, offer_badge })} />
        <Field label="Mô tả sự kiện" value={home.offer_blurb} rows={2} onChange={(offer_blurb) => patch("home", { ...home, offer_blurb })} />
        <Field label="Nút thử sức" value={home.offer_secondary} onChange={(offer_secondary) => patch("home", { ...home, offer_secondary })} />
        {home.steps.map((step, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-slate-100 p-3">
            <p className="text-sm font-bold">Bước {index + 1}</p>
            <Field label="Tiêu đề" value={step.title} onChange={(title) => {
              const steps = home.steps.map((item, i) => (i === index ? { ...item, title } : item));
              patch("home", { ...home, steps });
            }} />
            <Field label="Mô tả" value={step.description} rows={3} onChange={(description) => {
              const steps = home.steps.map((item, i) => (i === index ? { ...item, description } : item));
              patch("home", { ...home, steps });
            }} />
            <Field label="Nút" value={step.cta} onChange={(cta) => {
              const steps = home.steps.map((item, i) => (i === index ? { ...item, cta } : item));
              patch("home", { ...home, steps });
            }} />
          </div>
        ))}
        {home.why.map((card, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-slate-100 p-3">
            <p className="text-sm font-bold">Vì sao chọn {index + 1}</p>
            <Field label="Tiêu đề" value={card.title} onChange={(title) => {
              const why = home.why.map((item, i) => (i === index ? { ...item, title } : item));
              patch("home", { ...home, why });
            }} />
            <Field label="Mô tả" value={card.description} rows={3} onChange={(description) => {
              const why = home.why.map((item, i) => (i === index ? { ...item, description } : item));
              patch("home", { ...home, why });
            }} />
            <Field label="Nút" value={card.cta} onChange={(cta) => {
              const why = home.why.map((item, i) => (i === index ? { ...item, cta } : item));
              patch("home", { ...home, why });
            }} />
          </div>
        ))}
        <Field label="Câu kêu gọi cuối" value={home.closing_title} onChange={(closing_title) => patch("home", { ...home, closing_title })} />
        <Field label="Nút câu kêu gọi" value={home.closing_cta} onChange={(closing_cta) => patch("home", { ...home, closing_cta })} />
      </section>
    );
  }

  if (pane === "about") {
    const about = copy.about;
    return (
      <section className="mt-4 space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold">Chữ Về TAPTOT</h2>
        {about.sections.map((section, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-slate-100 p-3">
            <Field label={`Mục ${index + 1}`} value={section.title} onChange={(title) => {
              const sections = about.sections.map((item, i) => (i === index ? { ...item, title } : item));
              patch("about", { ...about, sections });
            }} />
            <Field label="Đoạn văn" value={section.body} rows={4} onChange={(body) => {
              const sections = about.sections.map((item, i) => (i === index ? { ...item, body } : item));
              patch("about", { ...about, sections });
            }} />
          </div>
        ))}
        {about.people.map((person, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-slate-100 p-3">
            <Field label="Vai trò" value={person.role} onChange={(role) => {
              const people = about.people.map((item, i) => (i === index ? { ...item, role } : item));
              patch("about", { ...about, people });
            }} />
            <Field label="Tên" value={person.name} onChange={(name) => {
              const people = about.people.map((item, i) => (i === index ? { ...item, name } : item));
              patch("about", { ...about, people });
            }} />
            <Field label="Giới thiệu" value={person.bio} rows={3} onChange={(bio) => {
              const people = about.people.map((item, i) => (i === index ? { ...item, bio } : item));
              patch("about", { ...about, people });
            }} />
          </div>
        ))}
      </section>
    );
  }

  if (pane === "contact") {
    const contact = copy.contact;
    return (
      <section className="mt-4 space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold">Chữ huấn luyện viên</h2>
        <Field label="Dòng nhỏ" value={contact.kicker} onChange={(kicker) => patch("contact", { ...contact, kicker })} />
        <Field label="Tên" value={contact.name} onChange={(name) => patch("contact", { ...contact, name })} />
        <Field label="Chức danh" value={contact.role} onChange={(role) => patch("contact", { ...contact, role })} />
        <Field label="Giới thiệu" value={contact.bio} rows={4} onChange={(bio) => patch("contact", { ...contact, bio })} />
      </section>
    );
  }

  if (pane === "shop") {
    const shop = copy.shop;
    return (
      <section className="mt-4 space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold">Chữ dụng cụ</h2>
        <Field label="Tiêu đề hướng dẫn" value={shop.guide_title} rows={2} onChange={(guide_title) => patch("shop", { ...shop, guide_title })} />
        <Field label="Dòng dưới video" value={shop.video_caption} onChange={(video_caption) => patch("shop", { ...shop, video_caption })} />
        <Field label="Tiêu đề danh sách" value={shop.catalog_title} onChange={(catalog_title) => patch("shop", { ...shop, catalog_title })} />
        {shop.steps.map((step, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-slate-100 p-3">
            <p className="text-sm font-bold">Bước {index + 1}</p>
            <Field label="Tiêu đề" value={step.title} onChange={(title) => {
              const steps = shop.steps.map((item, i) => (i === index ? { ...item, title } : item));
              patch("shop", { ...shop, steps });
            }} />
            <Field label="Mô tả" value={step.description} rows={2} onChange={(description) => {
              const steps = shop.steps.map((item, i) => (i === index ? { ...item, description } : item));
              patch("shop", { ...shop, steps });
            }} />
            <Field label="Nút" value={step.cta} onChange={(cta) => {
              const steps = shop.steps.map((item, i) => (i === index ? { ...item, cta } : item));
              patch("shop", { ...shop, steps });
            }} />
          </div>
        ))}
      </section>
    );
  }

  if (pane === "events") {
    const events = copy.events;
    return (
      <section className="mt-4 space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold">Chữ sự kiện</h2>
        <p className="text-sm text-slate-500">Đồng hồ 15 giây, 1 phút và 5 giây trong bài vẫn giữ nguyên. Chỉ câu hiển thị đổi.</p>
        {events.cards.map((card, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-slate-100 p-3">
            <Field label="Tên thẻ" value={card.title} onChange={(title) => {
              const cards = events.cards.map((item, i) => (i === index ? { ...item, title } : item));
              patch("events", { ...events, cards });
            }} />
            <Field label="Mô tả" value={card.summary} rows={2} onChange={(summary) => {
              const cards = events.cards.map((item, i) => (i === index ? { ...item, summary } : item));
              patch("events", { ...events, cards });
            }} />
            <Field label="Mức thưởng" value={card.reward} onChange={(reward) => {
              const cards = events.cards.map((item, i) => (i === index ? { ...item, reward } : item));
              patch("events", { ...events, cards });
            }} />
            <label className="inline-flex items-center gap-2 text-sm font-semibold text-slate-700">
              <input
                type="checkbox"
                checked={card.visible !== false}
                onChange={(event) => {
                  const visible = event.target.checked;
                  const cards = events.cards.map((item, i) => (i === index ? { ...item, visible } : item));
                  patch("events", { ...events, cards });
                }}
              />
              Hiện trên trang sự kiện
            </label>
          </div>
        ))}
        <RuleFields
          title="Chống đẩy"
          rules={events.pushup}
          extraLabel="Dòng không làm gì"
          extraKey="idle"
          onChange={(pushup) => patch("events", { ...events, pushup })}
        />
        <RuleFields
          title="Plank"
          rules={events.plank}
          extraLabel="Dòng vỡ form"
          extraKey="form"
          onChange={(plank) => patch("events", { ...events, plank })}
        />
      </section>
    );
  }

  if (pane === "challenge") {
    const challenge = copy.challenge;
    return (
      <section className="mt-4 space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold">Chữ thử thách 100 ngày</h2>
        <Field label="Tiêu đề vì sao" value={challenge.why_title} onChange={(why_title) => patch("challenge", { ...challenge, why_title })} />
        <Field label="Đoạn vì sao" value={challenge.why_body} rows={3} onChange={(why_body) => patch("challenge", { ...challenge, why_body })} />
        <Field label="Tiêu đề giai đoạn" value={challenge.phases_heading} onChange={(phases_heading) => patch("challenge", { ...challenge, phases_heading })} />
        {challenge.phases.map((phase, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-slate-100 p-3">
            <Field label="Tuần" value={phase.weeks} onChange={(weeks) => {
              const phases = challenge.phases.map((item, i) => (i === index ? { ...item, weeks } : item));
              patch("challenge", { ...challenge, phases });
            }} />
            <Field label="Tiêu đề" value={phase.title} onChange={(title) => {
              const phases = challenge.phases.map((item, i) => (i === index ? { ...item, title } : item));
              patch("challenge", { ...challenge, phases });
            }} />
            <Field label="Mô tả" value={phase.description} rows={2} onChange={(description) => {
              const phases = challenge.phases.map((item, i) => (i === index ? { ...item, description } : item));
              patch("challenge", { ...challenge, phases });
            }} />
          </div>
        ))}
        <Field label="Tiêu đề lợi ích" value={challenge.benefits_heading} onChange={(benefits_heading) => patch("challenge", { ...challenge, benefits_heading })} />
        {challenge.benefits.map((benefit, index) => (
          <div key={index} className="space-y-2 rounded-xl border border-slate-100 p-3">
            <Field label="Tiêu đề" value={benefit.title} onChange={(title) => {
              const benefits = challenge.benefits.map((item, i) => (i === index ? { ...item, title } : item));
              patch("challenge", { ...challenge, benefits });
            }} />
            <Field label="Mô tả" value={benefit.description} rows={3} onChange={(description) => {
              const benefits = challenge.benefits.map((item, i) => (i === index ? { ...item, description } : item));
              patch("challenge", { ...challenge, benefits });
            }} />
          </div>
        ))}
        <Field label="Tiêu đề dành cho ai" value={challenge.who_heading} onChange={(who_heading) => patch("challenge", { ...challenge, who_heading })} />
        {challenge.who.map((line, index) => (
          <Field key={index} label={`Dòng ${index + 1}`} value={line} rows={2} onChange={(next) => {
            const who = challenge.who.map((item, i) => (i === index ? next : item));
            patch("challenge", { ...challenge, who });
          }} />
        ))}
      </section>
    );
  }

  if (pane === "nav") {
    const nav = copy.nav;
    const fields: Array<[keyof SiteCopy["nav"], string]> = [
      ["start", "Bắt đầu"],
      ["about", "Về TAPTOT"],
      ["shop", "Dụng cụ"],
      ["explore", "Khám phá"],
      ["explore_exercises", "Kho bài tập"],
      ["explore_foods", "Kho thực phẩm"],
      ["explore_knowledge", "Kho kiến thức"],
      ["community", "Cộng đồng"],
      ["community_trainer", "Huấn luyện viên"],
      ["community_events", "Sự kiện"],
      ["community_challenge", "Thử thách 100 ngày"],
      ["community_calories", "Máy tính calo"],
      ["community_feedback", "Góp ý"],
      ["community_faq", "Câu hỏi thường gặp"],
    ];
    return (
      <section className="mt-4 space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-bold">Nhãn menu</h2>
        <p className="text-sm text-slate-500">Đường dẫn các mục giữ nguyên.</p>
        {fields.map(([key, label]) => (
          <Field key={key} label={label} value={nav[key]} onChange={(value) => patch("nav", { ...nav, [key]: value })} />
        ))}
      </section>
    );
  }

  const footer = copy.footer;
  return (
    <section className="mt-4 space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
      <h2 className="text-lg font-bold">Chữ hiện ở footer</h2>
      <Field label="Điện thoại" value={footer.phone} onChange={(phone) => patch("footer", { ...footer, phone })} />
      <Field label="Email" value={footer.email} onChange={(email) => patch("footer", { ...footer, email })} />
      <Field label="Facebook" value={footer.facebook} onChange={(facebook) => patch("footer", { ...footer, facebook })} />
      <Field label="TikTok" value={footer.tiktok} onChange={(tiktok) => patch("footer", { ...footer, tiktok })} />
    </section>
  );
}

function RuleFields<T extends SiteCopy["events"]["pushup"] | SiteCopy["events"]["plank"]>({
  title,
  rules,
  extraLabel,
  extraKey,
  onChange,
}: {
  title: string;
  rules: T;
  extraLabel: string;
  extraKey: "idle" | "form";
  onChange: (rules: T) => void;
}) {
  return (
    <div className="space-y-2 rounded-xl border border-slate-100 p-3">
      <p className="text-sm font-bold">{title}</p>
      <Field label="Tiêu đề" value={rules.heading} onChange={(heading) => onChange({ ...rules, heading })} />
      <Field label="Chuẩn bị" value={rules.prep} rows={2} onChange={(prep) => onChange({ ...rules, prep })} />
      <Field
        label={extraLabel}
        value={String(rules[extraKey as keyof T] || "")}
        rows={2}
        onChange={(value) => onChange({ ...rules, [extraKey]: value })}
      />
      <Field label="Bắt đầu" value={rules.start} rows={2} onChange={(start) => onChange({ ...rules, start })} />
      <Field label="Cách đặt camera" value={rules.camera_title} onChange={(camera_title) => onChange({ ...rules, camera_title })} />
      {rules.camera.map((line, index) => (
        <Field
          key={index}
          label={`Camera ${index + 1}`}
          value={line}
          rows={2}
          onChange={(next) => onChange({ ...rules, camera: rules.camera.map((item, i) => (i === index ? next : item)) })}
        />
      ))}
    </div>
  );
}
