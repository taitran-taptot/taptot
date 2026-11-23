import { describe, expect, it } from "vitest";
import {
  clampExperienceLevel,
  knowledgeHref,
  knowledgeSlugFromPathname,
  refsForChallengePhases,
  refsForPhase,
} from "./phaseKnowledge";

describe("clampExperienceLevel", () => {
  it("defaults missing or invalid values to beginner", () => {
    expect(clampExperienceLevel(undefined)).toBe(1);
    expect(clampExperienceLevel(null)).toBe(1);
    expect(clampExperienceLevel(0)).toBe(1);
    expect(clampExperienceLevel(Number.NaN)).toBe(1);
  });

  it("clamps to 1–3", () => {
    expect(clampExperienceLevel(1)).toBe(1);
    expect(clampExperienceLevel(2)).toBe(2);
    expect(clampExperienceLevel(3)).toBe(3);
    expect(clampExperienceLevel(4)).toBe(3);
  });
});

describe("refsForPhase", () => {
  it("returns four beginner articles for missing level", () => {
    const slugs = refsForPhase(undefined, 1).map((r) => r.slug);
    expect(slugs).toEqual([
      "cach-doc-lich-tap-va-quy-uoc-buoi-tap",
      "ky-thuat-tap-dung-va-an-toan-cho-khop",
      "tap-tai-nha-chon-va-su-dung-dung-cu-an-toan",
      "cach-uoc-luong-calo-co-the-dot-moi-ngay",
    ]);
    expect(slugs).not.toContain("hiep-nay-con-nang-den-muc-nao");
  });

  it("varies by goal and daily job without repeating articles", () => {
    const sedentary = refsForChallengePhases(1, { goal: "lose_weight", activity: "sedentary" });
    const labor = refsForChallengePhases(1, { goal: "gain_weight", activity: "very_active" });
    const home = refsForChallengePhases(1, { goal: "lose_weight", activity: "sedentary", location: "home" });
    expect(sedentary[0].map((r) => r.slug)).toEqual([
      "cach-doc-lich-tap-va-quy-uoc-buoi-tap",
      "khoi-dong-va-van-dong-khop",
      "ky-thuat-tap-dung-va-an-toan-cho-khop",
      "nang-luong-va-can-nang-an-thieu-an-vua-an-nhieu-hon",
    ]);
    expect(labor[0].map((r) => r.slug)).toEqual([
      "cach-doc-lich-tap-va-quy-uoc-buoi-tap",
      "theo-doi-dau-va-dau-hieu-can-di-kham",
      "hit-tho-va-giu-than-vung-khi-tap",
      "dam-tinh-bot-va-chat-beo",
    ]);
    expect(home.map((month) => month.map((r) => r.slug))).toEqual(
      sedentary.map((month) => month.map((r) => r.slug)),
    );
    expect(refsForChallengePhases(1, { goal: "lose_weight", activity: "light" })[0][2].slug).toBe(
      "tap-tai-nha-chon-va-su-dung-dung-cu-an-toan",
    );
    expect(labor[1].map((r) => r.slug)).toContain("tu-dien-thuat-ngu-tap-luyen-cho-nguoi-moi");
    expect(sedentary[1].map((r) => r.slug)).toContain("uoc-luong-khau-phan-va-an-uong-thuc-te");
    expect(labor[0].map((r) => r.slug)).toContain(
      "dam-tinh-bot-va-chat-beo",
    );
    const slugs = sedentary.flatMap((month) => month.map((r) => r.slug));
    expect(new Set(slugs).size).toBe(slugs.length);
    expect(refsForPhase(1, 3, { goal: "lose_weight", activity: "sedentary" }).map((r) => r.slug)).toEqual([
      "tap-kho-hon-tung-chut-mot",
      "tuan-xa-tai-nhe-deload-cho-nguoi-moi",
      "theo-doi-tien-bo-va-nhat-ky-tap-luyen",
      "bai-tim-mach-cho-suc-khoe-va-giam-mo",
    ]);
    expect(refsForPhase(3, 1).map((r) => r.slug)[1]).toBe("chia-lich-thanh-tung-giai-doan");
    expect(refsForPhase(3, 3, { goal: "lose_weight" }).map((r) => r.slug)).toContain("ngay-an-du-va-tuan-nghi-siet-khi-dang-giam-mo");
    expect(refsForPhase(2, 3, { goal: "lose_weight", activity: "sedentary" }).map((r) => r.slug)).toContain(
      "ngay-tap-an-nhieu-tinh-bot-hon-ngay-nghi",
    );
    expect(refsForPhase(2, 3, { goal: "lose_weight", activity: "moderate" }).map((r) => r.slug)).toContain(
      "bai-tim-mach-cho-suc-khoe-va-giam-mo",
    );
    expect(refsForPhase(1, 1, { goal: "maintain", activity: "sedentary" }).map((r) => r.slug)).toContain(
      "cach-uoc-luong-calo-co-the-dot-moi-ngay",
    );
    expect(refsForPhase(1, 2, { goal: "maintain", activity: "sedentary" }).map((r) => r.slug)).toContain(
      "uoc-luong-khau-phan-va-an-uong-thuc-te",
    );
    expect(refsForPhase(3, 3, { goal: "lose_weight", activity: "active" }).map((r) => r.slug)).toEqual([
      "khi-nao-nen-tap-nhe-mot-tuan",
      "phuc-hoi-giac-ngu-va-tien-bo",
      "nuoc-dien-giai-va-ruou-bia-khi-tap-luyen",
      "ngay-an-du-va-tuan-nghi-siet-khi-dang-giam-mo",
    ]);
  });

  it("returns nothing for unknown phase months", () => {
    expect(refsForPhase(2, 0)).toEqual([]);
    expect(refsForPhase(2, 4)).toEqual([]);
  });

  it("builds knowledge article path URLs", () => {
    expect(knowledgeHref("")).toBe("/kien-thuc");
    expect(knowledgeHref("10-xc-nh-mc-tiu-tp-luyn")).toBe(
      "/kien-thuc/xac-dinh-muc-tieu-tap-luyen",
    );
    expect(knowledgeSlugFromPathname("/kien-thuc/10-xc-nh-mc-tiu-tp-luyn")).toBe(
      "xac-dinh-muc-tieu-tap-luyen",
    );
    expect(knowledgeSlugFromPathname("/kien-thuc/cach-doc-lich-tap-quy-uoc-buoi-tap")).toBe(
      "cach-doc-lich-tap-va-quy-uoc-buoi-tap",
    );
    expect(knowledgeSlugFromPathname("/kien-thuc")).toBe("");
  });
});
