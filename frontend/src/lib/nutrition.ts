import type { Activity, ExtraGoal, Gender, Goal, WeightGoal } from "./types";

// Mirrors api/app/services/workout_generation/nutrition_targets.py
export const ACTIVITY: Record<Activity, number> = {
  sedentary: 1.2,
  light: 1.375,
  moderate: 1.55,
  active: 1.725,
  very_active: 1.9,
};

export const GOAL_ADJ: Record<Goal, number> = {
  lose_weight: -550,
  maintain: 0,
  gain_muscle: 150,
  gain_weight: 300,
};

export const MAX_SURPLUS_KCAL = 500;
export const GAIN_MUSCLE_MIN_SURPLUS = 150;
export const TRAINING_MET = 2.5;

export const GOAL_LABEL: Record<Goal, string> = {
  lose_weight: "giảm cân/giảm mỡ",
  maintain: "giữ cân",
  gain_muscle: "tăng cân/tăng cơ",
  gain_weight: "tăng cân/tăng cơ",
};

/** TDEE lifestyle — nghề / đi lại hằng ngày, không phải số buổi gym. */
export const ACTIVITY_FIELD_LABEL = "Công việc / ngày thường";

export const ACTIVITY_OPTS: { value: Activity; label: string }[] = [
  { value: "sedentary", label: "Ngồi nhiều — văn phòng, học, lái xe" },
  { value: "light", label: "Đứng / đi nhẹ — giáo viên, bán hàng, nội trợ" },
  { value: "moderate", label: "Đi lại nhiều — phục vụ, y tá, shipper" },
  { value: "active", label: "Lao động chân tay — công trình, kho, nông" },
  { value: "very_active", label: "Lao động nặng cả ngày — khuân vác, thợ hồ" },
];

/** Calculator / AI — 3 mục tiêu calo cơ bản */
export const GOAL_OPTS: { value: Goal; icon: string; label: string }[] = [
  { value: "lose_weight", icon: "🔥", label: "Giảm cân/Giảm mỡ" },
  { value: "maintain", icon: "⚖️", label: "Giữ cân" },
  { value: "gain_muscle", icon: "💪", label: "Tăng cân/Tăng cơ" },
];

/** Plan builder / AI — mục tiêu chính cân nặng (chỉ chọn 1) */
export const WEIGHT_GOAL_OPTS: { value: WeightGoal; icon: string; label: string }[] = [
  { value: "lose_weight", icon: "🔥", label: "Giảm cân/Giảm mỡ" },
  { value: "maintain", icon: "⚖️", label: "Giữ cân" },
  { value: "gain_weight", icon: "📈", label: "Tăng cân/Tăng cơ" },
];

/** Plan builder / AI — mục tiêu bổ sung (chọn nhiều) */
export const EXTRA_GOAL_OPTS: { value: ExtraGoal; icon: string; label: string }[] = [
  { value: "physique", icon: "✨", label: "Cải thiện vóc dáng" },
  { value: "strength", icon: "🏋️", label: "Tăng sức mạnh" },
  { value: "endurance", icon: "🏃", label: "Tăng sức bền" },
  { value: "mental_health", icon: "🧠", label: "Sức khỏe tinh thần" },
  { value: "heartbreak_recovery", icon: "💔", label: "Phục hồi sau thất tình" },
];

/** ~7700 kcal ≈ 1 kg mỡ cơ thể */
export const KCAL_PER_KG = 7700;

/** Giảm cân hợp lý: 0,5–1% trọng lượng cơ thể / tuần. */
export const LOSS_WEEKLY_PCT_MIN = 0.005;
export const LOSS_WEEKLY_PCT_MAX = 0.01;
export const LOSS_WEEKLY_KG_ABS_MIN = 0.2;
export const LOSS_WEEKLY_KG_ABS_MAX = 1.5;

export const LOSS_WEEKLY_HINT =
  "Hợp lý khoảng 0,5–1% cân hiện tại mỗi tuần. Người nhẹ hơn thì số kg nhỏ hơn — tránh giảm quá nhanh, dễ ảnh hưởng đến sức khỏe.";

const LOSS_WEEKLY_PACES = [
  { pct: LOSS_WEEKLY_PCT_MIN, hint: "Ổn định", recommended: false },
  { pct: 0.0075, hint: "Vừa", recommended: true },
  { pct: LOSS_WEEKLY_PCT_MAX, hint: "Nhanh", recommended: false },
] as const;

