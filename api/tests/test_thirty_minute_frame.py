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


def _challenge_day() -> dict:
    return {
        "day_number": 1,
        "title_vi": "Ngày 1",
        "main": [
            {"sets": 3, "reps": "8-12", "rest_seconds": 120},
            {"sets": 3, "reps": "4-8", "rest_seconds": 90},
            {"sets": 3, "reps": "3-5", "rest_seconds": 120},
            {"sets": 3, "reps": "20 giây", "rest_seconds": 60},
        ],
        "warmup": [{"sets": 1, "reps": "6", "rest_seconds": 30}],
    }


def _expand(minutes: int, goal: str) -> list:
    return expand_plan_days_for_weeks(
        [_challenge_day()],
        14,
        is_dict=True,
        experience_level=1,
        curriculum=True,
        goal=goal,
        session_minutes=minutes,
    )


def _rep(expanded: list, week: int, index: int) -> str:
    return expanded[week - 1]["main"][index]["reps"]


def test_30_minute_challenge_steps_reps_for_every_goal_and_keeps_the_clock():
    lost = _expand(30, "lose_weight")
    # 8-12 climbs, then the phase-2 window 10-14. The ceiling is held in weeks 10-13.
    assert [_rep(lost, week, 0) for week in (1, 2, 3, 4)] == ["8", "9", "10", "8"]
    assert [_rep(lost, week, 0) for week in (5, 6, 7, 8)] == ["10", "11", "12", "8"]
    assert _rep(lost, 9, 0) == "10"
    assert [_rep(lost, week, 0) for week in (10, 11, 12, 13, 14)] == [
        "14",
        "14",
        "14",
        "14",
        "8",
    ]
    # 4-8 and 3-5 only step the floor up by 1. The written top stays, so 3-5 never becomes 6.
    assert [_rep(lost, week, 1) for week in (1, 5, 7, 12)] == ["4", "5", "7", "8"]
    assert [_rep(lost, week, 2) for week in (1, 5, 7, 12)] == ["3", "4", "5", "5"]
    assert _rep(lost, 6, 3) == "20 giây"
    assert lost[5]["warmup"][0]["reps"] == "6"

    working = lost[5]["main"]
    assert [item["sets"] for item in working] == [3, 3, 3, 3]
    assert [item["rest_seconds"] for item in working] == [120, 90, 120, 60]
    assert lost[3]["main"][0]["sets"] == 2
    assert "tăng 1 nấc tải" in lost[11]["main"][0]["notes_vi"]
    assert "tăng 1 nấc tải" in lost[11]["main"][1]["notes_vi"]
    assert lost[11]["main"][3].get("notes_vi") in (None, "")
    assert "tăng 1 nấc tải" not in (lost[5]["main"][0].get("notes_vi") or "")
    assert "tăng 1 nấc tải" not in (lost[3]["main"][0].get("notes_vi") or "")

    # Same rule on a gain goal. 45 and 60 minutes do not take this path.
    gained = _expand(30, "gain_muscle")
    assert _rep(gained, 6, 0) == "11"
    longer = _expand(60, "lose_weight")
    assert _rep(longer, 6, 0) == "8-12"
    assert _rep(longer, 12, 2) == "3-5"
    open_gain = _expand(60, "gain_muscle")
    assert _rep(open_gain, 6, 0) == "12"


def test_band_stamp_keeps_a_thirty_minute_rep_target():
    from types import SimpleNamespace

    from app.services.workout_generation.load_estimate import attach_band_set_prescriptions

    day = SimpleNamespace(
        exercises=[
            SimpleNamespace(
                exercise_id=1,
                sets=3,
                reps="11",
                rest_seconds=120,
                rpe=None,
                section="main",
                notes_vi="Đủ số cái trần cả 3 hiệp với form đẹp thì tăng 1 nấc tải.",
                set_prescriptions=None,
            )
        ]
    )
    attach_band_set_prescriptions(
        day,
        meta_by_id={
            1: {
                "name_en": "Band Row",
                "name_vi": "Kéo dây",
                "movement_role": "compound",
                "equipment_slugs": ["resistance-band-2"],
            }
        },
        fitness_baseline={"band_level": "blue"},
    )
    assert day.exercises[0].reps == "11"
    assert day.exercises[0].set_prescriptions[0].reps == "11"
    assert day.exercises[0].set_prescriptions[0].load_note_vi
