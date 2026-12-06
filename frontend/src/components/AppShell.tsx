"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";
import { clearAuth, getStoredUser, saveUser, isAdmin, isCtv, isNv, isStaff, type AuthUser } from "@/lib/auth";
import { AUTH_EVENT, LOGOUT_EVENT } from "@/lib/http";
import { BRAND_SLOGAN } from "@/lib/brand";
import {
  accountNavEntries,
  accountRoleTitle,
  accountShellHref,
  accountTabFromLocation,
  isAccountShellPath,
  parseAccountTab,
  tabFromLegacyPath,
  type AccountNavEntry,
  type AccountNavGroup,
  type AccountNavItem,
  type AccountTabId,
} from "@/lib/accountWorkspace";
import AdminStepUpModal from "./AdminStepUpModal";
import TaptotChat from "./TaptotChat";
import { AccountTabProvider } from "./AccountTabContext";
import AuthMenu from "./AuthMenu";
import BrandWordmark from "./BrandWordmark";
import BrandMark from "./BrandMark";
import { brandRichText } from "./brandRichText";
import Footer from "./Footer";
import { SITE_COPY_DEFAULTS, fetchSitePageMedia, type SiteCopy } from "@/lib/sitePageMedia";

interface NavItem {
  href: string;
  label: string;
  short: string;
  children?: { href: string; label: string }[];
}

/** Public top-nav: product libraries, start, shop, community. */
const NAV: NavItem[] = [
  { href: "/batdau", label: "Bắt đầu", short: "Bắt đầu" },
  { href: "/ve-taptot", label: "Về TAPTOT", short: "Về TAPTOT" },
  { href: "/mua-dung-cu", label: "Dụng cụ", short: "Dụng cụ" },
  {
    href: "/bai-tap",
    label: "Khám phá",
    short: "Khám phá",
    children: [
      { href: "/bai-tap", label: "Kho bài tập" },
      { href: "/thuc-an", label: "Kho thực phẩm" },
      { href: "/kien-thuc", label: "Kho kiến thức" },
    ],
  },
  {
    href: "/cong-dong",
    label: "Cộng đồng",
    short: "Cộng đồng",
    children: [
      { href: "/lien-he", label: "Huấn luyện viên" },
      { href: "/sukien", label: "Sự kiện" },
      { href: "/thu-thach-100-ngay", label: "Thử thách 100 ngày" },
      { href: "/may-tinh-calo", label: "Máy tính calo" },
      { href: "/gop-y", label: "Góp ý" },
      { href: "/cau-hoi-thuong-gap", label: "Câu hỏi thường gặp" },
    ],
  },
];

function isAccountTabActive(activeTab: string, item: AccountNavItem) {
  return activeTab === item.tab;
}

/** Public top-nav — không nhồi Tìm HLV vào 5 tab */
function buildPublicNav(labels: SiteCopy["nav"] = SITE_COPY_DEFAULTS.nav): NavItem[] {
  return NAV.map((item) => {
    if (item.href === "/batdau") return { ...item, label: labels.start, short: labels.start };
    if (item.href === "/ve-taptot") return { ...item, label: labels.about, short: labels.about };
    if (item.href === "/mua-dung-cu") return { ...item, label: labels.shop, short: labels.shop };
    if (item.href === "/bai-tap") {
      return {
        ...item,
        label: labels.explore,
        short: labels.explore,
        children: [
          { href: "/bai-tap", label: labels.explore_exercises },
          { href: "/thuc-an", label: labels.explore_foods },
          { href: "/kien-thuc", label: labels.explore_knowledge },
        ],
      };
    }
    return {
      ...item,
      label: labels.community,
      short: labels.community,
      children: [
        { href: "/lien-he", label: labels.community_trainer },
        { href: "/sukien", label: labels.community_events },
        { href: "/thu-thach-100-ngay", label: labels.community_challenge },
        { href: "/may-tinh-calo", label: labels.community_calories },
        { href: "/gop-y", label: labels.community_feedback },
        { href: "/cau-hoi-thuong-gap", label: labels.community_faq },
      ],
    };
  });
}