export type LossWeeklyKgOpt = {
  value: number;
  label: string;
  hint: string;
  pctLabel: string;
  recommended: boolean;
};

function clampWeightKg(weightKg: number): number {
  if (!Number.isFinite(weightKg) || weightKg <= 0) return 65;
  return Math.min(250, Math.max(30, weightKg));
}

/** Half-even, matching Python round, so the calculator and the API pick the same 0.05 kg step. */
function roundHalfEven(value: number): number {
  const floor = Math.floor(value);
  const diff = value - floor;
  if (Math.abs(diff - 0.5) < 1e-8) return floor % 2 === 0 ? floor : floor + 1;
  return diff > 0.5 ? floor + 1 : floor;
}

/** Làm tròn 0,05 kg để hiện trên nút cho dễ đọc. */
export function roundWeeklyKg(kg: number): number {
  return roundHalfEven(kg * 20) / 20;
}

export function formatKgVi(kg: number): string {
  return `${String(kg).replace(".", ",")} kg`;
}

/** Tổng kg trên thử thách 100 ngày (14 tuần), làm tròn lên bậc 0,5 (8,0 / 8,5). */
export function challenge100DaysTotalKg(kgPerWeek: number, weeks = 14): number {
  const raw = kgPerWeek * weeks;
  return Math.ceil(raw * 2) / 2;
}

/** Ví dụ: "Giảm 8,5kg trong 100 ngày" / "Tăng 8,0kg trong 100 ngày". */
export function formatChallenge100DaysLabel(
  kind: "lose_weight" | "gain_weight",
  kgPerWeek: number,
): string {
  const total = challenge100DaysTotalKg(kgPerWeek);
  const kgText = `${total.toFixed(1).replace(".", ",")}kg`;
  return kind === "gain_weight" ? `Tăng ${kgText} trong 100 ngày` : `Giảm ${kgText} trong 100 ngày`;
}

function challengeGoalKind(
  goal?: string | null,
  goalVi?: string | null,
): "lose_weight" | "gain_weight" | null {
  if (goal === "lose_weight" || goal === "gain_weight") return goal;
  const vi = (goalVi || "").toLowerCase();
  if (vi.includes("giảm")) return "lose_weight";
  if (vi.includes("tăng")) return "gain_weight";
  return null;
}

/** Swap "14 tuần" on stored recaps for the kg-in-100-days label from wizard pace. */
export function recapWithChallenge100DaysGoal(
  recap: string | null | undefined,
  opts: {
    challenge?: boolean;
    kgPerWeek?: number | null;
    goal?: string | null;
    goalVi?: string | null;
  },
): string | null {
  const text = recap?.trim() || null;
  if (!text) return text;
  const kind = challengeGoalKind(opts.goal, opts.goalVi);
  if (!opts.challenge || kind == null || opts.kgPerWeek == null || opts.kgPerWeek <= 0) {
    return text;
  }
  const label = formatChallenge100DaysLabel(kind, opts.kgPerWeek);
  if (text.includes("trong 100 ngày")) return text;
  return text.replace(/\s*·\s*\d+\s*tuần/u, ` · ${label}`);
}

function capFirst(s: string): string {
  if (!s) return s;
  return s.charAt(0).toUpperCase() + s.slice(1);
}

const HERO_SKIP_PART =
  /^(nhà|phòng gym|thử thách 100 ngày|người mới|1–6 tháng|6–12 tháng|\d+\s*tuần)$/i;

/** Labeled 3-line hero recap for the plan overview header. */
export function formatPlanHeroRecapDisplay(recap: string | null | undefined): string | null {
  const text = recap?.trim() || null;
  if (!text) return text;
  const parts = text
    .split(/\n+/)
    .filter((line) => !/^\s*Ưu tiên:/i.test(line))
    .flatMap((line) => line.split(/\s*·\s*/))
    .map((p) => p.replace(/^(Thông tin cá nhân|Lịch tập|Mục tiêu):\s*/i, "").trim())
    .filter(Boolean);

  const personal: string[] = [];
  const schedule: string[] = [];
  let goal: string | null = null;

  for (const part of parts) {
    if (
      /^(nam|nữ)$/i.test(part) ||
      /^\d+\s*tuổi$/i.test(part) ||
      /^\d+\s*cm$/i.test(part) ||
      /^\d+(?:[.,]\d+)?\s*kg$/i.test(part)
    ) {
      personal.push(part);
      continue;
    }
    if (/trong 100 ngày/i.test(part) || /^(giảm|tăng)\s+\d/i.test(part)) {
      goal = part;
      continue;
    }
    if (HERO_SKIP_PART.test(part)) continue;
    if (/tháng\)\s*$/i.test(part) && /người mới|0–1|1–6|6–12/i.test(part)) continue;
    schedule.push(capFirst(part));
  }

  const lines: string[] = [];
  if (personal.length) lines.push(`Thông tin cá nhân: ${personal.join(" · ")}`);
  if (schedule.length) lines.push(`Lịch tập: ${schedule.join(" · ")}`);
  if (goal) lines.push(`Mục tiêu: ${goal}`);
  return lines.length ? lines.join("\n") : text;
}

