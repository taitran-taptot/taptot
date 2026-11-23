"use client";

import { useState } from "react";
import { viNum } from "@/lib/labels";
import type { CookedMacros, YieldPortion } from "@/lib/types";

export const COOKED_NUTRITION_NOTE =
  "Số liệu tính từ khối lượng nguyên liệu sống được ăn. Nước thêm vào hoặc nước bốc hơi làm thành phẩm nặng hơn hoặc nhẹ hơn, nên calo trên 100g sau khi nấu khác định lượng, nhưng tổng calo và macro cả mẻ giữ nguyên. Xương ninh nước dùng không được cộng vào calo vì phần xương không ăn. Mỡ và tủy tan vào nước dùng chưa được ước lượng.";

const GENERIC_SOURCE_TITLE =
  "Định lượng theo công thức trong bài. Dinh dưỡng lấy từ bảng per 100g của nguyên liệu sống, không ước lượng thêm sau khi nấu.";

function visibleSourceTitle(title?: string | null): string | null {
  const text = (title || "").trim();
  if (!text || text === GENERIC_SOURCE_TITLE) return null;
  return text;
}

function MacroLines({ data }: { data: CookedMacros }) {
  return (
    <div className="mt-2 space-y-1 text-sm">
      <div className="flex justify-between">
        <span className="text-slate-500">Calo</span>
        <span className="font-semibold">{viNum(data.calories)} calo</span>
      </div>
      <div className="flex justify-between">
        <span className="text-slate-500">Đạm</span>
        <span className="font-semibold">{viNum(data.protein_g)}g</span>
      </div>
      <div className="flex justify-between">
        <span className="text-slate-500">Tinh bột</span>
        <span className="font-semibold">{viNum(data.carbs_g)}g</span>
      </div>
      <div className="flex justify-between">
        <span className="text-slate-500">Chất béo</span>
        <span className="font-semibold">{viNum(data.fat_g)}g</span>
      </div>
    </div>
  );
}

export default function CookedNutritionPanel({
  batch,
  serving,
  per100,
  portions,
  yieldNote,
  sourceTitle,
  sourceUrl,
  note = COOKED_NUTRITION_NOTE,
}: {
  batch: CookedMacros | null;
  serving: CookedMacros | null;
  per100: CookedMacros | null;
  portions?: YieldPortion[];
  yieldNote?: string | null;
  sourceTitle?: string | null;
  sourceUrl?: string | null;
  note?: string | null;
}) {
  const [k, setK] = useState(1);
  const slices = portions || [];
  const active = slices.find((row) => row.k === k) || slices[0] || null;
  const source = visibleSourceTitle(sourceTitle);

  return (
    <section className="mt-6 rounded-2xl bg-white p-5 shadow-soft">
      <h2 className="text-lg font-bold">Dinh dưỡng thành phẩm</h2>
      {note ? <p className="mt-2 text-sm leading-relaxed text-slate-600">{note}</p> : null}
      {yieldNote ? <p className="mt-2 text-sm text-slate-600">{yieldNote}</p> : null}
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        {batch ? (
          <div className="rounded-xl bg-slate-50 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Cả mẻ</p>
            <MacroLines data={batch} />
          </div>
        ) : null}
        {serving ? (
          <div className="rounded-xl bg-slate-50 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              1 suất{serving.grams ? ` · ${viNum(serving.grams)}g` : ""}
            </p>
            <MacroLines data={serving} />
          </div>
        ) : null}
        {per100 ? (
          <div className="rounded-xl bg-slate-50 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">100g đã nấu</p>
            <MacroLines data={per100} />
          </div>
        ) : null}
      </div>
      {slices.length > 1 ? (
        <div className="mt-4">
          <p className="text-sm font-semibold text-slate-700">Ăn một phần mẻ</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {slices.map((row) => (
              <button
                key={row.label}
                type="button"
                onClick={() => setK(row.k)}
                className={`rounded-full px-3 py-1.5 text-sm font-bold ${
                  active?.k === row.k ? "bg-brand-500 text-white" : "bg-slate-100 text-slate-700"
                }`}
              >
                {row.label}
              </button>
            ))}
          </div>
          {active ? (
            <p className="mt-2 text-sm text-slate-700">
              {active.label} mẻ · {viNum(active.grams)}g · {viNum(active.calories)} calo · Đạm{" "}
              {viNum(active.protein_g)}g · Tinh bột {viNum(active.carbs_g)}g · Béo {viNum(active.fat_g)}g
            </p>
          ) : null}
        </div>
      ) : null}
      {source ? (
        <p className="mt-4 text-xs leading-relaxed text-slate-500">
          Nguồn: {source}
          {sourceUrl ? (
            <>
              {" "}
              <a href={sourceUrl} className="font-semibold text-brand-700 hover:underline" target="_blank" rel="noreferrer">
                Xem nguồn
              </a>
            </>
          ) : null}
        </p>
      ) : null}
    </section>
  );
}
