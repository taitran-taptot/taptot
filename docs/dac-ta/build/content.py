"""Điểm vào nội dung: gom các phần soạn tay và dữ liệu trích từ mã nguồn."""

from __future__ import annotations

from functools import lru_cache

from content_core import *  # noqa: F401,F403
from content_data import TABLE_GROUP_ORDER, TABLES, column_desc
from content_rules import *  # noqa: F401,F403
from content_uc import USE_CASES
from content_ui import *  # noqa: F401,F403
from content_ui import API_DESC, CRUD_RESOURCES
from dump_routes import load_routes
from parse_schema import parse

API_PREFIX = "/api/v1"


def _auth_label(route: dict) -> str:
    deps = route["deps"]
    path, method = route["path"], route["method"]
    if path.endswith("/shop/payments/sepay"):
        return "Webhook SePay (Apikey)"
    if path.endswith("/auth/refresh"):
        return "Cookie refresh"
    if route["router"] == "crud_factory" and method != "GET":
        return "Admin + step-up"
    if "require_admin_write" in deps:
        return "Admin + step-up"
    if "require_staff_write" in deps:
        return "HLV / Admin + step-up"
    if "require_admin" in deps:
        return "Admin"
    if "require_staff" in deps:
        return "HLV / Admin"
    if "require_ctv" in deps:
        return "CTV"
    if "get_current_user" in deps:
        return "Đã đăng nhập"
    if "get_current_user_optional" in deps or "_generate_user" in deps:
        return "Công khai (nhận diện nếu đăng nhập)"
    return "Công khai"


def _api_desc(method: str, short_path: str) -> str:
    key = f"{method} {short_path}"
    if key in API_DESC:
        return API_DESC[key]
    for res, vi in CRUD_RESOURCES.items():
        if short_path == f"/{res}":
            return {"GET": f"Danh sách {vi}", "POST": f"Tạo {vi}"}.get(method, "")
        if short_path == f"/{res}/{{id}}":
            return {"GET": f"Chi tiết {vi}", "PATCH": f"Sửa {vi}", "DELETE": f"Xóa {vi}"}.get(method, "")
    return ""


ROUTER_GROUP = {
    "auth": "Xác thực", "ai": "Sinh lịch", "plans": "Lịch", "templates": "Lịch", "my_exercises": "Lịch",
    "compliance": "Lịch", "search": "Tra cứu danh mục", "crud_factory": "Danh mục dùng chung",
    "cooking_posts": "Cách nấu", "shop": "Shop & mã kích hoạt", "collaborators": "Cộng tác viên",
    "site": "Nội dung trang", "admin": "Quản trị", "feedback": "Góp ý & liên hệ",
    "pushup_challenge": "Sự kiện", "media": "Media", "health": "Hệ thống", "app.main": "Hệ thống",
}


@lru_cache
def api_rows() -> list[dict]:
    rows = []
    for r in load_routes():
        short = r["path"][len(API_PREFIX):] if r["path"].startswith(API_PREFIX) else r["path"]
        rows.append({
            "group": ROUTER_GROUP.get(r["router"], r["router"]),
            "method": r["method"],
            "path": r["path"],
            "short": short,
            "auth": _auth_label(r),
            "desc": _api_desc(r["method"], short) or r["summary"],
            "router": f"api/app/api/v1/{r['router']}.py" if r["router"] != "app.main" else "api/app/main.py",
            "handler": r["handler"],
        })
    return rows


@lru_cache
def schema():
    return parse()


def table_rows() -> list[dict]:
    tabs = schema()
    rows = []
    for name, t in tabs.items():
        group, vi, desc = TABLES.get(name, ("Khác", name, ""))
        rows.append({
            "name": name, "group": group, "vi": vi, "desc": desc,
            "columns": len(t.columns), "pk": ", ".join(t.pk),
            "fks": "; ".join(f"{', '.join(f['cols'])} → {f['ref_table']}" for f in t.fks),
            "indexes": "; ".join(t.indexes),
        })
    order = {g: i for i, g in enumerate(TABLE_GROUP_ORDER)}
    rows.sort(key=lambda r: (order.get(r["group"], 99), r["name"]))
    return rows


def column_rows() -> list[dict]:
    rows = []
    tabs = schema()
    for tr in table_rows():
        t = tabs[tr["name"]]
        for i, c in enumerate(t.columns.values(), 1):
            keys = []
            if c.pk:
                keys.append("PK")
            if c.unique and not c.pk:
                keys.append("UNIQUE")
            if c.fk:
                keys.append("FK → " + c.fk)
            rows.append({
                "table": tr["name"], "group": tr["group"], "no": i, "column": c.name, "type": c.type,
                "nullable": "Có" if c.nullable else "Không", "default": c.default,
                "keys": "; ".join(keys), "checks": "; ".join(c.checks),
                "desc": column_desc(tr["name"], c.name),
            })
    return rows


def trace_rows() -> list[dict]:
    rows = []
    for u in USE_CASES:
        rows.append({
            "uc": u["id"], "name": u["name"], "module": u["module"],
            "rules": ", ".join(u["rules"]), "screens": ", ".join(u["screens"]),
            "apis": "\n".join(u["apis"]), "tables": ", ".join(u["tables"]),
        })
    return rows


if __name__ == "__main__":
    apis = api_rows()
    missing_api = [f"{a['method']} {a['short']}" for a in apis if not a["desc"]]
    cols = column_rows()
    missing_col = [f"{c['table']}.{c['column']}" for c in cols if not c["desc"]]
    missing_tab = [t for t in schema() if t not in TABLES]
    rule_ids = {r[0] for r in BUSINESS_RULES}  # noqa: F405
    bad_rule_refs = sorted({rid for u in USE_CASES for rid in u["rules"] if rid not in rule_ids})
    api_keys = {f"{a['method']} {a['short']}" for a in apis}
    print("API:", len(apis), "| thiếu mô tả:", missing_api)
    print("Bảng:", len(schema()), "| thiếu mô tả bảng:", missing_tab)
    print("Cột:", len(cols), "| thiếu mô tả:", len(missing_col), missing_col)
    print("UC:", len(USE_CASES), "| BR:", len(rule_ids), "| BR tham chiếu sai:", bad_rule_refs)
    print("API trong UC không có thật:", sorted({a for u in USE_CASES for a in u["apis"] if a.split(" ")[0] in {"GET","POST","PUT","PATCH","DELETE"} and a not in api_keys}))
