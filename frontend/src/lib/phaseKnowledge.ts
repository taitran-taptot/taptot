import { canonicalizeKnowledgeSlug } from "@/lib/knowledgeSlugAliases";

export type PhaseKnowledgeRef = { slug: string; label: string };

export type ExperienceLevel = 1 | 2 | 3;
export type PhaseMonth = 1 | 2 | 3;

const R = {
  readPlan: {
    slug: "cach-doc-lich-tap-va-quy-uoc-buoi-tap",
    label: "Cách đọc lịch tập và quy ước buổi tập",
  },
  goals: {
    slug: "xac-dinh-muc-tieu-tap-luyen",
    label: "Xác định mục tiêu tập luyện",
  },
  muscles: {
    slug: "ban-do-cac-nhom-co-chinh",
    label: "Bản đồ các nhóm cơ chính",
  },
  calories: {
    slug: "nang-luong-va-can-nang-an-thieu-an-vua-an-nhieu-hon",
    label: "Năng lượng và cân nặng: ăn thiếu, ăn vừa, ăn nhiều hơn",
  },
  tdee: {
    slug: "cach-uoc-luong-calo-co-the-dot-moi-ngay",
    label: "Cách ước lượng calo cơ thể đốt mỗi ngày",
  },
  macros: {
    slug: "dam-tinh-bot-va-chat-beo",
    label: "Đạm, tinh bột và chất béo",
  },
  warmup: {
    slug: "khoi-dong-va-van-dong-khop",
    label: "Khởi động và vận động khớp",
  },
  form: {
    slug: "ky-thuat-tap-dung-va-an-toan-cho-khop",
    label: "Kỹ thuật tập đúng và an toàn cho khớp",
  },
  vif: {
    slug: "ba-nut-chinh-tap-bao-nhieu-nang-the-nao-may-lan-mot-tuan",
    label: "Ba nút chỉnh: tập bao nhiêu, nặng thế nào, mấy lần một tuần",
  },
  recovery: {
    slug: "phuc-hoi-giac-ngu-va-tien-bo",
    label: "Phục hồi, giấc ngủ và tiến bộ",
  },
  overload: {
    slug: "tap-kho-hon-tung-chut-mot",
    label: "Tập khó hơn từng chút một",
  },
  beginnerDeload: {
    slug: "tuan-xa-tai-nhe-deload-cho-nguoi-moi",
    label: "Tuần xả tải nhẹ (Deload) cho người mới",
  },
  soreVsInjury: {
    slug: "moi-co-sau-tap-va-dau-can-dung",
    label: "Mỏi cơ sau tập và đau cần dừng",
  },
  glossary: {
    slug: "tu-dien-thuat-ngu-tap-luyen-cho-nguoi-moi",
    label: "Từ điển thuật ngữ tập luyện cho người mới",
  },
  movementPatterns: {
    slug: "mau-van-dong-va-cach-tang-giam-do-kho-bai-tap",
    label: "Mẫu vận động và cách tăng, giảm độ khó bài tập",
  },
  cardio: {
    slug: "bai-tim-mach-cho-suc-khoe-va-giam-mo",
    label: "Bài tim mạch cho sức khỏe và giảm mỡ",
  },
  painGuide: {
    slug: "theo-doi-dau-va-dau-hieu-can-di-kham",
    label: "Theo dõi đau và dấu hiệu cần đi khám",
  },
  hydration: {
    slug: "nuoc-dien-giai-va-ruou-bia-khi-tap-luyen",
    label: "Nước, điện giải và rượu bia khi tập luyện",
  },
  supplements: {
    slug: "thuc-pham-bo-sung-theo-muc-do-bang-chung",
    label: "Thực phẩm bổ sung theo mức độ bằng chứng",
  },
  overloadAdv: {
    slug: "lam-bai-kho-hon-khi-da-khong-tang-ta-moi-tuan",
    label: "Làm bài khó hơn khi đã không tăng tạ mỗi tuần",
  },
  rpe: {
    slug: "hiep-nay-con-nang-den-muc-nao",
    label: "Hiệp này còn nặng đến mức nào?",
  },
  volumeMuscle: {
    slug: "moi-nhom-co-tap-bao-nhieu-hiep-mot-tuan",
    label: "Mỗi nhóm cơ tập bao nhiêu hiệp một tuần?",
  },
  deload: {
    slug: "khi-nao-nen-tap-nhe-mot-tuan",
    label: "Khi nào nên tập nhẹ một tuần?",
  },
  carbCycle: {
    slug: "ngay-tap-an-nhieu-tinh-bot-hon-ngay-nghi",
    label: "Ngày tập ăn nhiều tinh bột hơn ngày nghỉ",
  },
  refeed: {
    slug: "ngay-an-du-va-tuan-nghi-siet-khi-dang-giam-mo",
    label: "Ngày ăn đủ và tuần nghỉ siết khi đang giảm mỡ",
  },
  mmc: {
    slug: "cam-co-dang-lam-viec-va-nhip-nang-ha",
    label: "Cảm cơ đang làm việc và nhịp nâng hạ",
  },
  intensityTech: {
    slug: "ba-cach-tap-day-hon-khi-it-thoi-gian",
    label: "Ba cách tập dày hơn khi ít thời gian",
  },
  periodization: {
    slug: "chia-lich-thanh-tung-giai-doan",
    label: "Chia lịch thành từng giai đoạn",
  },
  brace: {
    slug: "hit-tho-va-giu-than-vung-khi-tap",
    label: "Hít thở và giữ thân vững khi tập",
  },
  homeGear: {
    slug: "tap-tai-nha-chon-va-su-dung-dung-cu-an-toan",
    label: "Tập tại nhà: chọn và sử dụng dụng cụ an toàn",
  },
  journal: {
    slug: "theo-doi-tien-bo-va-nhat-ky-tap-luyen",
    label: "Theo dõi tiến bộ và nhật ký tập luyện",
  },
  portions: {
    slug: "uoc-luong-khau-phan-va-an-uong-thuc-te",
    label: "Ước lượng khẩu phần và ăn uống thực tế",
  },
  mistakes: {
    slug: "nhung-sai-lam-pho-bien-khi-moi-bat-dau-tap-luyen",
    label: "Những sai lầm phổ biến khi mới bắt đầu tập luyện",
  },
} as const satisfies Record<string, PhaseKnowledgeRef>;

