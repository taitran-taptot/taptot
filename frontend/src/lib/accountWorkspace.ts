import { isAdmin, isCtv, isNv } from "./auth";

export type AccountTabId =
  | "ke-hoach"
  | "doi-mat-khau"
  | "thong-ke"
  | "bai-tap-toi"
  | "bai-tap"
  | "dung-cu"
  | "thuc-an"
  | "bai-viet"
  | "kien-thuc"
  | "san-pham"
  | "don-hang"
  | "tu-van"
  | "noi-dung"
  | "cau-hoi"
  | "cong-tac-vien"
  | "nhan-vien"
  | "ma-giam-gia"
  | "kho-mon";

export const ADMIN_DEFAULT_TAB: AccountTabId = "thong-ke";
export const CTV_DEFAULT_TAB: AccountTabId = "ke-hoach";
export const NV_DEFAULT_TAB: AccountTabId = "don-hang";

export const CTV_TABS: AccountTabId[] = [
  "ke-hoach",
  "bai-tap-toi",
  "kho-mon",
  "ma-giam-gia",
  "doi-mat-khau",
];
export const NV_TABS: AccountTabId[] = ["thong-ke", "don-hang", "tu-van"];

export const ADMIN_TABS: AccountTabId[] = [
  "ke-hoach",
  "doi-mat-khau",
  "cong-tac-vien",
  "nhan-vien",
  "thong-ke",
  "bai-tap",
  "dung-cu",
  "thuc-an",
  "bai-viet",
  "kien-thuc",
  "san-pham",
  "don-hang",
  "tu-van",
  "noi-dung",
  "cau-hoi",
];

export type AccountNavItem = {
  tab: AccountTabId;
  label: string;
  short: string;
  icon: string;
};

export type AccountNavGroup = {
  id: string;
  label: string;
  short: string;
  icon: string;
  items: AccountNavItem[];
};

export type AccountNavEntry =
  | { kind: "tab"; item: AccountNavItem }
  | { kind: "group"; group: AccountNavGroup };

const ADMIN_NAV_GROUPS: Array<Omit<AccountNavGroup, "items"> & { tabs: AccountTabId[] }> = [
  {
    id: "danh-muc",
    label: "Danh mục",
    short: "Danh mục",
    icon: "/quan-tri/bai-tap",
    tabs: ["bai-tap", "thuc-an", "bai-viet", "dung-cu", "kien-thuc", "cau-hoi"],
  },
  {
    id: "tai-khoan",
    label: "Tài khoản",
    short: "Tài khoản",
    icon: "/ho-so",
    tabs: ["ke-hoach", "doi-mat-khau", "cong-tac-vien", "nhan-vien"],
  },
];

/** Sidebar order for admin. Group ids expand into dropdowns. */
const ADMIN_NAV_ORDER: Array<AccountTabId | "danh-muc" | "tai-khoan"> = [
  "thong-ke",
  "danh-muc",
  "san-pham",
  "don-hang",
  "tu-van",
  "noi-dung",
  "tai-khoan",
];

const NAV_BY_TAB: Record<AccountTabId, Omit<AccountNavItem, "tab">> = {
  "ke-hoach": { label: "Lịch của tôi", short: "Lịch", icon: "/ke-hoach" },
  "bai-tap-toi": { label: "Bài tập của tôi", short: "Bài riêng", icon: "/bai-tap" },
  "doi-mat-khau": { label: "Đổi mật khẩu", short: "Mật khẩu", icon: "/ho-so" },
  "thong-ke": { label: "Thống kê", short: "Thống kê", icon: "/quan-tri/thong-ke" },
  "bai-tap": { label: "Quản trị bài tập", short: "Bài tập", icon: "/quan-tri/bai-tap" },
  "dung-cu": { label: "Quản trị dụng cụ", short: "Dụng cụ", icon: "/quan-tri/dung-cu" },
  "thuc-an": { label: "Quản trị thức ăn", short: "Thức ăn", icon: "/quan-tri/thuc-an" },
  "bai-viet": { label: "Quản trị bài nấu", short: "Bài nấu", icon: "/quan-tri/bai-viet" },
  "kien-thuc": { label: "Kho kiến thức", short: "Kiến thức", icon: "/quan-tri/kien-thuc" },
  "cau-hoi": { label: "Câu hỏi thường gặp", short: "Câu hỏi", icon: "/quan-tri/cau-hoi" },
  "san-pham": { label: "Quản trị sản phẩm", short: "Sản phẩm", icon: "/quan-tri/san-pham" },
  "don-hang": { label: "Quản trị đơn hàng", short: "Đơn hàng", icon: "/quan-tri/don-hang" },
  "tu-van": { label: "Đăng ký tư vấn", short: "Tư vấn", icon: "/quan-tri/tu-van" },
  "noi-dung": { label: "Nội dung web", short: "Nội dung", icon: "/quan-tri/noi-dung" },
  "cong-tac-vien": { label: "Cộng tác viên", short: "Cộng tác", icon: "/quan-tri/ma-qua-tang" },
  "nhan-vien": { label: "Nhân viên", short: "Nhân viên", icon: "/dang-nhap" },
  "ma-giam-gia": { label: "Mã giảm giá", short: "Mã giảm", icon: "/quan-tri/ma-qua-tang" },
  "kho-mon": { label: "Kho món", short: "Kho món", icon: "/quan-tri/thuc-an" },
};

