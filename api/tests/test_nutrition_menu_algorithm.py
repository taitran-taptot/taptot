"""Locked calorie, macro, and portion-cap behavior for FEATURE-NUTRITION-MENU."""

import app.services.workout_generation.meal_engine as meal_engine
from app.schemas.plans import PlanDayIn
from app.services.workout_generation.meal_engine import (
    FoodView,
    PickedItem,
    _plate_reason_codes,
    _totals,
    fit_meals_to_target,
    generate_meals_with_blocks,
)
from app.services.workout_generation.nutrition_targets import (
    build_nutrition_blocks,
    build_weekly_calorie_schedule,
    estimate_targets,
    exercise_kcal_per_day,
)


def _food(**kwargs) -> FoodView:
    base = dict(
        id=1,
        name_vi="Món",
        food_kind="ingredient",
        prep_state=None,
        is_complete_meal=False,
        roles=frozenset({"protein"}),
        slots=frozenset({"breakfast", "lunch", "dinner"}),
        calories=100,
        protein_g=10,
        carbs_g=0,
        fat_g=1,
        serving_size="100g",
        is_common=True,
        ai_priority=1,
        default_for_ai=True,
        raw=False,
        serving_grams=100,
        slug="mon",
    )
    base.update(kwargs)
    return FoodView(**base)


def test_net_met_for_heavy_lifter_is_171():
    assert exercise_kcal_per_day(80, 6, 60) == 171


def test_gain_muscle_uses_percent_not_flat_300():
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "very_active",
            "goal": "gain_muscle",
            "sessions_per_week": 6,
            "session_minutes": 60,
        }
    )
    assert targets is not None
    assert targets.target_calories - targets.tdee == 220
    assert targets.target_calories - targets.tdee <= 500
    assert targets.protein_g == round(80 * 2.0, 1)
    energy = targets.protein_g * 4 + targets.carbs_g * 4 + targets.fat_g * 9
    assert abs(energy - targets.target_calories) <= 5


def test_obese_cut_fat_cap_wins_over_per_kg_floor():
    targets = estimate_targets(
        {
            "gender": "female",
            "weight_kg": 95,
            "height_cm": 158,
            "age": 35,
            "activity": "sedentary",
            "goal": "lose_weight",
            "kg_per_week": 1.0,
        }
    )
    assert targets is not None
    assert targets.target_calories == targets.bmr or targets.target_calories <= targets.tdee
    assert targets.fat_g * 9 <= targets.target_calories * 0.30 + 1


def test_gain_muscle_phase_weight_moves():
    payload = {
        "gender": "male",
        "weight_kg": 80,
        "height_cm": 175,
        "age": 30,
        "activity": "moderate",
        "goal": "gain_muscle",
    }
    blocks = build_nutrition_blocks(
        payload,
        goal="gain_muscle",
        duration_weeks=4,
        split_roles=["upper", "lower"],
    )
    assert len(blocks) == 2
    assert blocks[1].projected_weight_kg > blocks[0].projected_weight_kg


def test_carb_cycle_keeps_fat_inside_bounds():
    base = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "moderate",
            "goal": "lose_weight",
            "kg_per_week": 0.5,
        }
    )
    assert base is not None
    sched = build_weekly_calorie_schedule(
        goal="lose_weight",
        avg_target=base.target_calories,
        split_roles=["upper", "lower"],
        gender="male",
        weight_kg=80,
        bmr=float(base.bmr),
        base=base,
        carb_cycle=True,
    )
    for row in (*sched.training,):
        fat = row.targets.fat_g
        assert fat * 9 <= row.targets.target_calories * 0.30 + 1
        assert fat + 0.2 >= min(0.6 * 80, 0.30 * row.targets.target_calories / 9)
    week = sum(d.targets.target_calories for d in sched.training)
    week += sched.rest_days_per_week * sched.rest.target_calories
    assert abs(week - 7 * sched.avg_target) <= 7


