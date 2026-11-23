"""Corrections for published cooking posts.

Broth bones stay on the recipe as pot weight, but eaten_grams is 0 so they
do not add calories. Two yields that cannot match the ingredient list are
reset to the sum of what is eaten, excluding plain water.
"""

from __future__ import annotations

from typing import Any

from app.services.recipe_method import with_stated_oil, with_stated_water
from app.services.recipe_nutrition import nutrition_grams

BONE_NOTE = (
    "Xương bỏ đi, không cộng calo. "
    "Mỡ và tủy tan vào nước dùng chưa được ước lượng."
)
YIELD_FROM_EATEN_SLUGS = frozenset({"goi-cuon-tom-thit", "banh-mi-op-la-2-trung"})
WATER_SLUG = "nuoc-loc"


def is_broth_bone(slug: str) -> bool:
    return str(slug or "").startswith("xuong-ong")


def edible_yield_grams(ingredients: list[dict[str, Any]]) -> float:
    """Sum of grams that are eaten. Plain cooking water is not part of the plate."""
    total = 0.0
    for item in ingredients:
        if not isinstance(item, dict):
            continue
        if str(item.get("food_slug") or "") == WATER_SLUG:
            continue
        grams = nutrition_grams(item)
        if grams and grams > 0:
            total += grams
    return round(total, 1)


def _with_bone_note(note: str | None) -> str:
    text = str(note or "").strip()
    if "không cộng calo" in text:
        return text
    base = text.rstrip(".").strip()
    return f"{base}. {BONE_NOTE}" if base else BONE_NOTE


def apply_cooking_post_fixes(post: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return a copy and a list of change labels. Unchanged posts return the same shape."""
    changes: list[str] = []
    ingredients: list[dict[str, Any]] = []
    for raw in post.get("ingredients") or []:
        if not isinstance(raw, dict):
            continue
        item = dict(raw)
        slug = str(item.get("food_slug") or "")
        if is_broth_bone(slug):
            if item.get("eaten_grams") != 0:
                item["eaten_grams"] = 0
                changes.append(f"bone {slug}")
            note = _with_bone_note(item.get("note"))
            if note != str(item.get("note") or "").strip():
                item["note"] = note
                if f"bone {slug}" not in changes:
                    changes.append(f"bone note {slug}")
        ingredients.append(item)

    updated = dict(post)
    updated["ingredients"] = ingredients
    watered = with_stated_water(updated)
    if len(watered.get("ingredients") or []) != len(ingredients):
        changes.append("added nước lọc")
        updated = watered
    oiled = with_stated_oil(updated)
    if len(oiled.get("ingredients") or []) != len(updated.get("ingredients") or []):
        changes.append("added dầu ăn")
        updated = oiled

    slug = str(updated.get("slug") or "")
    if slug in YIELD_FROM_EATEN_SLUGS:
        new_yield = edible_yield_grams(updated.get("ingredients") or [])
        old = updated.get("yield_grams")
        try:
            old_f = float(old) if old is not None else None
        except (TypeError, ValueError):
            old_f = None
        if new_yield > 0 and old_f != new_yield:
            updated["yield_grams"] = new_yield
            changes.append(f"yield {old_f} -> {new_yield}")
    return updated, changes
