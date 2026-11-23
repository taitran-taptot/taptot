"use client";

import { Fragment, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getStoredUser } from "@/lib/auth";
import {
  adminGetStats,
  type AdminStatsResponse,
  type FinanceMonth,
  type FinanceProduct,
  type OpsStatsResponse,
} from "@/lib/adminStatsApi";
import { formatVnd } from "@/lib/labels";

const ORDER_STATUS = [
  ["awaiting_confirm", "Chờ xác nhận"],
  ["packing", "Đang đóng gói"],
  ["shipping", "Đang giao"],
  ["completed", "Hoàn thành"],
  ["cancelled", "Đã hủy"],
  ["returned", "Khách trả hàng"],
] as const;

function unitsInMonth(product: FinanceProduct, month: number): number {
  return product.months.find((row) => row.month === month)?.units ?? 0;
}

function productRevenueInMonth(product: FinanceProduct, month: number): number {
  return product.months.find((row) => row.month === month)?.revenue_vnd ?? 0;
}

function revenueInMonth(months: FinanceMonth[], month: number): number {
  return months.find((row) => row.month === month)?.revenue_vnd ?? 0;
}

function recentYears(count = 5): number[] {
  const now = new Date().getUTCFullYear();
  return Array.from({ length: count }, (_, index) => now - index);
}

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-2xl bg-white p-4 shadow-soft">
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className="mt-1 text-xl font-bold tabular-nums text-slate-800">{value}</p>
      {hint ? <p className="mt-0.5 text-xs text-slate-400">{hint}</p> : null}
    </div>
  );
}

