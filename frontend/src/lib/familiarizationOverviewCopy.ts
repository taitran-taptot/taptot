import type { PlanInsights } from "@/lib/plansApi";

export const FAMILIARIZATION_MISSION_TITLE_VI = "Bạn cần làm gì";

export const FAMILIARIZATION_MISSION_VI = [
  "Hãy cảm nhận cơ thể ở từng bài tập để làm quen với động tác.",
  "Chú ý hít thở đều, không nín thở hoặc thở dốc.",
  "Nếu mệt quá hãy giảm số lần hoặc nghỉ thêm 30–60 giây.",
  "Nạp đủ đạm 1,6–2,0 g/kg cân nặng mỗi ngày từ món quen (trứng, thịt nạc, cá, đậu).",
  "Uống khoảng 40–45 ml nước/kg, ngủ 7–8,5 tiếng trước 23h.",
  "Ngày nghỉ đi bộ nhẹ 15–20 phút.",
]
  .map((line, i) => `${i + 1}. ${line}`)
  .join("\n");

const OUTCOME_CLOSING_VI =
  "Đây sẽ là nền tảng để bạn tiếp tục tập luyện lên cao hơn hoặc tham gia các thử thách của TAPTOT.";

const WEEK_PROGRESS_VI =
  "Tuần 1–2 tập chống đẩy tường và chèo cặp sách hai tay. Từ tuần 3 chuyển chống đẩy quỳ.";

function viInt(value: number): string {
  return Math.round(value).toLocaleString("vi-VN");
}

function viKg(value: number): string {
  const rounded = Math.round(value * 10) / 10;
  if (rounded === Math.trunc(rounded)) return String(Math.trunc(rounded));
  return String(rounded).replace(".", ",");
}

export function familiarizationOutcomeVi(gender: string | null | undefined): string {
  const female = String(gender || "").trim().toLowerCase() === "female";
  if (female) {
    return [
      "Sau 28 ngày:",
      "Chống đẩy quỳ 4–10 cái.",
      "Chèo cặp 1 tay 3 × 8/tay.",
      "Squat 10–20 cái.",
      "Plank 15–40 giây.",
      "Đi/chạy 0,7–1,0 km trong 10 phút.",
      OUTCOME_CLOSING_VI,
    ].join("\n");
  }
  return [
    "Sau 28 ngày:",
    "Chống đẩy sàn 3–8 cái (hoặc kê ghế).",
    "Chèo cặp 1 tay 3 × 8/tay, lưng thẳng.",
    "Squat 12–25 cái.",
    "Plank 20–50 giây.",
    "Đi/chạy 0,8–1,2 km trong 10 phút.",
    OUTCOME_CLOSING_VI,
  ].join("\n");
}

export function familiarizationWeightGoalCopyVi(
  weightGoal: NonNullable<PlanInsights["weight_goal"]>,
): string {
  const band = (weightGoal.band_vi || "").toLowerCase();
  const currentKg = weightGoal.current_kg;
  const targetKg = weightGoal.target_kg;
  const dailyKcal = weightGoal.daily_kcal;
  if (
    currentKg == null ||
    targetKg == null ||
    dailyKcal == null ||
    !band
  ) {
    return stripProteinClause((weightGoal.copy_vi || "").trim());
  }
  const currentS = viKg(currentKg);
  const targetS = viKg(targetKg);
  const kcalS = viInt(dailyKcal);
  const bmiS =
    weightGoal.target_bmi != null ? viKg(weightGoal.target_bmi) : null;
  const header = `Do BMI của bạn đang là ${band}.`;
  const prefix = `${currentS} kg — ăn khoảng ${kcalS} calo/ngày`;
  if (weightGoal.goal === "lose_weight") {
    return (
      `${header}\n${prefix} để giảm còn khoảng ${targetS} kg` +
      (bmiS ? ` (BMI ${bmiS})` : "") +
      ` trong 1 tháng, hướng về BMI bình thường 18,5–22,9 với tốc độ an toàn nhất.`
    );
  }
  if (weightGoal.goal === "gain_weight") {
    return (
      `${header}\n${prefix} để tăng lên khoảng ${targetS} kg` +
      (bmiS ? ` (BMI ${bmiS})` : "") +
      ` trong 1 tháng, hướng về BMI bình thường 18,5–22,9 với tốc độ an toàn nhất.`
    );
  }
  return `${header}\n${prefix} để duy trì BMI trong vùng bình thường 18,5–22,9 trong 1 tháng.`;
}

function stripProteinClause(text: string): string {
  return text.replace(/\s*\(đạm [^)]+\)/gi, "");
}

export function familiarizationMissionVi(
  weightGoal: PlanInsights["weight_goal"] | null | undefined,
): string {
  const mission = `${FAMILIARIZATION_MISSION_VI}\n${WEEK_PROGRESS_VI}`;
  if (!weightGoal) return mission;
  return `${mission}\n\n${familiarizationWeightGoalCopyVi(weightGoal)}`;
}
