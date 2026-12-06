"use client";

import { useCallback, useEffect, useState } from "react";
import { adminFoodsApi, type AdminFood } from "@/lib/adminFoodsApi";
import { api } from "@/lib/api";
import { mediaUrl } from "@/lib/labels";
import type { FoodCategory } from "@/lib/types";

type Draft = {
  kcal: string;
  protein: string;
  carbs: string;
  fat: string;
};

const PAGE_SIZE = 20;

function fmt(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(Number(value))) return "";
  const rounded = Math.round(Number(value) * 100) / 100;
  return String(rounded);
}

function draftOf(row: AdminFood): Draft {
  return {
    kcal: fmt(row.kcal_100g),
    protein: fmt(row.protein_100g),
    carbs: fmt(row.carbs_100g),
    fat: fmt(row.fat_100g),
  };
}

function readMacro(raw: string, label: string): number {
  const text = raw.trim().replace(",", ".");
  if (!text) throw new Error(`Nhập ${label}.`);
  const value = Number(text);
  if (!Number.isFinite(value) || value < 0) throw new Error(`${label} phải là số từ 0 trở lên.`);
  return Math.round(value * 100) / 100;
}

function sameDraft(a: Draft, b: Draft): boolean {
  return a.kcal === b.kcal && a.protein === b.protein && a.carbs === b.carbs && a.fat === b.fat;
}