export function chipsWithChallenge100DaysGoal(
  chips: string[],
  opts: {
    challenge?: boolean;
    kgPerWeek?: number | null;
    goal?: string | null;
    goalVi?: string | null;
  },
): string[] {
  const kind = challengeGoalKind(opts.goal, opts.goalVi);
  if (!opts.challenge || kind == null || opts.kgPerWeek == null || opts.kgPerWeek <= 0) {
    return chips;
  }
  const label = formatChallenge100DaysLabel(kind, opts.kgPerWeek);
  return chips.map((chip) => (/^\d+\s*tuần$/u.test(chip.trim()) ? label : chip));
}

export function lossWeeklyKgRange(weightKg: number): { min: number; max: number } {
  const w = clampWeightKg(weightKg);
  const min = Math.max(LOSS_WEEKLY_KG_ABS_MIN, roundWeeklyKg(w * LOSS_WEEKLY_PCT_MIN));
  const max = Math.min(LOSS_WEEKLY_KG_ABS_MAX, roundWeeklyKg(w * LOSS_WEEKLY_PCT_MAX));
  return { min, max: Math.max(min, max) };
}

export function lossWeeklyKgOpts(weightKg: number): LossWeeklyKgOpt[] {
  const w = clampWeightKg(weightKg);
  const { min, max } = lossWeeklyKgRange(w);
  return LOSS_WEEKLY_PACES.map(({ pct, hint, recommended }) => {
    const value = Math.min(max, Math.max(min, roundWeeklyKg(w * pct)));
    const pctText = `${String(+(pct * 100).toPrecision(3)).replace(".", ",")}%`;
    return {
      value,
      label: formatKgVi(value),
      hint,
      pctLabel: `${pctText} cân`,
      recommended,
    };
  });
}

export function defaultLossKgPerWeek(weightKg: number): number {
  const opts = lossWeeklyKgOpts(weightKg);
  return opts.find((o) => o.recommended)?.value ?? opts[0]?.value ?? 0.5;
}

/** Tăng cân: 0,25–0,75% trọng lượng cơ thể / tuần. */
export const GAIN_WEEKLY_PCT_MIN = 0.0025;
export const GAIN_WEEKLY_PCT_DEFAULT = 0.005;
export const GAIN_WEEKLY_PCT_MAX = 0.0075;
export const GAIN_WEEKLY_KG_ABS_MIN = 0.1;
export const GAIN_WEEKLY_KG_ABS_MAX = 1.5;

const GAIN_WEEKLY_PACES = [
  { pct: GAIN_WEEKLY_PCT_MIN, hint: "Chắc, ít mỡ", recommended: false },
  { pct: GAIN_WEEKLY_PCT_DEFAULT, hint: "Vừa", recommended: true },
  { pct: GAIN_WEEKLY_PCT_MAX, hint: "Nhanh", recommended: false },
] as const;

export function gainWeeklyKgRange(weightKg: number): { min: number; max: number } {
  const w = clampWeightKg(weightKg);
  const min = Math.max(GAIN_WEEKLY_KG_ABS_MIN, roundWeeklyKg(w * GAIN_WEEKLY_PCT_MIN));
  const max = Math.min(GAIN_WEEKLY_KG_ABS_MAX, roundWeeklyKg(w * GAIN_WEEKLY_PCT_MAX));
  return { min, max: Math.max(min, max) };
}

