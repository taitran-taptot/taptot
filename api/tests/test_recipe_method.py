"""Cook steps that name a water volume must list nước lọc on the BOM."""

import json
from pathlib import Path

from app.services.recipe_method import method_liquid_gaps, with_stated_water

ROOT = Path(__file__).resolve().parents[2]


def test_plain_water_in_the_method_is_a_gap_until_it_is_on_the_bom():
    post = {
        "content_md": "## Cách nấu\n1. Cho gạo và 400ml nước lạnh vào nồi.\n",
        "ingredients": [{"food_slug": "gao-te", "grams": 320}],
    }
    assert method_liquid_gaps(post)
    fixed = with_stated_water(post)
    assert method_liquid_gaps(fixed) == []
    water = next(i for i in fixed["ingredients"] if i["food_slug"] == "nuoc-loc")
    assert water["grams"] == 400


def test_published_recipes_include_stated_plain_water():
    gaps: list[tuple[str, list[str]]] = []
    folder = ROOT / "seeds" / "cooking_posts"
    for path in sorted(folder.glob("*.json")):
        for post in json.loads(path.read_text(encoding="utf-8")):
            found = method_liquid_gaps(post)
            if found:
                gaps.append((str(post.get("slug")), found))
    assert gaps == []


def test_stated_oil_is_added_until_the_bom_has_some():
    from app.services.recipe_method import method_liquid_gaps, with_stated_oil

    post = {
        "content_md": "## Cách nấu\n1. Phi thơm với 15ml dầu.\n",
        "ingredients": [{"food_slug": "hanh-tim-kho", "grams": 20}],
    }
    assert method_liquid_gaps(post) == ["oil 15ml missing from BOM"]
    fixed = with_stated_oil(post)
    assert method_liquid_gaps(fixed) == []
    oil = next(i for i in fixed["ingredients"] if i["food_slug"] == "dau-an")
    assert oil["grams"] == 14.0
    post = {
        "content_md": (
            "## Cách nấu\n1. Thêm 30ml nước mắm.\n\n"
            "## Lỗi thường gặp\n- Khô: thêm 50ml nước.\n"
        ),
        "ingredients": [{"food_slug": "nuoc-mam", "grams": 30}],
    }
    assert method_liquid_gaps(post) == []


def test_steps_without_oil_or_leaf_on_the_table_are_warnings():
    from app.services.recipe_method import missing_method_ingredients

    assert missing_method_ingredients(
        {
            "content_md": "## Cách nấu\n1. Rưới mỡ hành.\n",
            "ingredients": [{"food_slug": "bot-gao", "grams": 160}],
        }
    ) == ["dầu hoặc mỡ trong bước nấu chưa có trên bảng"]
    assert missing_method_ingredients(
        {
            "content_md": "## Cách nấu\n1. Phi ớt với dầu.\n",
            "ingredients": [{"food_slug": "ot-hiem", "grams": 10}],
        }
    )
    assert missing_method_ingredients(
        {
            "content_md": "## Sơ chế\n1. Giã lá gai lấy nước.\n",
            "ingredients": [{"food_slug": "gao-nep", "grams": 300}],
        }
    ) == ["lá gai trong bước nấu chưa có trên bảng"]
    assert missing_method_ingredients(
        {
            "content_md": "## Cách nấu\n1. Phi gạo. Rắc hành phi.\n",
            "ingredients": [{"food_slug": "gao-te", "grams": 360}],
        }
    )
    assert missing_method_ingredients(
        {
            "content_md": "## Cách nấu\n1. Phi hành cho thơm.\n",
            "ingredients": [{"food_slug": "hanh-tim-kho", "grams": 20}],
        }
    ) == []
    assert missing_method_ingredients(
        {
            "content_md": "## Cách nấu\n1. Rưới mỡ hành.\n",
            "ingredients": [{"food_slug": "dau-an", "grams": 25}],
        }
    ) == []


def test_named_ingredients_must_appear_in_the_cook_steps():
    from app.services.recipe_method import ingredients_not_in_method

    post = {
        "content_md": "## Sơ chế\nRửa tôm.\n## Cách nấu\nCuốn với bánh tráng.\n## Lỗi thường gặp\nThêm muối.\n",
        "ingredients": [
            {"food_slug": "tom-su-bien-nuoi", "name_vi": "Tôm sú biển", "grams": 160},
            {"food_slug": "muoi", "name_vi": "Muối", "grams": 4},
            {"food_slug": "xuong-ong-bo", "name_vi": "Xương ống bò", "grams": 700, "eaten_grams": 0},
            {"food_slug": "bun-tuoi", "name_vi": "Bún tươi", "grams": 120},
        ],
    }
    assert ingredients_not_in_method(post) == ["Bún tươi"]


def test_step_amounts_cannot_exceed_the_table():
    from app.services.recipe_method import quantity_overages

    over = {
        "content_md": "## Cách nấu\n1. Phi 20g dầu. Nêm 15ml nước mắm.\n",
        "ingredients": [
            {"food_slug": "dau-an", "grams": 10},
            {"food_slug": "nuoc-mam", "grams": 10},
        ],
    }
    found = quantity_overages(over)
    assert any(line.startswith("dầu") for line in found)
    assert any(line.startswith("nước mắm") for line in found)
    ratio_only = {
        "content_md": "## Cách nấu\n1. Pha nước mắm đường theo tỷ lệ.\n",
        "ingredients": [
            {"food_slug": "nuoc-mam", "grams": 30},
            {"food_slug": "duong-cat", "grams": 18},
        ],
    }
    assert quantity_overages(ratio_only) == []


def test_estimate_labels_do_not_invent_grams():
    from app.services.recipe_method import estimate_annotations

    labeled = estimate_annotations(
        {
            "slug": "goi-cuon-tom-thit",
            "content_md": "## Cách nấu\n1. Cuốn.\n",
            "ingredients": [{"food_slug": "banh-trang", "grams": 80}],
        }
    )
    assert labeled["yield_is_ingredient_sum"] is True
    assert "chưa phải đĩa đã cân" in labeled["yield_note_extra"]
    assert labeled["nutrition_extra"] == ""
    fat = estimate_annotations(
        {
            "slug": "banh-uot-long-ga-trung-non",
            "content_md": "## Cách nấu\n1. Rưới mỡ hành.\n",
            "ingredients": [{"food_slug": "bot-gao", "grams": 160}],
        }
    )
    assert "không ghi số" in fat["nutrition_extra"]
    assert fat["yield_is_ingredient_sum"] is False

