"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getStoredUser } from "@/lib/auth";
import { formatVnd, mediaUrl } from "@/lib/labels";
import { shopApi, uploadAdminMedia, type ShopProductPayload } from "@/lib/shopApi";
import type { ShopProduct } from "@/lib/types";

const emptyForm: ShopProductPayload = {
  name_vi: "",
  description_vi: "",
  usage_vi: "",
  gallery_urls: [],
  youtube_url: "",
  price_vnd: 0,
  stock_qty: 0,
  image_url: "",
  slug: "",
  is_active: true,
};

export default function CatalogShopProductAdmin() {
  const router = useRouter();
  const [allowed, setAllowed] = useState(false);
  const [items, setItems] = useState<ShopProduct[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<ShopProductPayload>(emptyForm);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState<string | null>(null);

  useEffect(() => {
    const user = getStoredUser();
    if (!user || user.role !== "admin") {
      router.replace("/tai-khoan/ke-hoach");
      return;
    }
    setAllowed(true);
  }, [router]);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const d = await shopApi.adminListProducts({ page, q });
      setItems(d.items || []);
      setTotal(d.total || 0);
      setPages(d.pages || 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [page, q]);

  useEffect(() => {
    if (allowed) void load();
  }, [allowed, load]);

  function startCreate() {
    setEditingId(null);
    setForm(emptyForm);
  }

  function startEdit(row: ShopProduct) {
    setEditingId(row.id);
    setForm({
      name_vi: row.name_vi,
      description_vi: row.description_vi || "",
      usage_vi: row.usage_vi || "",
      gallery_urls: row.gallery_urls || [],
      youtube_url: row.youtube_url || "",
      price_vnd: row.price_vnd,
      stock_qty: row.stock_qty,
      image_url: row.image_url || "",
      slug: row.slug,
      is_active: row.is_active,
    });
  }

  async function onUpload(file: File) {
    setUploading("cover");
    setError("");
    try {
      const url = await uploadAdminMedia(file);
      setForm((f) => ({ ...f, image_url: url }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(null);
    }
  }

  async function onUploadGallery(index: number | null, file: File) {
    const key = index == null ? "gallery-new" : `gallery-${index}`;
    setUploading(key);
    setError("");
    try {
      const url = await uploadAdminMedia(file);
      setForm((f) => {
        const current = [...(f.gallery_urls || [])];
        if (index == null) current.push(url);
        else current[index] = url;
        return { ...f, gallery_urls: current.slice(0, 12) };
      });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(null);
    }
  }

  function removeGallery(index: number) {
    setForm((f) => ({
      ...f,
      gallery_urls: (f.gallery_urls || []).filter((_, i) => i !== index),
    }));
  }

  async function remove() {
    if (editingId == null) return;
    if (!window.confirm("Xóa sản phẩm này?")) return;
    setSaving(true);
    setError("");
    try {
      await shopApi.adminDeleteProduct(editingId);
      startCreate();
      await load();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const body: ShopProductPayload = {
        ...form,
        description_vi: form.description_vi || null,
        usage_vi: form.usage_vi || null,
        youtube_url: form.youtube_url || null,
        gallery_urls: form.gallery_urls || [],
        image_url: form.image_url || null,
        slug: form.slug || null,
      };
      if (editingId == null) await shopApi.adminCreateProduct(body);
      else await shopApi.adminUpdateProduct(editingId, body);
      startCreate();
      await load();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }

  if (!allowed) return null;
  const img = mediaUrl(form.image_url);

  return (
    <div>
      <h1 className="text-2xl font-bold tracking-tight">Quản trị sản phẩm</h1>
      <p className="mt-1 text-sm text-slate-500">
        Catalog giữ 3 kit. Giá, tên và trạng thái đang bán đã lưu được giữ khi API khởi động.
        Sản phẩm ngoài 3 kit mà chưa có đơn sẽ bị gỡ khi API khởi động.
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        <input
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
          placeholder="Tìm sản phẩm…"
          value={q}
          onChange={(e) => {
            setPage(1);
            setQ(e.target.value);
          }}
        />
      </div>
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      <div className="mt-6 grid gap-8 lg:grid-cols-2">
        <div className="overflow-x-auto rounded-xl border border-slate-200">
          {loading ? (
            <p className="p-6 text-sm text-slate-400">Đang tải…</p>
          ) : (
            <table className="min-w-full text-left text-sm">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="px-3 py-2">Tên</th>
                  <th className="px-3 py-2">Giá</th>
                  <th className="px-3 py-2">Kho</th>
                </tr>
              </thead>
              <tbody>
                {items.map((row) => (
                  <tr
                    key={row.id}
                    className={`cursor-pointer border-t border-slate-100 hover:bg-brand-50 ${
                      editingId === row.id ? "bg-brand-50" : ""
                    } ${row.is_active ? "" : "opacity-50"}`}
                    onClick={() => startEdit(row)}
                  >
                    <td className="px-3 py-2 font-medium">{row.name_vi}</td>
                    <td className="px-3 py-2">{formatVnd(row.price_vnd)}</td>
                    <td className="px-3 py-2">{row.stock_qty}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="flex items-center justify-between border-t border-slate-100 px-3 py-2 text-xs text-slate-500">
            <span>
              {total} SP · trang {page}/{pages}
            </span>
            <span className="flex gap-2">
              <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                Trước
              </button>
              <button type="button" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>
                Sau
              </button>
            </span>
          </div>
        </div>

        {editingId == null ? (
          <p className="text-sm text-slate-500">Chọn một kit trong danh sách để sửa giá, tên hoặc trạng thái đang bán.</p>
        ) : (
        <form onSubmit={(e) => void save(e)} className="space-y-3 rounded-xl border border-slate-200 p-4">
          <h2 className="font-medium text-slate-800">{`Sửa #${editingId}`}</h2>
          <label className="block text-sm">
            Tên
            <input
              required
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
              value={form.name_vi}
              onChange={(e) => setForm({ ...form, name_vi: e.target.value })}
            />
          </label>
          <label className="block text-sm">
            Mô tả
            <textarea
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
              rows={3}
              value={form.description_vi || ""}
              onChange={(e) => setForm({ ...form, description_vi: e.target.value })}
            />
          </label>
          <label className="block text-sm">
            Cách sử dụng
            <textarea
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
              rows={3}
              value={form.usage_vi || ""}
              onChange={(e) => setForm({ ...form, usage_vi: e.target.value })}
            />
          </label>
          <label className="block text-sm">
            Video hướng dẫn (YouTube)
            <input
              className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
              value={form.youtube_url || ""}
              onChange={(e) => setForm({ ...form, youtube_url: e.target.value })}
              placeholder="https://www.youtube.com/watch?v=…"
            />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-sm">
              Giá (VNĐ)
              <input
                required
                type="number"
                min={0}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                value={form.price_vnd}
                onChange={(e) => setForm({ ...form, price_vnd: Number(e.target.value) || 0 })}
              />
            </label>
            <label className="block text-sm">
              Tồn kho
              <input
                required
                type="number"
                min={0}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                value={form.stock_qty}
                onChange={(e) => setForm({ ...form, stock_qty: Number(e.target.value) || 0 })}
              />
            </label>
          </div>
          <label className="block text-sm">
            Ảnh bìa
            <input
              type="file"
              accept="image/*"
              className="mt-1 block w-full text-sm"
              disabled={!!uploading}
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                if (f) void onUpload(f);
              }}
            />
          </label>
          {img && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={img} alt="" className="h-28 rounded-lg object-contain bg-slate-50" />
          )}
          <div className="space-y-2">
            <p className="text-sm">Ảnh chi tiết</p>
            <ul className="space-y-2">
              {(form.gallery_urls || []).map((url, index) => {
                const src = mediaUrl(url);
                return (
                  <li key={index} className="flex items-center gap-3">
                    {src ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={src} alt="" className="h-16 w-16 rounded-lg bg-slate-50 object-contain" />
                    ) : (
                      <div className="grid h-16 w-16 place-items-center rounded-lg bg-slate-50 text-xs text-slate-400">Ảnh</div>
                    )}
                    <label className="text-sm">
                      {uploading === `gallery-${index}` ? "Đang tải…" : "Thay"}
                      <input
                        type="file"
                        accept="image/*"
                        className="mt-1 block w-full text-sm"
                        disabled={!!uploading}
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          e.target.value = "";
                          if (f) void onUploadGallery(index, f);
                        }}
                      />
                    </label>
                    <button
                      type="button"
                      className="rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-700 disabled:opacity-50"
                      disabled={!!uploading}
                      onClick={() => removeGallery(index)}
                    >
                      Xóa
                    </button>
                  </li>
                );
              })}
            </ul>
            {(form.gallery_urls || []).length < 12 ? (
              <label className="block text-sm">
                {uploading === "gallery-new" ? "Đang tải…" : "Thêm ảnh"}
                <input
                  type="file"
                  accept="image/*"
                  className="mt-1 block w-full text-sm"
                  disabled={!!uploading}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = "";
                    if (f) void onUploadGallery(null, f);
                  }}
                />
              </label>
            ) : null}
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={!!form.is_active}
              onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
            />
            Đang bán
          </label>
          <div className="flex flex-wrap gap-2">
            <button
              type="submit"
              disabled={saving || !!uploading}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              {saving ? "Đang lưu…" : "Lưu"}
            </button>
            {editingId != null ? (
              <button
                type="button"
                disabled={saving}
                className="rounded-lg border border-red-200 px-4 py-2 text-sm font-medium text-red-700 disabled:opacity-50"
                onClick={() => void remove()}
              >
                Xóa
              </button>
            ) : null}
          </div>
        </form>
        )}
      </div>
    </div>
  );
}