export function gainWeeklyKgOpts(weightKg: number): LossWeeklyKgOpt[] {
  const w = clampWeightKg(weightKg);
  const { min, max } = gainWeeklyKgRange(w);
  return GAIN_WEEKLY_PACES.map(({ pct, hint, recommended }) => {
    const value = Math.min(max, Math.max(min, roundWeeklyKg(w * pct)));
    const pctText = `${String(+(pct * 100).toPrecision(3)).replace(".", ",")}%`;
    return {
      value,
      label: formatKgVi(value),
      hint,
      pctLabel: `${pctText} cân`,
      recommended,
    };
  });
}

export function defaultGainKgPerWeek(weightKg: number): number {
  const opts = gainWeeklyKgOpts(weightKg);
  return opts.find((o) => o.recommended)?.value ?? opts[1]?.value ?? 0.5;
}

export interface NutritionResult {
  bmr: number;
  tdee: number;
  target: number;
  bmi: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  /** kg change estimate per week at current target (negative = lose) */
  weekly_kg?: number;
}

export type BmiBand = "underweight" | "normal" | "overweight" | "obese_1" | "obese_2";

export type BmiCategory = {
  key: BmiBand;
  vi: string;
  advice: string;
  cls: string;
  bg: string;
};

export function computeBmi(weightKg: number, heightCm: number): number | null {
  if (!Number.isFinite(weightKg) || !Number.isFinite(heightCm) || weightKg <= 0 || heightCm <= 0) {
    return null;
  }
  const hm = heightCm / 100;
  if (hm <= 0) return null;
  return Math.round((weightKg / (hm * hm)) * 10) / 10;
}

export function bmiCategory(b: number): BmiCategory {
  if (b < 18.5) {
    return {
      key: "underweight",
      vi: "Gầy (Thiếu cân)",
      advice: "Gợi ý tăng cân ở mức vừa để lấy lại sức khỏe.",
      cls: "text-amber-600",
      bg: "bg-amber-50",
    };
  }
  if (b < 23) {
    return {
      key: "normal",
      vi: "Bình thường (Lý tưởng)",
      advice: "Gợi ý tăng cân nhẹ ở mức chậm nhất nhằm tối ưu dáng.",
      cls: "text-brand-600",
      bg: "bg-brand-50",
    };
  }
  if (b < 25) {
    return {
      key: "overweight",
      vi: "Tiền béo phì (Thừa cân)",
      advice: "Gợi ý giảm về bình thường, chậm mà chắc.",
      cls: "text-orange-600",
      bg: "bg-orange-50",
    };
  }
  if (b < 30) {
    return {
      key: "obese_1",
      vi: "Béo phì độ I",
      advice: "Gợi ý giảm nhanh về bình thường.",
      cls: "text-rose-600",
      bg: "bg-rose-50",
    };
  }
  return {
    key: "obese_2",
    vi: "Béo phì độ II+",
    advice: "Nên tìm huấn luyện viên để được theo dõi sát.",
    cls: "text-rose-700",
    bg: "bg-rose-50",
  };
}

export function foundationNutritionRecap(band: BmiBand): { title: string; body: string } {
  if (band === "underweight") {
    return {
      title: "Ưu tiên tăng cân",
      body: "Lịch ghi hướng ăn dư calo nhẹ để tăng cân, đồng thời tăng tải balo và rút ngắn cardio.",
    };
  }
  if (band === "overweight") {
    return {
      title: "Ưu tiên giảm cân nhẹ",
      body: "Lịch kết hợp đi bộ hoặc jog nhẹ với thâm hụt calo vừa phải.",
    };
  }
  if (band === "obese_1" || band === "obese_2") {
    return {
      title: "Ưu tiên giảm cân nhẹ",
      body: "Lịch ưu tiên đi bộ, bài dễ trên ghế/tường, và thâm hụt calo vừa phải — tránh nhảy và chạy nhanh.",
    };
  }
  return {
    title: "Duy trì cân nặng",
    body: "",
  };
}

/** Matches api/app/services/workout_generation/bmi.py */
export const FOUNDATION_WEIGHT_GOAL_WEEKS = 4;
export const FOUNDATION_BMI_NORMAL_MIN = 18.5;
export const FOUNDATION_BMI_NORMAL_MAX = 22.9;
export const FOUNDATION_MIN_DAILY_KCAL = { female: 1200, male: 1500 } as const;

export type FoundationWeightGoal = "lose_weight" | "gain_weight" | "maintain";

