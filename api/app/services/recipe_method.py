"""Check that measured liquids in the cook steps also sit on the ingredient BOM.

Only ## Sơ chế and ## Cách nấu count. Troubleshooting tips (thêm 50ml nếu khô)
are not part of the batch.
"""

from __future__ import annotations

import re
from typing import Any

WATER_SLUG = "nuoc-loc"
OIL_SLUGS = frozenset({"dau-an", "dau-oliu", "dau-me"})

_SECTION = re.compile(
    r"^##\s*(Sơ chế|Cách nấu)\s*$([\s\S]*?)(?=^##\s|\Z)",
    re.M,
)
# Plain water, not fish sauce / coconut water / broth.
_WATER_ML = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*ml\s+nước(?!\s*(?:mắm|tương|dừa|màu|dùng|hàng|cốt|lá|chan|lèo|chấm))",
    re.I,
)
_OIL_ML = re.compile(r"(\d+(?:[.,]\d+)?)\s*ml\s+dầu", re.I)


def method_text(content_md: str) -> str:
    parts = [match.group(2) for match in _SECTION.finditer(content_md or "")]
    return "\n".join(parts)


def _sum_ml(pattern: re.Pattern[str], text: str) -> float:
    total = 0.0
    for match in pattern.finditer(text):
        total += float(match.group(1).replace(",", "."))
    return total


def _grams_of(post: dict, slugs: set[str] | frozenset[str]) -> float:
    total = 0.0
    for ing in post.get("ingredients") or []:
        if not isinstance(ing, dict):
            continue
        if str(ing.get("food_slug") or "") in slugs:
            total += float(ing.get("grams") or 0)
    return total


def method_liquid_gaps(post: dict) -> list[str]:
    """Return human-readable gaps when a stated ml amount is missing from the BOM."""
    text = method_text(str(post.get("content_md") or ""))
    gaps: list[str] = []
    water_ml = _sum_ml(_WATER_ML, text)
    if water_ml > 0:
        grams = _grams_of(post, {WATER_SLUG})
        if grams <= 0:
            gaps.append(f"plain water {water_ml:g}ml missing from BOM")
        elif abs(grams - water_ml) > max(5.0, water_ml * 0.15):
            gaps.append(f"plain water BOM {grams:g}g vs method {water_ml:g}ml")
    oil_ml = _sum_ml(_OIL_ML, text)
    if oil_ml > 0 and _grams_of(post, OIL_SLUGS) <= 0:
        gaps.append(f"oil {oil_ml:g}ml missing from BOM")
    return gaps


OIL_DENSITY_G_PER_ML = 14.0 / 15.0
DEFAULT_OIL_SLUG = "dau-an"


def water_ingredient(ml: float) -> dict[str, Any]:
    grams = round(ml, 1)
    label_g = int(grams) if grams == int(grams) else grams
    ml_label = int(ml) if ml == int(ml) else ml
    return {
        "food_slug": WATER_SLUG,
        "grams": grams,
        "amount_label": f"{ml_label}ml nước lọc (≈{label_g}g)",
        "note": "Nước nấu, 0 kcal. Khối này nằm trong thành phẩm hoặc bốc hơi.",
    }


def with_stated_water(post: dict) -> dict:
    """Add nước lọc when the method states plain-water millilitres and the BOM does not."""
    text = method_text(str(post.get("content_md") or ""))
    water_ml = _sum_ml(_WATER_ML, text)
    if water_ml <= 0 or _grams_of(post, {WATER_SLUG}) > 0:
        return post
    ingredients = [dict(ing) for ing in (post.get("ingredients") or []) if isinstance(ing, dict)]
    ingredients.append(water_ingredient(water_ml))
    updated = dict(post)
    updated["ingredients"] = ingredients
    return updated


def oil_ingredient(ml: float) -> dict[str, Any]:
    grams = round(float(ml) * OIL_DENSITY_G_PER_ML, 1)
    label_g = int(grams) if grams == int(grams) else grams
    ml_label = int(ml) if ml == int(ml) else ml
    return {
        "food_slug": DEFAULT_OIL_SLUG,
        "grams": grams,
        "amount_label": f"{ml_label}ml dầu ăn (≈{label_g}g)",
        "note": "Dầu ghi trong bước nấu, trước đó chưa có trên bảng.",
    }


def with_stated_oil(post: dict) -> dict:
    """Add dầu ăn when the method states oil millilitres and the BOM has none."""
    text = method_text(str(post.get("content_md") or ""))
    oil_ml = _sum_ml(_OIL_ML, text)
    if oil_ml <= 0 or _grams_of(post, OIL_SLUGS) > 0:
        return post
    ingredients = [dict(ing) for ing in (post.get("ingredients") or []) if isinstance(ing, dict)]
    ingredients.append(oil_ingredient(oil_ml))
    updated = dict(post)
    updated["ingredients"] = ingredients
    return updated


