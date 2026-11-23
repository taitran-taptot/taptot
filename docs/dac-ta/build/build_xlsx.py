"""Sinh file Excel danh mục chi tiết của đặc tả hệ thống TAPTOT."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import content as C
from content_uc import USE_CASES

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "TAPTOT_Dac_ta_he_thong.xlsx"

FONT = "Calibri"
HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=11)
BODY_FONT = Font(name=FONT, size=10.5)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(wrap_text=True, vertical="top", horizontal="center")
SEVERITY_FILL = {
    "Cao": PatternFill("solid", fgColor="F4CCCC"),
    "Trung bình": PatternFill("solid", fgColor="FFF2CC"),
    "Thấp": PatternFill("solid", fgColor="D9EAD3"),
}
PERM_FILL = {
    "✓": PatternFill("solid", fgColor="D9EAD3"),
    "Một phần": PatternFill("solid", fgColor="FFF2CC"),
}
METHOD_FILL = {
    "GET": PatternFill("solid", fgColor="DDEBF7"),
    "POST": PatternFill("solid", fgColor="E2EFDA"),
    "PUT": PatternFill("solid", fgColor="FFF2CC"),
    "PATCH": PatternFill("solid", fgColor="FFF2CC"),
    "DELETE": PatternFill("solid", fgColor="F4CCCC"),
}


def sheet(wb, title, headers, rows, widths, center_cols=(), fills=None):
    """fills: {chỉ số cột: dict giá trị -> PatternFill}."""
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in ws[1]:
        c.font, c.fill, c.alignment, c.border = HEADER_FONT, HEADER_FILL, CENTER, BORDER
    ws.row_dimensions[1].height = 30
    for row in rows:
        ws.append(["" if v is None else v for v in row])
    for r in ws.iter_rows(min_row=2):
        for c in r:
            c.font, c.border = BODY_FONT, BORDER
            c.alignment = CENTER if c.column - 1 in center_cols else WRAP
            if fills and c.column - 1 in fills and c.value in fills[c.column - 1]:
                c.fill = fills[c.column - 1][c.value]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ws.sheet_view.zoomScale = 90
    return ws


def build():
    wb = Workbook()
    apis = C.api_rows()
    tables = C.table_rows()
    columns = C.column_rows()
    module_name = {m[0]: m[1] for m in C.MODULES}

    # ---------- Bìa
    ws = wb.active
    ws.title = "Bìa & hướng dẫn"
    ws["A1"] = "TAPTOT – " + C.META["title"]
    ws["A1"].font = Font(name=FONT, bold=True, size=18, color="1F4E79")
    ws["A2"] = C.META["subtitle"]
    ws["A2"].font = Font(name=FONT, size=12, italic=True)
    info = [
        ("Phiên bản", C.META["version"]), ("Ngày", C.META["date"]), ("Trạng thái", C.META["status"]),
        ("Nguồn", C.META["source"]),
        ("Tài liệu đi kèm", "TAPTOT_Dac_ta_he_thong.docx – đặc tả dạng văn bản kèm sơ đồ"),
        ("Cách sinh lại", "cd docs/dac-ta/build; python render_diagrams.py; python build_docx.py; python build_xlsx.py"),
    ]
    for i, (k, v) in enumerate(info, 4):
        ws.cell(i, 1, k).font = Font(name=FONT, bold=True)
        ws.cell(i, 1).fill = PatternFill("solid", fgColor="DEEAF6")
        ws.cell(i, 2, v).alignment = WRAP
    start = 4 + len(info) + 1
    ws.cell(start, 1, "Sheet").font = HEADER_FONT
    ws.cell(start, 1).fill = HEADER_FILL
    ws.cell(start, 2, "Nội dung").font = HEADER_FONT
    ws.cell(start, 2).fill = HEADER_FILL
    guide = [
        ("Thuật ngữ", f"{len(C.GLOSSARY)} thuật ngữ và viết tắt dùng trong tài liệu"),
        ("Ma trận phân quyền", "Use case theo vai trò Khách / HLV / CTV / Admin"),
        ("Danh sách chức năng", f"{len(C.MODULES)} phân hệ và số use case của từng phân hệ"),
        ("Use case", f"{len(USE_CASES)} use case: tác nhân, tiền/hậu điều kiện, luồng chính, luồng thay thế"),
        ("Quy tắc nghiệp vụ", f"{len(C.BUSINESS_RULES)} quy tắc kèm giá trị/ngưỡng và file nguồn"),
        ("Màn hình", f"{len(C.SCREENS)} màn hình: route, vai trò, mô tả, API gọi đến"),
        ("API", f"{len(apis)} endpoint lấy tự động từ FastAPI: method, path, quyền, mô tả, handler"),
        ("Danh sách bảng", f"{len(tables)} bảng PostgreSQL theo nhóm"),
        ("Từ điển dữ liệu", f"{len(columns)} cột: kiểu, null, mặc định, khóa, ràng buộc, mô tả"),
        ("Giá trị trạng thái", f"{len(C.ENUMS)} giá trị enum/trạng thái và ý nghĩa"),
        ("Ma trận trạng thái đơn", "Các bước chuyển trạng thái đơn hàng được phép"),
        ("Tích hợp ngoài", f"{len(C.EXTERNAL_SYSTEMS)} hệ thống bên ngoài"),
        ("Biến cấu hình", f"{len(C.CONFIG_VARS)} biến môi trường (.env)"),
        ("Vấn đề tồn đọng", f"{len(C.ISSUES)} vấn đề kèm mức độ, ảnh hưởng, đề xuất"),
        ("Truy vết", "Use case → quy tắc nghiệp vụ → màn hình → API → bảng dữ liệu"),
    ]
    for i, (k, v) in enumerate(guide, start + 1):
        ws.cell(i, 1, k).font = Font(name=FONT, bold=True)
        ws.cell(i, 2, v).alignment = WRAP
    ws.cell(start + len(guide) + 2, 1, "Mẹo:").font = Font(name=FONT, bold=True)
    ws.cell(start + len(guide) + 2, 2,
            "Mọi sheet danh mục đều có bộ lọc ở dòng tiêu đề. Đường dẫn API trong các sheet viết tắt không có tiền tố "
            "/api/v1 (trừ sheet API có cả hai cột).").alignment = WRAP
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 110

    sheet(wb, "Thuật ngữ", ["Thuật ngữ", "Giải thích"], C.GLOSSARY, [32, 110])

    perm = []
    for u in USE_CASES:
        p = C.PERMISSIONS.get(u["id"], ("", "", "", ""))
        perm.append((u["id"], u["module"], module_name.get(u["module"], ""), u["name"], *p,
                     C.PERMISSION_NOTES.get(u["id"], "")))
    perm_fill = {i: PERM_FILL for i in (4, 5, 6, 7)}
    sheet(wb, "Ma trận phân quyền", ["UC", "Mã PH", "Phân hệ", "Chức năng", "Khách", "HLV", "CTV", "Admin", "Ghi chú"],
          perm, [9, 8, 22, 42, 10, 10, 10, 10, 60], center_cols=(0, 1, 4, 5, 6, 7), fills=perm_fill)

    uc_count = {}
    for u in USE_CASES:
        uc_count[u["module"]] = uc_count.get(u["module"], 0) + 1
    br_count = {}
    for r in C.BUSINESS_RULES:
        br_count[r[1]] = br_count.get(r[1], 0) + 1
    sheet(wb, "Danh sách chức năng", ["Mã PH", "Phân hệ", "Mô tả", "Số UC", "Số quy tắc", "Danh sách UC"],
          [(m[0], m[1], m[2], uc_count.get(m[0], 0), br_count.get(m[0], 0),
            "\n".join(f"{u['id']} {u['name']}" for u in USE_CASES if u["module"] == m[0])) for m in C.MODULES],
          [8, 24, 70, 8, 10, 50], center_cols=(0, 3, 4))

    sheet(wb, "Use case",
          ["UC", "Mã PH", "Tên use case", "Tác nhân", "Mô tả", "Tiền điều kiện", "Luồng chính",
           "Luồng thay thế / ngoại lệ", "Hậu điều kiện", "Quy tắc", "Màn hình", "API", "Bảng dữ liệu"],
          [(u["id"], u["module"], u["name"], u["actors"], u["desc"], u["pre"],
            "\n".join(f"{i}. {s}" for i, s in enumerate(u["main"], 1)),
            "\n".join(f"• {s}" for s in u["alt"]), u["post"], ", ".join(u["rules"]), ", ".join(u["screens"]),
            "\n".join(u["apis"]), ", ".join(u["tables"])) for u in USE_CASES],
          [8, 7, 28, 16, 40, 30, 60, 50, 30, 20, 14, 36, 30], center_cols=(0, 1))

    sheet(wb, "Quy tắc nghiệp vụ", ["Mã", "Mã PH", "Phân hệ", "Tên quy tắc", "Nội dung", "Giá trị / ngưỡng", "File nguồn"],
          [(r[0], r[1], module_name.get(r[1], "Dùng chung"), r[2], r[3], r[4], r[5]) for r in C.BUSINESS_RULES],
          [13, 7, 20, 30, 80, 26, 45], center_cols=(1,))

    sheet(wb, "Màn hình", ["Mã", "Route", "Màn hình", "Nhóm", "Vai trò", "Mô tả", "API gọi đến"],
          C.SCREENS, [8, 30, 26, 16, 16, 70, 45], center_cols=(0,))

    sheet(wb, "API", ["STT", "Nhóm", "Method", "Đường dẫn (rút gọn)", "Đường dẫn đầy đủ", "Truy cập", "Mô tả",
                      "Handler", "File router"],
          [(i, a["group"], a["method"], a["short"], a["path"], a["auth"], a["desc"], a["handler"], a["router"])
           for i, a in enumerate(C.api_rows(), 1)],
          [6, 20, 9, 42, 48, 24, 55, 32, 36], center_cols=(0, 2), fills={2: METHOD_FILL})

    sheet(wb, "Danh sách bảng", ["STT", "Nhóm", "Bảng", "Tên tiếng Việt", "Mô tả", "Số cột", "Khóa chính",
                                 "Khóa ngoại", "Chỉ mục"],
          [(i, t["group"], t["name"], t["vi"], t["desc"], t["columns"], t["pk"], t["fks"], t["indexes"])
           for i, t in enumerate(tables, 1)],
          [6, 18, 28, 26, 60, 8, 18, 50, 50], center_cols=(0, 5))

    sheet(wb, "Từ điển dữ liệu", ["Nhóm", "Bảng", "STT", "Cột", "Kiểu dữ liệu", "Cho phép null", "Mặc định",
                                  "Khóa", "Ràng buộc CHECK", "Mô tả"],
          [(c["group"], c["table"], c["no"], c["column"], c["type"], c["nullable"], c["default"], c["keys"],
            c["checks"], c["desc"]) for c in columns],
          [16, 26, 6, 26, 22, 10, 24, 30, 40, 60], center_cols=(2, 5))

    sheet(wb, "Giá trị trạng thái", ["Trường", "Giá trị", "Ý nghĩa"], C.ENUMS, [30, 24, 80])

    st = C.ORDER_STATUSES
    rows = [(f"{C.ORDER_STATUS_VI[a]} ({a})",
             *[("x" if a == b else C.ORDER_TRANSITIONS.get(a, {}).get(b, "—")) for b in st]) for a in st]
    ws = sheet(wb, "Ma trận trạng thái đơn", ["Từ \\ Đến", *[f"{C.ORDER_STATUS_VI[b]}\n({b})" for b in st]], rows,
               [28, 18, 18, 18, 18, 22, 18], center_cols=(1, 2, 3, 4, 5, 6))
    ws.row_dimensions[1].height = 34
    note = len(rows) + 3
    ws.cell(note, 1, "Chú giải").font = Font(name=FONT, bold=True)
    ws.cell(note + 1, 1, "Chuẩn: bước trong luồng vận hành thông thường.")
    ws.cell(note + 2, 1, "Cho phép (*): API quản trị chấp nhận nhưng không phải luồng chuẩn.")
    ws.cell(note + 3, 1, "Hủy / trả: hoàn tồn kho, hủy mã kích hoạt của đơn và xóa lịch đã tạo từ các mã đó.")
    ws.cell(note + 4, 1, "x: cùng trạng thái; —: không áp dụng.")

    sheet(wb, "Tích hợp ngoài", ["Hệ thống", "Vai trò", "Cách tích hợp", "Biến cấu hình"], C.EXTERNAL_SYSTEMS,
          [28, 34, 70, 45])

    sheet(wb, "Biến cấu hình", ["Nhóm", "Biến", "Mặc định", "Ý nghĩa"], C.CONFIG_VARS, [18, 36, 30, 80])

    sheet(wb, "Vấn đề tồn đọng", ["Mã", "Mức độ", "Phân hệ", "Vấn đề", "Mô tả", "Ảnh hưởng", "Đề xuất", "File nguồn"],
          C.ISSUES, [9, 12, 12, 40, 60, 45, 55, 40], center_cols=(0, 1, 2), fills={1: SEVERITY_FILL})

    sheet(wb, "Truy vết", ["UC", "Tên use case", "Mã PH", "Quy tắc nghiệp vụ", "Màn hình", "API", "Bảng dữ liệu"],
          [(t["uc"], t["name"], t["module"], t["rules"], t["screens"], t["apis"], t["tables"]) for t in C.trace_rows()],
          [8, 32, 7, 30, 16, 42, 40], center_cols=(0, 2))

    wb.save(OUT)
    print("Đã ghi", OUT, f"({OUT.stat().st_size // 1024} KB)", "| sheet:", len(wb.sheetnames))


if __name__ == "__main__":
    build()
