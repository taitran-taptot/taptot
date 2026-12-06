"""Exact 30-minute session frame. 45 and 60 stay on the previous rules."""

from app.schemas.plans import PlanDayIn, PlanExerciseIn
from app.services.periodization import expand_plan_days_for_weeks
from app.services.schedule_spec_master import session_frame, snap_session_minutes
from app.services.workout_generation.kit_schedule import (
    challenge_strength_slots,
    kit_kind_list,
    resistance_slot_count,
)
from app.services.workout_generation.minute_frame import (
    is_clock_unilateral,
    thirty_minute_problems,
)
from app.services.workout_generation.session_duration import estimate_exercises_minutes
from app.services.workout_generation.weekly_volume import l1_session_set_cap


def test_exact_30_is_its_own_frame_and_neighbors_stay_45_or_60():
    assert snap_session_minutes(30) == 30
    assert snap_session_minutes(29) == 45
    assert snap_session_minutes(31) == 45
    assert snap_session_minutes(32) == 45
    assert snap_session_minutes(37) == 45
    assert snap_session_minutes(58) == 60

    short = session_frame(30)
    mid = session_frame(45)
    long = session_frame(60)
    assert short["lockSets"] is True
    assert short["kitResistanceSlots"] == 3
    assert short["primerSets"] == 1
    assert short["cooldownCount"] == 1
    assert short["generalWarmupReps"] == "30 giây"
    assert short["generalWarmupSets"] == 3
    assert short["generalWarmupRest"] == 45
    assert short["unilateralWorkMin"] == 2.0
    assert short["skipTopUp"] is True
    assert short["coreCardioMinutes"] == 10
    assert mid["lockSets"] is False
    assert long["lockSets"] is False
    assert mid["kitResistanceSlots"] == 5
    assert long["kitResistanceSlots"] == 5
    assert mid["primerSets"] == 2
    assert mid["generalWarmupReps"] == "20-30 giây"
    assert mid["generalWarmupSets"] == 2
    assert mid["generalWarmupRest"] == 60
    assert long["generalWarmupSets"] == 2
    assert l1_session_set_cap(30) == 9
    assert l1_session_set_cap(45) == 14


def test_thirty_minute_kinds_do_not_replace_45_or_60_layouts():
    assert kit_kind_list(
        "dumbbell", "push", 5, None, phase_index=1, session_minutes=30
    ) == ["chest", "shoulder", "triceps"]
    assert kit_kind_list(
        "band", "legs", 5, None, phase_index=1, session_minutes=30
    ) == ["legs", "quad", "hinge"]
    assert kit_kind_list(
        "dumbbell", "legs", 5, None, phase_index=1, session_minutes=30
    ) == ["legs", "quad", "ham"]
    assert kit_kind_list(
        "bar_rings",
        "upper",
        5,
        None,
        phase_index=0,
        session_minutes=30,
        variety_odd=True,
    ) == ["back", "chest", "biceps"]
    assert kit_kind_list(
        "dumbbell", "push", 5, None, phase_index=1, session_minutes=60
    ) == ["chest", "chest", "shoulder", "shoulder", "triceps"]
    assert kit_kind_list(
        "dumbbell", "push", 5, None, phase_index=0, session_minutes=45
    ) == ["chest", "chest", "shoulder", "triceps"]
    assert challenge_strength_slots("push", 1, session_minutes=30) == 3
    assert challenge_strength_slots("push", 1) == 5
    assert resistance_slot_count(30) == 3
    assert resistance_slot_count(45) == 5
    assert resistance_slot_count(60) == 5


def test_unilateral_clock_is_only_on_the_30_minute_frame():
    assert is_clock_unilateral("Đá tay sau tạ đơn", "Dumbbell Tricep Kickback")
    assert is_clock_unilateral("Lunge một chân", "Reverse Lunge")
    assert not is_clock_unilateral("Đẩy ngực tạ đơn", "Dumbbell Bench Press")
    rows = [
        PlanExerciseIn(
            exercise_id=1, sets=2, reps="8", rest_seconds=120, section="main"
        )
    ]
    meta = {1: {"name_vi": "Lunge một chân", "name_en": "Lunge"}}
    assert estimate_exercises_minutes(rows, meta_by_id=meta, session_minutes=30) == 6
    assert estimate_exercises_minutes(rows, meta_by_id=meta, session_minutes=45) == 4
    assert estimate_exercises_minutes(rows) == 4