export default function CtvFoodMacroPanel() {
  const [categories, setCategories] = useState<FoodCategory[]>([]);
  const [items, setItems] = useState<AdminFood[]>([]);
  const [drafts, setDrafts] = useState<Record<number, Draft>>({});
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [categoryId, setCategoryId] = useState<number | "">("");
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [savingId, setSavingId] = useState<number | null>(null);
  const [rowError, setRowError] = useState<Record<number, string>>({});
  const [savedId, setSavedId] = useState<number | null>(null);

  useEffect(() => {
    api
      .foodCategories()
      .then((data) => setCategories(data.items || []))
      .catch(() => {});
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await adminFoodsApi.list({
        page,
        page_size: PAGE_SIZE,
        q: query,
        category_id: categoryId,
        status: "active",
      });
      const rows = data.items || [];
      setItems(rows);
      setDrafts(Object.fromEntries(rows.map((row) => [row.id, draftOf(row)])));
      setTotal(data.total || 0);
      setPages(data.pages || 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không tải được kho món");
    } finally {
      setLoading(false);
    }
  }, [page, query, categoryId]);

  useEffect(() => {
    void load();
  }, [load]);

  function search(event: React.FormEvent) {
    event.preventDefault();
    setPage(1);
    setQuery(q.trim());
  }

  function setField(id: number, key: keyof Draft, value: string) {
    setSavedId((current) => (current === id ? null : current));
    setRowError((current) => ({ ...current, [id]: "" }));
    setDrafts((current) => ({
      ...current,
      [id]: { ...(current[id] ?? { kcal: "", protein: "", carbs: "", fat: "" }), [key]: value },
    }));
  }

  async function save(row: AdminFood) {
    const draft = drafts[row.id] ?? draftOf(row);
    setSavingId(row.id);
    setRowError((current) => ({ ...current, [row.id]: "" }));
    try {
      const updated = await adminFoodsApi.update(row.id, {
        kcal_100g: readMacro(draft.kcal, "calo"),
        protein_100g: readMacro(draft.protein, "đạm"),
        carbs_100g: readMacro(draft.carbs, "tinh bột"),
        fat_100g: readMacro(draft.fat, "chất béo"),
      });
      setItems((current) => current.map((item) => (item.id === row.id ? { ...item, ...updated } : item)));
      setDrafts((current) => ({ ...current, [row.id]: draftOf(updated) }));
      setSavedId(row.id);
    } catch (err) {
      setRowError((current) => ({
        ...current,
        [row.id]: err instanceof Error ? err.message : "Không lưu được",
      }));
    } finally {
      setSavingId(null);
    }
  }

  return (
    <section className="space-y-4">
      <div>
        <h1 className="type-display">Kho món</h1>
        <p className="mt-1 text-sm text-slate-500">
          Sửa calo và macro trên 100 g trong kho món chung. Ảnh và tên món giữ nguyên.
        </p>
      </div>

      <form onSubmit={search} className="flex flex-col gap-2 rounded-2xl bg-white p-3 shadow-soft sm:flex-row">
        <input
          value={q}
          onChange={(event) => setQ(event.target.value)}
          placeholder="Tìm món, ví dụ cơm, trứng, ức gà"
          aria-label="Tìm món"
          className="field min-w-0 flex-1"
        />
        <select
          value={categoryId}
          aria-label="Nhóm món"
          onChange={(event) => {
            setCategoryId(event.target.value ? Number(event.target.value) : "");
            setPage(1);
          }}
          className="field sm:w-48"
        >
          <option value="">Mọi nhóm</option>
          {categories.map((category) => (
            <option key={category.id} value={category.id}>
              {category.name_vi}
            </option>
          ))}
        </select>
        <button type="submit" className="rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-bold text-white">
          Tìm
        </button>
      </form>

      {error && <p className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-600">{error}</p>}

      <div className="overflow-hidden rounded-2xl bg-white shadow-soft">
        {loading && <p className="px-4 py-8 text-sm text-slate-500">Đang tải kho món…</p>}
        {!loading && items.length === 0 && (
          <p className="px-4 py-8 text-center text-sm text-slate-500">Không có món nào khớp.</p>
        )}
        {!loading && items.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold text-slate-500">
                <tr>
                  <th className="px-3 py-2.5">Món</th>
                  <th className="w-24 px-2 py-2.5">Calo</th>
                  <th className="w-24 px-2 py-2.5">Đạm (g)</th>
                  <th className="w-24 px-2 py-2.5">Tinh bột (g)</th>
                  <th className="w-24 px-2 py-2.5">Chất béo (g)</th>
                  <th className="w-28 px-3 py-2.5" />
                </tr>
              </thead>
              <tbody>
                {items.map((row) => {
                  const draft = drafts[row.id] ?? draftOf(row);
                  const dirty = !sameDraft(draft, draftOf(row));
                  const image = mediaUrl(row.image_url);
                  return (
                    <tr key={row.id} className="border-t border-slate-100">
                      <td className="px-3 py-2">
                        <div className="flex items-center gap-2">
                          <div className="h-9 w-9 shrink-0 overflow-hidden rounded-lg bg-slate-100">
                            {image ? (
                              <img src={image} alt="" className="h-full w-full object-cover" />
                            ) : (
                              <div className="flex h-full w-full items-center justify-center text-xs font-bold text-slate-400">
                                {row.name_vi.slice(0, 1)}
                              </div>
                            )}
                          </div>
                          <span className="font-semibold text-slate-900">{row.name_vi}</span>
                        </div>
                        {rowError[row.id] && <p className="mt-1 text-xs text-rose-600">{rowError[row.id]}</p>}
                      </td>
                      <td className="px-2 py-2">
                        <input
                          inputMode="decimal"
                          aria-label={`Calo ${row.name_vi}`}
                          value={draft.kcal}
                          onChange={(event) => setField(row.id, "kcal", event.target.value)}
                          className="field"
                        />
                      </td>
                      <td className="px-2 py-2">
                        <input
                          inputMode="decimal"
                          aria-label={`Đạm ${row.name_vi}`}
                          value={draft.protein}
                          onChange={(event) => setField(row.id, "protein", event.target.value)}
                          className="field"
                        />
                      </td>
                      <td className="px-2 py-2">
                        <input
                          inputMode="decimal"
                          aria-label={`Tinh bột ${row.name_vi}`}
                          value={draft.carbs}
                          onChange={(event) => setField(row.id, "carbs", event.target.value)}
                          className="field"
                        />
                      </td>
                      <td className="px-2 py-2">
                        <input
                          inputMode="decimal"
                          aria-label={`Chất béo ${row.name_vi}`}
                          value={draft.fat}
                          onChange={(event) => setField(row.id, "fat", event.target.value)}
                          className="field"
                        />
                      </td>
                      <td className="px-3 py-2 text-right">
                        {savedId === row.id && !dirty && (
                          <p className="mb-1 text-xs font-semibold text-brand-700">Đã lưu</p>
                        )}
                        <button
                          type="button"
                          disabled={!dirty || savingId === row.id}
                          onClick={() => void save(row)}
                          className="rounded-lg bg-brand-500 px-3 py-1.5 text-xs font-bold text-white hover:bg-brand-600 disabled:opacity-40"
                        >
                          {savingId === row.id ? "Đang lưu…" : "Lưu"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        <div className="flex items-center justify-between border-t border-slate-100 px-3 py-2.5 text-sm text-slate-600">
          <span>
            {total} món · trang {page}/{pages}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1 || loading}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
              className="rounded-lg bg-slate-100 px-3 py-1.5 font-semibold disabled:opacity-40"
            >
              Trước
            </button>
            <button
              type="button"
              disabled={page >= pages || loading}
              onClick={() => setPage((current) => current + 1)}
              className="rounded-lg bg-slate-100 px-3 py-1.5 font-semibold disabled:opacity-40"
            >
              Sau
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}