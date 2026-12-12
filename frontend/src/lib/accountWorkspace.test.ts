import { describe, expect, it } from "vitest";
import {
  accountNavEntries,
  accountRoleTitle,
  accountShellHref,
  accountShellPath,
  accountTabFromLocation,
  isAccountShellPath,
  parseAccountTab,
  tabFromLegacyPath,
} from "./accountWorkspace";

describe("accountWorkspace", () => {
  it("names the signed-in workspace without changing who can open it", () => {
    expect(accountRoleTitle("admin")).toBe("Quản trị");
    expect(accountRoleTitle("hlv")).toBe("Huấn luyện viên");
    expect(accountRoleTitle("ctv")).toBe("Cộng tác viên");
    expect(accountRoleTitle("nv")).toBe("Nhân viên");
    expect(accountRoleTitle("guest")).toBe("");
  });

  it("uses quản trị shell for admin and tài khoản for CTV", () => {
    expect(accountShellPath("admin")).toBe("/tai-khoan/quan-tri");
    expect(accountShellPath("ctv")).toBe("/tai-khoan");
    expect(accountShellPath("hlv")).toBe("/tai-khoan");
  });

  it("maps legacy catalog URLs to tabs", () => {
    expect(tabFromLegacyPath("/tai-khoan/quan-tri/don-hang")).toBe("don-hang");
    expect(tabFromLegacyPath("/tai-khoan/don-hang")).toBeNull();
    expect(tabFromLegacyPath("/tai-khoan/ke-hoach")).toBe("ke-hoach");
    expect(tabFromLegacyPath("/tai-khoan/quan-tri")).toBeNull();
    expect(tabFromLegacyPath("/tai-khoan")).toBeNull();
  });

  it("falls back to role default when tab is missing or forbidden", () => {
    expect(parseAccountTab(null, "admin")).toBe("thong-ke");
    expect(parseAccountTab("bai-tap", "ctv")).toBe("ke-hoach");
    expect(parseAccountTab("bai-tap-toi", "ctv")).toBe("bai-tap-toi");
    expect(parseAccountTab("ma-giam-gia", "ctv")).toBe("ma-giam-gia");
    expect(parseAccountTab("thuc-an", "ctv")).toBe("ke-hoach");
    expect(parseAccountTab("thong-ke", "ctv")).toBe("ke-hoach");
    expect(parseAccountTab("bai-tap-toi", "hlv")).toBe("bai-tap-toi");
    expect(accountShellHref("admin", "don-hang")).toBe("/tai-khoan/quan-tri?tab=don-hang");
    expect(accountShellHref("admin", "noi-dung")).toBe("/tai-khoan/quan-tri?tab=noi-dung");
    expect(accountShellHref("admin", "tu-van")).toBe("/tai-khoan/quan-tri?tab=tu-van");
    expect(tabFromLegacyPath("/tai-khoan/quan-tri/noi-dung")).toBe("noi-dung");
    expect(tabFromLegacyPath("/tai-khoan/quan-tri/tu-van")).toBe("tu-van");
    expect(parseAccountTab("noi-dung", "ctv")).toBe("ke-hoach");
    expect(parseAccountTab("tu-van", "ctv")).toBe("ke-hoach");
    expect(parseAccountTab(null, "ctv")).toBe("ke-hoach");
    expect(parseAccountTab("don-hang", "ctv")).toBe("ke-hoach");
    expect(accountShellPath("ctv")).toBe("/tai-khoan");
    expect(accountShellHref("ctv", "ma-giam-gia")).toBe("/tai-khoan?tab=ma-giam-gia");
    expect(accountShellHref("ctv", "ke-hoach")).toBe("/tai-khoan?tab=ke-hoach");
    expect(parseAccountTab("thong-ke-ctv", "ctv")).toBe("ke-hoach");
    expect(parseAccountTab("thong-ke-ctv", "admin")).toBe("thong-ke");
    expect(parseAccountTab(null, "nv")).toBe("don-hang");
    expect(parseAccountTab("thong-ke", "nv")).toBe("thong-ke");
    expect(parseAccountTab("tu-van", "nv")).toBe("tu-van");
    expect(parseAccountTab("san-pham", "nv")).toBe("don-hang");
    for (const tab of ["bai-tap", "thuc-an", "bai-viet", "dung-cu", "kien-thuc", "ke-hoach", "bai-tap-toi", "cong-tac-vien", "nhan-vien"]) {
      expect(parseAccountTab(tab, "nv")).toBe("don-hang");
    }
    expect(accountShellPath("nv")).toBe("/tai-khoan");
    expect(accountShellHref("nv", "don-hang")).toBe("/tai-khoan?tab=don-hang");
    expect(accountNavEntries("nv").map((entry) => entry.kind === "tab" && entry.item.tab)).toEqual([
      "thong-ke",
      "don-hang",
      "tu-van",
    ]);
  });

  it("folds catalog and account tabs into admin dropdowns", () => {
    const entries = accountNavEntries("admin");
    const catalog = entries.find((entry) => entry.kind === "group" && entry.group.id === "danh-muc");
    const account = entries.find((entry) => entry.kind === "group" && entry.group.id === "tai-khoan");
    expect(catalog?.kind === "group" && catalog.group.items.map((item) => item.tab)).toEqual([
      "bai-tap",
      "thuc-an",
      "bai-viet",
      "dung-cu",
      "kien-thuc",
      "cau-hoi",
    ]);
    expect(account?.kind === "group" && account.group.items.map((item) => item.tab)).toEqual([
      "ke-hoach",
      "doi-mat-khau",
      "cong-tac-vien",
      "nhan-vien",
    ]);
    expect(accountNavEntries("ctv").map((entry) => entry.kind === "tab" && entry.item.tab)).toEqual([
      "ke-hoach",
      "bai-tap-toi",
      "kho-mon",
      "ma-giam-gia",
      "doi-mat-khau",
    ]);
    expect(parseAccountTab("kho-mon", "ctv")).toBe("kho-mon");
  });

  it("keeps lịch editor on the ke-hoach tab", () => {
    expect(accountTabFromLocation("/tai-khoan/lich/abc", "thong-ke", "admin")).toBe("ke-hoach");
    expect(isAccountShellPath("/tai-khoan/quan-tri/")).toBe(true);
  });
});