# Slugs the cook does not have to name again in the method.
_OPTIONAL_MENTION_SLUGS = frozenset({"muoi", "tieu-den", "nuoc-loc"})
_NAME_STOPWORDS = frozenset({
    "sống",
    "tươi",
    "khô",
    "trắng",
    "không",
    "thông",
    "thường",
    "nuôi",
    "biển",
    "rang",
    "cả",
    "quả",
})
_LEAF = re.compile(r"lá\s*gai", re.I)
_FAT_WORD = re.compile(r"mỡ\s*hành|(?<![\w])dầu(?!\s*(?:phộng|phong))", re.I)
_FRY_STEP = re.compile(r"hành\s*phi|phi\s+gạo", re.I)
_AMOUNT = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(g|ml)\s+(dầu|đường|nước\s*mắm)",
    re.I,
)
_AMOUNT_DENSITY = {
    "dầu": OIL_DENSITY_G_PER_ML,
    "đường": 1.0,
    "nước mắm": 1.2,
}
_AMOUNT_SLUGS = {
    "dầu": OIL_SLUGS,
    "đường": None,
    "nước mắm": frozenset({"nuoc-mam"}),
}
RAW_SUM_YIELD_SLUGS = frozenset({"goi-cuon-tom-thit", "banh-mi-op-la-2-trung"})
RAW_SUM_YIELD_NOTE = "Khối lượng này là tổng nguyên liệu được ăn, chưa phải đĩa đã cân."
UNMEASURED_FAT_NOTE = (
    "Calo cả mẻ chưa gồm phần dầu, mỡ hoặc lá gai mà bước nấu không ghi số."
)


def _ingredient_slugs(post: dict) -> set[str]:
    slugs: set[str] = set()
    for ing in post.get("ingredients") or []:
        if isinstance(ing, dict) and ing.get("food_slug"):
            slugs.add(str(ing["food_slug"]))
    return slugs


def _has_oil(post: dict) -> bool:
    return _grams_of(post, OIL_SLUGS) > 0


def _has_leaf(post: dict) -> bool:
    return any("la-gai" in slug or slug.endswith("-la-gai") for slug in _ingredient_slugs(post))


def missing_method_ingredients(post: dict) -> list[str]:
    """Steps name a fat or leaf the ingredient table does not list."""
    text = method_text(str(post.get("content_md") or ""))
    gaps: list[str] = []
    if _LEAF.search(text) and not _has_leaf(post):
        gaps.append("lá gai trong bước nấu chưa có trên bảng")
    if (_FAT_WORD.search(text) or _FRY_STEP.search(text)) and not _has_oil(post):
        gaps.append("dầu hoặc mỡ trong bước nấu chưa có trên bảng")
    return gaps


def _keywords(name: str) -> list[str]:
    cleaned = re.sub(r"\([^)]*\)", " ", name)
    keys: list[str] = []
    for part in re.split(r"[/,]", cleaned):
        words = [w for w in part.split() if w.casefold() not in _NAME_STOPWORDS]
        if not words:
            continue
        phrase = " ".join(words)
        if len(phrase) >= 3:
            keys.append(phrase)
        if len(words[0]) >= 3:
            keys.append(words[0])
    return keys


def _ingredient_name(ing: dict) -> str:
    name = str(ing.get("name_vi") or "").strip()
    if name:
        return name
    return str(ing.get("food_slug") or "").replace("-", " ")


def ingredients_not_in_method(post: dict) -> list[str]:
    """Ingredient lines whose name never appears in Sơ chế or Cách nấu."""
    text = method_text(str(post.get("content_md") or ""))
    folded = text.casefold()
    missing: list[str] = []
    for ing in post.get("ingredients") or []:
        if not isinstance(ing, dict):
            continue
        slug = str(ing.get("food_slug") or "")
        grams = float(ing.get("grams") or 0)
        if grams <= 0 or slug in _OPTIONAL_MENTION_SLUGS or slug.startswith("xuong-ong"):
            continue
        if ing.get("eaten_grams") == 0:
            continue
        if slug in OIL_SLUGS and (_FAT_WORD.search(text) or _FRY_STEP.search(text)):
            continue
        name = _ingredient_name(ing)
        keys = _keywords(name)
        if keys and any(key.casefold() in folded for key in keys):
            continue
        missing.append(name or slug)
    return missing


def _canonical_amount(kind: str) -> str:
    folded = re.sub(r"\s+", " ", kind.casefold())
    if "mắm" in folded:
        return "nước mắm"
    if "đường" in folded:
        return "đường"
    return "dầu"


def quantity_overages(post: dict) -> list[str]:
    """Step amounts of oil, sugar, or fish sauce that exceed the ingredient table."""
    text = method_text(str(post.get("content_md") or ""))
    totals = {"dầu": 0.0, "đường": 0.0, "nước mắm": 0.0}
    for match in _AMOUNT.finditer(text):
        qty = float(match.group(1).replace(",", "."))
        unit = match.group(2).casefold()
        kind = _canonical_amount(match.group(3))
        density = _AMOUNT_DENSITY[kind]
        totals[kind] += qty if unit == "g" else qty * density
    gaps: list[str] = []
    for kind, step_g in totals.items():
        if step_g <= 0:
            continue
        slugs = _AMOUNT_SLUGS[kind]
        if slugs is None:
            bom = sum(
                float(ing.get("grams") or 0)
                for ing in (post.get("ingredients") or [])
                if isinstance(ing, dict) and str(ing.get("food_slug") or "").startswith("duong")
            )
        else:
            bom = _grams_of(post, slugs)
        if bom <= 0 or step_g - bom > 5 or step_g > bom * 1.15:
            gaps.append(f"{kind} trong bước nấu {step_g:g}g vượt bảng {bom:g}g")
    return gaps


def estimate_annotations(post: dict) -> dict[str, Any]:
    """Labels shown with the nutrition panel. Does not change stored numbers."""
    notes: list[str] = []
    if missing_method_ingredients(post):
        notes.append(UNMEASURED_FAT_NOTE)
    slug = str(post.get("slug") or "")
    raw_sum = slug in RAW_SUM_YIELD_SLUGS
    return {
        "nutrition_extra": " ".join(notes),
        "yield_note_extra": RAW_SUM_YIELD_NOTE if raw_sum else "",
        "yield_is_ingredient_sum": raw_sum,
    }