function isActive(pathname: string, href: string, children?: { href: string }[]) {
  if (href === "/bai-tap") {
    return (
      pathname === "/kho-bai-tap" ||
      pathname.startsWith("/kho-bai-tap/") ||
      pathname === "/bai-tap" ||
      pathname.startsWith("/bai-tap/")
    );
  }
  if (href === "/thuc-an") {
    return (
      pathname === "/thuc-an" ||
      pathname.startsWith("/thuc-an/") ||
      pathname.startsWith("/cach-nau") ||
      pathname === "/kho-thuc-pham" ||
      pathname.startsWith("/kho-thuc-pham/")
    );
  }
  if (href === "/") return pathname === href;
  if (pathname === href || pathname.startsWith(`${href}/`)) return true;
  return !!children?.some((c) => pathname === c.href || pathname.startsWith(`${c.href}/`));
}

function Icon({ href, className }: { href: string; className: string }) {
  const key = href
    .replace(/^\/tai-khoan/, "")
    .replace(/\/$/, "") || "/tai-khoan";
  const paths: Record<string, React.ReactNode> = {
    "/ve-taptot": (
      <>
        <circle cx="12" cy="8" r="3.5" />
        <path d="M5 20c1.4-3.5 4-5.5 7-5.5s5.6 2 7 5.5" />
      </>
    ),
    "/cong-dong": (
      <>
        <circle cx="9" cy="8" r="2.5" />
        <circle cx="16" cy="9" r="2" />
        <path d="M4 19c.8-3 2.8-4.5 5-4.5s4.2 1.5 5 4.5" />
        <path d="M14 19c.4-1.8 1.6-2.8 3.2-2.8 1.4 0 2.5.8 3 2.3" />
      </>
    ),
    "/tai-khoan": (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    "/ke-hoach": (
      <>
        <rect x="4" y="4" width="16" height="16" rx="2" />
        <path d="M8 9h8M8 13h5M8 17h3" />
      </>
    ),
    "/ho-so": (
      <>
        <circle cx="12" cy="8" r="3.5" />
        <path d="M5 20c1.4-3.5 4-5.5 7-5.5s5.6 2 7 5.5" />
      </>
    ),
    "/dang-nhap": (
      <>
        <circle cx="12" cy="8" r="3.5" />
        <path d="M5 20c1.4-3.5 4-5.5 7-5.5s5.6 2 7 5.5" />
      </>
    ),
    "/batdau": (
      <>
        <rect x="4" y="5" width="16" height="16" rx="2" />
        <path d="M8 3v4M16 3v4M4 10h16M12 13v4M10 15h4" />
      </>
    ),
    "/bai-tap": <path d="M6.5 6.5h11M6.5 17.5h11M4 9v6M20 9v6M9 12h6" />,
    "/quan-tri/thong-ke": (
      <>
        <path d="M4 19h16" />
        <path d="M7 16v-5" />
        <path d="M12 16V8" />
        <path d="M17 16v-8" />
      </>
    ),
    "/quan-tri/bai-tap": (
      <>
        <circle cx="12" cy="12" r="3" />
        <path d="M12 3v2M12 19v2M5 5l1.5 1.5M17.5 17.5 19 19M3 12h2M19 12h2M5 19l1.5-1.5M17.5 6.5 19 5" />
      </>
    ),
    "/quan-tri/dung-cu": (
      <>
        <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
      </>
    ),
    "/mua-dung-cu": (
      <>
        <path d="M6 6h15l-1.5 9h-12z" />
        <path d="M6 6 5 3H2" />
        <circle cx="9" cy="20" r="1" />
        <circle cx="18" cy="20" r="1" />
      </>
    ),
    "/quan-tri/bai-viet": (
      <>
        <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
        <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
      </>
    ),
    "/quan-tri/kien-thuc": (
      <>
        <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
        <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
        <path d="M9 7h7M9 11h7" />
      </>
    ),
    "/quan-tri/thuc-an": <path d="M4 3v8a2 2 0 0 0 4 0V3M6 11v10M16 3c-1.5 0-3 2-3 5s1.5 4 3 4 3-1 3-4-1.5-5-3-5Zm0 9v9" />,
    "/quan-tri/san-pham": (
      <>
        <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
      </>
    ),
    "/quan-tri/don-hang": (
      <>
        <rect x="5" y="3" width="14" height="18" rx="2" />
        <path d="M8 8h8M8 12h8M8 16h5" />
      </>
    ),
    "/quan-tri/tu-van": (
      <>
        <path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z" />
      </>
    ),
    "/quan-tri/noi-dung": (
      <>
        <rect x="3" y="5" width="18" height="14" rx="2" />
        <path d="m10 9 5 3-5 3z" />
      </>
    ),
    "/quan-tri/cau-hoi": (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M9.5 9a2.5 2.5 0 1 1 3.2 2.4c-.8.3-1.2.8-1.2 1.6" />
        <path d="M12 17h.01" />
      </>
    ),
    "/quan-tri/ma-qua-tang": (
      <>
        <rect x="4" y="4" width="16" height="16" rx="2" />
        <path d="M8 8h3M8 12h8M8 16h5" />
      </>
    ),
  };
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} className={className} aria-hidden>
      {paths[key] ?? paths["/tai-khoan"] ?? null}
    </svg>
  );
}