export type FoundationWeightGoalCard = {
  bmi: number;
  targetBmi: number;
  band: BmiBand;
  bandVi: string;
  goal: FoundationWeightGoal;
  currentKg: number;
  targetKg: number;
  weeks: number;
  kgPerWeek: number;
  dailyKcal: number;
  proteinG: number;
  tdee: number;
  copyVi: string;
  summaryVi: string;
  title: string;
};

function foundationViInt(value: number): string {
  return Math.round(value).toLocaleString("vi-VN");
}

function foundationViKg(value: number): string {
  const rounded = Math.round(value * 10) / 10;
  if (rounded === Math.trunc(rounded)) return String(Math.trunc(rounded));
  return String(rounded).replace(".", ",");
}

export function goalFromBmiBand(band: BmiBand): FoundationWeightGoal {
  if (band === "underweight") return "gain_weight";
  if (band === "normal") return "maintain";
  return "lose_weight";
}

function clampWeeklyKgForGoal(
  weightKg: number,
  kg: number,
  goal: "lose_weight" | "gain_weight",
): number {
  const { min, max } = goal === "lose_weight" ? lossWeeklyKgRange(weightKg) : gainWeeklyKgRange(weightKg);
  return Math.max(min, Math.min(max, kg));
}

/** 4-week calorie card for foundation wizards — same math as the generated plan. */
export function foundationWeightGoalCard(input: {
  gender: Gender;
  age: number;
  heightCm: number;
  weightKg: number;
  activity: Activity;
  sessionsPerWeek?: number;
  sessionMinutes?: number;
}): FoundationWeightGoalCard | null {
  const { gender, age, heightCm, weightKg, activity, sessionsPerWeek, sessionMinutes } = input;
  if (
    !Number.isFinite(weightKg) ||
    !Number.isFinite(heightCm) ||
    !Number.isFinite(age) ||
    weightKg < 20 ||
    heightCm < 50
  ) {
    return null;
  }
  const bmi = computeBmi(weightKg, heightCm);
  if (bmi == null) return null;
  const cat = bmiCategory(bmi);
  const band = cat.key;
  const goal = goalFromBmiBand(band);
  const meters = heightCm / 100;
  let kgPerWeek = 0;
  let targetKg = weightKg;
  if (goal === "lose_weight") {
    kgPerWeek = clampWeeklyKgForGoal(
      weightKg,
      roundWeeklyKg(weightKg * LOSS_WEEKLY_PCT_MIN),
      "lose_weight",
    );
    targetKg = Math.max(30, weightKg - kgPerWeek * FOUNDATION_WEIGHT_GOAL_WEEKS);
    const floorKg = FOUNDATION_BMI_NORMAL_MIN * meters * meters;
    targetKg = Math.max(targetKg, Math.min(weightKg, floorKg));
  } else if (goal === "gain_weight") {
    kgPerWeek = clampWeeklyKgForGoal(
      weightKg,
      roundWeeklyKg(weightKg * GAIN_WEEKLY_PCT_MIN),
      "gain_weight",
    );
    targetKg = weightKg + kgPerWeek * FOUNDATION_WEIGHT_GOAL_WEEKS;
    const capKg = FOUNDATION_BMI_NORMAL_MAX * meters * meters;
    targetKg = Math.min(targetKg, Math.max(weightKg, capKg));
  }
  targetKg = Math.round(targetKg * 10) / 10;
  const nutritionGoal: Goal = goal === "gain_weight" ? "gain_weight" : goal;
  const nutrition = computeNutrition(
    gender,
    nutritionGoal,
    activity,
    weightKg,
    heightCm,
    age,
    goal === "maintain" ? undefined : kgPerWeek,
    sessionsPerWeek,
    sessionMinutes,
  );
  const floor = FOUNDATION_MIN_DAILY_KCAL[gender];
  const dailyKcal = goal === "lose_weight" ? Math.max(floor, nutrition.target) : nutrition.target;
  const proteinWeight = goal === "lose_weight" ? targetKg : weightKg;
  const proteinG = Math.round(proteinWeight * (goal === "gain_weight" ? 2.0 : 1.8));
  const targetBmi = Math.round((targetKg / (meters * meters)) * 10) / 10;
  const currentS = foundationViKg(weightKg);
  const targetS = foundationViKg(targetKg);
  const kcalS = foundationViInt(dailyKcal);
  const proteinS = foundationViInt(proteinG);
  const bmiS = foundationViKg(targetBmi);
  const recap = foundationNutritionRecap(band);
  let copyVi: string;
  let summaryVi: string;
  if (goal === "lose_weight") {
    copyVi =
      `Do BMI của bạn đang là ${cat.vi.toLowerCase()}.\n` +
      `${currentS} kg — ăn khoảng ${kcalS} kcal/ngày ` +
      `để giảm còn khoảng ${targetS} kg (BMI ${bmiS}) trong 1 tháng, ` +
      `hướng về BMI bình thường 18,5–22,9 với tốc độ an toàn nhất.`;
    summaryVi = `~${kcalS} kcal/ngày · giảm còn ~${targetS} kg / 1 tháng`;
  } else if (goal === "gain_weight") {
    copyVi =
      `Do BMI của bạn đang là ${cat.vi.toLowerCase()}.\n` +
      `${currentS} kg — ăn khoảng ${kcalS} kcal/ngày ` +
      `để tăng lên khoảng ${targetS} kg (BMI ${bmiS}) trong 1 tháng, ` +
      `hướng về BMI bình thường 18,5–22,9 với tốc độ an toàn nhất.`;
    summaryVi = `~${kcalS} kcal/ngày · tăng lên ~${targetS} kg / 1 tháng`;
  } else {
    copyVi =
      `Do BMI của bạn đang là ${cat.vi.toLowerCase()}.\n` +
      `${currentS} kg — ăn khoảng ${kcalS} kcal/ngày ` +
      `để duy trì BMI trong vùng bình thường 18,5–22,9 trong 1 tháng.`;
    summaryVi = `~${kcalS} kcal/ngày · duy trì ~${currentS} kg`;
  }
  return {
    bmi,
    targetBmi,
    band,
    bandVi: cat.vi,
    goal,
    currentKg: Math.round(weightKg * 10) / 10,
    targetKg,
    weeks: FOUNDATION_WEIGHT_GOAL_WEEKS,
    kgPerWeek,
    dailyKcal,
    proteinG,
    tdee: nutrition.tdee,
    copyVi,
    summaryVi,
    title: recap.title,
  };
}

