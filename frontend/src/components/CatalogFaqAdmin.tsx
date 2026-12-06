"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getStoredUser } from "@/lib/auth";
import { fetchSiteFaqs, siteFaqsApi, type SiteFaq, type SiteFaqInput } from "@/lib/siteFaqs";

const emptyForm: SiteFaqInput = {
  question: "",
  answer: "",
  href: "",
  show_in_chat: false,
  action: null,
  sort_order: 0,
};

function formFromFaq(row: SiteFaq): SiteFaqInput {
  return {
    question: row.question,
    answer: row.answer,
    href: row.href || "",
    show_in_chat: row.show_in_chat,
    action: row.action,
    sort_order: row.sort_order,
  };
}

export default function CatalogFaqAdmin() {
  const router = useRouter();
  const [allowed, setAllowed] = useState(false);
  const [items, setItems] = useState<SiteFaq[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState<SiteFaqInput>(emptyForm);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const rows = await fetchSiteFaqs();
      setItems([...rows].sort((a, b) => a.sort_order - b.sort_order || a.id - b.id));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const user = getStoredUser();
    if (!user || user.role !== "admin") {
      router.replace("/tai-khoan/ke-hoach");
      return;
    }
    setAllowed(true);
  }, [router]);

  useEffect(() => {
    if (allowed) void load();
  }, [allowed, load]);

  function startCreate() {
    const nextOrder = items.reduce((max, row) => Math.max(max, row.sort_order), 0) + 1;
    setCreating(true);
    setEditingId(null);
    setError("");
    setForm({ ...emptyForm, sort_order: nextOrder });
  }

  function startEdit(row: SiteFaq) {
    setCreating(false);
    setEditingId(row.id);
    setError("");
    setForm(formFromFaq(row));
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!creating && editingId == null) return;
    setSaving(true);
    setError("");
    const body: SiteFaqInput = {
      ...form,
      href: form.href?.trim() || null,
      action: form.show_in_chat ? form.action : null,
      question: form.question.trim(),
      answer: form.answer.trim(),
    };
    try {
      if (creating) {
        const created = await siteFaqsApi.create(body);
        setItems((prev) => [...prev, created].sort((a, b) => a.sort_order - b.sort_order || a.id - b.id));
        setCreating(false);
        setEditingId(created.id);
      } else if (editingId != null) {
        const updated = await siteFaqsApi.update(editingId, body);
        setItems((prev) =>
          prev
            .map((row) => (row.id === updated.id ? updated : row))
            .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id),
        );
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function remove() {
    if (editingId == null) return;
    if (!window.confirm("Xóa câu hỏi này?")) return;
    setSaving(true);
    setError("");
    try {
      await siteFaqsApi.remove(editingId);
      setItems((prev) => prev.filter((row) => row.id !== editingId));
      setEditingId(null);
      setCreating(false);
      setForm(emptyForm);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }

  if (!allowed) return null;

  const formOpen = creating || editingId != null;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold tracking-tight">Câu hỏi thường gặp</h1>
        <button type="button" className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white" onClick={startCreate}>
          Thêm câu hỏi
        </button>
      </div>
      {error ? <p className="mt-3 text-sm text-rose-600">{error}</p> : null}
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div className="overflow-hidden rounded-xl border border-slate-200">
          {loading ? (
            <p className="px-3 py-4 text-sm text-slate-400">Đang tải…</p>
          ) : (
            <table className="w-full text-left text-sm">
              <tbody>
                {items.map((row) => (
                  <tr
                    key={row.id}
                    className={`cursor-pointer border-t border-slate-100 hover:bg-brand-50 ${editingId === row.id ? "bg-brand-50" : ""}`}
                    onClick={() => startEdit(row)}
                  >
                    <td className="px-3 py-2 font-medium">{row.question}</td>
                    <td className="px-3 py-2 text-slate-500">{row.show_in_chat ? "Chatbot" : "FAQ"}</td>
                  </tr>
                ))}
                {!items.length ? (
                  <tr>
                    <td className="px-3 py-4 text-slate-400" colSpan={2}>
                      Chưa có câu hỏi.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          )}
          <p className="border-t border-slate-100 px-3 py-2 text-xs text-slate-500">{items.length} câu</p>
        </div>

        <form onSubmit={(e) => void save(e)} className="space-y-3 rounded-xl border border-slate-200 p-4">
          <h2 className="font-medium text-slate-800">
            {creating ? "Thêm câu hỏi" : editingId == null ? "Chọn một câu" : `Sửa #${editingId}`}
          </h2>
          <label className="block text-sm">
            Câu hỏi
            <input
              required
              disabled={!formOpen}
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 disabled:bg-slate-50"
              value={form.question}
              onChange={(e) => setForm({ ...form, question: e.target.value })}
            />
          </label>
          <label className="block text-sm">
            Câu trả lời
            <textarea
              required
              disabled={!formOpen}
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 disabled:bg-slate-50"
              rows={8}
              value={form.answer}
              onChange={(e) => setForm({ ...form, answer: e.target.value })}
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              Link
              <input
                disabled={!formOpen}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 disabled:bg-slate-50"
                placeholder="/batdau"
                value={form.href || ""}
                onChange={(e) => setForm({ ...form, href: e.target.value })}
              />
            </label>
            <label className="block text-sm">
              Thứ tự
              <input
                type="number"
                min={0}
                disabled={!formOpen}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 disabled:bg-slate-50"
                value={form.sort_order}
                onChange={(e) => setForm({ ...form, sort_order: Number(e.target.value) })}
              />
            </label>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              disabled={!formOpen}
              checked={form.show_in_chat}
              onChange={(e) =>
                setForm({
                  ...form,
                  show_in_chat: e.target.checked,
                  action: e.target.checked ? form.action : null,
                })
              }
            />
            Hiện trong chatbot
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              disabled={!formOpen || !form.show_in_chat}
              checked={form.action === "order_track"}
              onChange={(e) => setForm({ ...form, action: e.target.checked ? "order_track" : null })}
            />
            Mở form tra cứu đơn
          </label>
          <div className="flex flex-wrap gap-2">
            <button
              type="submit"
              disabled={saving || !formOpen}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              {saving ? "Đang lưu…" : "Lưu"}
            </button>
            {editingId != null ? (
              <button
                type="button"
                disabled={saving}
                className="rounded-lg border border-rose-200 px-4 py-2 text-sm font-medium text-rose-700 disabled:opacity-50"
                onClick={() => void remove()}
              >
                Xóa
              </button>
            ) : null}
          </div>
        </form>
      </div>
    </div>
  );
}
