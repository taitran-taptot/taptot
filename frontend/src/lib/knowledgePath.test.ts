import { describe, expect, it } from "vitest";
import { KNOWLEDGE_PATHS, pathForSlug } from "./knowledgePath";

describe("knowledge path order", () => {
  it("keeps a unique learning order", () => {
    const slugs = KNOWLEDGE_PATHS.flatMap((path) => path.stages.flatMap((stage) => stage.slugs));
    expect(slugs).toHaveLength(33);
    expect(new Set(slugs).size).toBe(33);
    expect(slugs.indexOf("hit-tho-va-giu-than-vung-khi-tap")).toBeLessThan(
      slugs.indexOf("ky-thuat-tap-dung-va-an-toan-cho-khop"),
    );
    expect(slugs.slice(-2)).toEqual(["ngay-tap-an-nhieu-tinh-bot-hon-ngay-nghi", "ngay-an-du-va-tuan-nghi-siet-khi-dang-giam-mo"]);
  });

  it("maps the four learning paths", () => {
    expect(pathForSlug("tu-dien-thuat-ngu-tap-luyen-cho-nguoi-moi")?.index).toBe("01");
    expect(pathForSlug("theo-doi-tien-bo-va-nhat-ky-tap-luyen")?.index).toBe("02");
    expect(pathForSlug("cach-uoc-luong-calo-co-the-dot-moi-ngay")?.index).toBe("03");
    expect(pathForSlug("ngay-an-du-va-tuan-nghi-siet-khi-dang-giam-mo")?.readWhen).toBe("experienced");
  });
});