type ChallengePaceKind = "slowest" | "medium" | "fastest";

function challengePaceByKind(
  kind: "lose_weight" | "gain_weight",
  weightKg: number,
  pace: ChallengePaceKind,
): number {
  const opts = kind === "gain_weight" ? gainWeeklyKgOpts(weightKg) : lossWeeklyKgOpts(weightKg);
  if (pace === "slowest") return opts[0]?.value ?? 0.2;
  if (pace === "fastest") return opts[opts.length - 1]?.value ?? 0.5;
  return opts.find((item) => item.recommended)?.value ?? opts[1]?.value ?? 0.5;
}

/** Pace to badge as Gợi ý when the chosen main challenge matches the BMI band. */
export function recommendedBmiChallengePace(
  bmi: number,
  goal: WeightGoal,
  weightKg: number,
): number | null {
  if (goal !== "lose_weight" && goal !== "gain_weight") return null;
  const band = bmiCategory(bmi).key;
  if (goal === "gain_weight") {
    if (band === "underweight") return challengePaceByKind("gain_weight", weightKg, "medium");
    if (band === "normal") return challengePaceByKind("gain_weight", weightKg, "slowest");
    return null;
  }
  if (band === "overweight") return challengePaceByKind("lose_weight", weightKg, "slowest");
  if (band === "obese_1" || band === "obese_2") {
    return challengePaceByKind("lose_weight", weightKg, "fastest");
  }
  return null;
}

function fatBounds(weightKg: number, target: number): { floor: number; cap: number } {
  const safe = Math.max(target, 1);
  const cap = (0.3 * safe) / 9;
  let floor = Math.max(0.6 * weightKg, (0.2 * safe) / 9);
  if (floor > cap) floor = cap;
  return { floor, cap };
}

