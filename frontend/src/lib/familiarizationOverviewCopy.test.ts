import { describe, expect, it } from "vitest";
import {
  FAMILIARIZATION_MISSION_TITLE_VI,
  FAMILIARIZATION_MISSION_VI,
  familiarizationMissionVi,
  familiarizationOutcomeVi,
  familiarizationWeightGoalCopyVi,
} from "./familiarizationOverviewCopy";

describe("familiarizationOverviewCopy", () => {
  it("uses the beginner checklist mission and gender-specific outcomes", () => {
    expect(FAMILIARIZATION_MISSION_TITLE_VI).toBe("Bạn cần làm gì");
    const lines = FAMILIARIZATION_MISSION_VI.split("\n");
    expect(lines).toHaveLength(6);
    expect(lines[1]).toBe("2. Chú ý hít thở đều, không nín thở hoặc thở dốc.");
    expect(lines[3]).toMatch(/^4\. Nạp đủ đạm/);
    expect(lines[5]).toBe("6. Ngày nghỉ đi bộ nhẹ 15–20 phút.");
    expect(familiarizationMissionVi(null)).toContain(FAMILIARIZATION_MISSION_VI);
    expect(familiarizationMissionVi(null)).toContain("Tuần 1–2 tập chống đẩy tường");
    expect(familiarizationMissionVi(null)).toContain("Từ tuần 3 chuyển chống đẩy quỳ");
    expect(familiarizationOutcomeVi("female")).toContain("Sau 28 ngày:");
    expect(familiarizationOutcomeVi("female")).toContain("Chống đẩy quỳ 4–10");
    expect(familiarizationOutcomeVi("male")).toContain("Chống đẩy sàn 3–8");
    expect(familiarizationOutcomeVi("female").split("\n").length).toBeGreaterThanOrEqual(6);
    expect(familiarizationOutcomeVi("female")).toContain("TAPTOT");
  });

  it("rebuilds nutrition from weight goal fields", () => {
    const copy = familiarizationWeightGoalCopyVi({
      bmi: 26.7,
      band: "obese_1",
      band_vi: "Béo phì độ I",
      goal: "lose_weight",
      current_kg: 65,
      target_kg: 61,
      target_bmi: 25.1,
      weeks: 4,
      daily_kcal: 1200,
      protein_g: 110,
      copy_vi: "old",
    });
    expect(copy).toContain("Do BMI của bạn đang là béo phì độ i.\n");
    expect(copy).toContain("65 kg");
    expect(copy).toContain("1.200 calo/ngày");
    expect(copy).not.toContain("đạm");
    expect(copy).toContain("61 kg");
    const mission = familiarizationMissionVi({
      bmi: 26.7,
      band: "obese_1",
      band_vi: "Béo phì độ I",
      goal: "lose_weight",
      current_kg: 65,
      target_kg: 61,
      target_bmi: 25.1,
      weeks: 4,
      daily_kcal: 1200,
      protein_g: 110,
      copy_vi: "old",
    });
    expect(mission.startsWith(FAMILIARIZATION_MISSION_VI)).toBe(true);
    expect(mission).toContain("chống đẩy tường");
    expect(mission).toContain("\n\nDo BMI của bạn");
  });
});
