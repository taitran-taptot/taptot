"use client";

import { useCallback, useEffect, useState } from "react";
import { authApi, type EmployeeAccount } from "@/lib/authApi";

const PAGE_SIZES = [10, 20, 50] as const;

function formatWhen(iso: string | null) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" });
}

export default function CreateEmployeeForm() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [creating, setCreating] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [employees, setEmployees] = useState<EmployeeAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [pageSize, setPageSize] = useState(20);
  const [q, setQ] = useState("");
  const [qDraft, setQDraft] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("created_desc");
  const [statusDraft, setStatusDraft] = useState<Record<string, string>>({});
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editEmail, setEditEmail] = useState("");
  const [editPassword, setEditPassword] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await authApi.listEmployees({
        page,
        page_size: pageSize,
        q: q || undefined,
        created_from: fromDate || undefined,
        created_to: toDate || undefined,
        status: status || undefined,
        sort,
      });
      setEmployees(data.items || []);
      setPages(data.pages || 1);
      setTotal(data.total || 0);
      setStatusDraft(Object.fromEntries((data.items || []).map((row) => [row.id, row.is_active ? "active" : "inactive"])));
      setErr("");
    } catch (ex) {
      setErr((ex as Error).message);
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, q, fromDate, toDate, status, sort]);

  useEffect(() => {
    void load();
  }, [load]);

  async function createEmployee(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setMsg("");
    setCreating(true);
    try {
      const created = await authApi.createEmployee(email, password, displayName);
      setMsg(`Đã tạo nhân viên ${created.email}.`);
      setEmail("");
      setPassword("");
      setDisplayName("");
      setPage(1);
      await load();
    } catch (ex) {
      setErr((ex as Error).message);
    } finally {
      setCreating(false);
    }
  }

  function startEdit(row: EmployeeAccount) {
    setEditingId(row.id);
    setEditName(row.display_name || "");
    setEditEmail(row.email || "");
    setEditPassword("");
    setErr("");
  }

  async function saveStatus(row: EmployeeAccount) {
    const next = statusDraft[row.id] === "active";
    if (next === row.is_active) return;
    setBusyId(row.id);
    setErr("");
    setMsg("");
    try {
      await authApi.updateEmployee(row.id, { is_active: next });
      setMsg(`Đã cập nhật trạng thái ${row.email}.`);
      await load();
    } catch (ex) {
      setErr((ex as Error).message);
    } finally {
      setBusyId(null);
    }
  }

  async function saveEdit(row: EmployeeAccount) {
    const name = editName.trim();
    const nextEmail = editEmail.trim();
    if (!name || !nextEmail) {
      setErr("Tên và email không được để trống");
      return;
    }
    setBusyId(row.id);
    setErr("");
    setMsg("");
    try {
      await authApi.updateEmployee(row.id, {
        display_name: name,
        email: nextEmail,
        is_active: statusDraft[row.id] === "active",
        ...(editPassword ? { password: editPassword } : {}),
      });
      setMsg(`Đã cập nhật ${nextEmail}.`);
      setEditingId(null);
      setEditPassword("");
      await load();
    } catch (ex) {
      setErr((ex as Error).message);
    } finally {
      setBusyId(null);
    }
  }

  async function remove(row: EmployeeAccount) {
    const label = row.display_name || row.email || "nhân viên này";
    if (!window.confirm(`Xóa ${label}? Tài khoản không đăng nhập được nữa.`)) return;
    setBusyId(row.id);
    setErr("");
    setMsg("");
    try {
      await authApi.deleteEmployee(row.id);
      setMsg(`Đã xóa ${label}.`);
      if (editingId === row.id) setEditingId(null);
      if (employees.length === 1 && page > 1) setPage((p) => p - 1);
      else await load();
    } catch (ex) {
      setErr((ex as Error).message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <form onSubmit={(e) => void createEmployee(e)} className="space-y-3 rounded-2xl bg-white p-5 shadow-soft">
        <h1 className="type-display">Tạo tài khoản nhân viên</h1>
        <p className="text-sm text-slate-500">
          Nhân viên xem đăng ký tư vấn, đơn hàng và thống kê kho. Chỉ đổi trạng thái đơn theo một chiều.
        </p>
        {msg && <p className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{msg}</p>}
        {err && <p className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-600">{err}</p>}
        <label className="block text-sm font-semibold text-slate-600">
          Tên hiển thị
          <input required value={displayName} onChange={(e) => setDisplayName(e.target.value)} className="field mt-1" />
        </label>
        <label className="block text-sm font-semibold text-slate-600">
          Email
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="field mt-1" />
        </label>
        <label className="block text-sm font-semibold text-slate-600">
          Mật khẩu
          <input
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="field mt-1"
          />
        </label>
        <button
          type="submit"
          disabled={creating}
          className="rounded-xl bg-brand-500 px-4 py-2.5 text-sm font-bold text-white hover:bg-brand-600 disabled:opacity-50"
        >
          {creating ? "Đang tạo…" : "Tạo nhân viên"}
        </button>
      </form>

      <section className="rounded-2xl bg-white p-5 shadow-soft">
        <h2 className="font-bold text-slate-800">Nhân viên</h2>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              setPage(1);
              setQ(qDraft.trim());
            }}
          >
            <input
              className="w-52 rounded-lg border border-slate-200 px-3 py-2 text-sm"
              placeholder="Tên hoặc email"
              aria-label="Tìm nhân viên"
              value={qDraft}
              onChange={(e) => setQDraft(e.target.value)}
            />
            <button type="submit" className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm">
              Tìm
            </button>
          </form>
          <label className="flex items-center gap-1.5 text-sm text-slate-600">
            Từ
            <input
              type="date"
              aria-label="Từ ngày"
              className="rounded-lg border border-slate-200 px-2 py-1.5 text-sm"
              value={fromDate}
              onChange={(e) => {
                setPage(1);
                setFromDate(e.target.value);
              }}
            />
          </label>
          <label className="flex items-center gap-1.5 text-sm text-slate-600">
            Đến
            <input
              type="date"
              aria-label="Đến ngày"
              className="rounded-lg border border-slate-200 px-2 py-1.5 text-sm"
              value={toDate}
              onChange={(e) => {
                setPage(1);
                setToDate(e.target.value);
              }}
            />
          </label>
          <select
            aria-label="Lọc trạng thái"
            className="rounded-lg border border-slate-200 px-2 py-1.5 text-sm"
            value={status}
            onChange={(e) => {
              setPage(1);
              setStatus(e.target.value);
            }}
          >
            <option value="">Mọi trạng thái</option>
            <option value="active">Đang hoạt động</option>
            <option value="inactive">Đã tắt</option>
          </select>
          <select
            aria-label="Sắp xếp"
            className="rounded-lg border border-slate-200 px-2 py-1.5 text-sm"
            value={sort}
            onChange={(e) => {
              setPage(1);
              setSort(e.target.value);
            }}
          >
            <option value="created_desc">Mới nhất</option>
            <option value="created_asc">Cũ nhất</option>
            <option value="name_asc">Tên A–Z</option>
            <option value="name_desc">Tên Z–A</option>
            <option value="email_asc">Email A–Z</option>
            <option value="email_desc">Email Z–A</option>
          </select>
        </div>

        {loading ? <p className="mt-4 text-sm text-slate-400">Đang tải…</p> : null}
        {!loading && employees.length === 0 ? (
          <p className="mt-4 text-sm text-slate-400">Không có nhân viên khớp bộ lọc.</p>
        ) : null}
        {employees.length > 0 ? (
          <ul className="mt-3 divide-y divide-slate-100">
            {employees.map((row) => {
              const editing = editingId === row.id;
              const draft = statusDraft[row.id] ?? (row.is_active ? "active" : "inactive");
              const dirty = (draft === "active") !== row.is_active;
              return (
                <li key={row.id} className="py-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-slate-800">{row.display_name || "—"}</p>
                      <p className="truncate text-sm text-slate-500">{row.email}</p>
                      <p className="text-xs text-slate-400">Tạo {formatWhen(row.created_at)}</p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        aria-label={`Trạng thái ${row.display_name || row.email || ""}`}
                        className="rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-sm"
                        value={draft}
                        disabled={busyId === row.id}
                        onChange={(e) => setStatusDraft((prev) => ({ ...prev, [row.id]: e.target.value }))}
                      >
                        <option value="active">Đang hoạt động</option>
                        <option value="inactive">Đã tắt</option>
                      </select>
                      <button
                        type="button"
                        disabled={busyId === row.id || !dirty}
                        className="rounded-lg bg-brand-500 px-3 py-1.5 text-sm font-semibold text-white disabled:opacity-40"
                        onClick={() => void saveStatus(row)}
                      >
                        Lưu
                      </button>
                      <button
                        type="button"
                        disabled={busyId === row.id}
                        className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-semibold text-slate-700"
                        onClick={() => (editing ? setEditingId(null) : startEdit(row))}
                      >
                        {editing ? "Đóng" : "Sửa"}
                      </button>
                      <button
                        type="button"
                        disabled={busyId === row.id}
                        className="rounded-lg bg-rose-50 px-3 py-1.5 text-sm font-semibold text-rose-700 disabled:opacity-50"
                        onClick={() => void remove(row)}
                      >
                        Xóa
                      </button>
                    </div>
                  </div>
                  {editing ? (
                    <div className="mt-3 grid gap-2 sm:grid-cols-3">
                      <label className="text-sm font-semibold text-slate-600">
                        Tên
                        <input value={editName} onChange={(e) => setEditName(e.target.value)} className="field mt-1" />
                      </label>
                      <label className="text-sm font-semibold text-slate-600">
                        Email
                        <input
                          type="email"
                          value={editEmail}
                          onChange={(e) => setEditEmail(e.target.value)}
                          className="field mt-1"
                        />
                      </label>
                      <label className="text-sm font-semibold text-slate-600">
                        Mật khẩu mới
                        <input
                          type="password"
                          value={editPassword}
                          minLength={8}
                          placeholder="Để trống nếu giữ mật khẩu"
                          onChange={(e) => setEditPassword(e.target.value)}
                          className="field mt-1"
                        />
                      </label>
                      <div className="sm:col-span-3">
                        <button
                          type="button"
                          disabled={busyId === row.id}
                          className="rounded-lg bg-brand-500 px-3 py-1.5 text-sm font-semibold text-white disabled:opacity-50"
                          onClick={() => void saveEdit(row)}
                        >
                          Lưu thay đổi
                        </button>
                      </div>
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
        ) : null}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
          <p>
            {total ? `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} / ${total}` : "0 nhân viên"}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-2">
              Hiển thị
              <select
                aria-label="Số dòng mỗi trang"
                className="rounded-lg border border-slate-200 px-2 py-1.5 text-sm"
                value={pageSize}
                onChange={(e) => {
                  setPage(1);
                  setPageSize(Number(e.target.value));
                }}
              >
                {PAGE_SIZES.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-40"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Trước
            </button>
            <span>
              {page}/{pages}
            </span>
            <button
              type="button"
              className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-40"
              disabled={page >= pages}
              onClick={() => setPage((p) => p + 1)}
            >
              Sau
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