function macrosFor(goal: Goal | WeightGoal, weightKg: number, target: number) {
  const safe = Math.max(target, 1);
  let protein = goal === "gain_muscle" || goal === "gain_weight" ? weightKg * 2.0 : weightKg * 1.8;
  let fat =
    goal === "gain_muscle" || goal === "gain_weight"
      ? Math.max(weightKg * 0.9, (0.22 * safe) / 9)
      : Math.max(weightKg * 0.8, (0.2 * safe) / 9);
  protein = Math.max(weightKg * 1.6, Math.min(weightKg * 2.0, protein));
  const bounds = fatBounds(weightKg, safe);
  fat = Math.min(bounds.cap, Math.max(bounds.floor, fat));
  let carbFloor = Math.min(weightKg * 1.5, (0.2 * safe) / 4);
  carbFloor = Math.max(carbFloor, Math.min(40, (0.15 * safe) / 4));
  while (protein * 4 + fat * 9 + carbFloor * 4 > safe + 0.5 && protein > weightKg * 1.6 + 0.05) {
    protein = Math.max(weightKg * 1.6, protein - 0.1);
  }
  while (protein * 4 + fat * 9 + carbFloor * 4 > safe + 0.5 && carbFloor > 0) {
    carbFloor = Math.max(0, carbFloor - 0.5);
  }
  let carbs = Math.max(carbFloor, (safe - protein * 4 - fat * 9) / 4);
  const round1 = (value: number) => roundHalfEven(value * 10) / 10;
  const proteinR = round1(protein);
  const fatR = round1(fat);
  let carbsR = round1(carbs);
  const drift = safe - (proteinR * 4 + fatR * 9 + carbsR * 4);
  carbsR = round1(Math.max(0, carbsR + drift / 4));
  return { protein_g: proteinR, fat_g: fatR, carbs_g: carbsR };
}

export function clampCalorieTarget(
  tdee: number,
  _goal: Goal | WeightGoal,
  desiredDelta: number,
  _weightKg: number,
  gender: Gender,
  bmr: number,
): number {
  let raw = Math.max(1, tdee + desiredDelta);
  if (_goal === "gain_muscle" || _goal === "gain_weight") {
    raw = Math.min(tdee + MAX_SURPLUS_KCAL, Math.max(tdee, raw));
  } else if (_goal === "lose_weight") {
    raw = Math.min(tdee, raw);
  } else if (_goal === "maintain") {
    raw = tdee;
  }
  const minDaily = FOUNDATION_MIN_DAILY_KCAL[gender] ?? FOUNDATION_MIN_DAILY_KCAL.male;
  const floor = Math.max(minDaily, roundHalfEven(bmr));
  return Math.max(floor, raw);
}

function exerciseKcalPerDay(weightKg: number, sessions?: number, minutes?: number): number {
  const count = sessions ?? 0;
  const length = minutes ?? 0;
  if (count <= 0 || length <= 0 || weightKg <= 0) return 0;
  return roundHalfEven((count * length * TRAINING_MET * weightKg) / 60 / 7);
}

export function computeNutrition(
  gender: Gender,
  goal: Goal,
  activity: Activity,
  weightKg: number,
  heightCm: number,
  age: number,
  kgPerWeek?: number,
  sessionsPerWeek?: number,
  sessionMinutes?: number,
): NutritionResult {
  const bmr =
    gender === "female"
      ? 10 * weightKg + 6.25 * heightCm - 5 * age - 161
      : 10 * weightKg + 6.25 * heightCm - 5 * age + 5;
  const tdee =
    Math.trunc(bmr * (ACTIVITY[activity] ?? 1.375)) +
    exerciseKcalPerDay(weightKg, sessionsPerWeek, sessionMinutes);
  let desired = 0;
  if (goal === "lose_weight") {
    const band = lossWeeklyKgRange(weightKg);
    const raw = kgPerWeek != null && kgPerWeek > 0 ? kgPerWeek : roundWeeklyKg(weightKg * 0.0075);
    const rate = Math.min(band.max, Math.max(band.min, raw));
    desired = -roundHalfEven((rate * KCAL_PER_KG) / 7);
  } else if (goal === "gain_weight" || goal === "gain_muscle") {
    const band = gainWeeklyKgRange(weightKg);
    const pct = goal === "gain_muscle" ? GAIN_WEEKLY_PCT_MIN : GAIN_WEEKLY_PCT_DEFAULT;
    const raw = kgPerWeek != null && kgPerWeek > 0 ? kgPerWeek : roundWeeklyKg(weightKg * pct);
    const rate = Math.min(band.max, Math.max(band.min, raw));
    let delta = roundHalfEven((rate * KCAL_PER_KG) / 7);
    if (goal === "gain_muscle") delta = Math.max(GAIN_MUSCLE_MIN_SURPLUS, delta);
    desired = Math.min(MAX_SURPLUS_KCAL, delta);
  }
  const target = clampCalorieTarget(tdee, goal, desired, weightKg, gender, bmr);
  const hm = heightCm / 100;
  const bmi = Math.round((weightKg / (hm * hm)) * 10) / 10;
  const macros = macrosFor(goal, weightKg, target);
  const weekly_kg = Math.round(((target - tdee) * 7) / KCAL_PER_KG * 100) / 100;
  return {
    bmr: Math.trunc(bmr),
    tdee,
    target,
    bmi,
    protein_g: macros.protein_g,
    fat_g: macros.fat_g,
    carbs_g: macros.carbs_g,
    weekly_kg,
  };
}

