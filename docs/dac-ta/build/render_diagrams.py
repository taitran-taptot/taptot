"""Sinh ERD Mermaid từ lược đồ và xuất toàn bộ diagrams/*.mmd ra PNG qua kroki.io."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from content_data import TABLES
from parse_schema import parse

HERE = Path(__file__).resolve().parent
DIAGRAMS = HERE / "diagrams"
CACHE_FILE = DIAGRAMS / ".render-cache.json"
KROKI_URL = "https://kroki.io/mermaid/png"

ERD_GROUPS = {
    "31_erd_account_content": ["Tài khoản", "Nội dung", "Nội dung trang", "Góp ý & liên hệ"],
    "32_erd_catalog": ["Danh mục bài tập", "Danh mục thực phẩm"],
    "33_erd_plan": ["Lịch"],
    "34_erd_shop": ["Shop", "Mã kích hoạt", "Cộng tác viên", "Sự kiện"],
}

# Liên kết logic không có khóa ngoại trong DB: (bảng con, cột, bảng cha)
LOGICAL_LINKS = [
    ("shop_orders", "promo_owner_user_id", "users"),
    ("product_redeem_codes", "order_id", "shop_orders"),
    ("product_redeem_codes", "order_item_id", "shop_order_items"),
    ("shop_month_product_costs", "product_id", "shop_products"),
    ("user_daily_plans", "ai_generation_id", "ai_generations"),
    ("cooking_posts", "dish_slug", "foods"),
]

SKIP_ATTRS = {"created_at", "updated_at"}
MAX_PLAIN_ATTRS = 5


def _type(t: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", t.split("(")[0]).strip("_") or "text"


def _relations(tables, names: set[str], include_external: bool):
    rels, ext = [], set()
    for t in tables.values():
        if t.name not in names:
            continue
        for fk in t.fks:
            parent = fk["ref_table"]
            if parent not in names and not include_external:
                continue
            if parent not in names:
                ext.add(parent)
            col = t.columns.get(fk["cols"][0])
            nullable = col.nullable if col else True
            one_to_one = col is not None and (col.unique or col.pk) and len(t.pk) == 1
            left = "|o" if nullable else "||"
            right = "o|" if one_to_one else "o{"
            rels.append(f'  {parent} {left}--{right} {t.name} : "{fk["cols"][0]}"')
    for child, col, parent in LOGICAL_LINKS:
        if child in names and (parent in names or include_external):
            if parent not in names:
                ext.add(parent)
            rels.append(f'  {parent} |o..o{{ {child} : "{col} (logic)"')
    return rels, ext


def build_erds(tables) -> dict[str, str]:
    out: dict[str, str] = {}
    all_names = set(tables)
    rels, _ = _relations(tables, all_names, False)
    out["30_erd_overview"] = "erDiagram\n" + "\n".join(rels) + "\n" + "\n".join(
        f"  {n} {{\n  }}" for n in sorted(all_names) if not any(f" {n} " in r for r in rels)
    )

    for key, groups in ERD_GROUPS.items():
        names = {n for n, (g, _, _) in TABLES.items() if g in groups and n in tables}
        rels, ext = _relations(tables, names, True)
        lines = ["erDiagram"]
        for n in sorted(names):
            t = tables[n]
            fk_cols = {c for fk in t.fks for c in fk["cols"]} | {c for ch, c, _ in LOGICAL_LINKS if ch == n}
            attrs, plain = [], 0
            for c in t.columns.values():
                marks = []
                if c.pk:
                    marks.append("PK")
                if c.name in fk_cols:
                    marks.append("FK")
                if c.unique and not c.pk:
                    marks.append("UK")
                if not marks:
                    if c.name in SKIP_ATTRS or plain >= MAX_PLAIN_ATTRS:
                        continue
                    plain += 1
                attrs.append(f"    {_type(c.type)} {c.name} {','.join(marks)}".rstrip())
            lines.append(f"  {n} {{")
            lines.extend(attrs)
            lines.append("  }")
        for n in sorted(ext):
            lines.append(f"  {n} {{\n  }}")
        lines.extend(rels)
        out[key] = "\n".join(lines) + "\n"
    return out


def render_all(force: bool = False) -> list[Path]:
    cache = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}
    pngs = []
    for mmd in sorted(DIAGRAMS.glob("*.mmd")):
        src = mmd.read_text(encoding="utf-8")
        digest = hashlib.sha256(src.encode("utf-8")).hexdigest()
        png = mmd.with_suffix(".png")
        if not force and png.exists() and cache.get(mmd.name) == digest:
            pngs.append(png)
            continue
        data = _kroki(src, mmd.name)
        png.write_bytes(data)
        cache[mmd.name] = digest
        pngs.append(png)
        print(f"  rendered {png.name} ({len(data) // 1024} KB)")
    CACHE_FILE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return pngs


def _kroki(src: str, name: str) -> bytes:
    req = urllib.request.Request(
        KROKI_URL,
        data=src.encode("utf-8"),
        headers={"Content-Type": "text/plain; charset=utf-8", "User-Agent": "taptot-docs"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:500]
            raise SystemExit(f"Kroki lỗi khi xuất {name}: {exc.code} {body}") from exc
        except urllib.error.URLError:
            if attempt == 2:
                raise
            time.sleep(2)
    raise RuntimeError("unreachable")


if __name__ == "__main__":
    tables = parse()
    for key, text in build_erds(tables).items():
        (DIAGRAMS / f"{key}.mmd").write_text(text, encoding="utf-8")
    pngs = render_all(force="--force" in sys.argv)
    print(len(pngs), "sơ đồ")