def test_refeed_week_still_sums():
    base = estimate_targets(
        {
            "gender": "female",
            "weight_kg": 70,
            "height_cm": 165,
            "age": 30,
            "activity": "moderate",
            "goal": "lose_weight",
            "kg_per_week": 0.4,
        }
    )
    assert base is not None
    sched = build_weekly_calorie_schedule(
        goal="lose_weight",
        avg_target=base.target_calories,
        split_roles=["upper", "lower"],
        gender="female",
        weight_kg=70,
        bmr=float(base.bmr),
        base=base,
        refeed=True,
    )
    week = sum(d.targets.target_calories for d in sched.training)
    week += sched.rest_days_per_week * sched.rest.target_calories
    assert abs(week - 7 * sched.avg_target) <= 7
    assert sched.training[0].targets.fat_g * 9 <= sched.training[0].targets.target_calories * 0.30 + 1


def test_selected_plate_stays_inside_gram_caps_and_reports_shortfall():
    chicken = _food(id=1, name_vi="Ức gà", calories=165, protein_g=31, fat_g=3.6, carbs_g=0)
    rice = _food(
        id=2,
        name_vi="Cơm",
        roles=frozenset({"carb"}),
        calories=130,
        protein_g=2.7,
        carbs_g=28,
        fat_g=0.3,
    )
    veg = _food(
        id=3,
        name_vi="Rau",
        roles=frozenset({"produce"}),
        calories=30,
        protein_g=2,
        carbs_g=4,
        fat_g=0.2,
    )
    oil = _food(
        id=4,
        name_vi="Dầu oliu",
        slug="dau-oliu",
        roles=frozenset({"fat"}),
        calories=884,
        protein_g=0,
        carbs_g=0,
        fat_g=100,
        serving_grams=100,
    )
    items = []
    for slot in ("breakfast", "lunch", "dinner"):
        items.append(PickedItem(chicken, slot, 1, "protein", ""))
        items.append(PickedItem(rice, slot, 1, "carb", ""))
        items.append(PickedItem(veg, slot, 1, "produce", ""))
    items.append(PickedItem(oil, "lunch", 0.1, "fat", ""))
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "very_active",
            "goal": "gain_muscle",
            "sessions_per_week": 6,
            "session_minutes": 60,
        }
    )
    assert targets is not None
    fitted, warning = fit_meals_to_target(
        items, targets, pool=[chicken, rice, veg, oil], weight_kg=80
    )
    for item in fitted:
        grams = item.servings * (item.food.serving_grams or 100)
        if item.food.id == 1:
            assert 80 <= grams <= 200
        if item.food.id == 2:
            assert grams <= 400
        if item.food.id == 4:
            assert grams <= 20.1
    assert warning is not None and "không đủ calo mục tiêu" in warning and "PORTION_CAP_BLOCKS_KCAL" not in warning
    assert _totals(fitted)["calories"] > 0
    codes = _plate_reason_codes(fitted, _totals(fitted), targets, [chicken, rice, veg, oil])
    assert "PORTION_CAP_BLOCKS_KCAL" in codes


def test_phase_starts_at_current_weight_and_floor_does_not_shrink_a_cut():
    payload = {
        "gender": "female",
        "weight_kg": 40,
        "height_cm": 150,
        "age": 50,
        "activity": "sedentary",
        "goal": "lose_weight",
    }
    blocks = build_nutrition_blocks(
        payload,
        goal="lose_weight",
        duration_weeks=4,
        split_roles=["strength"] * 7,
        block_size=2,
    )
    assert blocks[0].projected_weight_kg == 40
    assert blocks[0].targets.target_calories >= blocks[0].targets.tdee
    assert blocks[1].projected_weight_kg >= blocks[0].projected_weight_kg


def test_lean_pool_reports_missing_fat():
    chicken = _food(id=1, name_vi="Ức gà", roles=frozenset({"protein"}), calories=165, protein_g=31, fat_g=3.6)
    rice = _food(id=2, name_vi="Cơm", roles=frozenset({"carb"}), calories=130, protein_g=2.7, carbs_g=28, fat_g=0.3)
    veg = _food(id=3, name_vi="Rau", roles=frozenset({"produce"}), calories=25, protein_g=1.5, carbs_g=4, fat_g=0.2)
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 70,
            "height_cm": 170,
            "age": 30,
            "activity": "moderate",
            "goal": "maintain",
        }
    )
    assert targets is not None
    items = [
        PickedItem(chicken, "lunch", 1, "protein", ""),
        PickedItem(rice, "lunch", 1, "carb", ""),
        PickedItem(veg, "lunch", 1, "produce", ""),
    ]
    _fitted, warning = fit_meals_to_target(items, targets, pool=[chicken, rice, veg], weight_kg=70)
    assert warning is not None and "không có nguồn chất béo" in warning and "POOL_MISSING_FAT" not in warning