type KnowledgeKey = keyof typeof R;
type GoalBucket = "lose" | "gain" | "maintain";
type JobGroup = "sit" | "walk" | "heavy";

function goalBucket(goal: string | null | undefined): GoalBucket {
  const g = String(goal || "").trim().toLowerCase();
  if (g === "gain_weight" || g === "gain_muscle") return "gain";
  if (g === "lose_weight") return "lose";
  return "maintain";
}

function jobGroup(activity: string | null | undefined): JobGroup {
  const job = String(activity || "").trim().toLowerCase();
  if (job === "sedentary") return "sit";
  if (job === "active" || job === "very_active") return "heavy";
  return "walk";
}

function nutritionKey(bucket: GoalBucket): KnowledgeKey {
  if (bucket === "lose") return "calories";
  if (bucket === "gain") return "macros";
  return "tdee";
}

function phaseOneNutrition(level: ExperienceLevel, job: JobGroup, bucket: GoalBucket): KnowledgeKey {
  if ((level === 2 || level === 3) && job === "walk" && bucket === "gain") return "tdee";
  if ((level === 2 || level === 3) && job === "walk" && bucket === "maintain") return "calories";
  return nutritionKey(bucket);
}

function phaseOne(level: ExperienceLevel, job: JobGroup, bucket: GoalBucket): KnowledgeKey[] {
  const nutrition = phaseOneNutrition(level, job, bucket);
  if (level === 1) {
    if (job === "sit") return ["readPlan", "warmup", "form", nutrition];
    if (job === "heavy") return ["readPlan", "painGuide", "brace", nutrition];
    return ["readPlan", "form", "homeGear", nutrition];
  }
  if (level === 2) {
    const third: KnowledgeKey = job === "sit" ? "warmup" : job === "heavy" ? "painGuide" : "form";
    return ["readPlan", "vif", third, nutrition];
  }
  const third: KnowledgeKey = job === "sit" ? "rpe" : job === "heavy" ? "painGuide" : "volumeMuscle";
  return ["readPlan", "periodization", third, nutrition];
}