export default function AdminStatsDashboard() {
  const router = useRouter();
  const [allowed, setAllowed] = useState(false);
  const [opsOnly, setOpsOnly] = useState(false);
  const [year, setYear] = useState(() => new Date().getUTCFullYear());
  const [data, setData] = useState<AdminStatsResponse | OpsStatsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const user = getStoredUser();
    if (!user || (user.role !== "admin" && user.role !== "nv")) {
      router.replace("/tai-khoan");
      return;
    }
    setOpsOnly(user.role === "nv");
    setAllowed(true);
  }, [router]);

  const load = useCallback(async (y: number, limited: boolean) => {
    setLoading(true);
    setError("");
    try {
      setData(await adminGetStats(limited ? undefined : y));
    } catch (e) {
      setError((e as Error).message);
      setData(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!allowed) return;
    void load(year, opsOnly);
  }, [allowed, year, opsOnly, load]);

  if (!allowed) return null;

  const full = data && "finance" in data ? data : null;
  const life = full?.finance.lifetime;
  const products = full?.finance.products ?? [];
  const months = full?.finance.months ?? [];
  const orderStatus = full?.finance.order_status ?? (data && "order_status" in data ? data.order_status : undefined);
  const inventory = data?.inventory;
  const yearUnitsByProduct = products.map((product) =>
    product.months.reduce((sum, month) => sum + month.units, 0),
  );
  const yearRevenueByProduct = products.map((product) =>
    product.months.reduce((sum, month) => sum + month.revenue_vnd, 0),
  );
  const yearUnits = yearUnitsByProduct.reduce((sum, units) => sum + units, 0);
  const yearRevenue = months.reduce((sum, month) => sum + month.revenue_vnd, 0);

  return (
    <div>
      <h1 className="text-2xl font-bold tracking-tight">Thống kê shop</h1>

      {error ? <p className="mt-3 text-sm text-red-600">{error}</p> : null}
      {loading ? <p className="mt-6 text-sm text-slate-400">Đang tải…</p> : null}

      {!loading && data ? (
        <>
          {!opsOnly && life ? (
          <>
          <div className="mt-6 grid grid-cols-2 gap-3">
            <Kpi label={`Doanh thu năm ${year}`} value={formatVnd(yearRevenue)} hint="đơn không hủy, không trả hàng" />
            <Kpi label={`Số bán năm ${year}`} value={String(yearUnits)} hint="tổng số sản phẩm trong đơn" />
          </div>

          <section className="mt-6 rounded-2xl bg-white p-5 shadow-soft">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-bold text-slate-800">Doanh thu theo tháng</h2>
              <label className="text-sm text-slate-600">
                Năm{" "}
                <select
                  aria-label="Chọn năm"
                  className="ml-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
                  value={year}
                  onChange={(e) => setYear(Number(e.target.value))}
                >
                  {recentYears().map((y) => (
                    <option key={y} value={y}>
                      {y}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              12 tháng của năm đã chọn. Mỗi sản phẩm có số lượng và doanh thu. Đơn hủy và đơn khách trả hàng không tính.
            </p>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[64rem] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-xs text-slate-500">
                    <th className="py-2 pr-3 font-medium" rowSpan={2}>
                      Tháng
                    </th>
                    <th className="py-2 pr-3 text-right font-medium" rowSpan={2}>
                      Số bán
                    </th>
                    <th className="py-2 pr-3 text-right font-medium" rowSpan={2}>
                      Doanh thu
                    </th>
                    {products.map((product) => (
                      <th key={product.id} className="py-2 pr-3 text-center font-medium" colSpan={2}>
                        {product.name_vi}
                      </th>
                    ))}
                  </tr>
                  <tr className="border-b border-slate-100 text-xs text-slate-500">
                    {products.map((product) => (
                      <Fragment key={product.id}>
                        <th className="py-2 pr-3 text-right font-medium">Số</th>
                        <th className="py-2 pr-3 text-right font-medium">Doanh thu</th>
                      </Fragment>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Array.from({ length: 12 }, (_, index) => {
                    const month = index + 1;
                    const sold = products.reduce((sum, product) => sum + unitsInMonth(product, month), 0);
                    return (
                      <tr key={month} className="border-b border-slate-50">
                        <td className="py-2 pr-3 text-slate-800">Tháng {month}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{sold}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{formatVnd(revenueInMonth(months, month))}</td>
                        {products.map((product) => (
                          <Fragment key={product.id}>
                            <td className="py-2 pr-3 text-right tabular-nums">{unitsInMonth(product, month)}</td>
                            <td className="py-2 pr-3 text-right tabular-nums">
                              {formatVnd(productRevenueInMonth(product, month))}
                            </td>
                          </Fragment>
                        ))}
                      </tr>
                    );
                  })}
                  <tr className="font-semibold text-slate-800">
                    <td className="py-2 pr-3">Cả năm</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{yearUnits}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatVnd(yearRevenue)}</td>
                    {products.map((product, index) => (
                      <Fragment key={product.id}>
                        <td className="py-2 pr-3 text-right tabular-nums">{yearUnitsByProduct[index]}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">
                          {formatVnd(yearRevenueByProduct[index])}
                        </td>
                      </Fragment>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
            <Kpi label="Doanh thu tổng" value={formatVnd(life.revenue_vnd)} hint="cả thời gian" />
            <Kpi label="Tổng đơn đã bán" value={String(life.orders)} hint="cả thời gian" />
            <Kpi
              label="Đã thu"
              value={formatVnd(life.collected_vnd ?? 0)}
              hint="chuyển khoản đã nhận và COD đã giao"
            />
            <Kpi
              label="Chưa thu"
              value={formatVnd(life.uncollected_vnd ?? 0)}
              hint="đơn còn hiệu lực chưa nhận tiền"
            />
          </div>
          </>
          ) : null}

          <section className="mt-6 rounded-2xl bg-white p-5 shadow-soft">
            <h2 className="font-bold text-slate-800">Trạng thái đơn</h2>
            <p className="mt-1 text-xs text-slate-400">
              Toàn bộ đơn hiện tại. Chỉ là số lượng, không cộng vào doanh thu.
            </p>
            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {ORDER_STATUS.map(([key, label]) => (
                <Kpi key={key} label={label} value={String(orderStatus?.[key] ?? 0)} />
              ))}
            </div>
          </section>

          <section className="mt-6 rounded-2xl bg-white p-5 shadow-soft">
            <h2 className="font-bold text-slate-800">Kho</h2>
            <div className="mt-4 grid grid-cols-3 gap-3">
              <Kpi label="Tổng" value={String(inventory?.totals.total ?? 0)} />
              <Kpi label="Số sản phẩm đã bán" value={String(inventory?.totals.sold ?? 0)} />
              <Kpi label="Còn lại" value={String(inventory?.totals.remaining ?? 0)} />
            </div>
            {!inventory || inventory.products.length === 0 ? (
              <p className="mt-4 text-sm text-slate-400">Chưa có sản phẩm.</p>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full min-w-[28rem] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-100 text-xs text-slate-500">
                      <th className="py-2 pr-3 font-medium">Sản phẩm</th>
                      <th className="py-2 pr-3 text-right font-medium">Tổng</th>
                      <th className="py-2 pr-3 text-right font-medium">Số sản phẩm</th>
                      <th className="py-2 text-right font-medium">Còn lại</th>
                    </tr>
                  </thead>
                  <tbody>
                    {inventory.products.map((product) => (
                      <tr key={product.id} className="border-b border-slate-50">
                        <td className="py-2 pr-3 text-slate-800">{product.name_vi}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{product.total}</td>
                        <td className="py-2 pr-3 text-right tabular-nums">{product.sold}</td>
                        <td className="py-2 text-right tabular-nums">{product.remaining}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      ) : null}
    </div>
  );
}
