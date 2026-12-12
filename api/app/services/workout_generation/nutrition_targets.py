"""BMR / TDEE / macro targets with safety clamps for AI plans."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

KCAL_PER_KG = 7700.0
GAIN_MUSCLE_MIN_SURPLUS = 150

SessionKind = Literal["strength", "fullbody", "cardio", "rest"]

# Same kcal every day in the week (training = rest). Deload weeks may still
# raise the weekly average toward TDEE on a cut.
_CALORIE_MULTIPLIERS: dict[str, dict[str, float]] = {
    "lose_weight": {"strength": 1.0, "fullbody": 1.0, "cardio": 1.0, "rest": 1.0},
    "gain_weight": {"strength": 1.0, "fullbody": 1.0, "cardio": 1.0, "rest": 1.0},
    "gain_muscle": {"strength": 1.0, "fullbody": 1.0, "cardio": 1.0, "rest": 1.0},
    "maintain": {"strength": 1.0, "fullbody": 1.0, "cardio": 1.0, "rest": 1.0},
}

_STRENGTH_ROLES = frozenset(
    {
        "upper",
        "lower",
        "push",
        "pull",
        "legs",
        "chest",
        "back",
        "shoulders",
        "arms",
        "glutes",
        "core",
    }
)
_FULLBODY_ROLES = frozenset({"fb", "fb_a", "fb_b", "fullbody", "full_body", "full body"})
_CARDIO_ROLES = frozenset({"cardio", "conditioning", "recovery"})

MAX_BLOCK_CALORIE_DELTA = 150
MAX_BLOCK_CALORIE_DELTA_MONTHLY = 250
# Stagger around the UI calorie target: challenge ±100, 2-week blocks ±50.
PHASE_CALORIE_STEP = 50
PHASE_CALORIE_STEP_MONTHLY = 100
MAX_SURPLUS_KCAL = 500
MIN_DAILY_KCAL = {"female": 1200, "male": 1500}
BLOCK_SIZE_WEEKS = 2
CURRICULUM_BLOCK_SIZE_WEEKS = 4

# Net MET: light-moderate lifting is 3.5, minus 1 because those minutes already sit in BMR×PAL.
TRAINING_MET = 2.5


def exercise_kcal_per_day(weight_kg: float, sessions: Any, minutes: Any) -> int:
    """(sessions × minutes × MET × weight / 60) / 7. Missing sessions or minutes add nothing."""
    try:
        count = int(sessions)
        length = int(minutes)
        weight = float(weight_kg)
    except (TypeError, ValueError):
        return 0
    if count <= 0 or length <= 0 or weight <= 0:
        return 0
    return int(round(count * length * TRAINING_MET * weight / 60.0 / 7.0))


ACTIVITY_FACTORS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


@dataclass(frozen=True)
class NutritionTargets:
    bmr: int
    tdee: int
    target_calories: int
    protein_g: float
    carbs_g: float
    fat_g: float
    meals_per_day: int
    kg_per_week: float | None
    delta_kcal: int
    clamped: bool
    notes_vi: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class DayCalorieTarget:
    split_role: str | None
    session_kind: SessionKind
    targets: NutritionTargets


@dataclass(frozen=True)
class WeeklyCalorieSchedule:
    avg_target: int
    training: tuple[DayCalorieTarget, ...]
    rest: NutritionTargets
    rest_days_per_week: int


@dataclass(frozen=True)
class NutritionBlock:
    block_index: int
    week_from: int
    week_to: int
    projected_weight_kg: float
    targets: NutritionTargets
    schedule: WeeklyCalorieSchedule


def projected_weight_kg(
    initial_weight: float,
    *,
    goal: str,
    kg_per_week: float,
    block_index: int,
    block_size: int = BLOCK_SIZE_WEEKS,
) -> float:
    delta = kg_per_week * block_size * block_index
    goal_n = (goal or "maintain").lower()
    if goal_n == "lose_weight":
        return max(30.0, initial_weight - delta)
    if goal_n in {"gain_weight", "gain_muscle"}:
        return initial_weight + delta
    return initial_weight


def clamp_block_avg_target(
    new_avg: int,
    prev_avg: int | None,
    goal: str,
    *,
    max_delta: int | None = None,
) -> int:
    """Limit step change between nutrition blocks (monotonic for lose/gain)."""
    if prev_avg is None:
        return int(new_avg)
    goal_n = (goal or "maintain").lower()
    d = int(max_delta if max_delta is not None else MAX_BLOCK_CALORIE_DELTA)
    if goal_n == "lose_weight":
        return min(prev_avg, max(int(new_avg), prev_avg - d))
    if goal_n in {"gain_weight", "gain_muscle"}:
        return max(prev_avg, min(int(new_avg), prev_avg + d))
    return int(new_avg)


def _kcal_floor(gender: str, bmr: float) -> int:
    g = gender if gender in MIN_DAILY_KCAL else "male"
    return max(int(MIN_DAILY_KCAL[g]), int(round(bmr)))


def phase_calorie_target(
    *,
    tdee: int,
    full_target: int,
    block_index: int,  # noqa: ARG001 — kept for callers
    goal: str,
    bmr: float,
    gender: str,
    step: int = PHASE_CALORIE_STEP,  # noqa: ARG001 — kept for callers
    n_phases: int = 3,  # noqa: ARG001
) -> int:
    """Use the UI calorie target every block (no ±100/±50 phase bump).

    A cut stays in [floor, TDEE]. A surplus stays in [floor, TDEE+500].
    Maintenance is TDEE, then every goal is lifted to the safety floor.
    """
    goal_n = (goal or "maintain").lower()
    tdee_i = int(tdee)
    full = int(full_target)
    floor = _kcal_floor(gender, bmr)

    if goal_n == "lose_weight":
        raw = min(tdee_i, full)
    elif goal_n in {"gain_weight", "gain_muscle"}:
        ceiling = tdee_i + MAX_SURPLUS_KCAL
        raw = min(ceiling, max(tdee_i, full))
    else:
        raw = tdee_i
    return max(floor, raw)


def build_nutrition_blocks(
    payload: dict[str, Any],
    *,
    goal: str,
    duration_weeks: int,
    split_roles: list[str | None],
    block_size: int = BLOCK_SIZE_WEEKS,
    max_block_calorie_delta: int | None = None,
    week_ranges: list[tuple[int, int]] | tuple[tuple[int, int], ...] | None = None,
    experience_level: int | None = None,
) -> list[NutritionBlock]:
    """Project nutrition targets per block from initial weight + kg/week goal.

    Pass ``week_ranges`` (inclusive) for challenge phases, e.g. ((1,4),(5,8),(9,14)).
    """
    goal_n = (goal or "maintain").lower()
    if payload.get("weight_kg") in (None, ""):
        return []
    initial_weight = float(payload.get("weight_kg") or 65)
    weeks = max(1, int(duration_weeks or 1))
    gender = (payload.get("gender") or "male").lower()
    if gender not in {"male", "female"}:
        gender = "male"

    ranges: list[tuple[int, int]]
    if week_ranges:
        ranges = [(int(a), int(b)) for a, b in week_ranges if int(b) >= int(a)]
        ranges = [(a, min(b, weeks)) for a, b in ranges if a <= weeks]
    else:
        num_blocks = max(1, (weeks + block_size - 1) // block_size)
        ranges = [
            (bi * block_size + 1, min(weeks, (bi + 1) * block_size)) for bi in range(num_blocks)
        ]

    use_monthly_delta = bool(week_ranges) or block_size >= CURRICULUM_BLOCK_SIZE_WEEKS
    step = (
        max_block_calorie_delta
        if max_block_calorie_delta is not None
        else (
            MAX_BLOCK_CALORIE_DELTA_MONTHLY
            if use_monthly_delta
            else MAX_BLOCK_CALORIE_DELTA
        )
    )

    base_nt = estimate_targets({**payload, "weight_kg": initial_weight})
    if base_nt is None:
        return []

    blocks: list[NutritionBlock] = []
    prev_avg: int | None = None

    pw = initial_weight
    for bi, (week_from, week_to) in enumerate(ranges):
        block_weight = pw
        block_payload = {**payload, "weight_kg": block_weight, "goal": goal_n}
        nt = estimate_targets(block_payload) or base_nt
        avg = phase_calorie_target(
            tdee=nt.tdee,
            full_target=nt.target_calories,
            block_index=bi,
            goal=goal_n,
            bmr=float(nt.bmr),
            gender=gender,
            step=step,
            n_phases=len(ranges),
        )
        if prev_avg is not None:
            avg = clamp_block_avg_target(avg, prev_avg, goal_n, max_delta=step)
            avg = phase_calorie_target(
                tdee=nt.tdee,
                full_target=avg,
                block_index=bi,
                goal=goal_n,
                bmr=float(nt.bmr),
                gender=gender,
                n_phases=len(ranges),
            )
        prev_avg = avg
        signed_kg_week = (int(avg) - int(nt.tdee)) * 7.0 / KCAL_PER_KG
        span = max(1, week_to - week_from + 1)
        nt = targets_for_calories(
            nt, goal=goal_n, weight_kg=block_weight, target_calories=avg
        )
        flags = None
        if week_ranges and experience_level is not None:
            from app.services.workout_generation.phase_knowledge import flags_for_phase

            flags = flags_for_phase(experience_level, bi + 1, goal=goal_n)
        schedule = build_weekly_calorie_schedule(
            goal=goal_n,
            avg_target=avg,
            split_roles=split_roles,
            gender=gender,
            weight_kg=block_weight,
            bmr=float(nt.bmr),
            base=nt,
            carb_cycle=bool(flags and flags.want_carb_cycle),
            refeed=bool(
                flags
                and flags.want_refeed
                and goal_n == "lose_weight"
            ),
        )
        blocks.append(
            NutritionBlock(
                block_index=bi,
                week_from=week_from,
                week_to=week_to,
                projected_weight_kg=round(block_weight, 1),
                targets=nt,
                schedule=schedule,
            )
        )
        pw = max(30.0, block_weight + signed_kg_week * span)
    return blocks


def deload_week_avg_target(*, goal: str, block_avg: int, tdee: int) -> int:
    """Cut: nudge deload week toward maintenance; bulk/maintain: keep block avg."""
    goal_n = (goal or "maintain").lower()
    if goal_n != "lose_weight":
        return int(block_avg)
    # Blend 70% TDEE + 30% deficit avg — soft recovery without undoing the cut.
    blended = int(round(0.7 * int(tdee) + 0.3 * int(block_avg)))
    return max(int(block_avg), min(int(tdee), blended))


def split_role_category(split_role: str | None) -> SessionKind:
    role = (split_role or "").lower().strip().replace("-", "_").replace(" ", "_")
    if role in _CARDIO_ROLES:
        return "cardio"
    if role in _FULLBODY_ROLES:
        return "fullbody"
    if role in _STRENGTH_ROLES or role:
        return "strength"
    return "strength"


def _multiplier(goal: str, kind: SessionKind) -> float:
    table = _CALORIE_MULTIPLIERS.get(goal.lower(), _CALORIE_MULTIPLIERS["maintain"])
    return table.get(kind, 1.0)


def targets_for_calories(
    base: NutritionTargets,
    *,
    goal: str,
    weight_kg: float,
    target_calories: int,
) -> NutritionTargets:
    protein, carbs, fat = _macros_for(goal, weight_kg, int(target_calories))
    meals = 4 if target_calories >= 1800 else 3
    goal_n = (goal or "maintain").lower()
    if goal_n in {"lose_weight", "gain_weight", "gain_muscle"}:
        kg = round((int(target_calories) - int(base.tdee)) * 7.0 / KCAL_PER_KG, 3)
    else:
        kg = base.kg_per_week
    return NutritionTargets(
        bmr=base.bmr,
        tdee=base.tdee,
        target_calories=int(target_calories),
        protein_g=protein,
        carbs_g=carbs,
        fat_g=fat,
        meals_per_day=meals,
        kg_per_week=kg,
        delta_kcal=int(target_calories) - base.tdee,
        clamped=base.clamped,
        notes_vi=base.notes_vi,
    )


def _fat_bounds(weight_kg: float, target: int) -> tuple[float, float]:
    """Hard fat floor and 30% cap. The cap wins when both cannot fit."""
    safe_target = max(int(target), 1)
    cap = 0.30 * safe_target / 9.0
    floor = max(0.6 * float(weight_kg), 0.20 * safe_target / 9.0)
    if floor > cap:
        floor = cap
    return floor, cap


def _shift_carbs(nt: NutritionTargets, *, carb_mult: float, weight_kg: float) -> NutritionTargets:
    """Move carbs, then put fat back inside the same floor and cap as _macros_for."""
    protein = nt.protein_g
    fat_floor, fat_cap = _fat_bounds(weight_kg, nt.target_calories)
    carbs = max(0.0, nt.carbs_g * carb_mult)
    remain = float(nt.target_calories) - protein * 4 - carbs * 4
    fat = remain / 9.0
    fat = min(fat_cap, max(fat_floor, fat))
    carbs = max(0.0, (float(nt.target_calories) - protein * 4 - fat * 9) / 4)
    return NutritionTargets(
        bmr=nt.bmr,
        tdee=nt.tdee,
        target_calories=nt.target_calories,
        protein_g=protein,
        carbs_g=round(carbs, 1),
        fat_g=round(fat, 1),
        meals_per_day=nt.meals_per_day,
        kg_per_week=nt.kg_per_week,
        delta_kcal=nt.delta_kcal,
        clamped=nt.clamped,
        notes_vi=nt.notes_vi,
    )


def _refeed_day_calories(
    train_kcals: list[int],
    rest_kcal: int,
    rest_days: int,
    *,
    avg_target: int,
    tdee: int,
    floor: int,
) -> tuple[list[int], int]:
    """Raise one training day by at most +250, and take that surplus from the other days."""
    if not train_kcals:
        return train_kcals, rest_kcal
    current = train_kcals[0]
    desired = max(current, min(int(tdee), int(avg_target) + 250))
    others = 6
    if others <= 0:
        return train_kcals, rest_kcal
    lowest_others = 7 * int(avg_target) - int(floor) * others
    desired = min(desired, max(current, lowest_others))
    desired = max(int(floor), desired)
    budget = 7 * int(avg_target) - desired
    each = budget // others
    rem = budget - each * others
    new_train = list(train_kcals)
    new_train[0] = desired
    for i in range(1, len(new_train)):
        new_train[i] = each
    new_rest = each if rest_days > 0 else rest_kcal
    if len(new_train) > 1:
        new_train[-1] += rem
    elif rest_days > 0:
        # One rest calorie applies to every rest day, so the remainder stays on the refeed day.
        capped = min(int(tdee), int(avg_target) + 250)
        if desired + rem <= capped:
            new_train[0] = desired + rem
        else:
            each_up = (budget + rest_days - 1) // rest_days
            new_rest = max(int(floor), each_up)
            new_train[0] = 7 * int(avg_target) - rest_days * new_rest
    else:
        new_train[0] += rem
    return new_train, new_rest


def build_weekly_calorie_schedule(
    *,
    goal: str,
    avg_target: int,
    split_roles: list[str | None],
    gender: str,
    weight_kg: float,
    bmr: float,
    base: NutritionTargets,
    carb_cycle: bool = False,
    refeed: bool = False,
) -> WeeklyCalorieSchedule:
    """Balance training vs rest calories so 7-day sum equals 7 * avg_target."""
    goal_n = (goal or "maintain").lower()
    sessions = len(split_roles)
    rest_days = max(0, 7 - sessions)

    kinds: list[SessionKind] = [split_role_category(r) for r in split_roles]
    train_raw = [avg_target * _multiplier(goal_n, k) for k in kinds]
    if rest_days > 0:
        rest_raw = (7 * avg_target - sum(train_raw)) / rest_days
    else:
        rest_raw = avg_target * _multiplier(goal_n, "rest")

    train_kcals = [max(1, int(round(v))) for v in train_raw]
    rest_kcal = max(1, int(round(rest_raw))) if rest_days > 0 else int(round(rest_raw))

    target_total = 7 * avg_target
    total = sum(train_kcals) + rest_days * rest_kcal
    if total != target_total and train_kcals:
        remainder = target_total - total
        train_kcals[-1] = max(1, train_kcals[-1] + remainder)
        total = sum(train_kcals) + rest_days * rest_kcal
        if total != target_total and rest_days > 0:
            rest_kcal = max(1, rest_kcal + (target_total - total) // rest_days)

    if refeed and train_kcals:
        train_kcals, rest_kcal = _refeed_day_calories(
            train_kcals,
            rest_kcal,
            rest_days,
            avg_target=int(avg_target),
            tdee=int(base.tdee),
            floor=_kcal_floor(gender, bmr),
        )

    training: list[DayCalorieTarget] = []
    for role, kind, kcal in zip(split_roles, kinds, train_kcals):
        training.append(
            DayCalorieTarget(
                split_role=role,
                session_kind=kind,
                targets=targets_for_calories(
                    base, goal=goal_n, weight_kg=weight_kg, target_calories=kcal
                ),
            )
        )

    rest_targets = targets_for_calories(
        base, goal=goal_n, weight_kg=weight_kg, target_calories=rest_kcal
    )
    if carb_cycle:
        train_mult = 1.08 if goal_n in {"gain_weight", "gain_muscle"} else 1.18
        rest_mult = 0.95 if goal_n in {"gain_weight", "gain_muscle"} else 0.82
        training = [
            DayCalorieTarget(
                split_role=row.split_role,
                session_kind=row.session_kind,
                targets=_shift_carbs(row.targets, carb_mult=train_mult, weight_kg=weight_kg),
            )
            for row in training
        ]
        rest_targets = _shift_carbs(rest_targets, carb_mult=rest_mult, weight_kg=weight_kg)
    if refeed and training:
        first = training[0]
        bumped = _shift_carbs(first.targets, carb_mult=1.20, weight_kg=weight_kg)
        training[0] = DayCalorieTarget(
            split_role=first.split_role,
            session_kind=first.session_kind,
            targets=bumped,
        )
    return WeeklyCalorieSchedule(
        avg_target=int(avg_target),
        training=tuple(training),
        rest=rest_targets,
        rest_days_per_week=rest_days,
    )


def activity_factor(activity: str) -> float:
    return ACTIVITY_FACTORS.get((activity or "").lower(), 1.375)


LOSS_WEEKLY_PCT_MIN = 0.005
LOSS_WEEKLY_PCT_MAX = 0.01
LOSS_WEEKLY_KG_ABS_MIN = 0.2
LOSS_WEEKLY_KG_ABS_MAX = 1.5
GAIN_WEEKLY_PCT_MIN = 0.0025
GAIN_WEEKLY_PCT_DEFAULT = 0.005
GAIN_WEEKLY_PCT_MAX = 0.0075
GAIN_WEEKLY_KG_ABS_MIN = 0.1
GAIN_WEEKLY_KG_ABS_MAX = 1.5


def _payload_weight_kg(payload: dict[str, Any]) -> float | None:
    raw = payload.get("weight_kg")
    if raw in (None, ""):
        return None
    try:
        weight = float(raw)
    except (TypeError, ValueError):
        return None
    if weight <= 0:
        return None
    return weight


def _round_weekly_kg(kg: float) -> float:
    return round(kg * 20) / 20


def parse_kg_per_week(payload: dict[str, Any], *, goal: str) -> float:
    raw = payload.get("kg_per_week")
    if goal == "lose_weight":
        weight = _payload_weight_kg(payload)
        if weight is not None:
            lo = max(LOSS_WEEKLY_KG_ABS_MIN, _round_weekly_kg(weight * LOSS_WEEKLY_PCT_MIN))
            hi = min(LOSS_WEEKLY_KG_ABS_MAX, _round_weekly_kg(weight * LOSS_WEEKLY_PCT_MAX))
            if hi < lo:
                hi = lo
            default = max(lo, min(hi, _round_weekly_kg(weight * 0.0075)))
        else:
            # Không có cân nặng: giữ khung kg cũ để tương thích test / payload thiếu.
            default, lo, hi = 0.5, 0.5, 1.0
    elif goal in {"gain_weight", "gain_muscle"}:
        weight = _payload_weight_kg(payload)
        default_pct = GAIN_WEEKLY_PCT_MIN if goal == "gain_muscle" else GAIN_WEEKLY_PCT_DEFAULT
        if weight is not None:
            lo = max(GAIN_WEEKLY_KG_ABS_MIN, _round_weekly_kg(weight * GAIN_WEEKLY_PCT_MIN))
            hi = min(GAIN_WEEKLY_KG_ABS_MAX, _round_weekly_kg(weight * GAIN_WEEKLY_PCT_MAX))
            if hi < lo:
                hi = lo
            default = max(lo, min(hi, _round_weekly_kg(weight * default_pct)))
        else:
            default, lo, hi = (0.25, 0.25, 0.75) if goal == "gain_muscle" else (0.5, 0.25, 0.75)
    else:
        return 0.0
    try:
        rate = float(raw) if raw not in (None, "") else default
    except (TypeError, ValueError):
        rate = default
    return max(lo, min(hi, rate))


def _kg_adjustment(goal: str, payload: dict[str, Any]) -> int:
    """Signed kcal/day from the chosen weekly rate, before surplus floor and cap."""
    if goal == "lose_weight":
        return -int(round(parse_kg_per_week(payload, goal=goal) * KCAL_PER_KG / 7))
    if goal in {"gain_weight", "gain_muscle"}:
        return int(round(parse_kg_per_week(payload, goal=goal) * KCAL_PER_KG / 7))
    return 0


def desired_calorie_adjustment(goal: str, payload: dict[str, Any]) -> int:
    raw = _kg_adjustment(goal, payload)
    if goal == "gain_muscle":
        raw = max(GAIN_MUSCLE_MIN_SURPLUS, raw)
    if goal in {"gain_weight", "gain_muscle"}:
        raw = min(MAX_SURPLUS_KCAL, raw)
    return raw


def _macros_for(goal: str, weight: float, target: int) -> tuple[float, float, float]:
    """Protein and fat by goal. Carbs take the remainder. Fat cap wins over the fat floor."""
    goal_n = (goal or "maintain").lower()
    safe_target = max(int(target), 1)
    if goal_n in {"gain_weight", "gain_muscle"}:
        protein = weight * 2.0
        fat = max(weight * 0.9, 0.22 * safe_target / 9.0)
    else:
        protein = weight * 1.8
        fat = max(weight * 0.8, 0.20 * safe_target / 9.0)
    protein = max(weight * 1.6, min(weight * 2.0, protein))
    fat_floor, fat_cap = _fat_bounds(weight, safe_target)
    fat = min(fat_cap, max(fat_floor, fat))

    carb_floor = min(weight * 1.5, 0.20 * safe_target / 4.0)
    carb_floor = max(carb_floor, min(40.0, 0.15 * safe_target / 4.0))
    while protein * 4 + fat * 9 + carb_floor * 4 > safe_target + 0.5 and protein > weight * 1.6 + 0.05:
        protein = max(weight * 1.6, protein - 0.1)
    while protein * 4 + fat * 9 + carb_floor * 4 > safe_target + 0.5 and carb_floor > 0:
        carb_floor = max(0.0, carb_floor - 0.5)
    carbs = max(carb_floor, (safe_target - protein * 4 - fat * 9) / 4)
    protein_r = round(protein, 1)
    fat_r = round(fat, 1)
    carbs_r = round(carbs, 1)
    drift = safe_target - (protein_r * 4 + fat_r * 9 + carbs_r * 4)
    carbs_r = round(max(0.0, carbs_r + drift / 4.0), 1)
    return protein_r, carbs_r, fat_r


def estimate_targets(payload: dict[str, Any]) -> NutritionTargets | None:
    if payload.get("weight_kg") in (None, "") or payload.get("height_cm") in (None, ""):
        return None
    gender = (payload.get("gender") or "male").lower()
    if gender not in {"male", "female"}:
        gender = "male"
    weight = float(payload.get("weight_kg") or 65)
    height = float(payload.get("height_cm") or 170)
    raw_age = payload.get("age")
    age = 25 if raw_age in (None, "") else int(raw_age)
    if gender == "female":
        bmr = 10 * weight + 6.25 * height - 5 * age - 161
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    tdee = int(bmr * activity_factor(str(payload.get("activity") or "moderate")))
    tdee += exercise_kcal_per_day(
        weight,
        payload.get("sessions_per_week"),
        payload.get("session_minutes"),
    )
    goal = (payload.get("goal") or "maintain").lower()
    requested = _kg_adjustment(goal, payload)
    desired = desired_calorie_adjustment(goal, payload)
    raw_target = max(1, tdee + desired)
    if goal in {"gain_weight", "gain_muscle"}:
        raw_target = min(tdee + MAX_SURPLUS_KCAL, max(tdee, raw_target))
    elif goal == "lose_weight":
        raw_target = min(tdee, raw_target)
    else:
        raw_target = tdee
    floor = _kcal_floor(gender, bmr)
    target = max(floor, raw_target)
    clamped = int(target) != int(max(1, tdee + requested))

    protein, carbs, fat = _macros_for(goal, weight, target)
    meals = 4 if target >= 1800 else 3
    if goal in {"lose_weight", "gain_weight", "gain_muscle"}:
        kg = round((int(target) - tdee) * 7.0 / KCAL_PER_KG, 3)
    else:
        kg = None

    return NutritionTargets(
        bmr=int(bmr),
        tdee=tdee,
        target_calories=int(target),
        protein_g=protein,
        carbs_g=carbs,
        fat_g=fat,
        meals_per_day=meals,
        kg_per_week=kg,
        delta_kcal=int(target) - tdee,
        clamped=clamped,
        notes_vi=(),
    )