function HeaderUserMenu({ user }: { user: AuthUser }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);

  async function logout() {
    const { authApi } = await import("@/lib/authApi");
    await authApi.logout();
    clearAuth();
    window.dispatchEvent(new CustomEvent(LOGOUT_EVENT));
    router.push("/");
  }

  return (
    <div className="relative flex items-center gap-2">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="max-w-[140px] truncate rounded-lg px-2 py-1.5 text-sm font-semibold text-slate-600 hover:bg-brand-50"
        title={user.email || ""}
      >
        {user.display_name || user.email}
      </button>
      <button
        type="button"
        onClick={() => void logout()}
        className="rounded-lg px-3 py-1.5 text-sm font-semibold text-rose-600 hover:bg-rose-50"
      >
        Đăng xuất
      </button>
      {open && (
        <>
          <button type="button" className="fixed inset-0 z-40 cursor-default" aria-label="Đóng" onClick={() => setOpen(false)} />
          <div className="absolute right-0 top-full z-50 mt-1 w-52 overflow-hidden rounded-xl border border-slate-100 bg-white py-1 shadow-soft">
            <Link
              href={accountShellHref(user.role, "doi-mat-khau")}
              className="block px-4 py-2 text-sm font-medium text-slate-600 hover:bg-brand-50 hover:text-brand-600"
              onClick={() => setOpen(false)}
            >
              Đổi mật khẩu
            </Link>
            <button
              type="button"
              onClick={() => void logout()}
              className="w-full px-4 py-2 text-left text-sm font-medium text-rose-600 hover:bg-rose-50"
            >
              Đăng xuất
            </button>
          </div>
        </>
      )}
    </div>
  );
}

function tabButtonClass(active: boolean, compact = false) {
  const pad = compact ? "px-3 py-2 text-xs" : "px-3 py-2.5 text-sm";
  return `flex w-full items-center gap-2 rounded-xl text-left font-semibold transition ${pad} ${
    active ? "bg-brand-50 text-brand-700" : "text-slate-500 hover:bg-brand-50 hover:text-brand-600"
  }`;
}

function AccountTabButton({
  item,
  activeTab,
  onSelect,
  nested = false,
}: {
  item: AccountNavItem;
  activeTab: string;
  onSelect: (tab: string) => void;
  nested?: boolean;
}) {
  const active = isAccountTabActive(activeTab, item);
  return (
    <button type="button" onClick={() => onSelect(item.tab)} className={tabButtonClass(active, nested)}>
      <Icon href={item.icon} className={nested ? "h-4 w-4 shrink-0" : "h-5 w-5 shrink-0"} />
      <span className="min-w-0">{item.label}</span>
    </button>
  );
}

