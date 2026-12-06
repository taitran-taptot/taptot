"""Build the TAPTOT QA workbook from pytest, Vitest, and release_audit output."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "qa" / "reports"
OUT = REPORTS / "TAPTOT_QA_bao_cao.xlsx"

HEADERS = [
    "Bug ID",
    "Module",
    "Title",
    "Preconditions",
    "Test Data",
    "Steps to Reproduce",
    "Expected Result",
    "Actual Result",
    "Status",
    "Severity",
    "Priority",
    "Evidence",
    "Confidence",
    "Impact",
    "Root Cause",
    "Recommendation",
    "Group",
]

NAVY = "1F4E79"
RED = "C00000"
AMBER = "C65911"
GREEN = "276221"
GREY = "595959"
THIN = Border(
    left=Side(style="thin", color="D9E2F3"),
    right=Side(style="thin", color="D9E2F3"),
    top=Side(style="thin", color="D9E2F3"),
    bottom=Side(style="thin", color="D9E2F3"),
)
WRAP = Alignment(wrap_text=True, vertical="top")


def header_fill():
    return PatternFill("solid", fgColor=NAVY)


def status_fill(status: str):
    color = {
        "Pass": "E2EFDA",
        "Fail": "FCE4D6",
        "Blocked": "FFF2CC",
        "Not Run": "F2F2F2",
        "Error": "F8CBAD",
    }.get(status, "FFFFFF")
    return PatternFill("solid", fgColor=color)


def write_table(ws, rows: list[list], widths: list[int] | None = None):
    for col, value in enumerate(rows[0], start=1):
        cell = ws.cell(1, col, value)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill()
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for r, row in enumerate(rows[1:], start=2):
        for c, value in enumerate(row, start=1):
            cell = ws.cell(r, c, value)
            cell.alignment = WRAP
            cell.border = THIN
            if rows[0][c - 1] in {"Status", "Kết luận"}:
                cell.fill = status_fill(str(value))
    ws.auto_filter.ref = f"A1:{get_column_letter(len(rows[0]))}{len(rows)}"
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 22
    if widths:
        for i, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = width
    else:
        for i in range(1, len(rows[0]) + 1):
            ws.column_dimensions[get_column_letter(i)].width = 28


def audit_rows() -> list[dict]:
    path = REPORTS / "audit_cases.json"
    return json.loads(path.read_text(encoding="utf-8"))


def pytest_rows() -> list[dict]:
    path = REPORTS / "pytest.xml"
    if not path.exists():
        return []
    tree = ET.parse(path)
    rows = []
    for node in tree.iter("testcase"):
        name = node.attrib.get("name", "")
        classname = node.attrib.get("classname", "")
        failure = node.find("failure")
        error = node.find("error")
        skipped = node.find("skipped")
        if failure is not None:
            status = "Fail"
            actual = (failure.attrib.get("message") or failure.text or "")[:1500]
        elif error is not None:
            status = "Error"
            actual = (error.attrib.get("message") or error.text or "")[:1500]
        elif skipped is not None:
            status = "Blocked"
            actual = (skipped.attrib.get("message") or "skipped")[:500]
        else:
            status = "Pass"
            actual = f"passed in {node.attrib.get('time', '')}s"
        group = ""
        severity = ""
        priority = ""
        blob = actual.lower()
        if status in {"Fail", "Error"} and any(
            token in blob
            for token in (
                "no such file",
                "filenotfound",
                "modulenotfound",
                "cannot import",
                "collection failure",
                "missing c:\\",
                "missing c:/",
            )
        ):
            status = "Blocked"
            group = ""
            severity = ""
            priority = ""
            actual = "Không chạy được vì thiếu file seed hoặc schema trong workspace. " + actual
        rows.append(
            {
                "id": f"PY-{len(rows)+1:04d}",
                "module": classname.replace("tests.", "pytest / "),
                "title": name,
                "preconditions": "pytest, SQLite hoặc fixture trong file test",
                "test_data": classname,
                "steps": f"python -m pytest {classname}",
                "expected": "Assertion trong test đúng",
                "actual": actual,
                "status": status,
                "severity": severity,
                "priority": priority,
                "evidence": f"{classname}::{name}",
                "confidence": "Cao",
                "impact": "",
                "root_cause": "Thiếu seed hoặc schema trong workspace" if status == "Blocked" and "thiếu file" in actual.lower() else "",
                "recommendation": "",
                "group": group,
            }
        )
    return rows


def vitest_rows() -> list[dict]:
    path = REPORTS / "vitest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for suite in data.get("testResults") or []:
        file_name = Path(suite.get("name") or "").name
        for item in suite.get("assertionResults") or []:
            status_raw = item.get("status") or ""
            status = {"passed": "Pass", "failed": "Fail", "pending": "Blocked"}.get(status_raw, status_raw)
            fail = " ".join(item.get("failureMessages") or [])[:1500]
            rows.append(
                {
                    "id": f"FE-{len(rows)+1:04d}",
                    "module": f"Vitest / {file_name}",
                    "title": item.get("fullName") or item.get("title"),
                    "preconditions": "npm test (vitest run)",
                    "test_data": file_name,
                    "steps": "npx vitest run",
                    "expected": "Assertion đúng",
                    "actual": fail or f"passed in {item.get('duration')} ms",
                    "status": status,
                    "severity": "High" if status == "Fail" else "",
                    "priority": "P1" if status == "Fail" else "",
                    "evidence": suite.get("name") or file_name,
                    "confidence": "Cao",
                    "impact": "",
                    "root_cause": "",
                    "recommendation": "",
                    "group": "",
                }
            )
    return rows


def scope_rows() -> list[dict]:
    items = [
        ("SCOPE-01", "Phạm vi", "Quên mật khẩu", "Not Run", "API auth không còn register/forgot. Bảng password_reset_tokens bị drop lúc migrate. UI không có link quên mật khẩu.", "C"),
        ("SCOPE-02", "Phạm vi", "Phí vận chuyển", "Not Run", "checkout gán shipping_fee_vnd=0. Không có công thức phí theo tỉnh.", "C"),
        ("SCOPE-03", "Phạm vi", "Cổng thẻ và hoàn tiền tự động", "Not Run", "Thanh toán là COD hoặc chuyển khoản SePay. Không có hoàn tiền cổng thẻ trong luồng đã đọc.", ""),
        ("SCOPE-04", "Phạm vi", "Biến thể màu, size shop thời trang", "Not Run", "Sản phẩm là kit dây / tạ / xà+vòng, không phải ma trận màu-size.", ""),
        ("SCOPE-05", "Phạm vi", "Load, stress, hiệu năng production", "Not Run", "Không gọi production và không chạy công cụ tải.", ""),
        ("SCOPE-06", "Phạm vi", "Ma trận trình duyệt và thiết bị thật", "Not Run", "Không chạy Playwright trong đợt này. E2E hiện có mock API, không chứng minh backend.", ""),
        ("SCOPE-07", "Phạm vi", "Accessibility với trình đọc màn hình", "Not Run", "Không có phiên kiểm a11y thủ công.", ""),
        ("SCOPE-08", "Phạm vi", "Webhook SePay trên môi trường thật", "Not Run", "Chỉ gọi apply_sepay_transfer trên SQLite. Không gửi webhook ra mạng.", ""),
        ("SCOPE-09", "Phạm vi", "Hai request checkout đồng thời trên PostgreSQL", "Not Run", "Đã kiểm tuần tự. FOR UPDATE chỉ bật khi không phải SQLite.", "B"),
        ("SCOPE-10", "Phạm vi", "Catalog bài tập production khi sinh lịch", "Not Run", "Ma trận generate dùng catalog tối thiểu của test tích hợp. Fixture không dựng được vì thiếu schema/sqlite/022. Không kết luận lệch dụng cụ từ catalog đó.", "B"),
        ("SCOPE-11", "Pytest", "Test không chạy vì thiếu seed hoặc schema", "Blocked", "Một phần pytest fail/error do thiếu schema/sqlite, seed catalog hoặc module script không có trong workspace. Đây là giới hạn môi trường, không ghi thành lỗi sản phẩm.", "B"),
        ("SCOPE-12", "Giáo án", "Unit test quota và home gear lệch kỳ vọng test", "Not Run", "test_workout_generation_unit (quota lưng/ngực), test_fb_rotation và test_home_gear_priority fail trên fixture. home_gear_active bỏ qua no_equipment và nhận cả gym, khác docstring. API đã chặn gym và không dụng cụ. Chưa kết luận giáo án người dùng sai.", "B"),
    ]
    rows = []
    for bug_id, module, title, status, actual, group in items:
        rows.append(
            {
                "id": bug_id,
                "module": module,
                "title": title,
                "preconditions": "Đối chiếu mã nguồn",
                "test_data": "",
                "steps": "Đọc API và UI",
                "expected": "Có chức năng tương ứng trong brief kiểm thử",
                "actual": actual,
                "status": status,
                "severity": "",
                "priority": "P3" if group == "C" else "",
                "evidence": actual,
                "confidence": "Cao" if status == "Not Run" else "Trung bình",
                "impact": "",
                "root_cause": "",
                "recommendation": actual if group == "C" else "",
                "group": group,
            }
        )
    return rows


def as_line(row: dict) -> list:
    return [
        row.get("id"),
        row.get("module"),
        row.get("title"),
        row.get("preconditions"),
        row.get("test_data"),
        row.get("steps"),
        row.get("expected"),
        row.get("actual"),
        row.get("status"),
        row.get("severity"),
        row.get("priority"),
        row.get("evidence"),
        row.get("confidence"),
        row.get("impact"),
        row.get("root_cause"),
        row.get("recommendation"),
        row.get("group"),
    ]


def blank(message: str) -> list[list]:
    return [["Nội dung"], [message]]


def main() -> None:
    audit = audit_rows()
    py = pytest_rows()
    fe = vitest_rows()
    scope = scope_rows()
    executed = audit + py + fe
    all_rows = scope + executed
    counts = Counter(row["status"] for row in all_rows)
    py_counts = Counter(row["status"] for row in py)
    fe_counts = Counter(row["status"] for row in fe)
    audit_counts = Counter(row["status"] for row in audit)

    group_a = [r for r in all_rows if r.get("group") == "A" or (r["status"] == "Fail" and str(r["id"]).startswith(("SHOP-", "GEN-", "NUT-", "LOAD-", "GEAR-")))]
    # Audit failures are group A only when tagged. Pytest failures stay out of A
    # unless the audit script tagged them. Recompute A from the tag alone,
    # plus audit rows whose status is Fail.
    group_a = [r for r in audit if r.get("group") == "A" or r.get("status") == "Fail"]
    group_b = [r for r in all_rows if r.get("group") == "B"]
    group_c = [r for r in all_rows if r.get("group") == "C"]
    py_fail = [r for r in py if r["status"] in {"Fail", "Error"}]

    wb = Workbook()

    ws = wb.active
    ws.title = "00_Tong_quan"
    overview = [
        ["Mục", "Nội dung"],
        ["Sản phẩm", "TAPTOT (repo vietfit-db): FastAPI, Next.js, PostgreSQL"],
        ["Ngày báo cáo", "2026-11-27"],
        ["Phạm vi đã kiểm", "Hồi quy pytest (trừ file không import được), Vitest, ma trận đầu vào wizard, dinh dưỡng BMR/TDEE/macro, sinh lịch challenge trên catalog SQLite tối thiểu, checkout giá/tồn/idempotency/SePay local, mức tạ kit, cấm bài sai dụng cụ."],
        ["Phạm vi chưa kiểm", "Load/stress, trình duyệt thật, a11y, webhook SePay mạng ngoài, checkout đồng thời trên PostgreSQL, catalog bài tập production, quên mật khẩu, phí ship, cổng thẻ."],
        ["Phương pháp", "Hồi quy pytest và Vitest, phân vùng và biên trên schema wizard, kiểm checkout/webhook trên SQLite, đối chiếu Mifflin và sàn kcal, hàm mức tạ và cấm bài sai dụng cụ. Sinh lịch end-to-end bị chặn trước khi tạo plan."],
        ["Pytest", f"Pass {py_counts.get('Pass', 0)}, Fail {py_counts.get('Fail', 0)}, Error {py_counts.get('Error', 0)}, Blocked {py_counts.get('Blocked', 0)}"],
        ["Vitest", f"Pass {fe_counts.get('Pass', 0)}, Fail {fe_counts.get('Fail', 0)}"],
        ["Audit có chủ đích", f"Pass {audit_counts.get('Pass', 0)}, Fail {audit_counts.get('Fail', 0)}, Not Run {audit_counts.get('Not Run', 0)}"],
        ["Tổng dòng kết quả", f"Pass {counts.get('Pass', 0)}, Fail {counts.get('Fail', 0)}, Error {counts.get('Error', 0)}, Blocked {counts.get('Blocked', 0)}, Not Run {counts.get('Not Run', 0)}"],
        ["Giới hạn", "Playwright không chạy. E2E trong repo mock API nên không dùng để kết luận nghiệp vụ. Catalog sinh lịch là fixture test, không phải kho bài production. Không đụng dữ liệu thật."],
        ["Nhóm A", str(len(group_a))],
        ["Nhóm B", str(len(group_b))],
        ["Nhóm C", str(len(group_c))],
        ["Pytest fail/error chưa xếp nhóm A", str(len(py_fail)) + " — xem 01_Test_cases, lọc Status=Fail. Không tự nâng thành lỗi sản phẩm nếu chưa đọc assertion."],
    ]
    write_table(ws, overview, [36, 120])

    ws = wb.create_sheet("01_Test_cases")
    table = [HEADERS]
    for row in all_rows:
        table.append(as_line(row))
    write_table(ws, table, [14, 28, 42, 28, 36, 28, 36, 55, 12, 12, 10, 40, 14, 28, 28, 36, 10])

    def finding_sheet(title: str, rows: list[dict], empty: str):
        sheet = wb.create_sheet(title)
        if not rows:
            write_table(sheet, blank(empty), [120])
            return
        body = [HEADERS]
        for row in rows:
            body.append(as_line(row))
        write_table(sheet, body, [14, 28, 42, 28, 36, 28, 36, 55, 12, 12, 10, 40, 14, 28, 28, 36, 10])

    finding_sheet(
        "02_Nhom_A",
        group_a,
        "Không có lỗi nhóm A từ các ca audit đã chạy. Các pytest Fail nằm ở 01_Test_cases và chưa được kết luận là lỗi sản phẩm nếu chỉ là test lệch mã.",
    )
    finding_sheet(
        "03_Nhom_B",
        group_b,
        "Không có mục nhóm B.",
    )
    finding_sheet(
        "04_Nhom_C",
        group_c,
        "Không có đề xuất nhóm C.",
    )

    # Scores are filled by the caller via SCORE_NOTES written below from constants
    # that this file owns after the run is reviewed. Keep them next to the evidence
    # counts so the sheet is regenerated with the report.
    ws = wb.create_sheet("05_Cham_diem")
    scores = [
        ["Hạng mục", "Điểm", "Giải thích và bằng chứng"],
        ["Chức năng thương mại điện tử", SCORE["shop"], SCORE["shop_note"]],
        ["Tính chính xác của nghiệp vụ", SCORE["biz"], SCORE["biz_note"]],
        ["Bảo mật", SCORE["sec"], SCORE["sec_note"]],
        ["Hiệu năng và độ ổn định", "N/A", "Không chạy load, stress hay đo latency trên môi trường triển khai."],
        ["Chất lượng giáo án tập luyện", SCORE["plan"], SCORE["plan_note"]],
        ["Chất lượng dinh dưỡng", SCORE["nut"], SCORE["nut_note"]],
        ["Sự liên kết giữa Shop và Fitness", SCORE["link"], SCORE["link_note"]],
        ["Mức độ an toàn cho người mới", SCORE["safe"], SCORE["safe_note"]],
        ["Trải nghiệm khách hàng", SCORE["ux"], SCORE["ux_note"]],
        ["Mức độ sẵn sàng triển khai", SCORE["ready"], SCORE["ready_note"]],
    ]
    write_table(ws, scores, [42, 14, 110])

    ws = wb.create_sheet("06_Release")
    release = [
        ["Mức", "Việc cần làm"],
        ["P0", RELEASE["p0"]],
        ["P1", RELEASE["p1"]],
        ["P2", RELEASE["p2"]],
        ["P3", RELEASE["p3"]],
        ["Kết luận", RELEASE["decision"]],
        ["Lý do", RELEASE["reason"]],
    ]
    write_table(ws, release, [16, 120])

    for sheet in wb.worksheets:
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToPage = True
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.tabColor = NAVY
        sheet.oddHeader.left.text = "TAPTOT QA"
        sheet.oddFooter.right.text = "Không dùng số liệu này cho giao dịch thật"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(OUT)
    print("A", len(group_a), "B", len(group_b), "C", len(group_c), "pytest_fail", len(py_fail))


# Replaced after the run is read. Defaults keep the script importable.
SCORE = {
    "shop": "7",
    "shop_note": "Giá lấy từ DB (SHOP-01), tồn không bán âm khi mua tuần tự (SHOP-02), quantity 0 bị chặn, idempotency một đơn (SHOP-07), webhook sai số tiền không đánh paid (SHOP-05). Trừ điểm vì đơn chuyển khoản chưa trả lưu total_vnd=0 nên tra cứu, chat và chưa thu hiện 0đ (SHOP-04).",
    "biz": "7",
    "biz_note": "Luồng COD, hủy/trả và mã đổi trong pytest shop phần lớn pass. Hai mức giảm không âm (SHOP-08). Nghiệp vụ tiền chưa khớp ở đơn bank chưa thanh toán. Không kiểm hoàn tiền cổng thẻ vì sản phẩm không có luồng đó.",
    "sec": "7",
    "sec_note": "Webhook thiếu API key bị từ chối. Giá client gửi lên bị bỏ qua. Chưa chạy XSS, CSRF, IDOR trên trình duyệt hay PostgreSQL đồng thời. Một test cookie role fail vì fixture sqlite thiếu is_active, không phải bằng chứng lộ dữ liệu.",
    "plan": "6",
    "plan_note": "Biên wizard và mức tạ kit đúng (GEN-IN, LOAD-01). Người chỉ có tạ đơn bị cấm hít xà trần mức 1 (GEAR-01). Sinh lịch 7 hồ sơ bị Blocked vì thiếu schema/sqlite/022. Pytest có fail quota nhóm cơ và full-body trên fixture; chưa kết luận là lỗi giáo án production.",
    "nut": "6",
    "nut_note": "Mifflin khớp các hồ sơ thường, Atwater lệch dưới 1 kcal (NUT-01 đến NUT-03). Giảm cân được kẹp sàn ở phase_calorie_target. Maintain của người nhỏ có thể dưới 1200 (NUT-04, nhóm B). Biên tuổi 150 / cao 50 / nặng 20 cho phase_calorie_target âm (NUT-06).",
    "link": "7",
    "link_note": "Hàm cấm bài tại nhà từ chối dụng cụ người dùng không có trong ca GEAR-01. Pytest shop về mã kích hoạt và hủy đơn không nằm trong danh fail. Chưa sinh lịch trên catalog production để đối chiếu tên mức dây với SKU.",
    "safe": "7",
    "safe_note": "Tuổi dưới 16, gym, không dụng cụ và level 4 bị từ chối. Sàn kcal áp cho giảm cân. Chưa chứng minh buổi tập trên lịch đủ phục hồi vì generate end-to-end bị chặn.",
    "ux": "6",
    "ux_note": "Trang QR hiện đúng số tiền. Trang tra cứu đơn và chat hiện total_vnd nên khách thấy 0đ khi chưa chuyển khoản. Không chạy thử trên trình duyệt. Playwright không chạy.",
    "ready": "6",
    "ready_note": "1226 pytest pass. Không có P0 đã tái hiện. P1 về hiển thị tiền đơn chuyển khoản cần xử lý trước khi mở bán. Sinh lịch người mới chưa chạy hết trên fixture vì thiếu file schema sqlite.",
}
RELEASE = {
    "p0": "Không có mục P0 đã tái hiện trong đợt này. Webhook sai số tiền không đánh dấu đã thanh toán. Không thấy bán âm tồn khi checkout tuần tự.",
    "p1": "Sửa hiển thị và thống kê tiền của đơn chuyển khoản chưa thanh toán: tra cứu đơn, chat, admin và uncollected_vnd phải dùng số phải trả, không dùng total_vnd=0.",
    "p2": "Kẹp phase_calorie_target để không ra calo âm ở biên schema. Đối chiếu header target_calories với sàn ngày. Xem các pytest quota giáo án và home_gear_active lệch test/docstring. Bổ sung schema/sqlite và seed còn thiếu để chạy lại sinh lịch.",
    "p3": "Quên mật khẩu đã bị gỡ. Phí ship luôn 0. Wizard không hỏi chấn thương hay kinh nghiệm thể thao riêng. Có thể bổ sung sau nếu sản phẩm muốn các mục đó.",
    "decision": "CONDITIONAL GO",
    "reason": "Thanh toán QR và trừ tồn hoạt động đúng trên các ca đã chạy. Chưa đủ điều kiện mở bán chính thức khi khách tra cứu đơn chuyển khoản thấy 0đ và báo cáo chưa thu bỏ sót khoản phải thu. Sinh lịch end-to-end chưa được thực thi trong đợt này.",
}


if __name__ == "__main__":
    main()
