"""Sinh file Word đặc tả hệ thống TAPTOT."""

from __future__ import annotations

import struct
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import content as C
from content_uc import USE_CASES

HERE = Path(__file__).resolve().parent
DIAGRAMS = HERE / "diagrams"
OUT = HERE.parent / "TAPTOT_Dac_ta_he_thong.docx"

FONT = "Times New Roman"
HEADER_FILL = "1F4E79"
LABEL_FILL = "DEEAF6"
ACCENT = RGBColor(0x1F, 0x4E, 0x79)
SEVERITY_FILL = {"Cao": "F4CCCC", "Trung bình": "FFF2CC", "Thấp": "D9EAD3"}


class Doc:
    def __init__(self):
        self.d = Document()
        self.fig = 0
        self.tab = 0
        self.toc_entries: list[tuple[int, str, str]] = []
        self.toc_para = None
        self._setup_styles()
        sec = self.d.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        sec.left_margin = sec.right_margin = Cm(2.0)
        sec.top_margin = sec.bottom_margin = Cm(2.0)
        self._footer(sec)

    # ---------- định dạng chung
    def _setup_styles(self):
        st = self.d.styles
        normal = st["Normal"]
        normal.font.name = FONT
        normal.font.size = Pt(12)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        normal.paragraph_format.space_after = Pt(4)
        normal.paragraph_format.line_spacing = 1.15
        for lvl, size in ((1, 16), (2, 14), (3, 12.5)):
            h = st[f"Heading {lvl}"]
            h.font.name = FONT
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.color.rgb = ACCENT
            rpr = h.element.get_or_add_rPr()
            fonts = rpr.find(qn("w:rFonts"))
            if fonts is None:
                fonts = OxmlElement("w:rFonts")
                rpr.append(fonts)
            for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
                fonts.set(qn(attr), FONT)
            for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                if fonts.get(qn(attr)) is not None:
                    del fonts.attrib[qn(attr)]
            h.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
            h.paragraph_format.space_after = Pt(6)
            h.paragraph_format.keep_with_next = True
        cap = st["Caption"]
        cap.font.name = FONT
        cap.font.size = Pt(10.5)
        cap.font.italic = True
        cap.font.bold = False
        cap.font.color.rgb = RGBColor(0x40, 0x40, 0x40)

    def _footer(self, sec):
        p = sec.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("TAPTOT – Đặc tả hệ thống v" + C.META["version"] + "    |    Trang ")
        run.font.size = Pt(9)
        self._field(p, "PAGE", "1", size=9)

    def _field(self, p, instr: str, placeholder: str, size: float | None = None):
        def r(el):
            run = p.add_run()
            if size:
                run.font.size = Pt(size)
            run._r.append(el)
            return run
        b = OxmlElement("w:fldChar")
        b.set(qn("w:fldCharType"), "begin")
        r(b)
        t = OxmlElement("w:instrText")
        t.set(qn("xml:space"), "preserve")
        t.text = f" {instr} "
        r(t)
        s = OxmlElement("w:fldChar")
        s.set(qn("w:fldCharType"), "separate")
        r(s)
        ph = p.add_run(placeholder)
        if size:
            ph.font.size = Pt(size)
        e = OxmlElement("w:fldChar")
        e.set(qn("w:fldCharType"), "end")
        r(e)

    # ---------- khối nội dung
    def h(self, text: str, level: int = 1):
        para = self.d.add_heading(text, level=level)
        if level <= 2:
            name = f"_TocTT{len(self.toc_entries) + 1:04d}"
            bid = str(len(self.toc_entries) + 1)
            start = OxmlElement("w:bookmarkStart")
            start.set(qn("w:id"), bid)
            start.set(qn("w:name"), name)
            end = OxmlElement("w:bookmarkEnd")
            end.set(qn("w:id"), bid)
            para._p.insert(1 if para._p.pPr is not None else 0, start)
            para._p.append(end)
            self.toc_entries.append((level, text, name))
        return para

    def p(self, text: str = "", bold: bool = False, italic: bool = False, size: float | None = None,
          align=None, style: str | None = None):
        para = self.d.add_paragraph(style=style)
        if text:
            run = para.add_run(text)
            run.bold = bold
            run.italic = italic
            if size:
                run.font.size = Pt(size)
        if align is not None:
            para.alignment = align
        return para

    def rich(self, parts: list[tuple[str, bool]], style: str | None = None):
        para = self.d.add_paragraph(style=style)
        for text, bold in parts:
            para.add_run(text).bold = bold
        return para

    def bullets(self, items, numbered: bool = False):
        style = "List Number" if numbered else "List Bullet"
        for it in items:
            if isinstance(it, tuple):
                self.rich([(it[0] + ": ", True), (it[1], False)], style=style)
            else:
                self.d.add_paragraph(it, style=style)

    def page_break(self):
        self.d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def caption_table(self, text: str):
        self.tab += 1
        self.p(f"Bảng {self.tab}: {text}", style="Caption")

    def table(self, headers, rows, widths=None, size: float = 10, caption: str | None = None,
              fills: dict[int, str] | None = None, fill_col: int | None = None):
        if caption:
            self.caption_table(caption)
        t = self.d.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, text in enumerate(headers):
            cell = t.rows[0].cells[i]
            self._cell(cell, text, bold=True, size=size, color=RGBColor(0xFF, 0xFF, 0xFF))
            _shade(cell, HEADER_FILL)
        _repeat_header(t.rows[0])
        for row in rows:
            cells = t.add_row().cells
            for i, val in enumerate(row):
                self._cell(cells[i], "" if val is None else str(val), size=size)
            if fills and fill_col is not None and row[fill_col] in fills:
                _shade(cells[fill_col], fills[row[fill_col]])
        if widths:
            _widths(t, widths)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def kv_table(self, pairs, widths=(4.2, 12.8), size: float = 10):
        t = self.d.add_table(rows=0, cols=2)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for k, v in pairs:
            cells = t.add_row().cells
            self._cell(cells[0], k, bold=True, size=size)
            _shade(cells[0], LABEL_FILL)
            if isinstance(v, list):
                self._cell_lines(cells[1], v, size=size)
            else:
                self._cell(cells[1], v, size=size)
        _widths(t, widths)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def _cell(self, cell, text: str, bold=False, size: float = 10, color=None):
        lines = text.split("\n")
        para = cell.paragraphs[0]
        para.paragraph_format.space_after = Pt(0)
        para.paragraph_format.line_spacing = 1.0
        for i, line in enumerate(lines):
            run = para.add_run(line)
            run.bold = bold
            run.font.size = Pt(size)
            if color:
                run.font.color.rgb = color
            if i < len(lines) - 1:
                run.add_break()

    def _cell_lines(self, cell, lines, size: float = 10):
        first = True
        for line in lines:
            para = cell.paragraphs[0] if first else cell.add_paragraph()
            first = False
            para.paragraph_format.space_after = Pt(1)
            para.paragraph_format.line_spacing = 1.0
            para.add_run(line).font.size = Pt(size)

    def figure(self, name: str, caption: str, max_w: float = 17.0, max_h: float = 21.0):
        path = DIAGRAMS / f"{name}.png"
        w, h = _png_size(path)
        width = max_w
        if h / w * width > max_h:
            width = max_h * w / h
        para = self.d.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.add_run().add_picture(str(path), width=Cm(width))
        self.fig += 1
        cap = self.p(f"Hình {self.fig}: {caption}", style="Caption")
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def landscape(self, on: bool):
        sec = self.d.add_section(WD_SECTION.NEW_PAGE)
        portrait_w, portrait_h = Cm(21.0), Cm(29.7)
        if on:
            sec.orientation = WD_ORIENT.LANDSCAPE
            sec.page_width, sec.page_height = portrait_h, portrait_w
        else:
            sec.orientation = WD_ORIENT.PORTRAIT
            sec.page_width, sec.page_height = portrait_w, portrait_h

    def toc(self):
        self.p("Mở bằng Microsoft Word, bấm vào mục lục và nhấn F9 để cập nhật số trang.", italic=True, size=9.5)
        para = self.d.add_paragraph()
        for kind, text in (("begin", None), ("instr", 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None)):
            run = para.add_run()
            if kind == "instr":
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = f" {text} "
            else:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), kind)
            run._r.append(el)
        self.toc_para = para

    def _fill_toc(self):
        """Điền sẵn kết quả trường TOC (không có số trang) để mục lục hiện ngay cả khi chưa cập nhật."""
        last = self.toc_para._p
        for level, text, name in self.toc_entries:
            p = OxmlElement("w:p")
            ppr = OxmlElement("w:pPr")
            spacing = OxmlElement("w:spacing")
            spacing.set(qn("w:after"), "40")
            ppr.append(spacing)
            ind = OxmlElement("w:ind")
            ind.set(qn("w:left"), "0" if level == 1 else "440")
            ppr.append(ind)
            p.append(ppr)
            link = OxmlElement("w:hyperlink")
            link.set(qn("w:anchor"), name)
            link.set(qn("w:history"), "1")
            r = OxmlElement("w:r")
            rpr = OxmlElement("w:rPr")
            if level == 1:
                rpr.append(OxmlElement("w:b"))
            sz = OxmlElement("w:sz")
            sz.set(qn("w:val"), "24" if level == 1 else "22")
            rpr.append(sz)
            r.append(rpr)
            t = OxmlElement("w:t")
            t.set(qn("xml:space"), "preserve")
            t.text = text
            r.append(t)
            link.append(r)
            p.append(link)
            last.addnext(p)
            last = p
        r = OxmlElement("w:r")
        end = OxmlElement("w:fldChar")
        end.set(qn("w:fldCharType"), "end")
        r.append(end)
        last.append(r)

    def save(self):
        if self.toc_para is not None:
            self._fill_toc()
        self.d.save(OUT)


