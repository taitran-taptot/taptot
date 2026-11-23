"""Broth bones and the two impossible yields."""

from app.services.cooking_post_service import _ingredient_rows
from app.services.cooking_recipe_fixes import apply_cooking_post_fixes, edible_yield_grams
from app.services.recipe_nutrition import nutrition_grams


class _Food:
    def __init__(self) -> None:
        self.name_vi = "Xương ống bò"
        self.image_url = None
        self.kcal_100g = 250
        self.protein_100g = 12
        self.carbs_100g = 0
        self.fat_100g = 22
        self.serving_grams = 100


def test_eaten_grams_overrides_pot_weight():
    assert nutrition_grams({"grams": 700, "eaten_grams": 0}) == 0
    assert nutrition_grams({"grams": 40}) == 40


def test_broth_bone_adds_no_calories_but_keeps_pot_grams():
    rows, lines = _ingredient_rows(
        [{"food_slug": "xuong-ong-bo", "grams": 700, "eaten_grams": 0, "amount_label": "700g xương"}],
        {"xuong-ong-bo": _Food()},
    )
    assert rows[0]["grams"] == 700
    assert rows[0]["calories"] == 0
    assert lines[0]["kcal"] == 0


def test_goi_cuon_and_banh_mi_yields_follow_eaten_grams():
    goi = {
        "slug": "goi-cuon-tom-thit",
        "content_md": "## Cách nấu\n1. Cuốn.\n",
        "yield_grams": 240,
        "servings": 4,
        "ingredients": [
            {"food_slug": "banh-trang", "grams": 80},
            {"food_slug": "tom-su-bien-nuoi", "grams": 160},
            {"food_slug": "nuoc-loc", "grams": 200},
            {"food_slug": "nuoc-tuong", "grams": 30},
        ],
    }
    fixed, changes = apply_cooking_post_fixes(goi)
    assert fixed["yield_grams"] == 270
    assert any(change.startswith("yield") for change in changes)
    assert edible_yield_grams(fixed["ingredients"]) == 270

    banh_mi = {
        "slug": "banh-mi-op-la-2-trung",
        "content_md": "## Cách nấu\n1. Ốp trứng.\n",
        "yield_grams": 800,
        "servings": 2,
        "ingredients": [
            {"food_slug": "banh-mi", "grams": 160},
            {"food_slug": "trung-ga-ca-qua-song", "grams": 240},
        ],
    }
    fixed_mi, _changes = apply_cooking_post_fixes(banh_mi)
    assert fixed_mi["yield_grams"] == 400


def test_broth_bone_fix_is_idempotent():
    post = {
        "slug": "pho-bo-chin-nac",
        "content_md": "## Cách nấu\n1. Ninh xương.\n",
        "yield_grams": 1300,
        "servings": 2,
        "ingredients": [{"food_slug": "xuong-ong-bo", "grams": 700, "note": "ninh"}],
    }
    once, changes = apply_cooking_post_fixes(post)
    assert changes
    assert once["ingredients"][0]["eaten_grams"] == 0
    assert "không cộng calo" in once["ingredients"][0]["note"]
    assert once["yield_grams"] == 1300
    twice, again = apply_cooking_post_fixes(once)
    assert again == []
    assert twice["ingredients"][0]["note"] == once["ingredients"][0]["note"]


def test_plain_recipe_is_not_rewritten():
    post = {
        "slug": "com-tam-suon-bi-cha-day-du",
        "content_md": "## Cách nấu\n1. Nướng sườn.\n",
        "yield_grams": 900,
        "servings": 1,
        "ingredients": [
            {"food_slug": "gao-te", "grams": 200},
            {"food_slug": "suon-lon-song", "grams": 400},
        ],
    }
    fixed, changes = apply_cooking_post_fixes(post)
    assert changes == []
    assert fixed["yield_grams"] == 900
    assert [(item["food_slug"], item["grams"]) for item in fixed["ingredients"]] == [
        ("gao-te", 200),
        ("suon-lon-song", 400),
    ]
