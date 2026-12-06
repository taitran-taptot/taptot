import { expect, test, type Page } from "@playwright/test";
import { installApiMocks, type MockState } from "./mockApi";

async function login(page: Page, email: string) {
  const state: MockState = { user: null, orderPosts: 0 };
  await installApiMocks(page, state);
  await page.goto("/dang-nhap");
  await page.locator('input[type="email"]').fill(email);
  await page.locator('input[type="password"]').fill("Secret12");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
}

test("public signup page is not found", async ({ page }) => {
  const state: MockState = { user: null, orderPosts: 0 };
  await installApiMocks(page, state);
  const response = await page.goto("/dang-ky");
  expect(response?.status()).toBe(404);
});

test("admin sees stats and orders", async ({ page }) => {
  await login(page, "admin@example.com");
  await expect(page).toHaveURL(/\/tai-khoan\/quan-tri/);
  await expect(page.getByRole("button", { name: "Thống kê" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Quản trị đơn hàng" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Thống kê shop" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Đăng xuất" })).toBeVisible();
  await page.getByRole("button", { name: "Tài khoản" }).click();
  await page.getByRole("button", { name: "Nhân viên" }).click();
  await expect(page.getByText("Lan")).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Trạng thái Lan" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Lưu" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sửa" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Xóa" })).toBeVisible();
});

test("collaborator sees plans, private exercises, and promo", async ({ page }) => {
  await login(page, "ctv@example.com");
  await expect(page).toHaveURL(/\/tai-khoan$/);
  await expect(page.getByRole("button", { name: "Lịch của tôi" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Bài tập của tôi" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mã giảm giá" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Đổi mật khẩu" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Đăng xuất" })).toBeVisible();
  await page.getByRole("button", { name: "Mã giảm giá" }).click();
  await page.getByRole("button", { name: "Tháng", exact: true }).click();
  const month = page.getByRole("combobox", { name: "Tháng" });
  await expect(month).toBeVisible();
  await expect(month.getByRole("option", { name: "Tháng 1", exact: true })).toHaveCount(1);
  await expect(month.getByRole("option", { name: "Tháng 12", exact: true })).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Thống kê" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Quản trị đơn hàng" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Tạo HLV" })).toHaveCount(0);
});

test("employee sees consultation, orders, and limited stats", async ({ page }) => {
  await login(page, "nv@example.com");
  await expect(page).toHaveURL(/\/tai-khoan/);
  await expect(page.getByRole("button", { name: "Thống kê" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Quản trị đơn hàng" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Đăng ký tư vấn" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Đăng xuất" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Lịch của tôi" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Tạo HLV" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Cộng tác viên" })).toHaveCount(0);
  await page.getByRole("button", { name: "Thống kê" }).click();
  await expect(page.getByRole("heading", { name: "Trạng thái đơn" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Kho" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Doanh thu theo tháng" })).toHaveCount(0);
});