def test_oil_can_land_on_ten_grams():
    from app.services.workout_generation.meal_engine import _round_servings, _serving_bounds

    oil = _food(
        id=4,
        name_vi="Dầu",
        slug="dau-oliu",
        roles=frozenset({"fat"}),
        calories=884,
        protein_g=0,
        carbs_g=0,
        fat_g=100,
    )
    item = PickedItem(oil, "lunch", 0.1, "fat", "")
    lo, hi = _serving_bounds(item)
    servings = _round_servings(0.10, lo=lo, hi=hi, item=item)
    assert abs(servings * 100 - 10) < 0.1


def _atwater(**kwargs) -> FoodView:
    protein = float(kwargs.get("protein_g") or 0)
    carbs = float(kwargs.get("carbs_g") or 0)
    fat = float(kwargs.get("fat_g") or 0)
    kwargs["calories"] = 4 * protein + 4 * carbs + 9 * fat
    return _food(**kwargs)


def _grams(item: PickedItem) -> float:
    return item.servings * (item.food.serving_grams or 100)


def test_target_matrix_covers_sex_goal_activity_and_session_length():
    goals = ("lose_weight", "maintain", "gain_weight", "gain_muscle")
    for gender, weight, height in (("female", 54, 160), ("male", 80, 175)):
        for goal in goals:
            for activity in ("sedentary", "very_active"):
                for sessions, minutes in ((2, 30), (6, 60)):
                    targets = estimate_targets(
                        {
                            "gender": gender,
                            "weight_kg": weight,
                            "height_cm": height,
                            "age": 30,
                            "activity": activity,
                            "goal": goal,
                            "sessions_per_week": sessions,
                            "session_minutes": minutes,
                        }
                    )
                    label = (gender, goal, activity, sessions, minutes)
                    assert targets is not None, label
                    energy = targets.protein_g * 4 + targets.carbs_g * 4 + targets.fat_g * 9
                    assert abs(energy - targets.target_calories) <= 5, label
                    assert exercise_kcal_per_day(weight, sessions, minutes) == round(
                        sessions * minutes * 2.5 * weight / 60 / 7
                    )
                    if goal == "lose_weight":
                        assert targets.target_calories <= targets.tdee or targets.clamped
                    elif goal == "maintain":
                        assert targets.target_calories == targets.tdee or targets.clamped
                    else:
                        assert targets.tdee <= targets.target_calories <= targets.tdee + 500


def test_gain_weight_hits_surplus_cap():
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "very_active",
            "goal": "gain_weight",
            "kg_per_week": 2,
            "sessions_per_week": 6,
            "session_minutes": 60,
        }
    )
    assert targets is not None
    assert targets.target_calories - targets.tdee == 500
    assert targets.clamped is True


def test_obese_cut_sits_on_bmr_floor():
    targets = estimate_targets(
        {
            "gender": "female",
            "weight_kg": 95,
            "height_cm": 158,
            "age": 35,
            "activity": "sedentary",
            "goal": "lose_weight",
            "kg_per_week": 1,
        }
    )
    assert targets is not None
    assert targets.target_calories == 1602
    assert targets.clamped is True
    assert targets.fat_g * 9 <= targets.target_calories * 0.30 + 1


def test_gain_muscle_fourteen_week_projection_uses_start_weight():
    payload = {
        "gender": "male",
        "weight_kg": 80,
        "height_cm": 175,
        "age": 30,
        "activity": "moderate",
        "goal": "gain_muscle",
    }
    blocks = build_nutrition_blocks(
        payload,
        goal="gain_muscle",
        duration_weeks=14,
        split_roles=["upper", "lower"],
        week_ranges=((1, 4), (5, 8), (9, 14)),
    )
    assert [block.week_from for block in blocks] == [1, 5, 9]
    assert blocks[0].projected_weight_kg == 80
    assert blocks[-1].projected_weight_kg > blocks[0].projected_weight_kg