const LEGACY_PATHS: Array<{ prefix: string; tab: AccountTabId }> = [
  { prefix: "/tai-khoan/quan-tri/thong-ke", tab: "thong-ke" },
  { prefix: "/tai-khoan/quan-tri/bai-tap", tab: "bai-tap" },
  { prefix: "/tai-khoan/quan-tri/dung-cu", tab: "dung-cu" },
  { prefix: "/tai-khoan/quan-tri/thuc-an", tab: "thuc-an" },
  { prefix: "/tai-khoan/quan-tri/bai-viet", tab: "bai-viet" },
  { prefix: "/tai-khoan/quan-tri/kien-thuc", tab: "kien-thuc" },
  { prefix: "/tai-khoan/quan-tri/cau-hoi", tab: "cau-hoi" },
  { prefix: "/tai-khoan/quan-tri/san-pham", tab: "san-pham" },
  { prefix: "/tai-khoan/quan-tri/don-hang", tab: "don-hang" },
  { prefix: "/tai-khoan/quan-tri/tu-van", tab: "tu-van" },
  { prefix: "/tai-khoan/quan-tri/noi-dung", tab: "noi-dung" },
  { prefix: "/tai-khoan/quan-tri/ma-qua-tang", tab: "don-hang" },
  { prefix: "/tai-khoan/ke-hoach", tab: "ke-hoach" },
  { prefix: "/tai-khoan/doi-mat-khau", tab: "doi-mat-khau" },
  { prefix: "/tai-khoan/ho-so", tab: "doi-mat-khau" },
];

export function accountRoleTitle(role?: string | null): string {
  if (role === "admin") return "Quản trị";
  if (role === "hlv") return "Huấn luyện viên";
  if (role === "ctv") return "Cộng tác viên";
  if (role === "nv") return "Nhân viên";
  return "";
}

export function accountTabsForRole(role?: string | null): AccountTabId[] {
  if (isAdmin(role)) return ADMIN_TABS;
  if (isNv(role)) return NV_TABS;
  if (isCtv(role)) return CTV_TABS;
  return [];
}

function navItem(tab: AccountTabId): AccountNavItem {
  return { tab, ...NAV_BY_TAB[tab] };
}

export function accountNavEntries(role?: string | null): AccountNavEntry[] {
  const allowed = new Set(accountTabsForRole(role));
  if (!isAdmin(role)) {
    return accountTabsForRole(role).map((tab) => ({ kind: "tab", item: navItem(tab) }));
  }
  const groups = new Map(ADMIN_NAV_GROUPS.map((group) => [group.id, group]));
  return ADMIN_NAV_ORDER.flatMap((id): AccountNavEntry[] => {
    const group = groups.get(id);
    if (group) {
      const items = group.tabs.filter((tab) => allowed.has(tab)).map(navItem);
      if (!items.length) return [];
      return [{ kind: "group", group: { id: group.id, label: group.label, short: group.short, icon: group.icon, items } }];
    }
    const tab = id as AccountTabId;
    if (!allowed.has(tab)) return [];
    return [{ kind: "tab", item: navItem(tab) }];
  });
}

export function accountShellPath(role?: string | null): string {
  return isAdmin(role) ? "/tai-khoan/quan-tri" : "/tai-khoan";
}

export function defaultAccountTab(role?: string | null): AccountTabId {
  if (isAdmin(role)) return ADMIN_DEFAULT_TAB;
  if (isNv(role)) return NV_DEFAULT_TAB;
  if (isCtv(role)) return CTV_DEFAULT_TAB;
  return CTV_DEFAULT_TAB;
}

export function isAccountShellPath(pathname: string): boolean {
  const p = pathname.replace(/\/$/, "") || "/";
  return p === "/tai-khoan" || p === "/tai-khoan/quan-tri";
}

export function parseAccountTab(raw: string | null | undefined, role?: string | null): AccountTabId {
  const allowed = accountTabsForRole(role);
  const fallback = defaultAccountTab(role);
  if (raw && allowed.includes(raw as AccountTabId)) return raw as AccountTabId;
  return fallback;
}

export function accountShellHref(role?: string | null, tab?: string | null): string {
  return `${accountShellPath(role)}?tab=${parseAccountTab(tab, role)}`;
}

export function tabFromLegacyPath(pathname: string): AccountTabId | null {
  const p = pathname.replace(/\/$/, "") || "/";
  if (isAccountShellPath(p)) return null;
  for (const row of LEGACY_PATHS) {
    if (p === row.prefix || p.startsWith(`${row.prefix}/`)) return row.tab;
  }
  return null;
}

export function accountTabFromLocation(
  pathname: string,
  searchTab: string | null | undefined,
  role?: string | null,
): AccountTabId {
  if (pathname.startsWith("/tai-khoan/lich")) return "ke-hoach";
  const legacy = tabFromLegacyPath(pathname);
  if (legacy && accountTabsForRole(role).includes(legacy)) return legacy;
  return parseAccountTab(searchTab, role);
}
