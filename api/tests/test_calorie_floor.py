"""Safety floor for every calorie goal, and the 0–65 plan age cap."""

from pydantic import ValidationError
import pytest

from app.api.v1.ai import WorkoutScheduleRequest
from app.services.workout_generation.nutrition_targets import (
    MIN_DAILY_KCAL,
    estimate_targets,
    phase_calorie_target,
)


def _schedule(**overrides):
    data = {
        "goal": "maintain",
        "gender": "male",
        "age": 25,
        "height_cm": 170,
        "weight_kg": 70,
        "activity": "moderate",
        "sessions_per_week": 3,
        "session_minutes": 45,
        "equipment_list": ["dumbbell"],
        "experience_level": 1,
        "challenge_100_days": True,
    }
    data.update(overrides)
    return data


def test_schedule_accepts_age_0_and_65_and_rejects_66():
    assert WorkoutScheduleRequest.model_validate(_schedule(age=0)).age == 0
    assert WorkoutScheduleRequest.model_validate(_schedule(age=65)).age == 65
    with pytest.raises(ValidationError):
        WorkoutScheduleRequest.model_validate(_schedule(age=66))


def test_maintain_below_floor_is_lifted_and_macros_match():
    payload = {
        "gender": "female",
        "weight_kg": 40,
        "height_cm": 145,
        "age": 60,
        "activity": "sedentary",
        "goal": "maintain",
        "sessions_per_week": 2,
        "session_minutes": 30,
    }
    targets = estimate_targets(payload)
    assert targets is not None
    floor = MIN_DAILY_KCAL["female"]
    assert targets.tdee < floor
    assert targets.target_calories == max(floor, targets.bmr)
    assert targets.clamped is True
    atwater = targets.protein_g * 4 + targets.carbs_g * 4 + targets.fat_g * 9
    assert abs(atwater - targets.target_calories) <= 80
    phased = phase_calorie_target(
        tdee=targets.tdee,
        full_target=targets.target_calories,
        block_index=0,
        goal="maintain",
        bmr=targets.bmr,
        gender="female",
    )
    assert phased == targets.target_calories


def test_negative_tdee_phase_uses_floor():
    phased = phase_calorie_target(
        tdee=-265,
        full_target=1,
        block_index=0,
        goal="maintain",
        bmr=-232,
        gender="male",
    )
    assert phased == MIN_DAILY_KCAL["male"]
    assert phased > 0


def test_deep_cut_is_floored_without_changing_a_safe_cut():
    small = estimate_targets(
        {
            "gender": "female",
            "weight_kg": 40,
            "height_cm": 145,
            "age": 60,
            "activity": "sedentary",
            "goal": "lose_weight",
            "sessions_per_week": 2,
            "session_minutes": 30,
        }
    )
    assert small is not None
    assert small.target_calories == max(MIN_DAILY_KCAL["female"], small.bmr)
    assert small.clamped is True

    safe = estimate_targets(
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
    assert safe is not None
    assert safe.clamped is False
    assert safe.target_calories < safe.tdee