def test_carb_cycle_rest_day_stays_inside_fat_bounds():
    base = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "moderate",
            "goal": "lose_weight",
            "kg_per_week": 0.5,
        }
    )
    assert base is not None
    sched = build_weekly_calorie_schedule(
        goal="lose_weight",
        avg_target=base.target_calories,
        split_roles=["upper", "lower"],
        gender="male",
        weight_kg=80,
        bmr=float(base.bmr),
        base=base,
        carb_cycle=True,
    )
    checked = [day.targets for day in sched.training]
    checked.append(sched.rest)
    for row in checked:
        fat = row.fat_g
        assert fat * 9 <= row.target_calories * 0.30 + 1
        assert fat + 0.2 >= min(0.6 * 80, row.target_calories * 0.30 / 9)


def test_refeed_day_stays_within_bump_and_floor():
    base = estimate_targets(
        {
            "gender": "female",
            "weight_kg": 70,
            "height_cm": 165,
            "age": 30,
            "activity": "moderate",
            "goal": "lose_weight",
            "kg_per_week": 0.4,
        }
    )
    assert base is not None
    sched = build_weekly_calorie_schedule(
        goal="lose_weight",
        avg_target=base.target_calories,
        split_roles=["upper", "lower"],
        gender="female",
        weight_kg=70,
        bmr=float(base.bmr),
        base=base,
        refeed=True,
    )
    assert sched.training[0].targets.target_calories <= sched.avg_target + 250
    floor = 1200
    assert sched.rest.target_calories >= floor
    assert all(day.targets.target_calories >= floor for day in sched.training)


def _plate(foods: list[FoodView], targets, weight: float):
    items = [PickedItem(food, "lunch", 2.0, next(iter(food.roles)), "") for food in foods]
    return fit_meals_to_target(items, targets, pool=foods, weight_kg=weight)


def test_pool_gaps_report_the_missing_group():
    protein = _atwater(id=1, name_vi="Ức gà", roles=frozenset({"protein"}), protein_g=31, fat_g=1, carbs_g=0)
    starch = _atwater(id=2, name_vi="Cơm", roles=frozenset({"carb"}), protein_g=2.7, carbs_g=28, fat_g=0.3)
    fat = _atwater(id=3, name_vi="Dầu", slug="dau-oliu", roles=frozenset({"fat"}), protein_g=0, carbs_g=0, fat_g=100)
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 70,
            "height_cm": 172,
            "age": 30,
            "activity": "moderate",
            "goal": "maintain",
        }
    )
    assert targets is not None
    _, only_protein = _plate([protein], targets, 70)
    _, only_starch = _plate([starch], targets, 70)
    _, only_fat = _plate([fat], targets, 70)
    assert only_protein is not None and "không có nguồn tinh bột" in only_protein and "không có nguồn chất béo" in only_protein
    assert only_starch is not None and "không có nguồn đạm" in only_starch and "không có nguồn chất béo" in only_starch
    assert "POOL_MISSING_" not in (only_protein or "") and "POOL_MISSING_" not in (only_starch or "")
    assert only_fat is not None and "không có nguồn đạm" in only_fat and "không có nguồn tinh bột" in only_fat
    assert "POOL_MISSING_" not in only_fat


def test_cooked_rice_and_dry_oats_use_different_caps():
    rice = _atwater(id=2, name_vi="Cơm chín", roles=frozenset({"carb"}), protein_g=2.7, carbs_g=28, fat_g=0.3)
    oats = _atwater(
        id=5,
        name_vi="Yến mạch",
        roles=frozenset({"carb"}),
        protein_g=13,
        carbs_g=60,
        fat_g=7,
        raw=True,
        prep_state="raw",
    )
    chicken = _atwater(id=1, name_vi="Ức gà", protein_g=31, fat_g=1, carbs_g=0)
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "moderate",
            "goal": "maintain",
            "sessions_per_week": 4,
            "session_minutes": 45,
        }
    )
    assert targets is not None
    rice_plate, _ = fit_meals_to_target(
        [PickedItem(chicken, "lunch", 1, "protein", ""), PickedItem(rice, "lunch", 6, "carb", "")],
        targets,
        pool=[chicken, rice],
        weight_kg=80,
    )
    oat_plate, _ = fit_meals_to_target(
        [PickedItem(chicken, "lunch", 1, "protein", ""), PickedItem(oats, "lunch", 4, "carb", "")],
        targets,
        pool=[chicken, oats],
        weight_kg=80,
    )
    rice_g = max(_grams(item) for item in rice_plate if item.food.id == 2)
    oat_g = max(_grams(item) for item in oat_plate if item.food.id == 5)
    assert rice_g > 120
    assert rice_g <= 400
    assert oat_g <= 120


