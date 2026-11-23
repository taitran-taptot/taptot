import { clearAuth, isAccountRole, isAuthenticated, saveUser, type AuthUser } from "./auth";
import { getOrCreateDeviceId } from "./deviceId";
import { apiFetch, AUTH_EVENT, LOGOUT_EVENT } from "./http";

async function postPublic<T>(path: string, body: unknown): Promise<T> {
  return apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) }, { auth: false });
}

function persistUser(user: AuthUser) {
  saveUser(user);
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(AUTH_EVENT, { detail: user }));
  }
}

export type EmployeeAccount = {
  id: string;
  email: string | null;
  display_name: string | null;
  role: string;
  is_active: boolean;
  created_at: string | null;
};

export type EmployeePage = {
  items: EmployeeAccount[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};

export type EmployeeQuery = {
  page?: number;
  page_size?: number;
  q?: string;
  created_from?: string;
  created_to?: string;
  status?: string;
  sort?: string;
};

export type EmployeeUpdate = {
  display_name?: string;
  email?: string;
  password?: string;
  is_active?: boolean;
};

export const authApi = {
  login: (email: string, password: string) =>
    postPublic<AuthUser>("/auth/login", { email, password }),

  logout: async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" }, { auth: true, requireAuth: false });
    } catch {
      /* ignore */
    }
    clearAuth();
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(LOGOUT_EVENT));
    }
  },

  me: () => apiFetch<AuthUser>("/auth/me", {}, { auth: true, requireAuth: false }),

  confirmPassword: (password: string) =>
    apiFetch<{ message: string }>(
      "/auth/confirm-password",
      { method: "POST", body: JSON.stringify({ password }) },
      { auth: true },
    ),

  changePassword: (current_password: string, new_password: string) =>
    apiFetch<{ message: string }>(
      "/auth/change-password",
      { method: "POST", body: JSON.stringify({ current_password, new_password }) },
      { auth: true },
    ),

  createStaff: (email: string, password: string, display_name: string) =>
    apiFetch<AuthUser>(
      "/admin/staff",
      { method: "POST", body: JSON.stringify({ email, password, display_name, role: "hlv" }) },
      { auth: true },
    ),

  createEmployee: (email: string, password: string, display_name: string) =>
    apiFetch<AuthUser>(
      "/admin/employees",
      { method: "POST", body: JSON.stringify({ email, password, display_name }) },
      { auth: true },
    ),

  listEmployees: (query: EmployeeQuery = {}) => {
    const u = new URLSearchParams();
    if (query.page) u.set("page", String(query.page));
    if (query.page_size) u.set("page_size", String(query.page_size));
    if (query.q) u.set("q", query.q);
    if (query.created_from) u.set("created_from", query.created_from);
    if (query.created_to) u.set("created_to", query.created_to);
    if (query.status) u.set("status", query.status);
    if (query.sort) u.set("sort", query.sort);
    const qs = u.toString();
    return apiFetch<EmployeePage>(`/admin/employees${qs ? `?${qs}` : ""}`, {}, { auth: true });
  },

  updateEmployee: (id: string, body: EmployeeUpdate) =>
    apiFetch<EmployeeAccount>(
      `/admin/employees/${id}`,
      { method: "PATCH", body: JSON.stringify(body) },
      { auth: true },
    ),

  deleteEmployee: (id: string) =>
    apiFetch<void>(`/admin/employees/${id}`, { method: "DELETE" }, { auth: true }),

  loginAndSave: async (email: string, password: string) => {
    const user = await authApi.login(email, password);
    if (!isAccountRole(user.role)) {
      clearAuth();
      throw new Error("Chỉ huấn luyện viên, cộng tác viên, nhân viên và quản trị được đăng nhập.");
    }
    persistUser(user);
    await claimGuestPlansAfterAuth();
    await mergeGuestCartAfterAuth();
    return user;
  },
};

/** Gộp giỏ guest (localStorage) vào giỏ tài khoản sau đăng nhập. */
export async function mergeGuestCartAfterAuth(): Promise<void> {
  try {
    const { getGuestCart, clearGuestCart, CART_CHANGED_EVENT } = await import("./guestCart");
    const items = getGuestCart();
    if (!items.length || !isAuthenticated()) return;
    const { shopApi } = await import("./shopApi");
    await shopApi.mergeCart(items);
    clearGuestCart();
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(CART_CHANGED_EVENT));
    }
  } catch {
    /* ignore merge errors — cart still usable as guest lines until next login */
  }
}

/** Gắn lịch guest trên thiết bị vào tài khoản vừa đăng nhập/đăng ký. */
export async function claimGuestPlansAfterAuth(): Promise<void> {
  try {
    const { getGuestPlanTokens, saveGuestPlanTokens, clearGuestPlanTokens } = await import("./guestPlans");
    const tokens = getGuestPlanTokens();
    if (!tokens.length || !isAuthenticated()) return;
    const { plansApi } = await import("./plansApi");
    const result = await plansApi.claim(tokens);
    const keep = new Set(result.skipped_full);
    const remaining = tokens.filter((t) => keep.has(t));
    if (remaining.length) saveGuestPlanTokens(remaining);
    else clearGuestPlanTokens();
  } catch {
    /* claim is best-effort */
  }
}