def _fitting_push_day() -> tuple[PlanDayIn, dict]:
    day = PlanDayIn(
        day_number=1,
        split_role="push",
        title_vi="Ngày 1",
        exercises=[
            PlanExerciseIn(
                exercise_id=10, sets=2, reps="30 giây", rest_seconds=60, section="warmup"
            ),
            PlanExerciseIn(
                exercise_id=11, sets=1, reps="6", rest_seconds=90, section="warmup"
            ),
            PlanExerciseIn(
                exercise_id=11, sets=3, reps="8", rest_seconds=120, section="main"
            ),
            PlanExerciseIn(
                exercise_id=12, sets=3, reps="8", rest_seconds=120, section="main"
            ),
            PlanExerciseIn(
                exercise_id=13, sets=3, reps="12", rest_seconds=90, section="main"
            ),
            PlanExerciseIn(
                exercise_id=14, sets=2, reps="30 giây", rest_seconds=20, section="cooldown"
            ),
        ],
    )
    meta = {
        11: {"name_vi": "Đẩy ngực", "name_en": "Bench Press", "movement_role": "compound"},
        12: {"name_vi": "Đẩy vai", "name_en": "Overhead Press", "movement_role": "compound"},
        13: {"name_vi": "Duỗi tay sau", "name_en": "Triceps Extension", "movement_role": "isolation"},
    }
    return day, meta


def test_standard_30_minute_push_is_inside_27_to_30_after_the_extra_warmup_minute():
    day = PlanDayIn(
        day_number=1,
        split_role="push",
        title_vi="Ngày 1",
        exercises=[
            PlanExerciseIn(
                exercise_id=10, sets=3, reps="30 giây", rest_seconds=45, section="warmup"
            ),
            PlanExerciseIn(
                exercise_id=11, sets=1, reps="6", rest_seconds=90, section="warmup"
            ),
            PlanExerciseIn(
                exercise_id=11, sets=3, reps="8", rest_seconds=120, section="main"
            ),
            PlanExerciseIn(
                exercise_id=12, sets=3, reps="12", rest_seconds=90, section="main"
            ),
            PlanExerciseIn(
                exercise_id=13, sets=3, reps="12", rest_seconds=90, section="main"
            ),
            PlanExerciseIn(
                exercise_id=14, sets=2, reps="30 giây", rest_seconds=20, section="cooldown"
            ),
        ],
    )
    meta = {
        11: {"name_vi": "Đẩy ngực", "name_en": "Bench Press", "movement_role": "compound"},
        12: {"name_vi": "Nâng tay ngang", "name_en": "Lateral Raise", "movement_role": "isolation"},
        13: {"name_vi": "Duỗi tay sau", "name_en": "Triceps Extension", "movement_role": "isolation"},
    }
    minutes = estimate_exercises_minutes(
        day.exercises, meta_by_id=meta, session_minutes=30
    )
    assert 27 <= minutes <= 30
    assert thirty_minute_problems([day], meta, template_week=True) == []
    day, meta = _fitting_push_day()
    assert thirty_minute_problems([day], meta, template_week=True) == []

    over = day.model_copy(deep=True)
    for ex in over.exercises:
        if ex.section == "main":
            ex.rest_seconds = 180
    problems = thirty_minute_problems([over], meta, template_week=True)
    assert any(item.startswith("OVER_30_MINUTES") for item in problems)

    short = day.model_copy(deep=True)
    short.exercises = [ex for ex in short.exercises if ex.section == "main"]
    for ex in short.exercises:
        ex.sets = 1
    problems = thirty_minute_problems([short], meta, template_week=True)
    assert any(item.startswith("MISSING_BLOCK") for item in problems)
    assert any(item.startswith("UNDER_MIN_DURATION") for item in problems)
    assert any(item.startswith("SET_LOCK") for item in problems)


def test_30_minute_expand_keeps_sets_and_rest_through_week_12():
    template = {
        "day_number": 1,
        "title_vi": "Ngày 1",
        "main": [{"sets": 3, "reps": "8-10", "rest_seconds": 120}],
        "warmup": [{"sets": 1, "reps": "6", "rest_seconds": 90}],
    }
    frozen = expand_plan_days_for_weeks(
        [template],
        14,
        is_dict=True,
        experience_level=3,
        curriculum=True,
        goal="gain_muscle",
        session_minutes=30,
    )
    open_ramp = expand_plan_days_for_weeks(
        [template],
        14,
        is_dict=True,
        experience_level=3,
        curriculum=True,
        goal="gain_muscle",
        session_minutes=60,
    )

    def main_of(expanded, week: int) -> dict:
        return expanded[week - 1]["main"][0]

    assert main_of(frozen, 12)["sets"] == 3
    assert main_of(frozen, 12)["rest_seconds"] == 120
    assert main_of(frozen, 4)["sets"] == 2
    assert main_of(open_ramp, 12)["sets"] > 3