def test_oil_nuts_and_avocado_keep_separate_caps():
    oil = _atwater(id=4, name_vi="Dầu", slug="dau-oliu", roles=frozenset({"fat"}), fat_g=100)
    nuts = _atwater(id=6, name_vi="Đậu phộng", roles=frozenset({"fat"}), protein_g=25, carbs_g=16, fat_g=50)
    avocado = _atwater(id=7, name_vi="quả bơ", slug="qua-bo", roles=frozenset({"fat"}), protein_g=2, carbs_g=9, fat_g=15)
    chicken = _atwater(id=1, roles=frozenset({"protein"}), protein_g=31, fat_g=1)
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "moderate",
            "goal": "maintain",
        }
    )
    assert targets is not None
    fitted, _ = fit_meals_to_target(
        [
            PickedItem(chicken, "lunch", 1, "protein", ""),
            PickedItem(oil, "lunch", 1, "fat", ""),
            PickedItem(nuts, "dinner", 2, "fat", ""),
            PickedItem(avocado, "breakfast", 3, "fat", ""),
        ],
        targets,
        pool=[chicken, oil, nuts, avocado],
        weight_kg=80,
    )
    by_id = {item.food.id: _grams(item) for item in fitted}
    assert by_id[4] <= 20.1
    assert by_id[6] <= 45.1
    assert by_id[7] <= 150.1


def test_whey_uses_powder_cap_and_meat_uses_weight_band():
    meat = _atwater(id=1, name_vi="Ức gà", roles=frozenset({"protein"}), protein_g=31, fat_g=1)
    whey = _atwater(id=8, name_vi="Whey", roles=frozenset({"protein"}), protein_g=80, carbs_g=8, fat_g=3)
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "moderate",
            "goal": "gain_muscle",
        }
    )
    assert targets is not None
    fitted, _ = fit_meals_to_target(
        [
            PickedItem(meat, "lunch", 4, "protein", ""),
            PickedItem(whey, "snack", 2, "protein", ""),
        ],
        targets,
        pool=[meat, whey],
        weight_kg=80,
    )
    by_id = {item.food.id: _grams(item) for item in fitted}
    assert 80 <= by_id[1] <= 200
    assert 25 <= by_id[8] <= 60


def test_light_woman_meat_cap_is_120g():
    meat = _atwater(id=1, roles=frozenset({"protein"}), protein_g=31, fat_g=1)
    targets = estimate_targets(
        {
            "gender": "female",
            "weight_kg": 48,
            "height_cm": 158,
            "age": 28,
            "activity": "sedentary",
            "goal": "lose_weight",
        }
    )
    assert targets is not None
    assert targets.target_calories == 1200
    fitted, _ = fit_meals_to_target(
        [PickedItem(meat, "lunch", 4, "protein", "")],
        targets,
        pool=[meat],
        weight_kg=48,
    )
    assert _grams(fitted[0]) <= 120


def test_complete_dish_stays_one_serving():
    dish = _atwater(
        id=9,
        name_vi="Cơm gà",
        food_kind="dish",
        is_complete_meal=True,
        roles=frozenset({"complete"}),
        protein_g=30,
        carbs_g=45,
        fat_g=12,
        serving_grams=350,
    )
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "very_active",
            "goal": "gain_muscle",
            "sessions_per_week": 6,
            "session_minutes": 60,
        }
    )
    assert targets is not None
    fitted, warning = fit_meals_to_target(
        [PickedItem(dish, "lunch", 3, "complete", "")],
        targets,
        pool=[dish],
        weight_kg=80,
    )
    assert abs(fitted[0].servings - 1) < 0.01
    assert warning is not None and "giữ đúng một suất" in warning and "COMPLETE_DISH_FIXED" not in warning
    assert abs(_totals(fitted)["calories"] - dish.calories) < 1


