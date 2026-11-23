"""Export active public food catalog to Excel (api/exports/)."""

from __future__ import annotations

import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.entities import Food, FoodCategory, FoodPortion
from app.services.food_energy import SKIP_ENERGY_SLUGS, classic_atwater_kcal, relative_error

HEADER = [
    "id",
    "slug",
    "name_vi",
    "category_slug",
    "category_name_vi",
    "food_kind",
    "prep_state",
    "status",
    "is_common",
    "serving_size",
    "serving_grams",
    "calories",
    "protein_g",
    "carbs_g",
    "fat_g",
    "kcal_100g",
    "protein_100g",
    "carbs_100g",
    "fat_100g",
    "tags",
    "macro_roles",
    "meal_slots",
    "portions",
    "source_ref",
    "confidence",
    "ai_eligible",
    "ai_priority",
    "default_for_ai",
    "is_complete_meal",
    "region_slug",
    "image_url",
    "created_at",
]

HEADER_FILL = PatternFill("FF1F4E3D", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFFFF")
CHECK_HEADER = [
    "id",
    "slug",
    "ten",
    "nhom",
    "loai",
    "che_bien",
    "khau_phan",
    "gram_khau_phan",
    "kcal_100g",
    "dam_100g",
    "tinh_bot_100g",
    "beo_100g",
    "kcal_atwater_100g",
    "lech_kcal_atwater",
    "lech_atwater_pct",
    "kcal_tu_dam",
    "kcal_tu_tinh_bot",
    "kcal_tu_beo",
    "ty_le_dam_pct",
    "ty_le_tinh_bot_pct",
    "ty_le_beo_pct",
    "tong_dam_bot_beo_g",
    "kcal_khau_phan",
    "kcal_khau_phan_tinh",
    "lech_kcal_khau_phan",
    "dam_khau_phan",
    "dam_khau_phan_tinh",
    "tinh_bot_khau_phan",
    "tinh_bot_khau_phan_tinh",
    "beo_khau_phan",
    "beo_khau_phan_tinh",
    "nguon",
    "do_tin_cay",
    "co_lech",
]


def _csv_list(value: Any) -> str:
    if not value:
        return ""
    if isinstance(value, list):
        return ", ".join(str(v) for v in value if v is not None and str(v).strip())
    return str(value)


def _format_portions(portions: list[FoodPortion]) -> str:
    if not portions:
        return ""
    parts: list[str] = []
    for p in sorted(portions, key=lambda x: (x.sort_order, x.id)):
        flag = "*" if p.is_default else ""
        parts.append(f"{p.label_vi}={p.grams:g}g{flag}")
    return "; ".join(parts)


def _write_header(ws) -> None:
    ws.append(HEADER)
    for col, _ in enumerate(HEADER, start=1):
        cell = ws.cell(1, col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    ws.freeze_panes = "A2"


def _set_widths(ws) -> None:
    for col, title in enumerate(HEADER, start=1):
        letter = get_column_letter(col)
        if title in {"portions", "tags"}:
            width = 40
        elif title in {"name_vi", "name_en", "slug", "image_url", "source_ref"}:
            width = 28
        elif title in {"category_name_vi", "category_slug"}:
            width = 22
        else:
            width = max(12, min(18, len(title) + 2))
        ws.column_dimensions[letter].width = width


def _row_for(
    food: Food,
    category: FoodCategory | None,
    portions: list[FoodPortion],
) -> list[Any]:
    created = food.created_at
    created_s = ""
    if created is not None:
        created_s = (
            created.isoformat(timespec="seconds")
            if hasattr(created, "isoformat")
            else str(created)
        )
    return [
        food.id,
        food.slug,
        food.name_vi,
        category.slug if category else "",
        category.name_vi if category else "",
        food.food_kind,
        food.prep_state or "",
        food.status,
        bool(food.is_common),
        food.serving_size,
        food.serving_grams,
        food.calories,
        food.protein_g,
        food.carbs_g,
        food.fat_g,
        food.kcal_100g,
        food.protein_100g,
        food.carbs_100g,
        food.fat_100g,
        _csv_list(food.tags),
        _csv_list(food.macro_roles),
        _csv_list(food.meal_slots),
        _format_portions(portions),
        food.source_ref or "",
        food.confidence or "",
        bool(food.ai_eligible),
        food.ai_priority,
        bool(food.default_for_ai),
        food.is_complete_meal if food.is_complete_meal is not None else "",
        food.region_slug or "",
        food.image_url or "",
        created_s,
    ]


def _write_foods_sheet(
    ws,
    foods: list[Food],
    categories: dict[int, FoodCategory],
    portions_by_food: dict[int, list[FoodPortion]],
) -> None:
    _write_header(ws)
    for food in foods:
        ws.append(
            _row_for(
                food,
                categories.get(food.category_id) if food.category_id else None,
                portions_by_food.get(food.id, []),
            )
        )
    _set_widths(ws)


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _round(value: float | None, digits: int = 2) -> float | None:
    if value is None:
        return None
    return round(value, digits)


def _check_row(food: Food, category: FoodCategory | None) -> tuple[list[Any], list[str]]:
    protein = _num(food.protein_100g) or 0.0
    carbs = _num(food.carbs_100g) or 0.0
    fat = _num(food.fat_100g) or 0.0
    kcal = _num(food.kcal_100g)
    grams = _num(food.serving_grams) or 0.0
    atwater = classic_atwater_kcal(protein, carbs, fat)
    flags: list[str] = []
    if kcal is None:
        flags.append("thieu_kcal_100g")
        diff = None
        diff_pct = None
    else:
        diff = kcal - atwater
        diff_pct = relative_error(kcal, atwater) * 100.0
        if food.slug not in SKIP_ENERGY_SLUGS and kcal > 5 and diff_pct > 5:
            flags.append("lech_atwater")
        elif food.slug in SKIP_ENERGY_SLUGS:
            flags.append("giu_kcal_nguon")

    scale = grams / 100.0 if grams else None
    kcal_serving = _num(food.calories)
    protein_serving = _num(food.protein_g)
    carbs_serving = _num(food.carbs_g)
    fat_serving = _num(food.fat_g)
    kcal_from_100 = kcal * scale if kcal is not None and scale is not None else None
    protein_from_100 = protein * scale if scale is not None else None
    carbs_from_100 = carbs * scale if scale is not None else None
    fat_from_100 = fat * scale if scale is not None else None

    def _drift(actual: float | None, expected: float | None, name: str, floor: float) -> float | None:
        if actual is None or expected is None:
            return None
        gap = actual - expected
        if abs(gap) > max(floor, 0.02 * abs(expected)):
            flags.append(name)
        return gap

    kcal_gap = _drift(kcal_serving, kcal_from_100, "lech_khau_phan_kcal", 1.0)
    _drift(protein_serving, protein_from_100, "lech_khau_phan_dam", 0.6)
    _drift(carbs_serving, carbs_from_100, "lech_khau_phan_tinh_bot", 0.6)
    _drift(fat_serving, fat_from_100, "lech_khau_phan_beo", 0.6)

    macro_sum = protein + carbs + fat
    if macro_sum > 100:
        flags.append("macro_vuot_100g")
    if not (food.source_ref or "").strip():
        flags.append("thieu_nguon")

    energy = atwater if atwater > 0 else None
    return [
        food.id,
        food.slug,
        food.name_vi,
        category.name_vi if category else "",
        food.food_kind,
        food.prep_state or "",
        food.serving_size,
        food.serving_grams,
        food.kcal_100g,
        food.protein_100g,
        food.carbs_100g,
        food.fat_100g,
        _round(atwater),
        _round(diff),
        _round(diff_pct),
        _round(4 * protein),
        _round(4 * carbs),
        _round(9 * fat),
        _round(4 * protein / energy * 100) if energy else None,
        _round(4 * carbs / energy * 100) if energy else None,
        _round(9 * fat / energy * 100) if energy else None,
        _round(macro_sum),
        food.calories,
        _round(kcal_from_100),
        _round(kcal_gap),
        food.protein_g,
        _round(protein_from_100),
        food.carbs_g,
        _round(carbs_from_100),
        food.fat_g,
        _round(fat_from_100),
        food.source_ref or "",
        food.confidence or "",
        ", ".join(flags),
    ], flags


def _write_check_sheet(
    ws,
    foods: list[Food],
    categories: dict[int, FoodCategory],
) -> dict[str, int]:
    ws.append(CHECK_HEADER)
    for col, _ in enumerate(CHECK_HEADER, start=1):
        cell = ws.cell(1, col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    ws.freeze_panes = "A2"
    counts: dict[str, int] = {}
    for food in foods:
        row, flags = _check_row(food, categories.get(food.category_id) if food.category_id else None)
        ws.append(row)
        for flag in flags:
            counts[flag] = counts.get(flag, 0) + 1
    for col, title in enumerate(CHECK_HEADER, start=1):
        letter = get_column_letter(col)
        ws.column_dimensions[letter].width = 32 if title in {"ten", "nguon", "co_lech"} else 18
    return counts


def _write_note_sheet(ws, total: int, counts: dict[str, int]) -> None:
    lines = [
        "File này xuất thực phẩm public đang active trong kho TAPTOT.",
        "Calo Atwater trên 100 g = đạm×4 + tinh bột×4 + béo×9. Tinh bột là carbohydrate tổng, không trừ chất xơ.",
        "Khẩu phần tính = số trên 100 g × gram khẩu phần / 100.",
        "lech_atwater_pct là độ lệch tương đối giữa kcal ghi và kcal Atwater.",
        "Cột co_lech chỉ là kiểm tra nội bộ, không phải kết luận sai so với USDA hay Viện Dinh dưỡng.",
        f"Số món: {total}.",
    ]
    for flag, count in sorted(counts.items()):
        lines.append(f"{flag}: {count}")
    for line in lines:
        ws.append([line])
    ws.column_dimensions["A"].width = 110


def export_foods(db: Session, out: Path) -> int:
    foods = (
        db.query(Food)
        .filter(Food.owner_user_id.is_(None), Food.status == "active")
        .all()
    )
    foods = sorted(
        foods,
        key=lambda f: (
            f.category_id is None,
            f.category_id or 0,
            (f.name_vi or "").lower(),
            f.id,
        ),
    )

    cat_ids = {f.category_id for f in foods if f.category_id is not None}
    categories = (
        {
            c.id: c
            for c in db.query(FoodCategory).filter(FoodCategory.id.in_(cat_ids)).all()
        }
        if cat_ids
        else {}
    )

    food_ids = [f.id for f in foods]
    portions_by_food: dict[int, list[FoodPortion]] = defaultdict(list)
    if food_ids:
        for p in (
            db.query(FoodPortion)
            .filter(FoodPortion.food_id.in_(food_ids))
            .order_by(FoodPortion.sort_order, FoodPortion.id)
            .all()
        ):
            portions_by_food[p.food_id].append(p)

    ingredients = [f for f in foods if (f.food_kind or "ingredient") != "dish"]
    dishes = [f for f in foods if (f.food_kind or "") == "dish"]

    wb = Workbook()
    ws_all = wb.active
    assert ws_all is not None
    ws_all.title = "Tat_ca"
    _write_foods_sheet(ws_all, foods, categories, portions_by_food)

    ws_ing = wb.create_sheet("Nguyen_lieu")
    _write_foods_sheet(ws_ing, ingredients, categories, portions_by_food)

    ws_dish = wb.create_sheet("Mon_truyen_thong_gia_dinh")
    _write_foods_sheet(ws_dish, dishes, categories, portions_by_food)

    ws_check = wb.create_sheet("Kiem_tra_macro", 0)
    counts = _write_check_sheet(ws_check, foods, categories)
    ws_note = wb.create_sheet("Ghi_chu", 1)
    _write_note_sheet(ws_note, len(foods), counts)

    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"  ingredients={len(ingredients)} dishes={len(dishes)}")
    return len(foods)


def main() -> Path:
    out_dir = Path(__file__).resolve().parents[1] / "exports"
    out = out_dir / f"foods_catalog_active_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    db = SessionLocal()
    try:
        n = export_foods(db, out)
        print(f"Exported {n} active public foods")
        print("Sheet Kiem_tra_macro has Atwater and serving calculations")
        return out
    finally:
        db.close()


if __name__ == "__main__":
    path = main()
    print(path)