/**
 * Recalculate daily calorie target from desired weekly weight change.
 * weekly_kg on the result is signed: gain positive, loss negative.
 */
export function targetFromWeeklyRate(
  tdee: number,
  weightGoal: WeightGoal,
  kgPerWeek: number,
  weightKg: number,
  opts?: { gender?: Gender; bmr?: number },
): NutritionResult {
  const gender = opts?.gender ?? "male";
  const bmr = opts?.bmr ?? tdee / 1.55;
  let desired = 0;
  if (weightGoal === "lose_weight") {
    const band = lossWeeklyKgRange(weightKg);
    const rate = Math.min(band.max, Math.max(band.min, Math.max(0, kgPerWeek)));
    desired = -roundHalfEven((rate * KCAL_PER_KG) / 7);
  } else if (weightGoal === "gain_weight") {
    const band = gainWeeklyKgRange(weightKg);
    const rate = Math.min(band.max, Math.max(band.min, Math.max(0, kgPerWeek)));
    desired = Math.min(MAX_SURPLUS_KCAL, roundHalfEven((rate * KCAL_PER_KG) / 7));
  }
  const target = clampCalorieTarget(tdee, weightGoal, desired, weightKg, gender, bmr);
  const weekly_kg = Math.round(((target - tdee) * 7) / KCAL_PER_KG * 100) / 100;
  const macros = macrosFor(weightGoal, weightKg, target);
  const hmDummy = computeNutrition(gender, weightGoal === "gain_weight" ? "gain_weight" : weightGoal, "moderate", weightKg, 170, 25);
  return {
    bmr: Math.trunc(bmr),
    tdee,
    target,
    bmi: hmDummy.bmi,
    protein_g: macros.protein_g,
    fat_g: macros.fat_g,
    carbs_g: macros.carbs_g,
    weekly_kg,
  };
}

export function gramsToMacroPercents(n: NutritionResult): { protein: number; carbs: number; fat: number } {
  const t = Math.max(1, n.target);
  const protein = Math.round(((n.protein_g * 4) / t) * 100);
  const fat = Math.round(((n.fat_g * 9) / t) * 100);
  const carbs = Math.max(0, 100 - protein - fat);
  return { protein, carbs, fat };
}

/** Recalculate grams from calorie target + P/C/F percents (normalized to 100). */
export function applyMacroPercents(
  n: NutritionResult,
  pct: { protein: number; carbs: number; fat: number },
): NutritionResult {
  let protein = Math.min(70, Math.max(10, Math.round(pct.protein) || 0));
  let carbs = Math.min(75, Math.max(5, Math.round(pct.carbs) || 0));
  let fat = Math.min(50, Math.max(15, Math.round(pct.fat) || 0));
  const sum = protein + carbs + fat;
  if (sum !== 100 && sum > 0) {
    protein = Math.round((protein / sum) * 100);
    fat = Math.round((fat / sum) * 100);
    carbs = Math.max(0, 100 - protein - fat);
  }
  const t = n.target;
  return {
    ...n,
    protein_g: Math.round(((t * protein) / 100 / 4) * 10) / 10,
    carbs_g: Math.round(((t * carbs) / 100 / 4) * 10) / 10,
    fat_g: Math.round(((t * fat) / 100 / 9) * 10) / 10,
  };
}

export function formatGoalsLabel(weightGoal: WeightGoal, extras: ExtraGoal[]): string {
  const parts = [
    WEIGHT_GOAL_OPTS.find((o) => o.value === weightGoal)?.label ?? weightGoal,
    ...extras.map((e) => EXTRA_GOAL_OPTS.find((o) => o.value === e)?.label ?? e),
  ];
  return parts.join(", ");
}