def test_final_clamp_holds_when_the_plate_starts_far_above_the_cap():
    meat = _atwater(id=1, roles=frozenset({"protein"}), protein_g=31, fat_g=1)
    rice = _atwater(id=2, roles=frozenset({"carb"}), protein_g=2.7, carbs_g=28, fat_g=0.3)
    items = []
    for slot in ("breakfast", "lunch", "dinner"):
        items.append(PickedItem(meat, slot, 8, "protein", ""))
        items.append(PickedItem(rice, slot, 8, "carb", ""))
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 80,
            "height_cm": 175,
            "age": 30,
            "activity": "moderate",
            "goal": "maintain",
        }
    )
    assert targets is not None
    fitted, _ = fit_meals_to_target(items, targets, pool=[meat, rice], weight_kg=80)
    for item in fitted:
        if item.food.id == 1:
            assert _grams(item) <= 200
        if item.food.id == 2:
            assert _grams(item) <= 400
    starch_by_meal: dict[str, float] = {}
    for item in fitted:
        if item.food.id == 2:
            starch_by_meal[item.meal_type] = starch_by_meal.get(item.meal_type, 0) + _grams(item)
    total = sum(starch_by_meal.values())
    if len(starch_by_meal) >= 3 and total > 0:
        assert max(starch_by_meal.values()) <= total * 0.45 + 15


class _FakeDb:
    def query(self, *_args, **_kwargs):
        return self

    def filter(self, *_args, **_kwargs):
        return self

    def all(self):
        return []


def _user_pool() -> list[FoodView]:
    return [
        _atwater(id=1, name_vi="Ức gà", roles=frozenset({"protein"}), protein_g=31, fat_g=1),
        _atwater(id=2, name_vi="Cá", roles=frozenset({"protein"}), protein_g=22, fat_g=2),
        _atwater(id=3, name_vi="Cơm", roles=frozenset({"carb"}), protein_g=2.7, carbs_g=28, fat_g=0.3),
        _atwater(id=4, name_vi="Khoai", roles=frozenset({"carb"}), protein_g=1.6, carbs_g=20, fat_g=0.1),
        _atwater(id=5, name_vi="Rau", roles=frozenset({"produce"}), protein_g=2, carbs_g=3, fat_g=0.2),
        _atwater(id=6, name_vi="Cải", roles=frozenset({"produce"}), protein_g=1.5, carbs_g=3, fat_g=0.2),
    ]


def test_user_pool_does_not_add_unselected_dish_or_oil(monkeypatch):
    pool = _user_pool()
    dish = _atwater(id=90, name_vi="Phở", food_kind="dish", is_complete_meal=True, roles=frozenset({"complete"}), protein_g=20, carbs_g=40, fat_g=8)
    called = {"selected": 0, "catalog": 0}

    def fake_load(_db, _payload):
        return pool, False

    def fake_selected(_db, _payload):
        called["selected"] += 1
        return [dish]

    def fake_catalog(*_args, **_kwargs):
        called["catalog"] += 1
        return pool + [dish]

    monkeypatch.setattr(meal_engine, "load_meal_pool", fake_load)
    monkeypatch.setattr(meal_engine, "_selected_complete_dishes", fake_selected)
    monkeypatch.setattr(meal_engine, "_pool_with_dishes", fake_catalog)
    payload = {
        "gender": "male",
        "weight_kg": 70,
        "height_cm": 172,
        "age": 30,
        "activity": "moderate",
        "goal": "maintain",
        "ai_suggest_foods": False,
        "food_ids": [1, 2, 3, 4, 5, 6],
    }
    blocks = build_nutrition_blocks(payload, goal="maintain", duration_weeks=2, split_roles=["upper"])
    days = [PlanDayIn(day_number=1, split_role="upper")]
    result = generate_meals_with_blocks(_FakeDb(), payload, blocks, days, goal="maintain")
    ids = {meal.food_id for meal in result.rest_day_template.meals} if result.rest_day_template else set()
    for day in result.nutrition_blocks[0]["sessions"]:
        for meal in day["meals"]:
            ids.add(int(meal["food_id"]))
    assert called["selected"] == 0
    assert called["catalog"] == 0
    assert ids.isdisjoint({90})
    assert ids <= {food.id for food in pool}