function phaseTwo(level: ExperienceLevel, job: JobGroup, bucket: GoalBucket): KnowledgeKey[] {
  if (level === 1) {
    if (job === "heavy") return ["movementPatterns", "glossary", "recovery", "portions"];
    return ["movementPatterns", "soreVsInjury", "glossary", "portions"];
  }
  if (level === 2) {
    if (job === "sit") {
      const fourth: KnowledgeKey = bucket === "lose" ? "portions" : "soreVsInjury";
      return ["overload", "rpe", "form", fourth];
    }
    if (job === "heavy") return ["overload", "form", "soreVsInjury", "portions"];
    return ["overload", "rpe", "soreVsInjury", "portions"];
  }
  if (job === "sit") {
    const fourth: KnowledgeKey = bucket === "lose" ? "portions" : "hydration";
    return ["overloadAdv", "mmc", "intensityTech", fourth];
  }
  if (job === "heavy") return ["overloadAdv", "mmc", "soreVsInjury", "portions"];
  const fourth: KnowledgeKey = bucket === "lose" ? "portions" : "hydration";
  return ["overloadAdv", "mmc", "rpe", fourth];
}

function phaseThree(level: ExperienceLevel, job: JobGroup, bucket: GoalBucket): KnowledgeKey[] {
  if (level === 1) {
    const fourth: KnowledgeKey = bucket === "lose" ? (job === "heavy" ? "hydration" : "cardio") : "mistakes";
    return ["overload", "beginnerDeload", "journal", fourth];
  }
  if (level === 2) {
    if (job === "heavy") {
      const fourth: KnowledgeKey = bucket === "lose" ? "hydration" : bucket === "gain" ? "tdee" : "calories";
      return ["volumeMuscle", "recovery", "journal", fourth];
    }
    let fourth: KnowledgeKey;
    if (bucket === "lose") fourth = job === "sit" ? "carbCycle" : "cardio";
    else if (job === "walk") fourth = bucket === "gain" ? "macros" : "tdee";
    else fourth = "portions";
    return ["volumeMuscle", "periodization", "journal", fourth];
  }
  if (job === "sit") {
    if (bucket === "lose") return ["deload", "journal", "carbCycle", "refeed"];
    return ["deload", "journal", "portions", "supplements"];
  }
  if (job === "walk") {
    if (bucket === "lose") return ["deload", "journal", "carbCycle", "refeed"];
    if (bucket === "gain") return ["deload", "journal", "portions", "macros"];
    return ["deload", "journal", "portions", "tdee"];
  }
  if (bucket === "lose") return ["deload", "recovery", "hydration", "refeed"];
  return ["deload", "recovery", "hydration", "supplements"];
}

/** Four articles for one phase, in the order to read that month. Location does not change the list. */
function keysForPhase(
  level: ExperienceLevel,
  month: PhaseMonth,
  goal: string | null | undefined,
  activity: string | null | undefined,
  _location: string | null | undefined,
): KnowledgeKey[] {
  const bucket = goalBucket(goal);
  const job = jobGroup(activity);
  const phases = [phaseOne(level, job, bucket), phaseTwo(level, job, bucket), phaseThree(level, job, bucket)];
  return phases[month - 1];
}

export function clampExperienceLevel(raw: number | null | undefined): ExperienceLevel {
  const n = Math.round(Number(raw));
  if (n >= 3) return 3;
  if (n === 2) return 2;
  return 1;
}

export function refsForChallengePhases(
  level: number | null | undefined,
  opts?: { goal?: string | null; activity?: string | null; location?: string | null },
): PhaseKnowledgeRef[][] {
  const exp = clampExperienceLevel(level);
  return ([1, 2, 3] as PhaseMonth[]).map((month) =>
    keysForPhase(exp, month, opts?.goal, opts?.activity, opts?.location).map((key) => R[key]),
  );
}

export function refsForPhase(
  level: number | null | undefined,
  month: number | null | undefined,
  opts?: { goal?: string | null; activity?: string | null; location?: string | null },
): PhaseKnowledgeRef[] {
  if (month !== 1 && month !== 2 && month !== 3) return [];
  return refsForChallengePhases(level, opts)[month - 1];
}

export function knowledgeHref(slug: string) {
  const s = canonicalizeKnowledgeSlug(slug);
  if (!s) return "/kien-thuc";
  return `/kien-thuc/${encodeURIComponent(s)}`;
}

export function knowledgeSlugFromPathname(pathname: string): string {
  const m = /^\/kien-thuc\/([^/]+)\/?$/.exec(pathname || "");
  if (!m?.[1]) return "";
  try {
    return canonicalizeKnowledgeSlug(decodeURIComponent(m[1]));
  } catch {
    return canonicalizeKnowledgeSlug(m[1]);
  }
}