export interface FitnessBaseline {
  pushups_max?: number | null;
  pushup_variant?: "standard" | "incline_high" | "incline_low" | "knee" | string | null;
  pullups_max?: number | null;
  pull_test_variant?: "strict" | "hang" | "inverted_row" | "inverted_row_low" | string | null;
  pull_hold_seconds?: number | null;
  inverted_rows_max?: number | null;
  plank_seconds?: number | null;
  squats_max?: number | null;
  run_10min_meters?: number | null;
  test_kit?: "bar_rings" | "dumbbell" | "band" | string | null;
  db_press_reps?: number | null;
  db_press_kg?: number | null;
  db_row_reps?: number | null;
  db_row_kg?: number | null;
  goblet_reps?: number | null;
  goblet_kg?: number | null;
  band_level?: string | null;
  band_level_push?: string | null;
  band_level_pull?: string | null;
  band_level_squat?: string | null;
}

export interface WorkoutScheduleRequest {
  goal: string;
  gender: string;
  age: number;
  height_cm: number;
  weight_kg: number;
  activity: string;
  sessions_per_week: number;
  session_minutes: number;
  location: string;
  focus_areas: string[];
  equipment_list: string[];
  food_ids: number[];
  experience_level?: number;
  ai_suggest_foods?: boolean;
  fitness_baseline?: FitnessBaseline | null;
  duration_weeks?: number;
  /** Tốc độ đổi cân mong muốn (kg/tuần): giảm 0,5–1% cân; tăng 0,25–0,75% cân */
  kg_per_week?: number;
  /** Thử thách 100 ngày (14 tuần) */
  challenge_100_days?: boolean;
  /** Alias cũ — backend map sang challenge_100_days */
  curriculum_12_weeks?: boolean;
  /** familiarization = lịch Nhập môn do seed, không tạo từ wizard */
  generation_mode?: string | null;
  familiarization_path?: "first_push_pull" | string | null;
  /** ISO weekday 1=Mon … 7=Sun */
  preferred_weekdays?: number[];
  preferred_start_time?: string | null;
  redeem_code?: string | null;
}

export type FamiliarizationCatalog = {
  duration_weeks: number;
  duration_days?: number;
  paths: {
    key: "first_push_pull";
    label_vi: string;
    description_vi: string;
    target_level: string;
    duration_days?: number;
    duration_weeks?: number;
  }[];
  standards: Record<
    "male" | "female",
    Record<"basic" | "advanced", { key: string; label_vi: string; display_vi: string }[]>
  >;
  exit_goals?: Record<
    "male" | "female",
    { key: string; label_vi: string; display_vi: string }[]
  >;
};

export type AiWorkoutResult = {
  plan: unknown;
  plan_id?: number | null;
  share_token?: string | null;
  share_url_path?: string | null;
  view_path?: string | null;
  code_applied?: boolean;
};

export const aiApi = {
  familiarizationCatalog: () =>
    apiFetch<FamiliarizationCatalog>("/ai/familiarization-catalog", {}, { auth: false }),
  generateWorkout: (body: WorkoutScheduleRequest) =>
    apiFetch<AiWorkoutResult>(
      "/ai/generate-workout-schedule",
      {
        method: "POST",
        body: JSON.stringify(body),
        headers: { "X-Device-Id": getOrCreateDeviceId() },
      },
      { auth: true, requireAuth: false },
    ),
};

export type FeedbackCategory =
  | "equipment"
  | "workout_plan"
  | "meal_plan"
  | "food_catalog"
  | "exercise_catalog"
  | "knowledge"
  | "trainer"
  | "other";

export const feedbackApi = {
  submit: (payload: { category: FeedbackCategory; content: string; plan_url?: string }) =>
    apiFetch<{ id: number; category: string; title: string; message: string }>(
      "/feedback",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: true, requireAuth: false },
    ),

  contactTrainer: (payload: {
    full_name: string;
    phone_zalo: string;
    goal?: "lose_fat" | "gain";
    message?: string;
  }) =>
    apiFetch<{ id: number; message: string }>(
      "/contact/trainer",
      { method: "POST", body: JSON.stringify(payload) },
      { auth: false },
    ),
};

export type TrainerLeadStatus = "new" | "contacted" | "won" | "lost";

export type TrainerLead = {
  id: number;
  full_name: string;
  phone_zalo: string;
  goal: "lose_fat" | "gain" | null;
  message: string | null;
  status: TrainerLeadStatus;
  admin_note: string | null;
  created_at: string | null;
};

export const trainerContactAdminApi = {
  list: (p: {
    page?: number;
    page_size?: number;
    q?: string;
    status?: string;
    created_from?: string;
    created_to?: string;
  } = {}) => {
    const u = new URLSearchParams();
    if (p.page) u.set("page", String(p.page));
    u.set("page_size", String(p.page_size ?? 20));
    if (p.q) u.set("q", p.q);
    if (p.status) u.set("status", p.status);
    if (p.created_from) u.set("created_from", p.created_from);
    if (p.created_to) u.set("created_to", p.created_to);
    const qs = u.toString();
    return apiFetch<{
      items: TrainerLead[];
      total: number;
      page: number;
      page_size: number;
      pages: number;
    }>(`/admin/trainer-contacts${qs ? `?${qs}` : ""}`, {}, { auth: true });
  },
  patch: (id: number, body: { status?: TrainerLeadStatus; admin_note?: string | null }) =>
    apiFetch<TrainerLead>(
      `/admin/trainer-contacts/${id}`,
      { method: "PATCH", body: JSON.stringify(body) },
      { auth: true },
    ),
};