def test_ai_pool_merges_only_the_selected_dish(monkeypatch):
    pool = _user_pool()
    chosen = _atwater(
        id=90,
        name_vi="Phở",
        food_kind="dish",
        is_complete_meal=True,
        roles=frozenset({"complete"}),
        protein_g=20,
        carbs_g=40,
        fat_g=8,
        slots=frozenset({"breakfast", "lunch", "dinner"}),
    )

    def fake_load(_db, _payload):
        return list(pool), True

    def fake_selected(_db, _payload):
        return [chosen]

    def fake_catalog(*_args, **_kwargs):
        raise AssertionError("catalog dishes must not be merged")

    monkeypatch.setattr(meal_engine, "load_meal_pool", fake_load)
    monkeypatch.setattr(meal_engine, "_selected_complete_dishes", fake_selected)
    monkeypatch.setattr(meal_engine, "_pool_with_dishes", fake_catalog)
    monkeypatch.setattr(meal_engine, "_load_olive_oil", lambda _db: None)
    payload = {
        "gender": "male",
        "weight_kg": 70,
        "height_cm": 172,
        "age": 30,
        "activity": "moderate",
        "goal": "maintain",
        "ai_suggest_foods": True,
        "food_ids": [90],
    }
    blocks = build_nutrition_blocks(payload, goal="maintain", duration_weeks=2, split_roles=["upper"])
    days = [PlanDayIn(day_number=1, split_role="upper")]
    seen_pools: list[set[int]] = []
    original = meal_engine.build_day_templates

    def wrapped(pool, targets, **kwargs):
        seen_pools.append({food.id for food in pool})
        return original(pool, targets, **kwargs)

    monkeypatch.setattr(meal_engine, "build_day_templates", wrapped)
    generate_meals_with_blocks(_FakeDb(), payload, blocks, days, goal="maintain")
    assert seen_pools
    assert all(90 in ids for ids in seen_pools)
    assert all(91 not in ids for ids in seen_pools)


def test_training_rest_and_deload_receive_the_phase_weight(monkeypatch):
    seen: list[float | None] = []
    original = meal_engine.build_day_templates

    def wrapped(pool, targets, **kwargs):
        seen.append(kwargs.get("weight_kg"))
        return original(pool, targets, **kwargs)

    monkeypatch.setattr(meal_engine, "build_day_templates", wrapped)
    monkeypatch.setattr(meal_engine, "load_meal_pool", lambda _db, _payload: (_user_pool(), False))
    payload = {
        "gender": "female",
        "weight_kg": 70,
        "height_cm": 165,
        "age": 30,
        "activity": "moderate",
        "goal": "lose_weight",
        "kg_per_week": 0.4,
        "ai_suggest_foods": False,
        "food_ids": [1, 2, 3, 4, 5, 6],
    }
    blocks = build_nutrition_blocks(
        payload,
        goal="lose_weight",
        duration_weeks=8,
        split_roles=["upper", "lower"],
        block_size=4,
    )
    days = [PlanDayIn(day_number=1, split_role="upper"), PlanDayIn(day_number=2, split_role="lower")]
    generate_meals_with_blocks(
        _FakeDb(),
        payload,
        blocks,
        days,
        goal="lose_weight",
        block_size=4,
        include_deload_meals=True,
    )
    assert blocks[0].projected_weight_kg == 70
    assert blocks[1].projected_weight_kg != 70
    assert set(seen) == {block.projected_weight_kg for block in blocks}


def test_uneven_starch_moves_toward_a_forty_percent_share():
    from app.services.workout_generation.meal_engine import (
        _FIT_KCAL,
        _FIT_PROTEIN,
        _FIT_WEIGHT,
        _balance_starch_share,
    )

    rice = _atwater(id=2, roles=frozenset({"carb"}), protein_g=2.7, carbs_g=28, fat_g=0.3)
    items = [
        PickedItem(rice, "breakfast", 2.5, "carb", ""),
        PickedItem(rice, "lunch", 0.8, "carb", ""),
        PickedItem(rice, "dinner", 0.8, "carb", ""),
    ]
    token_w = _FIT_WEIGHT.set(70)
    token_k = _FIT_KCAL.set(1800)
    token_p = _FIT_PROTEIN.set(120)
    try:
        balanced = _balance_starch_share(items)
    finally:
        _FIT_WEIGHT.reset(token_w)
        _FIT_KCAL.reset(token_k)
        _FIT_PROTEIN.reset(token_p)
    by_meal: dict[str, float] = {}
    for item in balanced:
        by_meal[item.meal_type] = by_meal.get(item.meal_type, 0) + item.servings * 100
    total = sum(by_meal.values())
    assert max(by_meal.values()) <= total * 0.40 + 10