def _shade(cell, fill: str):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def _repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def _widths(table, widths):
    table.autofit = False
    for row in table.rows:
        for i, w in enumerate(widths):
            if i < len(row.cells):
                row.cells[i].width = Cm(w)


def _png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


# ======================================================================
def build():
    D = Doc()
    module_name = {m[0]: m[1] for m in C.MODULES}
    rules_by_module = defaultdict(list)
    for r in C.BUSINESS_RULES:
        rules_by_module[r[1]].append(r)
    ucs_by_module = defaultdict(list)
    for u in USE_CASES:
        ucs_by_module[u["module"]].append(u)
    apis = C.api_rows()
    tables = C.table_rows()

    # ---------- Bìa
    for _ in range(5):
        D.p()
    D.p("TAPTOT", bold=True, size=34, align=WD_ALIGN_PARAGRAPH.CENTER).runs[0].font.color.rgb = ACCENT
    D.p(C.META["title"], bold=True, size=22, align=WD_ALIGN_PARAGRAPH.CENTER)
    D.p(C.META["subtitle"], size=14, align=WD_ALIGN_PARAGRAPH.CENTER)
    for _ in range(6):
        D.p()
    D.kv_table([
        ("Phiên bản", C.META["version"]),
        ("Ngày", C.META["date"]),
        ("Trạng thái", C.META["status"]),
        ("Nguồn", C.META["source"]),
        ("Tài liệu đi kèm", "TAPTOT_Dac_ta_he_thong.xlsx – danh mục chi tiết để tra cứu và lọc "
                            "(quy tắc nghiệp vụ, màn hình, API, từ điển dữ liệu, truy vết...)"),
    ], widths=(4.0, 13.0), size=11)
    D.page_break()

    D.p("LỊCH SỬ PHIÊN BẢN", bold=True, size=14)
    D.table(["Phiên bản", "Ngày", "Nội dung thay đổi", "Người thực hiện"], C.REVISIONS,
            widths=(2.5, 3.0, 8.0, 3.5))
    D.p("MỤC LỤC", bold=True, size=14)
    D.toc()
    D.page_break()

    # ---------- 1. Giới thiệu
    D.h("1. Giới thiệu")
    D.h("1.1 Mục đích tài liệu", 2)
    for t in C.PURPOSE:
        D.p(t)
    D.h("1.2 Phạm vi", 2)
    D.p("Trong phạm vi:", bold=True)
    D.bullets(C.SCOPE_IN)
    D.p("Ngoài phạm vi:", bold=True)
    D.bullets(C.SCOPE_OUT)
    D.h("1.3 Thuật ngữ và viết tắt", 2)
    D.table(["Thuật ngữ", "Giải thích"], C.GLOSSARY, widths=(4.5, 12.5), caption="Thuật ngữ")
    D.h("1.4 Tài liệu tham chiếu", 2)
    D.table(["Tài liệu / file", "Nội dung"], C.REFERENCES, widths=(7.5, 9.5))
    D.h("1.5 Quy ước trong tài liệu", 2)
    D.bullets([
        ("UC-xx", "mã use case (chức năng nhìn từ phía người dùng)."),
        ("BR-<nhóm>-xx", "mã quy tắc nghiệp vụ; nội dung đầy đủ kèm file nguồn nằm ở mục 4 và sheet «Quy tắc nghiệp vụ»."),
        ("SC-xx", "mã màn hình (mục 9)."),
        ("ISS-xx", "mã vấn đề tồn đọng (Phụ lục A)."),
        ("Đường dẫn API", "viết tắt không có tiền tố /api/v1, ví dụ POST /shop/orders = POST /api/v1/shop/orders."),
    ])

    # ---------- 2. Tổng quan
    D.h("2. Tổng quan hệ thống")
    D.h("2.1 Giới thiệu sản phẩm", 2)
    D.p("TAPTOT là website giúp người Việt tập luyện tại nhà với dụng cụ đơn giản. Khách truy cập không cần tài "
        "khoản vẫn có thể nhận lịch tập miễn phí (Nhập môn 28 ngày) hoặc mua bộ dụng cụ kèm mã kích hoạt để nhận "
        "lộ trình cá nhân hóa 100 ngày gồm cả lịch tập và thực đơn. Website còn có kho bài tập, thực phẩm Việt, "
        "cách nấu, kiến thức, máy tính calo và các sự kiện chống đẩy / plank qua camera để nhận ưu đãi.")
    D.p("Phía vận hành có ba loại tài khoản nội bộ: HLV soạn lịch cho học viên, CTV giới thiệu khách bằng mã giảm "
        "giá, Admin quản trị toàn bộ danh mục, đơn hàng và nội dung.")
    D.h("2.2 Sơ đồ ngữ cảnh", 2)
    D.figure("01_context", "Sơ đồ ngữ cảnh hệ thống TAPTOT")
    D.h("2.3 Tác nhân", 2)
    D.table(["Mã", "Tác nhân", "Mô tả", "Phạm vi truy cập"],
            [(a["code"], a["name"], a["desc"], a["access"]) for a in C.ACTORS],
            widths=(1.2, 3.0, 8.8, 4.0), caption="Tác nhân của hệ thống")
    D.h("2.4 Hệ thống bên ngoài", 2)
    D.table(["Hệ thống", "Vai trò", "Cách tích hợp", "Cấu hình"], C.EXTERNAL_SYSTEMS,
            widths=(3.2, 3.6, 6.5, 3.7), size=9.5, caption="Tích hợp bên ngoài")
    D.h("2.5 Danh sách phân hệ", 2)
    D.table(["Mã", "Phân hệ", "Mô tả", "Số UC"],
            [(m[0], m[1], m[2], len(ucs_by_module[m[0]])) for m in C.MODULES],
            widths=(1.3, 3.5, 10.9, 1.3), caption="Phân hệ chức năng")
    D.figure("03_modules", "Phân rã chức năng theo phân hệ")

    # ---------- 3. Kiến trúc
    D.h("3. Kiến trúc và triển khai")
    D.h("3.1 Kiến trúc tổng thể", 2)
    for t in C.ARCHITECTURE["overview"]:
        D.p(t)
    D.table(["Thành phần", "Công nghệ", "Vị trí mã / cấu hình", "Trách nhiệm"], C.ARCHITECTURE["components"],
            widths=(3.0, 4.0, 3.5, 6.5), size=9.5, caption="Thành phần kiến trúc")
    D.h("3.2 Sơ đồ triển khai", 2)
    D.figure("02_deployment", "Sơ đồ triển khai trên VPS", max_h=15)
    D.h("3.3 Ghi chú vận hành", 2)
    D.bullets(C.DEPLOYMENT_NOTES)

    # ---------- 4. Đặc tả chức năng
    D.h("4. Đặc tả chức năng")
    D.p(f"Hệ thống có {len(C.MODULES)} phân hệ với {len(USE_CASES)} use case và {len(C.BUSINESS_RULES)} quy tắc "
        "nghiệp vụ. Mỗi phân hệ trình bày mô tả, các use case dạng bảng và các quy tắc nghiệp vụ liên quan. "
        "Ma trận truy vết use case – màn hình – API – bảng dữ liệu nằm trong sheet «Truy vết» của file Excel.")
    D.h("4.1 Sơ đồ use case", 2)
    D.figure("04_usecase_public", "Use case của Khách và SePay", max_h=17)
    D.figure("05_usecase_staff", "Use case của HLV, CTV và Admin", max_h=19)
    D.h("4.2 Ma trận phân quyền", 2)
    perm_rows = []
    for u in USE_CASES:
        p = C.PERMISSIONS.get(u["id"], ("", "", "", ""))
        perm_rows.append((u["id"], u["name"], *p, C.PERMISSION_NOTES.get(u["id"], "")))
    D.table(["UC", "Chức năng", "Khách", "HLV", "CTV", "Admin", "Ghi chú"], perm_rows,
            widths=(1.4, 5.0, 1.3, 1.3, 1.3, 1.4, 5.3), size=9, caption="Ma trận phân quyền theo use case")

    sec_no = 3
    for code, name, desc in C.MODULES:
        D.h(f"4.{sec_no} {code} – {name}", 2)
        sec_no += 1
        D.p(desc)
        for u in ucs_by_module[code]:
            D.h(f"{u['id']}: {u['name']}", 3)
            D.kv_table([
                ("Mã / Phân hệ", f"{u['id']} – {code} {name}"),
                ("Tác nhân", u["actors"]),
                ("Mô tả", u["desc"]),
                ("Tiền điều kiện", u["pre"]),
                ("Luồng chính", [f"{i}. {s}" for i, s in enumerate(u["main"], 1)]),
                ("Luồng thay thế / ngoại lệ", [f"• {s}" for s in u["alt"]] or ["—"]),
                ("Hậu điều kiện", u["post"]),
                ("Quy tắc nghiệp vụ", ", ".join(u["rules"]) or "—"),
                ("Màn hình", ", ".join(u["screens"]) or "—"),
                ("API", list(u["apis"]) or ["—"]),
                ("Bảng dữ liệu", ", ".join(u["tables"]) or "—"),
            ])
        rules = rules_by_module.get(code, [])
        if rules:
            D.h(f"Quy tắc nghiệp vụ phân hệ {code}", 3)
            D.table(["Mã", "Tên quy tắc", "Nội dung", "Giá trị / ngưỡng"],
                    [(r[0], r[2], r[3], r[4]) for r in rules],
                    widths=(2.2, 3.3, 8.7, 2.8), size=9, caption=f"Quy tắc nghiệp vụ {code} – {name}")
    other = [r for m, rs in rules_by_module.items() if m not in module_name for r in rs]
    if other:
        D.h(f"4.{sec_no} Quy tắc nghiệp vụ dùng chung", 2)
        D.table(["Mã", "Phạm vi", "Tên quy tắc", "Nội dung", "Giá trị / ngưỡng"],
                [(r[0], r[1], r[2], r[3], r[4]) for r in other],
                widths=(2.2, 1.6, 3.0, 7.6, 2.6), size=9)

    # ---------- 5. Quy trình
    D.h("5. Quy trình nghiệp vụ")
    D.h("5.1 Sinh lịch Thử thách 100 ngày bằng mã kích hoạt", 2)
    D.p("Khách quét QR trên bìa sản phẩm hoặc nhập mã TT-XXXX-XXXX. Website tra trạng thái mã, khách khai báo thể "
        "trạng, dụng cụ, bài kiểm tra năng lực, thời gian và món ăn. API xin một chỗ trong hàng đợi sinh lịch "
        "(tối đa 5 yêu cầu đồng thời, chờ tối đa 60 giây), giữ chỗ mã bằng cập nhật có điều kiện (hạn 30 phút), "
        "chạy bộ máy luật rồi ghi lịch và đánh dấu mã đã dùng trong cùng giao dịch. Lỗi ở bất kỳ bước nào sẽ trả "
        "mã về trạng thái chưa dùng. Liên quan: UC-02, BR-GEN-*, BR-RC-*.")
    D.figure("10_seq_generate", "Tuần tự sinh lịch 100 ngày")
    D.h("5.2 Đặt hàng, thanh toán và giao hàng", 2)
    D.p("Đơn hàng được tạo với khóa Idempotency-Key để tránh đặt trùng khi mạng chập chờn. API khóa dòng sản phẩm "
        "để kiểm tra tồn kho, áp vé sự kiện hoặc mã CTV, tạo đơn ở trạng thái Chờ xác nhận, trừ tồn và sinh một "
        "mã kích hoạt cho mỗi đơn vị sản phẩm. Sau đó Admin chuyển đơn qua Đóng gói, Đang giao, Hoàn tất (mục 6). "
        "Liên quan: UC-20 đến UC-25, BR-SHOP-*, BR-PAY-*.")
    D.figure("11_seq_checkout", "Tuần tự đặt hàng")
    D.h("5.3 Xác nhận chuyển khoản qua webhook SePay", 2)
    D.p("Khi tiền vào tài khoản, SePay gọi webhook. Hệ thống chỉ đánh dấu đã thanh toán khi đúng Apikey, đúng chiều "
        "tiền vào, tìm thấy mã đơn chuyển khoản còn mở và số tiền khớp chính xác. Các trường hợp khác trả 200 kèm "
        "matched=false để SePay không gửi lại, và Admin đối soát thủ công.")
    D.figure("12_flow_sepay", "Luồng xử lý webhook SePay", max_h=19)
    D.h("5.4 Sự kiện chống đẩy / plank giảm giá", 2)
    D.p("Nhận diện tư thế chạy hoàn toàn trên trình duyệt bằng MediaPipe; server chỉ nhận số lần và kiểm tra tính "
        "hợp lý (thời lượng phiên, tốc độ tối đa, thời gian giữ plank) trước khi cấp vé JWT. Vé dùng một lần khi "
        "đặt hàng. Liên quan: UC-29, UC-30, BR-EVT-*.")
    D.figure("13_seq_event", "Tuần tự sự kiện giảm giá")
    D.h("5.5 Đăng nhập, làm mới phiên và xác thực lại của Admin", 2)
    D.p("Nhân sự đăng nhập bằng email/mật khẩu, nhận cookie access 30 phút và refresh 7 ngày. Khi access hết hạn, "
        "website tự gọi làm mới phiên. Mọi thao tác ghi của Admin cần cookie step-up 10 phút cấp sau khi nhập lại "
        "mật khẩu. Liên quan: UC-43 đến UC-46, BR-AUTH-*.")
    D.figure("14_seq_login", "Tuần tự đăng nhập, làm mới phiên và step-up")

    # ---------- 6. Trạng thái
    D.h("6. Sơ đồ trạng thái")
    D.h("6.1 Đơn hàng", 2)
    D.figure("20_state_order", "Trạng thái đơn hàng (order_status)")
    D.p("Luồng chuẩn là Chờ xác nhận → Đóng gói → Đang giao → Hoàn tất. API quản trị cho phép chuyển giữa các "
        "trạng thái linh hoạt hơn (đánh dấu (*) trong bảng dưới); trạng thái Đã hủy và Đã trả là trạng thái đóng.")
    st = C.ORDER_STATUSES
    trans_rows = [
        (f"{C.ORDER_STATUS_VI[a]} ({a})", *[("x" if a == b else C.ORDER_TRANSITIONS.get(a, {}).get(b, "—")) for b in st])
        for a in st
    ]
    D.table(["Từ \\ Đến", *[C.ORDER_STATUS_VI[b] for b in st]], trans_rows,
            widths=(3.2, 2.3, 2.3, 2.3, 2.3, 2.3, 2.3), size=8.5, caption="Ma trận chuyển trạng thái đơn hàng")
    D.h("6.2 Thanh toán", 2)
    D.figure("21_state_payment", "Trạng thái thanh toán (payment_status)", max_w=12)
    D.h("6.3 Mã kích hoạt", 2)
    D.figure("22_state_redeem", "Vòng đời mã kích hoạt")
    D.h("6.4 Lead tư vấn HLV", 2)
    D.figure("23_state_lead", "Trạng thái lead tư vấn", max_w=13)

    # ---------- 7. Thuật toán
    D.h("7. Thuật toán sinh lịch và dinh dưỡng")
    D.p("Bộ máy sinh lịch là chuỗi luật xác định trong api/app/services/workout_generation (không dùng mô hình AI). "
        "Cùng một đầu vào cho cùng kết quả, trừ bước chọn ngẫu nhiên có kiểm soát giữa các bài cùng điểm.")
    D.figure("15_flow_generation", "Các bước của bộ máy sinh lịch", max_h=19)
    for i, (title, paras) in enumerate(C.ALGORITHM_SECTIONS, 1):
        D.h(f"7.{i} {title}", 2)
        D.bullets(paras)

    # ---------- 8. Dữ liệu
    D.h("8. Thiết kế dữ liệu")
    D.p(f"Cơ sở dữ liệu PostgreSQL gồm {len(tables)} bảng, {len(C.column_rows())} cột. Sơ đồ ERD dưới đây chỉ hiển thị "
        "khóa chính (PK), khóa ngoại (FK), khóa duy nhất (UK) và một số cột tiêu biểu; đường nét đứt là liên kết logic "
        "không có ràng buộc khóa ngoại trong DB. Chi tiết từng cột (kiểu, null, mặc định, ràng buộc, mô tả) nằm trong "
        "sheet «Từ điển dữ liệu».")
    D.landscape(True)
    D.h("8.1 ERD tổng quan", 2)
    D.figure("30_erd_overview", "ERD tổng quan 41 bảng (chỉ quan hệ)", max_w=25.5, max_h=15)
    D.figure("31_erd_account_content", "ERD nhóm Tài khoản, Nội dung, Nội dung trang, Góp ý", max_w=25.5, max_h=15)
    D.landscape(False)
    D.h("8.2 ERD theo nhóm", 2)
    D.figure("32_erd_catalog", "ERD nhóm Danh mục bài tập và thực phẩm")
    D.figure("33_erd_plan", "ERD nhóm Lịch tập và ăn uống", max_h=21)
    D.figure("34_erd_shop", "ERD nhóm Shop, Mã kích hoạt, CTV, Sự kiện", max_h=21)
    D.h("8.3 Danh sách bảng", 2)
    for group in C.TABLE_GROUP_ORDER:
        rows = [(t["name"], t["vi"], t["desc"], t["columns"]) for t in tables if t["group"] == group]
        if not rows:
            continue
        D.h(f"Nhóm {group}", 3)
        D.table(["Bảng", "Tên tiếng Việt", "Mô tả", "Số cột"], rows, widths=(4.3, 3.5, 8.0, 1.2), size=9.5)

    # ---------- 9. Giao diện
    D.h("9. Thiết kế giao diện")
    D.h("9.1 Sơ đồ trang", 2)
    D.figure("40_sitemap", "Sơ đồ trang website")
    D.h("9.2 Danh sách màn hình", 2)
    groups = []
    for s in C.SCREENS:
        if s[3] not in groups:
            groups.append(s[3])
    for g in groups:
        D.h(f"Nhóm {g}", 3)
        D.table(["Mã", "Route", "Màn hình", "Vai trò", "Mô tả"],
                [(s[0], s[1], s[2], s[4], s[5]) for s in C.SCREENS if s[3] == g],
                widths=(1.3, 3.6, 3.0, 1.9, 7.2), size=9)
    D.h("9.3 Chuyển hướng", 2)
    D.table(["Đường dẫn cũ", "Chuyển tới"], C.REDIRECTS, widths=(9.0, 8.0), size=9.5)

    # ---------- 10. API
    D.h("10. Giao diện API")
    D.p(f"API REST có {len(apis)} endpoint dưới tiền tố /api/v1 (trừ / và /health), trả JSON. Lỗi có dạng "
        "{\"detail\": ..., \"code\": ...}. Danh sách đầy đủ kèm handler và file nguồn nằm trong sheet «API».")
    cnt = Counter(a["group"] for a in apis)
    auth_cnt = Counter(a["auth"] for a in apis)
    D.table(["Nhóm API", "Số endpoint"], sorted(cnt.items(), key=lambda x: -x[1]), widths=(8.0, 3.0),
            caption="Số endpoint theo nhóm")
    D.table(["Mức truy cập", "Số endpoint"], sorted(auth_cnt.items(), key=lambda x: -x[1]), widths=(8.0, 3.0),
            caption="Số endpoint theo mức truy cập")
    for g, _ in sorted(cnt.items(), key=lambda x: -x[1]):
        D.h(f"Nhóm {g}", 3)
        D.table(["Method", "Đường dẫn", "Truy cập", "Mô tả"],
                [(a["method"], a["short"], a["auth"], a["desc"]) for a in apis if a["group"] == g],
                widths=(1.6, 6.0, 3.4, 6.0), size=8.5)

    # ---------- 11. NFR
    D.h("11. Yêu cầu phi chức năng")
    D.h("11.1 Danh sách yêu cầu", 2)
    D.table(["Mã", "Nhóm", "Yêu cầu", "Hiện trạng đáp ứng"], C.NFR, widths=(2.2, 2.2, 5.4, 7.2), size=9,
            caption="Yêu cầu phi chức năng")
    D.h("11.2 Cơ chế bảo mật", 2)
    D.table(["Hạng mục", "Cách thực hiện"], C.SECURITY_OVERVIEW, widths=(3.8, 13.2), size=9.5)
    D.h("11.3 Cấu hình môi trường", 2)
    D.p(f"Ứng dụng đọc {len(C.CONFIG_VARS)} biến môi trường (.env). Danh sách đầy đủ kèm giá trị mặc định nằm trong "
        "sheet «Biến cấu hình». Nhóm biến chính:")
    cfg = Counter(c[0] for c in C.CONFIG_VARS)
    D.table(["Nhóm", "Số biến", "Ví dụ"],
            [(g, n, ", ".join([c[1] for c in C.CONFIG_VARS if c[0] == g][:4])) for g, n in cfg.items()],
            widths=(4.0, 2.0, 11.0), size=9.5)

    # ---------- 12. Phụ lục
    D.h("12. Phụ lục")
    D.h("Phụ lục A. Vấn đề tồn đọng", 2)
    sev = Counter(i[1] for i in C.ISSUES)
    D.p(f"Khảo sát mã nguồn ghi nhận {len(C.ISSUES)} điểm hệ thống đang chạy khác kỳ vọng hoặc có rủi ro: "
        f"{sev.get('Cao', 0)} mức Cao, {sev.get('Trung bình', 0)} mức Trung bình, {sev.get('Thấp', 0)} mức Thấp. "
        "Các điểm này không được coi là yêu cầu mà cần chủ sản phẩm quyết định sửa hay chấp nhận.")
    D.table(["Mã", "Mức độ", "Phân hệ", "Vấn đề"], [(i[0], i[1], i[2], i[3]) for i in C.ISSUES],
            widths=(1.6, 2.2, 2.2, 11.0), size=9.5, fills=SEVERITY_FILL, fill_col=1, caption="Tổng hợp vấn đề tồn đọng")
    for i in C.ISSUES:
        D.h(f"{i[0]}: {i[3]}", 3)
        t = D.kv_table([
            ("Mức độ", i[1]), ("Phân hệ", i[2]), ("Mô tả", i[4]), ("Ảnh hưởng", i[5]),
            ("Đề xuất", i[6]), ("File nguồn", i[7]),
        ], size=9.5)
        _shade(t.rows[0].cells[1], SEVERITY_FILL.get(i[1], "FFFFFF"))
    D.h("Phụ lục B. Giá trị trạng thái và danh mục mã", 2)
    D.table(["Trường", "Giá trị", "Ý nghĩa"], C.ENUMS, widths=(5.0, 4.0, 8.0), size=9.5,
            caption="Giá trị trạng thái / enum")

    D.save()
    print("Đã ghi", OUT, f"({OUT.stat().st_size // 1024} KB)", "| hình:", D.fig, "| bảng có tiêu đề:", D.tab)


if __name__ == "__main__":
    build()
