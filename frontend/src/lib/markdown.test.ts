import { describe, expect, it } from "vitest";
import { renderMarkdown } from "./markdown";

describe("renderMarkdown", () => {
  it("renders bold, italic, and bullets", () => {
    const html = renderMarkdown("**Ngực**\n_Lưng_\n- Ngày nghỉ");
    expect(html).toContain("<strong");
    expect(html).toContain("Ngực");
    expect(html).toContain("<em>Lưng</em>");
    expect(html).toContain("<ul");
    expect(html).toContain("<li>");
  });

  it("renders pending image placeholders as dashed frames", () => {
    const html = renderMarkdown("![Bản đồ nhóm cơ](pending:muscle-heat-map)");
    expect(html).toContain('data-pending-image="muscle-heat-map"');
    expect(html).toContain("border-dashed");
    expect(html).toContain("Bản đồ nhóm cơ");
    expect(html).not.toContain("<img");
  });

  it("renders safe /media images without visible captions", () => {
    const html = renderMarkdown("![TDEE](/media/knowledge/cach-tinh-tdee-theo-muc-van-dong-thuc-te/tdee-pie.png)");
    expect(html).toContain("<img");
    expect(html).toContain('src="/media/knowledge/cach-tinh-tdee-theo-muc-van-dong-thuc-te/tdee-pie.png"');
    expect(html).toContain('alt="TDEE"');
    expect(html).not.toContain("<figcaption");
  });

  it("rejects unsafe image urls", () => {
    const html = renderMarkdown("![x](javascript:alert(1))");
    expect(html).not.toContain("<img");
    expect(html).not.toContain("javascript:");
  });

  it("encodes quotes inside link hrefs as one attribute", () => {
    const html = renderMarkdown('[xem](https://example.com/a"onclick="alert`1`)');
    expect(html).toContain('href="https://example.com/a&quot;onclick=&quot;alert`1`"');
    expect(html).not.toMatch(/<a\b[^>]*\sonclick=/);
    expect(html.match(/<a\b/g)).toHaveLength(1);
  });

  it("renders a markdown table and a rule", () => {
    const html = renderMarkdown("| Bài | Hiệp |\n|---|---:|\n| Squat | **3** |\n\n---\n");
    expect(html).toContain("<table");
    expect(html).toContain("<th");
    expect(html).toContain("Squat");
    expect(html).toContain("<strong");
    expect(html).toContain("<hr");
    expect(html).not.toContain("|---|");
  });

  it("encodes query ampersands once", () => {
    const html = renderMarkdown("[xem](https://example.com/a?x=1&y=2)");
    expect(html).toContain('href="https://example.com/a?x=1&amp;y=2"');
    expect(html).not.toContain("&amp;amp;");
  });
});