def test_realized_rate_is_signed():
    light = estimate_targets(
        {
            "gender": "female",
            "weight_kg": 48,
            "height_cm": 158,
            "age": 28,
            "activity": "sedentary",
            "goal": "lose_weight",
            "sessions_per_week": 2,
            "session_minutes": 30,
        }
    )
    assert light is not None
    assert light.kg_per_week == round((light.target_calories - light.tdee) * 7 / 7700, 3)
    assert light.kg_per_week < 0
    floored = estimate_targets(
        {
            "gender": "female",
            "weight_kg": 40,
            "height_cm": 150,
            "age": 50,
            "activity": "sedentary",
            "goal": "lose_weight",
        }
    )
    assert floored is not None
    assert floored.target_calories > floored.tdee
    assert floored.kg_per_week > 0


def test_one_session_refeed_week_sums_exactly():
    sched = build_weekly_calorie_schedule(
        goal="lose_weight",
        avg_target=1600,
        split_roles=["fullbody"],
        gender="female",
        weight_kg=60,
        bmr=1400,
        base=estimate_targets(
            {
                "gender": "female",
                "weight_kg": 60,
                "height_cm": 160,
                "age": 30,
                "activity": "moderate",
                "goal": "lose_weight",
            }
        ),
        refeed=True,
    )
    week = sched.training[0].targets.target_calories + sched.rest_days_per_week * sched.rest.target_calories
    assert week == 7 * 1600
    assert sched.training[0].targets.target_calories <= 1600 + 250


def test_group_cap_survives_rounding():
    from app.services.workout_generation.meal_engine import _enforce_portion_caps

    rice = _atwater(id=2, roles=frozenset({"carb"}), protein_g=2.7, carbs_g=28, fat_g=0.3)
    potato = _atwater(id=3, name_vi="Khoai", roles=frozenset({"carb"}), protein_g=1.6, carbs_g=20, fat_g=0.1)
    targets = estimate_targets(
        {
            "gender": "male",
            "weight_kg": 70,
            "height_cm": 172,
            "age": 30,
            "activity": "moderate",
            "goal": "maintain",
        }
    )
    assert targets is not None
    items = [
        PickedItem(rice, "lunch", 1.9, "carb", ""),
        PickedItem(potato, "lunch", 1.5, "carb", ""),
    ]
    capped = _enforce_portion_caps(items)
    assert sum(item.servings * 100 for item in capped) <= 250.1


def test_backend_matches_frontend_literals():
    cases = [
        (
            {"gender": "female", "weight_kg": 48, "height_cm": 158, "age": 28, "activity": "sedentary", "goal": "lose_weight", "sessions_per_week": 2, "session_minutes": 30},
            (1166, 1416, 1200, 86.4, 38.4, 127.2),
        ),
        (
            {"gender": "male", "weight_kg": 70, "height_cm": 172, "age": 35, "activity": "moderate", "goal": "maintain", "sessions_per_week": 4, "session_minutes": 45},
            (1605, 2562, 2562, 126.0, 56.9, 386.5),
        ),
        (
            {"gender": "male", "weight_kg": 80, "height_cm": 175, "age": 30, "activity": "very_active", "goal": "gain_weight", "kg_per_week": 2, "sessions_per_week": 6, "session_minutes": 60},
            (1748, 3493, 3993, 160.0, 97.6, 618.6),
        ),
        (
            {"gender": "male", "weight_kg": 80, "height_cm": 175, "age": 30, "activity": "very_active", "goal": "gain_muscle", "sessions_per_week": 6, "session_minutes": 60},
            (1748, 3493, 3713, 160.0, 90.8, 564.0),
        ),
        (
            {"gender": "male", "weight_kg": 70, "height_cm": 175, "age": 30, "activity": "moderate", "goal": "maintain", "sessions_per_week": 5, "session_minutes": 30},
            (1648, 2617, 2617),
        ),
    ]
    for payload, expected in cases:
        targets = estimate_targets(payload)
        assert targets is not None
        assert (targets.bmr, targets.tdee, targets.target_calories) == expected[:3]
        if len(expected) == 6:
            assert (targets.protein_g, targets.fat_g, targets.carbs_g) == expected[3:]