function AccountNavGroupBlock({
  group,
  activeTab,
  onSelect,
}: {
  group: AccountNavGroup;
  activeTab: string;
  onSelect: (tab: string) => void;
}) {
  const childActive = group.items.some((item) => item.tab === activeTab);
  const [open, setOpen] = useState(childActive);

  useEffect(() => {
    if (childActive) setOpen(true);
  }, [activeTab, childActive]);

  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className={tabButtonClass(childActive)}
      >
        <Icon href={group.icon} className="h-5 w-5 shrink-0" />
        <span className="min-w-0 flex-1">{group.label}</span>
        <svg
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          className={`h-4 w-4 shrink-0 transition ${open ? "rotate-180" : ""}`}
          aria-hidden
        >
          <path d="M5 7.5 10 12.5 15 7.5" />
        </svg>
      </button>
      {open ? (
        <div className="ml-3 mt-1 space-y-0.5 border-l border-slate-100 pl-2">
          {group.items.map((item) => (
            <AccountTabButton key={item.tab} item={item} activeTab={activeTab} onSelect={onSelect} nested />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function AccountTabList({
  entries,
  activeTab,
  role,
  onSelect,
  variant,
}: {
  entries: AccountNavEntry[];
  activeTab: string;
  role: string;
  onSelect: (tab: string) => void;
  variant: "side" | "mobile";
}) {
  const roleTitle = accountRoleTitle(role);
  const groupIdForTab = (tab: string) => {
    const match = entries.find(
      (entry) => entry.kind === "group" && entry.group.items.some((item) => item.tab === tab),
    );
    return match?.kind === "group" ? match.group.id : null;
  };
  const [openGroup, setOpenGroup] = useState<string | null>(() => groupIdForTab(activeTab));

  useEffect(() => {
    const next = groupIdForTab(activeTab);
    if (next) setOpenGroup(next);
  }, [activeTab, entries]);

  if (variant === "mobile") {
    const opened = entries.find((entry) => entry.kind === "group" && entry.group.id === openGroup);
    return (
      <nav className="mb-4 md:hidden" aria-label="Mục tài khoản">
        {roleTitle ? <p className="mb-2 text-sm font-semibold text-slate-500">{roleTitle}</p> : null}
        <div className="flex gap-2 overflow-x-auto pb-1">
          {entries.map((entry) => {
            if (entry.kind === "tab") {
              const active = isAccountTabActive(activeTab, entry.item);
              return (
                <button
                  key={entry.item.tab}
                  type="button"
                  onClick={() => onSelect(entry.item.tab)}
                  className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-2 text-xs font-semibold transition ${
                    active ? "bg-brand-50 text-brand-700" : "bg-white text-slate-500 shadow-soft hover:text-brand-600"
                  }`}
                >
                  <Icon href={entry.item.icon} className="h-4 w-4 shrink-0" />
                  {entry.item.short}
                </button>
              );
            }
            const childActive = entry.group.items.some((item) => item.tab === activeTab);
            const open = openGroup === entry.group.id;
            return (
              <button
                key={entry.group.id}
                type="button"
                aria-expanded={open}
                onClick={() => setOpenGroup((current) => (current === entry.group.id ? null : entry.group.id))}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-2 text-xs font-semibold transition ${
                  childActive || open ? "bg-brand-50 text-brand-700" : "bg-white text-slate-500 shadow-soft hover:text-brand-600"
                }`}
              >
                <Icon href={entry.group.icon} className="h-4 w-4 shrink-0" />
                {entry.group.short}
                <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth={2} className={`h-3.5 w-3.5 ${open ? "rotate-180" : ""}`} aria-hidden>
                  <path d="M5 7.5 10 12.5 15 7.5" />
                </svg>
              </button>
            );
          })}
        </div>
        {opened?.kind === "group" ? (
          <div className="mt-2 grid grid-cols-2 gap-2">
            {opened.group.items.map((item) => {
              const active = isAccountTabActive(activeTab, item);
              return (
                <button
                  key={item.tab}
                  type="button"
                  onClick={() => onSelect(item.tab)}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-left text-xs font-semibold transition ${
                    active ? "bg-brand-50 text-brand-700" : "bg-white text-slate-500 shadow-soft hover:text-brand-600"
                  }`}
                >
                  <Icon href={item.icon} className="h-4 w-4 shrink-0" />
                  {item.label}
                </button>
              );
            })}
          </div>
        ) : null}
      </nav>
    );
  }

  return (
    <aside className="hidden w-56 shrink-0 md:block">
      <nav
        className="sticky top-20 max-h-[calc(100vh-6rem)] space-y-1 overflow-y-auto rounded-2xl bg-white p-3 shadow-soft"
        aria-label="Mục tài khoản"
      >
        {roleTitle ? <p className="px-3 pb-2 text-sm font-semibold text-slate-500">{roleTitle}</p> : null}
        {entries.map((entry) =>
          entry.kind === "tab" ? (
            <AccountTabButton key={entry.item.tab} item={entry.item} activeTab={activeTab} onSelect={onSelect} />
          ) : (
            <AccountNavGroupBlock key={entry.group.id} group={entry.group} activeTab={activeTab} onSelect={onSelect} />
          ),
        )}
      </nav>
    </aside>
  );
}

function AccountNavBody({
  user,
  pathname,
  children,
}: {
  user: AuthUser;
  pathname: string;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const search = useSearchParams();
  const entries = useMemo(() => accountNavEntries(user.role), [user.role]);
  const urlTab = accountTabFromLocation(pathname, search.get("tab"), user.role);
  const [tab, setTab] = useState<AccountTabId>(urlTab);

  useEffect(() => {
    setTab(urlTab);
  }, [urlTab]);

  function selectTab(next: string) {
    const parsed = parseAccountTab(next, user.role);
    setTab(parsed);
    router.replace(accountShellHref(user.role, parsed));
  }

  return (
    <AccountTabProvider value={{ tab, setTab: selectTab, user }}>
      <AccountTabList entries={entries} activeTab={tab} role={user.role} onSelect={selectTab} variant="side" />
      <div className="min-w-0 flex-1">
        <AccountTabList entries={entries} activeTab={tab} role={user.role} onSelect={selectTab} variant="mobile" />
        <main className="min-w-0">{children}</main>
      </div>
    </AccountTabProvider>
  );
}

function AccountLayout({
  user,
  pathname,
  children,
}: {
  user: AuthUser;
  pathname: string;
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen">
      <AdminStepUpModal />
      <header className="sticky top-0 z-40 border-b border-slate-100 bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-[96rem] items-center justify-between gap-4 px-4">
          <BrandLockup />
          <HeaderUserMenu user={user} />
        </div>
      </header>

      <div className="mx-auto flex max-w-[96rem] gap-5 px-4 py-6">
        <Suspense
          fallback={
            <div className="min-w-0 flex-1">
              <main className="min-w-0">{children}</main>
            </div>
          }
        >
          <AccountNavBody user={user} pathname={pathname}>
            {children}
          </AccountNavBody>
        </Suspense>
      </div>
    </div>
  );
}

function BrandLockup() {
  return (
    <Link href="/" className="flex min-w-0 shrink items-center gap-2">
      <BrandMark className="h-8 w-8 shrink-0 sm:h-9 sm:w-9" />
      <div className="min-w-0">
        <p className="text-sm leading-none sm:text-lg">
          <BrandWordmark />
        </p>
        <p className="mt-0.5 truncate text-[9px] leading-none text-slate-400 sm:text-[11px]">
          {BRAND_SLOGAN}
        </p>
      </div>
    </Link>
  );
}

const ACCOUNT_PUBLIC_REDIRECTS = [
  "/tai-khoan/kho",
  "/tai-khoan/bai-tap",
  "/tai-khoan/thuc-an",
  "/tai-khoan/cach-nau",
  "/tai-khoan/kien-thuc",
  "/tai-khoan/dung-cu",
  "/tai-khoan/mua-dung-cu",
  "/tai-khoan/may-tinh-calo",
  "/tai-khoan/batdau",
  "/tai-khoan/tao-lich-tap",
  "/tai-khoan/gop-y",
];

function isAccountRoute(pathname: string): boolean {
  if (!pathname.startsWith("/tai-khoan")) return false;
  return !ACCOUNT_PUBLIC_REDIRECTS.some(
    (p) => pathname === p || pathname.startsWith(`${p}/`),
  );
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [openNav, setOpenNav] = useState<string | null>(null);
  const [navLabels, setNavLabels] = useState(SITE_COPY_DEFAULTS.nav);
  const [cartCount, setCartCount] = useState(0);
  const isAccount = isAccountRoute(pathname);

  useEffect(() => {
    let live = true;
    void fetchSitePageMedia().then((media) => {
      if (live) setNavLabels(media.site_copy.nav);
    });
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function refreshCartCount() {
      try {
        const { getStoredUser } = await import("@/lib/auth");
        if (getStoredUser()) {
          const { shopApi } = await import("@/lib/shopApi");
          const cart = await shopApi.getCart();
          if (!cancelled) {
            setCartCount((cart.items || []).reduce((s, i) => s + i.quantity, 0));
          }
        } else {
          const { guestCartCount } = await import("@/lib/guestCart");
          if (!cancelled) setCartCount(guestCartCount());
        }
      } catch {
        if (!cancelled) setCartCount(0);
      }
    }
    void refreshCartCount();
    const onCart = () => void refreshCartCount();
    window.addEventListener("taptot:cart-changed", onCart);
    window.addEventListener(AUTH_EVENT, onCart);
    window.addEventListener(LOGOUT_EVENT, onCart);
    return () => {
      cancelled = true;
      window.removeEventListener("taptot:cart-changed", onCart);
      window.removeEventListener(AUTH_EVENT, onCart);
      window.removeEventListener(LOGOUT_EVENT, onCart);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { authApi } = await import("@/lib/authApi");
        const me = await authApi.me();
        if (cancelled) return;
        saveUser(me);
        setUser(me);
      } catch {
        if (cancelled) return;
        clearAuth();
        setUser(null);
      } finally {
        if (!cancelled) setAuthReady(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onLogout = () => setUser(null);
    const onAuth = (e: Event) => {
      const detail = (e as CustomEvent<AuthUser>).detail;
      if (detail) setUser(detail);
    };
    window.addEventListener(LOGOUT_EVENT, onLogout);
    window.addEventListener(AUTH_EVENT, onAuth);
    return () => {
      window.removeEventListener(LOGOUT_EVENT, onLogout);
      window.removeEventListener(AUTH_EVENT, onAuth);
    };
  }, []);

  useEffect(() => {
    if (!authReady || !isAccount) return;
    const stored = getStoredUser();
    if (!stored) {
      const next =
        typeof window !== "undefined"
          ? `${pathname}${window.location.search}`
          : pathname;
      router.replace(`/dang-nhap?next=${encodeURIComponent(next)}`);
      return;
    }
    if (!isStaff(stored.role) && !isCtv(stored.role) && !isNv(stored.role)) {
      clearAuth();
      router.replace("/dang-nhap");
      return;
    }
    const legacy = tabFromLegacyPath(pathname);
    if (legacy) {
      router.replace(accountShellHref(stored.role, legacy));
      return;
    }
    const path = pathname.replace(/\/$/, "") || "/";
    if (isAdmin(stored.role) && path === "/tai-khoan") {
      const tab = new URLSearchParams(window.location.search).get("tab");
      router.replace(accountShellHref(stored.role, tab));
      return;
    }
    if (!isAdmin(stored.role) && path === "/tai-khoan/quan-tri") {
      const tab = new URLSearchParams(window.location.search).get("tab");
      router.replace(accountShellHref(stored.role, tab));
      return;
    }
    if (!isAdmin(stored.role)) {
      const allowed = pathname.startsWith("/tai-khoan/lich") || isAccountShellPath(pathname);
      if (!allowed) {
        router.replace(accountShellHref(stored.role));
      }
    }
  }, [authReady, isAccount, pathname, router]);

  useEffect(() => {
    setOpenNav(null);
    window.scrollTo(0, 0);
  }, [pathname]);

  if (isAccount && !authReady) {
    return (
      <div className="grid min-h-screen place-items-center text-sm text-slate-400">
        Đang tải tài khoản…
      </div>
    );
  }

  if (isAccount && !user) {
    return (
      <div className="grid min-h-screen place-items-center text-sm text-slate-400">
        Đang chuyển hướng đăng nhập…
      </div>
    );
  }

  if (isAccount && user) {
    return (
      <AccountLayout user={user} pathname={pathname}>
        {children}
      </AccountLayout>
    );
  }

  const publicNav = buildPublicNav(navLabels);
  const wideWhiteCanvas =
    pathname === "/ve-taptot" ||
    pathname === "/lien-he" ||
    pathname === "/gop-y" ||
    pathname === "/cau-hoi-thuong-gap" ||
    pathname === "/thu-thach-100-ngay" ||
    pathname === "/sukien" ||
    pathname.startsWith("/sukien/");

  return (
    <div className={`min-h-screen pb-24 md:pb-0 ${pathname === "/" ? "bg-white" : ""} ${wideWhiteCanvas ? "lg:bg-white" : ""}`}>
      <AdminStepUpModal />
      <header className="sticky top-0 z-40 border-b border-slate-100 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-[4.5rem] max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
          <BrandLockup />

          <nav className="hidden min-w-0 flex-1 flex-nowrap items-center justify-center gap-3 md:flex">
            {publicNav.map((n) => {
              const active = isActive(pathname, n.href, n.children);
              const base = `whitespace-nowrap rounded-lg px-3 py-2 text-[13px] transition lg:px-4 lg:text-sm ${
                active
                  ? "bg-brand-50 font-semibold text-brand-700"
                  : "font-medium text-slate-600 hover:bg-brand-50 hover:text-brand-700"
              }`;
              if (n.children) {
                const open = openNav === n.href;
                return (
                  <div key={n.href} className="relative shrink-0">
                    <button
                      type="button"
                      className={`${base} inline-flex items-center gap-1`}
                      aria-expanded={open}
                      aria-haspopup="menu"
                      onClick={() => setOpenNav(open ? null : n.href)}
                    >
                      {n.label}
                      <svg
                        className={`h-3.5 w-3.5 shrink-0 transition ${open ? "rotate-180" : ""}`}
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth={2}
                      >
                        <path d="m6 9 6 6 6-6" />
                      </svg>
                    </button>
                    {open && (
                      <>
                        <button
                          type="button"
                          className="fixed inset-0 z-[55] cursor-default"
                          aria-label="Đóng menu"
                          onClick={() => setOpenNav(null)}
                        />
                        <div className="absolute left-0 top-full z-[60] pt-1">
                          <div
                            role="menu"
                            className="nav-menu-in min-w-[12rem] overflow-hidden rounded-xl border border-slate-100 bg-white py-1 shadow-soft"
                          >
                            {n.children.map((c) => (
                              <Link
                                key={c.href}
                                href={c.href}
                                role="menuitem"
                                onClick={() => setOpenNav(null)}
                                className={`block whitespace-nowrap px-4 py-2 text-sm font-medium transition hover:bg-brand-50 hover:text-brand-600 ${
                                  pathname === c.href ? "text-brand-700" : "text-slate-600"
                                }`}
                              >
                                {brandRichText(c.label)}
                              </Link>
                            ))}
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                );
              }
              return (
                <Link key={n.href} href={n.href} className={`${base} shrink-0`}>
                  {brandRichText(n.label)}
                </Link>
              );
            })}
          </nav>

          <div className="flex shrink-0 items-center gap-2">
            <Link
              href="/gio-hang"
              className="relative inline-flex h-10 w-10 items-center justify-center rounded-lg text-slate-600 transition hover:bg-brand-50 hover:text-brand-700"
              aria-label="Giỏ hàng"
            >
              <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}>
                <path d="M6 6h15l-1.5 9h-12z" />
                <path d="M6 6 5 3H2" />
                <circle cx="9" cy="20" r="1.2" />
                <circle cx="18" cy="20" r="1.2" />
              </svg>
              {cartCount > 0 ? (
                <span className="absolute -right-0.5 -top-0.5 grid min-w-[1.15rem] place-items-center rounded-full bg-brand-600 px-1 text-[10px] font-bold leading-4 text-white">
                  {cartCount > 99 ? "99+" : cartCount}
                </span>
              ) : null}
            </Link>
            <AuthMenu />
          </div>
        </div>
      </header>

      <main
        key={pathname}
        className={`page-enter mx-auto min-w-0 overflow-x-clip px-3 sm:px-4 ${
          pathname === "/" ? "max-w-7xl" : "max-w-6xl"
        } ${
          pathname === "/lien-he" ? "py-2 sm:py-3" : pathname === "/" ? "pt-6 pb-2" : "py-6"
        }`}
      >
        {children}
      </main>

      <div
        className={`mx-auto min-w-0 overflow-x-clip px-3 sm:px-4 ${
          pathname === "/" ? "max-w-7xl" : "max-w-6xl"
        }`}
      >
        <Footer />
      </div>

      {openNav && publicNav.some((n) => n.href === openNav && n.children) ? (
        <div className="fixed inset-0 z-[45] md:hidden">
          <button
            type="button"
            className="nav-backdrop-in absolute inset-0 bg-slate-900/40"
            aria-label="Đóng menu"
            onClick={() => setOpenNav(null)}
          />
          <div className="nav-sheet-in absolute inset-x-0 bottom-16 z-50 rounded-t-2xl border-t border-slate-100 bg-white p-3 pb-4 shadow-soft">
            {publicNav
              .filter((n) => n.href === openNav && n.children)
              .map((n) => (
                <div key={n.href}>
                  <p className="type-kicker px-2 pb-2 text-slate-400">
                    {n.label}
                  </p>
                  {n.children!.map((c) => (
                    <Link
                      key={c.href}
                      href={c.href}
                      onClick={() => setOpenNav(null)}
                      className={`block rounded-xl px-3 py-3 text-sm font-semibold transition ${
                        pathname === c.href || pathname.startsWith(`${c.href}/`)
                          ? "bg-brand-50 text-brand-700"
                          : "text-slate-600 hover:bg-slate-50"
                      }`}
                    >
                      {brandRichText(c.label)}
                    </Link>
                  ))}
                </div>
              ))}
          </div>
        </div>
      ) : null}

      <nav className="fixed inset-x-0 bottom-0 z-50 flex border-t border-slate-100 bg-white md:hidden">
        {publicNav.map((n) => {
          const active = isActive(pathname, n.href, n.children);
          const className = `flex min-w-0 flex-1 flex-col items-center gap-0.5 py-2.5 text-[11px] font-medium transition ${
            active ? "text-brand-600" : "text-slate-400"
          }`;
          if (n.children) {
            const open = openNav === n.href;
            return (
              <button
                key={n.href}
                type="button"
                className={className}
                aria-expanded={open}
                aria-haspopup="menu"
                onClick={() => setOpenNav(open ? null : n.href)}
              >
                <Icon href={n.href} className="h-6 w-6" />
                {n.short}
              </button>
            );
          }
          return (
            <Link key={n.href} href={n.href} className={className}>
              <Icon href={n.href} className="h-6 w-6" />
              {n.short}
            </Link>
          );
        })}
      </nav>
      {pathname.startsWith("/tai-khoan/quan-tri") ? null : <TaptotChat />}
    </div>
  );
}
