"""Pin the fitness-test lift for bands and dumbbells, and script bar/rings days."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.entities import Equipment, Exercise, ExerciseEquipment, MuscleGroup
from app.schemas.plans import PlanDayIn, PlanExerciseIn
from app.services.workout_generation.focus import (
    extra_focus_kind,
    normalize_focus_areas,
    sixty_push_pull_kinds,
)
from app.services.workout_generation.load_estimate import infer_test_kit
from app.services.workout_generation.shortlist import ShortlistItem
from app.services.workout_generation.split_map import normalize_split_role

# (name_en, name_vi) candidates, first hit in the catalog wins.
_DB_PUSH = [("Dumbbell Bench Press", "Đẩy ngực tạ đơn")]
_DB_PULL = [("Dumbbell Row Bilateral", "Chèo tạ đơn hai tay")]
_DB_LEGS = [("Dumbbell Goblet Squat", "Ngồi xổm ôm tạ đơn")]
_DB_FRONT = [
    ("Dumbbell Lateral Raise", "Nâng tay ngang tạ đơn"),
    ("Dumbbell Seated Overhead Press", "Đẩy vai ngồi tạ đơn"),
    ("Dumbbell Front Raise", "Nâng vai trước tạ đơn"),
]
_DB_TRI = [
    ("Dumbbell Skullcrusher", "Đập tạ sau đầu tạ đơn"),
    ("Dumbbell Seated Overhead Tricep Extension", "Duỗi tay sau ngồi tạ đơn"),
    ("Dumbbell Tricep Kickback", "Đá tay sau tạ đơn"),
]
_DB_FLY = [
    ("Dumbbell Chest Fly", "Ép ngực tạ đơn"),
    ("Dumbbell Incline Bench Press", "Đẩy ngực dốc lên tạ đơn"),
    ("Dumbbell Incline Chest Fly", "Ép ngực dốc lên tạ đơn"),
    ("Dumbbell Decline Bench Press", "Đẩy ngực dốc xuống tạ đơn"),
]
_DB_REAR = [
    ("Dumbbell Seated Rear Delt Fly", "Mở vai sau ngồi tạ đơn"),
    ("Dumbbell Rear Delt Fly", "Mở vai sau tạ đơn"),
]
_DB_BI = [
    ("Dumbbell Curl", "Cuốn tay tạ đơn"),
    ("Dumbbell Hammer Curl", "Cuốn tay kiểu búa tạ đơn"),
    ("Dumbbell Concentration Curl", "Cuốn tay tập trung tạ đơn"),
]
_DB_ROW2 = [
    ("Dumbbell Row Unilateral", "Chèo tạ đơn một tay"),
    ("Dumbbell Single Arm Row", "Chèo tạ đơn một tay"),
    ("Chest-Supported Dumbbell Row", "Chèo tạ đơn tựa ngực"),
]
_DB_HINGE = [
    ("Kickstand Dumbbell Romanian Deadlift", "Nhấc tạ đơn gập hông chân trụ"),
    ("Dumbbell Deadlift", "Nhấc tạ đơn từ đất"),
    ("Single-Leg Dumbbell Romanian Deadlift", "Kéo tạ đơn kiểu Romania một chân"),
]
_DB_QUAD = [
    [
        ("Dumbbell Lateral Lunge", "Chùng chân sang ngang tạ đơn"),
        ("Bodyweight Alternating Lateral Lunge", "Chùng chân sang ngang xen kẽ"),
    ],
    [("Dumbbell Step-Up (Low)", "Bước lên bục thấp tạ đơn")],
    [("Dumbbell Sumo Squat", "Ngồi xổm chân rộng tạ đơn")],
    [("Dumbbell Front Squat", "Ngồi xổm tạ đơn trước ngực")],
]
_DB_HAM = [
    [("Dumbbell Leg Curl", "Cuốn đùi sau tạ đơn")],
    [("Dumbbell Hamstring Curl", "Cuốn đùi sau")],
    [("Hip Hinge Speed Romanian Deadlift", "Nhấc tạ gập hông nhanh")],
    [("Kickstand Dumbbell Romanian Deadlift", "Nhấc tạ đơn gập hông chân trụ")],
    [("Dumbbell Deadlift", "Nhấc tạ đơn từ đất")],
]
_DB_CALF = [("Seated Calf Raise", "Nhón bắp chân ngồi")]
_DB_SUMO_FILL = [
    ("Dumbbell Sumo Squat", "Ngồi xổm chân rộng tạ đơn"),
    ("Dumbbell Step-Up (Low)", "Bước lên bục thấp tạ đơn"),
    ("Dumbbell Front Squat", "Ngồi xổm tạ đơn trước ngực"),
    ("Dumbbell Hip Thrust", "Đẩy hông tạ đơn"),
]
_BAND_PUSH = [("Band Chest Press", "Đẩy ngực với dây kháng lực")]
_BAND_PULL = [("Band Seated Pulldown", "Kéo xô ngồi với dây")]
_BAND_LEGS = [("Band Squat", "Ngồi xổm với dây")]
_BAND_QUAD = [("Band Lunge", "Chùng chân với dây kháng lực")]
_BAND_FRONT = [
    ("Band Front Raise", "Nâng tay trước với dây"),
    ("Band Lateral Raise", "Nâng tay ngang với dây"),
    ("Band Single Arm Lateral Raise", "Nâng tay ngang một tay với dây"),
]
_BAND_SHOULDER_LATER = [
    ("Band Overhead Press", "Đẩy vai trên đầu với dây"),
    ("Band Lateral Raise", "Nâng tay ngang với dây"),
    ("Band Single Arm Lateral Raise", "Nâng tay ngang một tay với dây"),
]
_BAND_TRI = [
    ("Band Tricep Pushdown", "Đẩy tay sau với dây"),
    ("Band Tricep Kickback", "Đá tay sau với dây"),
]
_BAND_FLY = [("Band Chest Fly", "Ép ngực với dây")]
_BAND_REAR = [
    ("Band Reverse Fly", "Bay vai sau với dây"),
    ("Band Pull-Apart", "Kéo dây tách"),
    ("Band Shrug", "Nhún vai với dây"),
]
_BAND_BI = [("Band Curl", "Cuốn tay với dây")]
_BAND_ROW2 = [("Band Row", "Chèo với dây"), ("Band Seated Row", "Chèo ngồi với dây")]
_BAND_HINGE = [
    ("Band Romanian Deadlift", "Nhấc tạ gập hông với dây"),
    ("Band Pull-Through", "Kéo dây qua háng"),
    ("Band Deadlift", "Kéo dây từ sàn"),
]
_BAND_HAM = [("Band Leg Curl", "Cuốn đùi sau với dây")]
_BAND_CALF = [
    ("Standing Calf Raise", "Nhón bắp chân đứng"),
    ("Bodyweight Calf Raise", "Nhón bắp chân"),
    ("Calf Raise", "Nhón bắp chân"),
]

_RING_PUSH = [("Ring Push-Up", "Chống đẩy vòng")]
_FLOOR_PUSH = [("Push Up", "Chống đẩy")]
_WALL_PUSH = [("Wall Push-up", "Chống đẩy tường")]
_KNEE_PUSH = [
    ("Bodyweight Knee Push Ups", "Chống đẩy chống gối"),
    ("Knee Push-up", "Chống đẩy quỳ gối"),
    ("Knee Push Ups", "Chống đẩy gối"),
]
_EASY_PUSH = [*_WALL_PUSH, *_KNEE_PUSH]
_RING_DIP = [("Ring Dip", "Hít vòng")]
_PIKE = [
    ("Pike Push-Up", "Chống đẩy pike"),
    ("Elevated Pike Push-Up", "Chống đẩy pike chân cao"),
]
_RING_TRI = [
    ("Ring Triceps Extension", "Duỗi tay sau vòng"),
    ("Diamond Push Ups", "Chống đẩy kim cương"),
]
_EASY_TRI = [("Ring Triceps Extension", "Duỗi tay sau vòng")]
_RING_FLY = [("Ring Chest Fly", "Ép ngực vòng")]
_INCLINE_PUSH = [("Incline Push Up", "Chống đẩy tay trên ghế")]
_BAR_PULL = [("Pull Ups", "Hít xà"), ("Ring Pull-Up", "Kéo xà vòng")]
_RING_ROW = [("Ring Row", "Chèo vòng")]
_REAR = [("Ring Rear Delt Fly", "Bay vai sau vòng"), ("Ring Face Pull", "Kéo mặt vòng")]
_RING_BI = [
    ("Ring Biceps Curl", "Cuốn tay trước vòng"),
    ("Chin-Up", "Hít xà úp"),
]
_RING_BI_CURL = [("Ring Biceps Curl", "Cuốn tay trước vòng")]
_ROW_EXTRA = [
    ("Ring Row", "Chèo vòng treo"),
    ("Pull Ups", "Hít xà"),
    ("Ring Pull-Up", "Hít xà vòng treo"),
]
_SQUAT = [
    ("Bodyweight Squat", "Ngồi xổm không tạ"),
    ("Bodyweight Box Squat", "Ngồi xổm xuống hộp"),
    ("Bodyweight Alternating Reverse Lunges", "Chùng chân sau xen kẽ"),
]
_BULGARIAN = [("Bulgarian Ring Squat", "Squat Bulgaria vòng treo")]
_HAM = [("Ring Hamstring Curl", "Cuốn đùi sau vòng")]
_HINGE = [("Glute Bridge", "Cầu mông"), ("Single Leg Glute Bridge", "Cầu mông một chân")]
_CALF = [
    ("Standing Calf Raise", "Nhón bắp chân đứng"),
    ("Bodyweight Calf Raise", "Nhón bắp chân"),
    ("Calf Raise", "Nhón bắp chân"),
]
_BW_LEG_EXTRA = [
    ("Walking Lunge", "Bước tới"),
    ("Bodyweight Alternating Reverse Lunges", "Chùng chân sau xen kẽ"),
    ("Glute Bridge", "Cầu mông"),
    ("Standing Calf Raise", "Nhón bắp chân đứng"),
    ("Single Leg Glute Bridge", "Cầu mông một chân"),
]
# Challenge bar+rings leg finisher, one per week across the whole plan.
_BW_LEG_WEEK = [
    ("Glute Bridge", "Cầu mông"),
    ("Frog Pump", "Bơm mông tư thế ếch"),
    ("Pause Squat", "Ngồi xổm dừng dưới"),
    ("Bulgarian Split Squat", "Ngồi xổm chân sau kê ghế"),
]
_ABS = [
    ("Dead Bug", "Bọ chết"),
    ("Hand Plank", "Plank chống tay"),
    ("Bodyweight Russian Twist", "Xoay người"),
]
_FRONT_PLANK = [("Front Plank on Elbows", "Plank chống khuỷu")]
_ABS_EXTRA = [
    ("Dead Bug", "Nằm ngửa giơ tay chân"),
    ("Elbow Side Plank", "Chống người nghiêng chống khuỷu"),
    ("V-Up", "Gập bụng hai đầu"),
    ("Bodyweight Russian Twist", "Xoay người"),
]
_BW_ABS = [
    ("Dead Bug", "Bọ chết"),
    ("Front Plank on Elbows", "Plank chống khuỷu"),
    ("Hand Plank", "Plank chống tay"),
    ("Bodyweight Russian Twist", "Xoay người"),
]
_DB_GLUTE = [
    ("Dumbbell Hip Thrust", "Đẩy hông tạ đơn"),
    ("Glute Bridge", "Cầu mông"),
    ("Single Leg Glute Bridge", "Cầu mông một chân"),
]
_BAND_GLUTE = [
    ("Band Hip Thrust", "Đẩy hông với dây"),
    ("Band Glute Kickback", "Đá mông với dây"),
    ("Glute Bridge", "Cầu mông"),
    ("Single Leg Glute Bridge", "Cầu mông một chân"),
]
_CARDIO_INTERVAL = [
    ("Jumping Jack", "Nhảy dang chân"),
    ("Running Intervals", "Chạy ngắt quãng"),
    ("Mountain Climber", "Leo núi tại chỗ"),
]
_FOCUS_ABS_PAIR = [
    ("Bodyweight Russian Twist", "Xoay người"),
    ("Dead Bug", "Nằm ngửa giơ tay chân"),
]
_CARDIO_RUN = [("Trail Run", "Chạy bền")]


def resistance_slot_count(session_minutes: int | None) -> int:
    """Home resistance slots. Unknown minutes stay at the 3-slot frame; 45/60 stay at 5."""
    if session_minutes is None:
        return 3
    from app.services.schedule_spec_master import session_frame

    return int(session_frame(int(session_minutes)).get("kitResistanceSlots") or 5)


def _baseline_int(baseline: dict[str, Any] | None, key: str) -> int | None:
    if not isinstance(baseline, dict) or key not in baseline:
        return None
    raw = baseline.get(key)
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _cycle(options: list[tuple[str, str]], month: int) -> list[tuple[str, str]]:
    """Keep the same muscle, start at a different exercise each month."""
    if len(options) < 2:
        return list(options)
    i = int(month) % len(options)
    return options[i:] + options[:i]


def _pick_month(
    groups: list[list[tuple[str, str]]], month: int
) -> list[tuple[str, str]]:
    if not groups:
        return []
    return list(groups[int(month) % len(groups)])


def _month_index(day_number: int | None) -> int:
    return max(0, int(day_number or 1) - 1) // 28


def _variety_index(day_number: int | None, explicit: int | None) -> int:
    if explicit is not None:
        return max(0, int(explicit))
    return max(0, (int(day_number or 1) - 1) // 3)


def _insert_kind(base: list[str], extra: str) -> list[str]:
    out = list(base)
    last = max((i for i, kind in enumerate(out) if kind == extra), default=None)
    if last is None:
        out.append(extra)
    else:
        out.insert(last + 1, extra)
    return out


def _thirty_challenge_kinds(
    location: str,
    role: str | None,
    *,
    variety_odd: bool = False,
) -> list[str]:
    """Three force slots for an exact 30-minute challenge day. Anchor stays first."""
    key = normalize_split_role(role)
    loc = str(location or "").strip().lower()
    if key == "push":
        return ["chest", "shoulder", "triceps"]
    if key == "pull":
        return ["back", "rear", "biceps"]
    if key == "upper":
        if variety_odd:
            return ["back", "chest", "biceps"]
        return ["chest", "back", "shoulder"]
    if key in {"legs", "lower"}:
        if loc == "resistance_band" or loc == "band":
            return ["legs", "quad", "hinge"]
        return ["legs", "quad", "ham"]
    return []


def challenge_strength_kinds(role: str | None, phase_index: int) -> list[str]:
    """Fixed force-slot kinds for a 100-day phase. Test lift is always first."""
    key = str(role or "").strip().lower()
    extra = max(0, min(2, int(phase_index))) >= 1
    if key == "push":
        return (
            ["chest", "chest", "shoulder", "shoulder", "triceps"]
            if extra
            else ["chest", "chest", "shoulder", "triceps"]
        )
    if key == "pull":
        return (
            ["back", "back", "rear", "rear", "biceps"]
            if extra
            else ["back", "back", "rear", "biceps"]
        )
    if key in {"legs", "lower"}:
        return ["legs", "quad", "ham"] if extra else ["legs", "quad"]
    if key == "upper":
        return (
            ["chest", "back", "shoulder", "back", "biceps"]
            if extra
            else ["chest", "back", "shoulder", "biceps"]
        )
    return []


def challenge_strength_slots(
    role: str | None,
    phase_index: int,
    session_minutes: int | None = None,
) -> int:
    if session_minutes is not None:
        from app.services.schedule_spec_master import session_frame

        if session_frame(int(session_minutes)).get("lockSets"):
            return len(_thirty_challenge_kinds("dumbbell", role))
    kinds = challenge_strength_kinds(role, phase_index)
    if kinds:
        return len(kinds)
    return 5 if max(0, min(2, int(phase_index))) >= 1 else 4


def challenge_finisher_kind(phase_index: int | None, week_day_index: int) -> str:
    """P1 both abs+cardio; P2/P3 alternate by session order in the week."""
    try:
        phase = 0 if phase_index is None else int(phase_index)
    except (TypeError, ValueError):
        phase = 0
    if phase <= 0:
        return "both"
    try:
        idx = int(week_day_index)
    except (TypeError, ValueError):
        idx = 0
    return "abs" if idx % 2 == 0 else "cardio"


def kit_kind_list(
    kit: str,
    role: str,
    slots: int,
    focus_keys: list[str] | None = None,
    phase_index: int | None = None,
    session_minutes: int | None = None,
    variety_odd: bool = False,
) -> list[str]:
    """Default 45/60 kit layout; 60-minute extra isolation follows focus.

    Pass ``phase_index`` for the 100-day challenge (P1 four force slots, P2/P3 five).
    ``phase_index=None`` keeps the legacy 2-2-1 list even when ``slots`` is 4.
    Exact 30 minutes uses its own 3-kind list even when a phase is set.
    """
    if session_minutes is not None:
        from app.services.schedule_spec_master import session_frame

        if session_frame(int(session_minutes)).get("lockSets"):
            return _thirty_challenge_kinds(kit, role, variety_odd=variety_odd)
    n = max(1, int(slots))
    key = str(role or "").strip().lower()
    loc = str(kit or "").strip().lower()
    if phase_index is not None:
        kinds = challenge_strength_kinds(role, phase_index)
        if kinds:
            extra = max(0, min(2, int(phase_index))) >= 1
            if loc == "band" and key in {"legs", "lower"}:
                return (
                    ["legs", "quad", "ham", "hinge", "glute"]
                    if extra
                    else ["legs", "quad", "hinge", "glute"]
                )
            if loc == "bar_rings" and key == "push" and extra:
                return ["chest", "chest", "shoulder", "chest", "triceps"]
            if loc == "dumbbell" and key in {"legs", "lower"}:
                out = list(kinds)
                if len(out) < 3:
                    out.append("hinge")
                if extra:
                    out.append("calf")
                return out
            if loc == "dumbbell" and key == "pull" and extra:
                return ["back", "back", "rear", "row_support", "biceps"]
            if loc == "bar_rings" and key in {"legs", "lower"}:
                return ["legs", "quad", "ham", "bw"]
            return kinds
    if key == "push":
        base = ["chest", "shoulder", "triceps"]
        default_extra = "chest"
    elif key == "pull":
        base = ["back", "rear", "biceps"]
        default_extra = "back"
    elif key in {"legs", "lower"}:
        if loc == "band":
            base = ["legs", "quad", "hinge"]
            default_extra = "glute"
        elif loc in {"dumbbell", "bar_rings"}:
            base = ["legs", "quad", "ham"]
            default_extra = "calf"
        else:
            base = ["legs", "hinge", "calf"]
            default_extra = "calf"
    elif key == "upper":
        base = ["chest", "back", "shoulder"]
        default_extra = "biceps"
    else:
        return []
    if n < 3:
        if key in {"legs", "lower"} and loc == "dumbbell":
            return ["legs", "ham"][:n]
        return base[:n]
    if n == 3:
        return base[:n]
    extra = extra_focus_kind(key, normalize_focus_areas(focus_keys))
    sixty = sixty_push_pull_kinds(key, extra)
    if sixty:
        return sixty
    if n >= 5 and key in {"legs", "lower"}:
        if loc == "band":
            return ["legs", "quad", "ham", "hinge", "glute"]
        if loc in {"dumbbell", "bar_rings"}:
            return ["legs", "quad", "ham", "glute", "calf"]
        return ["legs", "hinge", "glute", "ham", "calf"]
    if n >= 5 and key == "upper":
        return ["chest", "back", "back", "shoulder", "biceps"]
    if key in {"legs", "lower"}:
        extra = default_extra
    else:
        extra = extra or default_extra
    return _insert_kind(base, extra)[:n]


def gear_plan(
    kit: str,
    role: str,
    slots: int,
    month: int = 0,
    focus_keys: list[str] | None = None,
    phase_index: int | None = None,
    session_minutes: int | None = None,
    variety_odd: bool = False,
) -> list[tuple[str, list[tuple[str, str]]]]:
    """Ordered (muscle, name candidates). The test lift stays; the rest rotate by month."""
    if kit == "dumbbell":
        bank = {
            "chest": [_DB_PUSH, _cycle(_DB_FLY, month)],
            "shoulder": [_cycle(_DB_FRONT, month)],
            "triceps": [_cycle(_DB_TRI, month)],
            "back": [_DB_PULL, _cycle(_DB_ROW2, month)],
            "row_support": [
                [
                    ("Chest-Supported Dumbbell Row", "Chèo tạ đơn tựa ngực"),
                    ("Dumbbell Row Unilateral", "Chèo tạ đơn một tay"),
                ]
            ],
            "rear": [_cycle(_DB_REAR, month)],
            "biceps": [_cycle(_DB_BI, month)],
            "legs": [_DB_LEGS],
            "quad": [_pick_month(_DB_QUAD, month)],
            "ham": [_pick_month(_DB_HAM, month)],
            "sumo": [_DB_SUMO_FILL],
            "calf": [_DB_CALF],
            "glute": [_cycle(_DB_GLUTE, month)],
            "hinge": [_DB_HINGE],
        }
    elif kit == "band":
        shoulder = [_cycle(_BAND_FRONT, month)]
        if phase_index is not None and int(phase_index) >= 1:
            shoulder = [_cycle(_BAND_SHOULDER_LATER, month)]
        bank = {
            "chest": [_BAND_PUSH, _cycle(_BAND_FLY, month)],
            "shoulder": shoulder,
            "triceps": [_cycle(_BAND_TRI, month)],
            "back": [_BAND_PULL, _cycle(_BAND_ROW2, month)],
            "rear": [_cycle(_BAND_REAR, month)],
            "biceps": [_cycle(_BAND_BI, month)],
            "legs": [_BAND_LEGS],
            "quad": [_cycle(_BAND_QUAD, month)],
            "ham": [_cycle(_BAND_HAM, month)],
            "calf": [_cycle(_BAND_CALF, month)],
            "glute": [_cycle(_BAND_GLUTE, month)],
            "hinge": [_cycle(_BAND_HINGE, month)],
        }
    else:
        return []
    kinds = kit_kind_list(
        kit,
        role,
        slots,
        focus_keys,
        phase_index=phase_index,
        session_minutes=session_minutes,
        variety_odd=variety_odd,
    )
    seen: dict[str, int] = {}
    out: list[tuple[str, list[tuple[str, str]]]] = []
    for kind in kinds:
        options = bank.get(kind) or []
        idx = seen.get(kind, 0)
        seen[kind] = idx + 1
        cands = options[min(idx, len(options) - 1)] if options else []
        if idx and len(options) == 1:
            cands = _cycle(cands, month + idx)
        out.append((kind, list(cands or [])))
    return out


def gear_main_slots(
    kit: str,
    role: str,
    slots: int,
    month: int = 0,
    focus_keys: list[str] | None = None,
    phase_index: int | None = None,
) -> list[list[tuple[str, str]]]:
    """Full main list for a home band or dumbbell day. Empty for other kits."""
    return [
        candidates
        for _kind, candidates in gear_plan(
            kit, role, slots, month, focus_keys=focus_keys, phase_index=phase_index
        )
    ]


def kit_anchor_slots(kit: str, role: str) -> list[list[tuple[str, str]]]:
    """First mains to lock for band and dumbbell days. Empty when this kit does not pin."""
    if kit == "dumbbell":
        push, pull, legs = _DB_PUSH, _DB_PULL, _DB_LEGS
    elif kit == "band":
        push, pull, legs = _BAND_PUSH, _BAND_PULL, _BAND_LEGS
    elif kit == "bar_rings":
        push, pull, legs = _RING_PUSH, _BAR_PULL, _SQUAT[:1]
    else:
        return []
    if role == "push":
        return [push]
    if role == "pull":
        return [pull]
    if role in {"legs", "lower"}:
        return [legs]
    if role == "upper":
        return [push, pull]
    return []


def _effective_pushups(
    pushups_max: int | None, pushup_variant: str | None
) -> int:
    """Knee push-ups count as 45% of a floor push-up, same rule as dose."""
    from app.services.workout_generation.bar_rings_dose import _t_push

    hit = _t_push(
        {"pushups_max": pushups_max, "pushup_variant": pushup_variant}
    )
    return 0 if hit is None else hit


def _ring_leg_skills(
    experience_level: int | None, squats_max: int | None
) -> bool:
    from app.services.workout_generation.pull_day_menu import must_include_ring_legs

    baseline: dict[str, Any] = {}
    if squats_max is not None:
        baseline["squats_max"] = squats_max
    return must_include_ring_legs(
        baseline,
        ["pull-up-bar", "gymnastic-rings"],
        experience_level=experience_level,
    )


def bar_rings_slots(
    role: str,
    *,
    pushups_max: int | None,
    pullups_max: int | None,
    experience_level: int | None,
    slots: int,
    variety: int = 0,
    focus_keys: list[str] | None = None,
    phase_index: int | None = None,
    pushup_variant: str | None = None,
    squats_max: int | None = None,
    session_minutes: int | None = None,
    variety_odd: bool = False,
) -> list[list[tuple[str, str]]]:
    """Ordered main slots for a pull-up bar and rings day. Each slot is a name fallback list."""
    push_n = _effective_pushups(pushups_max, pushup_variant)
    pull_n = pullups_max if pullups_max is not None else 0
    knee = str(pushup_variant or "").strip().lower() == "knee"
    easy_push = push_n <= 10
    allow_dip = push_n > 15 and not knee
    v = max(0, int(variety or 0))
    n = max(1, int(slots))
    if phase_index is not None:
        n = max(1, challenge_strength_slots(role, phase_index, session_minutes=session_minutes))
    knee_count = pushups_max if pushups_max is not None else 0
    knee_first = bool(knee and knee_count > 0)
    if easy_push and knee_first:
        push_first = [*_KNEE_PUSH, *_WALL_PUSH]
    elif easy_push:
        push_first = _EASY_PUSH
    else:
        push_first = _RING_PUSH
    other_push = _WALL_PUSH if knee_first else _KNEE_PUSH
    pull_ok = pull_n >= 5
    pull_first = _BAR_PULL if pull_ok else _RING_ROW
    # A second copy of Ring Row is dropped at lookup, then save shifts the curl slot.
    row_extra = _ROW_EXTRA if pull_ok else _cycle(_REAR, v)
    biceps = _RING_BI if pull_ok else _RING_BI_CURL
    if allow_dip:
        chest_extra = list(_RING_DIP) + list(_RING_FLY)
    elif easy_push:
        chest_extra = list(_EASY_PUSH)
    else:
        chest_extra = list(_RING_FLY) + list(_FLOOR_PUSH)
    squat = list(_SQUAT[:1]) if phase_index is not None else _cycle(_SQUAT, v)
    ring_legs = _ring_leg_skills(experience_level, squats_max)
    quad_slot = _BULGARIAN if ring_legs else _HINGE
    ham_slot = _HAM if ring_legs else _cycle(_BW_LEG_EXTRA, v)
    keys = normalize_focus_areas(focus_keys)

    if not keys and phase_index is None:
        if role in {"legs", "lower"}:
            if ring_legs:
                if n >= 5:
                    return [squat, _BULGARIAN, _HAM, _cycle(_BW_LEG_EXTRA, v), _HINGE]
                if n >= 4:
                    return [squat, _BULGARIAN, _HAM, _cycle(_BW_LEG_EXTRA, v)]
                if n >= 3:
                    return [squat, _BULGARIAN, _HAM]
                return [squat, _HAM][:n]
            easy_legs = [squat, _HINGE, _cycle(_BW_LEG_EXTRA, v)]
            if n >= 5:
                return [*easy_legs, list(_HINGE), _CALF]
            if n >= 4:
                return [*easy_legs, _CALF]
            return easy_legs[:n]

        if role == "upper":
            shoulder = other_push if easy_push else _PIKE
            extras = [shoulder, _cycle(_REAR, v), biceps]
            rotated = extras[v % len(extras) :] + extras[: v % len(extras)]
            mains = [push_first, pull_first]
            if n >= 5 and pull_ok:
                mains.append(_RING_ROW)
            return [*mains, *rotated][:n]

    kinds = kit_kind_list(
        "bar_rings",
        role,
        n,
        keys,
        phase_index=phase_index,
        session_minutes=session_minutes,
        variety_odd=variety_odd,
    )
    if phase_index is not None:
        if allow_dip:
            chest_slots = [push_first, list(_RING_DIP), list(_RING_FLY)]
        elif easy_push:
            chest_slots = [push_first, list(_INCLINE_PUSH)]
        else:
            chest_slots = [push_first, list(_RING_FLY), list(_RING_TRI[1:])]
        shoulder_slots = [other_push] if easy_push else [_PIKE]
    else:
        chest_slots = [push_first, _cycle(chest_extra, v)]
        if easy_push:
            shoulder_slots = [other_push]
        else:
            shoulder_slots = [
                _PIKE,
                [
                    ("Elevated Pike Push-Up", "Chống đẩy pike chân cao"),
                    ("Pike Push-Up", "Chống đẩy pike"),
                ],
            ]
    bank: dict[str, list[list[tuple[str, str]]]] = {
        "chest": chest_slots,
        "shoulder": shoulder_slots,
        "triceps": [_EASY_TRI if easy_push else _RING_TRI],
        "back": [pull_first, row_extra if not pull_ok else _cycle(row_extra, v)],
        "rear": [_cycle(_REAR, v + (0 if pull_ok else 1))],
        "biceps": [biceps],
        "legs": [squat],
        "quad": [quad_slot],
        "ham": [ham_slot],
        "bw": [
            [_BW_LEG_WEEK[v % len(_BW_LEG_WEEK)]]
            if ring_legs
            else list(_HINGE)
        ],
        "calf": [_cycle(_BW_LEG_EXTRA, v)],
        "glute": [_HINGE],
        "hinge": [_HINGE],
    }
    if session_minutes is not None:
        from app.services.schedule_spec_master import session_frame

        if session_frame(int(session_minutes)).get("lockSets") and easy_push:
            bank["shoulder"] = [_WALL_PUSH if knee_first else _KNEE_PUSH]
            bank["triceps"] = [_RING_TRI]
    seen: dict[str, int] = {}
    out: list[list[tuple[str, str]]] = []
    for kind in kinds:
        options = bank.get(kind) or []
        idx = seen.get(kind, 0)
        seen[kind] = idx + 1
        cands = options[min(idx, len(options) - 1)] if options else []
        if idx and len(options) == 1:
            cands = _cycle(cands, v + idx)
        out.append(list(cands or []))
    return out


def _lookup_named(
    db: Session,
    candidates: list[tuple[str, str]],
    used_ids: set[int] | None = None,
) -> Exercise | None:
    from app.services.workout_generation.request_cache import request_cache

    taken = used_ids or set()
    box = request_cache()
    cache = None if box is None else box.setdefault("exercise_names", {})
    for name_en, name_vi in candidates:
        for column, value in ((Exercise.name_en, name_en), (Exercise.name_vi, name_vi)):
            text = str(value or "").strip()
            if not text:
                continue
            key = (column.key, text.lower())
            if cache is not None and key in cache:
                row = cache[key]
            else:
                row = (
                    db.query(Exercise)
                    .filter(
                        Exercise.is_active.is_(True),
                        Exercise.owner_user_id.is_(None),
                        func.lower(column) == text.lower(),
                    )
                    .first()
                )
                if cache is not None:
                    cache[key] = row
            if row is not None and int(row.id) not in taken:
                return row
    return None


def _place_extra(
    pairs: list[tuple[str, Exercise]],
    kind: str,
    row: Exercise,
) -> None:
    """Keep chest with chest and shoulders with shoulders. Abs close the day."""
    if kind == "abs":
        pairs.append((kind, row))
        return
    last = None
    for i, (slot_kind, _row) in enumerate(pairs):
        if slot_kind == kind:
            last = i
    if last is None:
        pairs.append((kind, row))
    else:
        pairs.insert(last + 1, (kind, row))


def _remember(db: Session, row: Exercise, meta_by_id: dict[int, Any] | None) -> None:
    if meta_by_id is None or int(row.id) in meta_by_id:
        return
    muscle = db.query(MuscleGroup).filter(MuscleGroup.id == row.muscle_group_id).first()
    gear = (
        db.query(Equipment.slug)
        .join(ExerciseEquipment, ExerciseEquipment.equipment_id == Equipment.id)
        .filter(ExerciseEquipment.exercise_id == row.id)
        .all()
    )
    meta_by_id[int(row.id)] = ShortlistItem(
        id=int(row.id),
        name_vi=row.name_vi,
        name_en=row.name_en,
        movement_role=row.movement_role,
        movement_pattern=row.movement_pattern,
        muscle_slug=str(getattr(muscle, "slug", "") or ""),
        difficulty=int(row.difficulty or 2),
        equipment_slugs=frozenset(str(slug) for (slug,) in gear if slug),
    )


def _clone_main(template: Any, exercise_id: int) -> PlanExerciseIn:
    return PlanExerciseIn(
        exercise_id=exercise_id,
        sets=int(getattr(template, "sets", None) or 3),
        reps=getattr(template, "reps", None) or "8-12",
        rest_seconds=int(getattr(template, "rest_seconds", None) or 90),
        section="main",
        notes_vi=getattr(template, "notes_vi", None),
        set_prescriptions=getattr(template, "set_prescriptions", None),
    )


def _splice_mains(day: PlanDayIn, mains: list[Any]) -> None:
    out: list[Any] = []
    inserted = False
    for ex in day.exercises:
        if str(getattr(ex, "section", "") or "") == "main":
            if not inserted:
                out.extend(mains)
                inserted = True
            continue
        out.append(ex)
    if not inserted:
        out.extend(mains)
    day.exercises = out
    for i, ex in enumerate(day.exercises, start=1):
        ex.sort_order = i


def _sets_max_for_level(experience_level: int | None) -> int:
    return 3 if int(experience_level or 2) <= 1 else 4


def _stamp_challenge_test_lift_sets(
    mains: list[PlanExerciseIn],
    pairs: list[tuple[str, Exercise]],
    *,
    phase_index: int,
    sets_cap: int,
) -> None:
    """P1 3 / P2 4 / P3 3 on the first force slot only. Isolation stays capped."""
    from app.services.workout_generation.challenge_dose import challenge_test_lift_sets

    test_sets = challenge_test_lift_sets(phase_index)
    first = True
    for ex, (kind, _row) in zip(mains, pairs):
        if kind in {"abs", "abs_extra", "bw", "cardio"}:
            continue
        if first:
            ex.sets = test_sets
            first = False
        else:
            ex.sets = min(int(sets_cap or 3), 3)


def _shift_one_set(
    mains: list[PlanExerciseIn],
    pairs: list[tuple[str, Exercise]],
    *,
    add: str,
    sub: str,
    sets_max: int,
) -> None:
    for ex, (kind, _row) in zip(mains, pairs):
        if kind == add:
            cur = int(ex.sets or 3)
            if cur < sets_max:
                ex.sets = cur + 1
            break
    for ex, (kind, _row) in zip(mains, pairs):
        if kind == sub:
            ex.sets = max(2, int(ex.sets or 3) - 1)
            break


def _apply_60_focus_sets(
    mains: list[PlanExerciseIn],
    pairs: list[tuple[str, Exercise]],
    role: str,
    focus_keys: list[str] | None,
    *,
    experience_level: int | None = None,
) -> None:
    extra = extra_focus_kind(role, normalize_focus_areas(focus_keys))
    if not extra:
        return
    sets_max = _sets_max_for_level(experience_level)
    if role == "push":
        if extra == "chest":
            _shift_one_set(mains, pairs, add="chest", sub="shoulder", sets_max=sets_max)
        elif extra == "shoulder":
            _shift_one_set(mains, pairs, add="shoulder", sub="chest", sets_max=sets_max)
        return
    if role == "pull":
        if extra == "back":
            _shift_one_set(mains, pairs, add="back", sub="rear", sets_max=sets_max)
        elif extra == "rear":
            _shift_one_set(mains, pairs, add="rear", sub="back", sets_max=sets_max)
        return
    if role != "upper":
        return
    for ex, (kind, _row) in zip(mains, pairs):
        if kind == extra:
            cur = int(ex.sets or 3)
            if cur < sets_max:
                ex.sets = cur + 1
            break
    else:
        return
    for ex, (kind, _row) in zip(mains, pairs):
        if kind not in {extra, "abs", "abs_extra", "cardio", "bw"}:
            ex.sets = max(2, int(ex.sets or 3) - 1)
            break


def apply_kit_mains(
    day: PlanDayIn,
    db: Session,
    *,
    equipment_slugs: list[str] | None,
    fitness_baseline: dict[str, Any] | None,
    experience_level: int | None,
    session_minutes: int | None,
    meta_by_id: dict[int, Any] | None,
    home_session: bool,
    challenge_session: bool = False,
    variety_index: int | None = None,
    focus_keys: list[str] | None = None,
    phase_index: int | None = None,
    week_day_index: int | None = None,
    injury: Any = None,
) -> None:
    """Overwrite the mains that must follow the kit. Other sections stay put."""
    if not home_session:
        return
    role = normalize_split_role(getattr(day, "split_role", None))
    kit = infer_test_kit(fitness_baseline, equipment_slugs)
    challenge_kit = bool(challenge_session) and kit in {"dumbbell", "band", "bar_rings"}
    phase_i: int | None = None
    if challenge_kit:
        try:
            phase_i = 0 if phase_index is None else max(0, min(2, int(phase_index)))
        except (TypeError, ValueError):
            phase_i = 0
    day_number = getattr(day, "day_number", None)
    month = phase_i if phase_i is not None else _month_index(day_number)
    cardio_month = _month_index(day_number)
    from app.services.schedule_spec_master import session_frame, snap_session_minutes

    minutes = snap_session_minutes(int(session_minutes or 45))
    frame = session_frame(minutes)
    locked = bool(frame.get("lockSets"))
    if phase_i is not None:
        slots = challenge_strength_slots(role, phase_i, session_minutes=minutes)
    else:
        slots = resistance_slot_count(session_minutes)
    order = _variety_index(day_number, variety_index)
    slot_index = month if kit == "band" else order
    variety_odd = locked and role == "upper" and int(order) % 2 == 1
    if kit == "bar_rings":
        slot_cands = bar_rings_slots(
            role,
            pushups_max=_baseline_int(fitness_baseline, "pushups_max"),
            pullups_max=_baseline_int(fitness_baseline, "pullups_max"),
            experience_level=experience_level,
            slots=slots,
            variety=slot_index,
            focus_keys=focus_keys,
            phase_index=phase_i,
            pushup_variant=(
                str((fitness_baseline or {}).get("pushup_variant") or "") or None
            ),
            squats_max=_baseline_int(fitness_baseline, "squats_max"),
            session_minutes=minutes,
            variety_odd=variety_odd,
        )
        kinds = kit_kind_list(
            "bar_rings",
            role,
            slots,
            focus_keys,
            phase_index=phase_i,
            session_minutes=minutes,
            variety_odd=variety_odd,
        )
        planned = (
            list(zip(kinds, slot_cands))
            if len(kinds) == len(slot_cands)
            else [("main", candidates) for candidates in slot_cands]
        )
    else:
        planned = gear_plan(
            kit,
            role,
            slots,
            slot_index,
            focus_keys=focus_keys,
            phase_index=phase_i,
            session_minutes=minutes,
            variety_odd=variety_odd,
        )
    if not planned:
        return
    mains = [ex for ex in day.exercises if str(getattr(ex, "section", "") or "") == "main"]
    template = mains[0] if mains else PlanExerciseIn(exercise_id=1, sets=3, reps="8-12", rest_seconds=90)
    pairs: list[tuple[str, Exercise]] = []
    occupied = {
        int(ex.exercise_id)
        for ex in day.exercises
        if getattr(ex, "exercise_id", None)
        and str(getattr(ex, "section", "") or "main").strip().lower()
        not in {"main", "exercises", "warmup", "primer"}
    }
    for kind, candidates in planned:
        row = _lookup_named(
            db, candidates, occupied | {int(item.id) for _k, item in pairs}
        )
        if row is None:
            continue
        pairs.append((kind, row))
        occupied.add(int(row.id))
        _remember(db, row, meta_by_id)
    if not pairs:
        return
    challenge_db = bool(challenge_session) and kit == "dumbbell"
    challenge_rings = bool(challenge_session) and kit == "bar_rings"
    challenge_band = bool(challenge_session) and kit == "band"
    day_i = week_day_index
    if day_i is None:
        try:
            day_i = max(0, int(day_number or 1) - 1)
        except (TypeError, ValueError):
            day_i = 0
    finisher = challenge_finisher_kind(phase_i, day_i) if challenge_kit else None
    want_cardio = False
    want_abs = False
    if challenge_kit and not locked:
        want_cardio = finisher in {"both", "cardio"}
        want_abs = finisher in {"both", "abs"}
    elif kit == "dumbbell" and minutes >= 60:
        _add_cardio_replacement(
            db,
            pairs,
            kit=kit,
            month=month,
            day_number=day_number,
            meta_by_id=meta_by_id,
        )
    if want_abs or (not challenge_kit and minutes >= 60):
        _inject_abs_pairs(
            db,
            pairs,
            occupied,
            day_number=int(day_number or month or 1),
            meta_by_id=meta_by_id,
            extra=not (challenge_kit and finisher == "abs"),
            focus_keys=focus_keys,
        )
    compound_reps, accessory_reps = _db_rep_bands(role, fitness_baseline)
    sets_cap = _sets_max_for_level(experience_level)
    new_mains = []
    for index, (kind, row) in enumerate(pairs):
        ex = _clone_main(template, int(row.id))
        ex.set_prescriptions = None
        if kind == "abs":
            _dose_abs(ex, row, fitness_baseline, compact=True)
        elif kind == "abs_extra":
            _dose_abs_extra(ex, row)
        else:
            ex.sets = min(sets_cap, 3)
            if kit == "dumbbell":
                ex.reps = compound_reps if index == 0 else accessory_reps
            elif kit == "bar_rings":
                ex.reps = _rings_rep_label(row, fitness_baseline, experience_level)
        if kind in {"abs", "abs_extra"}:
            ex.rest_seconds = 60
        else:
            heavy = kind in {"back", "legs", "hinge", "quad", "sumo"} or (
                kind in {"chest", "main"} and index == 0
            )
            ex.rest_seconds = 120 if heavy else 90
        new_mains.append(ex)
    if phase_i is not None and not locked:
        _stamp_challenge_test_lift_sets(
            new_mains, pairs, phase_index=phase_i, sets_cap=sets_cap
        )
    scripted = sum(1 for kind, _row in pairs if kind not in {"abs", "abs_extra", "bw"})
    if (
        kit in {"band", "dumbbell"}
        and not locked
        and not challenge_db
        and not challenge_band
        and len(mains) > scripted
    ):
        for ex, (kind, _row) in zip(new_mains, pairs):
            if kind in {"abs", "abs_extra"}:
                continue
            ex.sets = min(sets_cap, int(ex.sets or 3) + 1)
    if locked:
        from app.services.workout_generation.minute_frame import is_clock_unilateral

        for index, (ex, (kind, row)) in enumerate(zip(new_mains, pairs)):
            if kind in {"abs", "abs_extra", "bw"}:
                continue
            role_name = str(getattr(row, "movement_role", "") or "").strip().lower()
            unilateral = is_clock_unilateral(
                getattr(row, "name_vi", None),
                getattr(row, "name_en", None),
            )
            if role_name in {"compound", "resistance"}:
                ex.rest_seconds = 120
            elif role_name == "isolation":
                ex.rest_seconds = 90
            elif kind in {"back", "legs", "hinge", "quad", "sumo", "ham", "chest", "shoulder"}:
                ex.rest_seconds = 120
            ex.sets = 2 if unilateral and index > 0 else 3
    if minutes >= 60 and not challenge_kit and not locked:
        _apply_60_focus_sets(
            new_mains,
            pairs,
            role,
            focus_keys,
            experience_level=experience_level,
        )
    _splice_mains(day, new_mains)
    drop_cardio = (
        ((challenge_db or challenge_rings or challenge_band) and not want_cardio)
        or (
            not challenge_db
            and not challenge_rings
            and not challenge_band
            and kit in {"band", "dumbbell"}
            and minutes >= 60
        )
    )
    if drop_cardio:
        _strip_cardio(day)
    if (challenge_db or challenge_rings or challenge_band) and want_cardio:
        _strip_cardio(day)
        denied = set(getattr(injury, "denied_name_tokens", ()) or ())
        cardio = _lookup_named(
            db,
            _cardio_pool(cardio_month, avoid_jump="jump" in denied),
            occupied | {int(item.id) for _k, item in pairs},
        )
        if cardio is not None:
            _remember(db, cardio, meta_by_id)
            _insert_cardio(
                day,
                _dose_cardio(cardio, minutes, extra_minutes=2 if minutes >= 60 else 0),
            )
    _dedupe_day_exercise_ids(day)
    for i, ex in enumerate(day.exercises, start=1):
        ex.sort_order = i


def rotate_db_accessories_across_days(
    days: list[PlanDayIn],
    db: Session,
    *,
    equipment_slugs: list[str] | None,
    fitness_baseline: dict[str, Any] | None,
    session_minutes: int | None,
    meta_by_id: dict[int, Any] | None,
    home_session: bool,
    challenge_session: bool = False,
    sessions_per_week: int = 3,
    focus_keys: list[str] | None = None,
    experience_level: int | None = None,
    deload_weeks: set[int] | None = None,
) -> None:
    """Keep test lifts; walk accessory pools by same-role session across the whole plan."""
    if not home_session or not days:
        return
    kit = infer_test_kit(fitness_baseline, equipment_slugs)
    if kit not in {"dumbbell", "bar_rings"}:
        return
    from app.services.schedule_spec_master import session_frame, snap_session_minutes
    from app.services.workout_generation.minute_frame import (
        _meta_names,
        is_clock_unilateral,
    )

    skipped_weeks = {int(week) for week in (deload_weeks or set())}

    minutes = snap_session_minutes(int(session_minutes or 45))
    locked = bool(session_frame(minutes).get("lockSets"))
    per_week = max(1, int(sessions_per_week or 3))
    slots = (
        challenge_strength_slots("push", 0, session_minutes=minutes)
        if locked
        else resistance_slot_count(minutes)
    )
    if experience_level is None:
        experience_level = (
            _baseline_int(fitness_baseline, "_gate_level")
            if _baseline_int(fitness_baseline, "_gate_level") is not None
            else _baseline_int(fitness_baseline, "experience_level")
        )
    role_seen: dict[str, int] = {}
    week_role_seen: dict[tuple[int, str], int] = {}
    for day in days:
        if not getattr(day, "exercises", None):
            continue
        try:
            day_number = int(getattr(day, "day_number", 1) or 1)
        except (TypeError, ValueError):
            day_number = 1
        week = (day_number - 1) // per_week + 1
        title = str(getattr(day, "title_vi", "") or "").lower()
        if "deload" in title or week in skipped_weeks:
            continue
        role = normalize_split_role(getattr(day, "split_role", None))
        variety = role_seen.get(role, 0)
        local = week_role_seen.get((week, role), 0)
        variety_odd = locked and role == "upper" and local % 2 == 1
        mains = [
            ex
            for ex in day.exercises
            if str(getattr(ex, "section", "") or "") == "main"
            and not _is_core_fill_ex(ex, meta_by_id)
        ]
        if not mains:
            continue
        planned_slots = min(slots, len(mains))
        if locked:
            planned_slots = min(
                challenge_strength_slots(role, 0, session_minutes=minutes),
                len(mains),
            )
        phase_index = None
        if challenge_session:
            from app.services.workout_generation.session_policy import (
                challenge_phase_index,
            )

            phase_index = challenge_phase_index(week)
        if kit == "bar_rings":
            planned = list(
                zip(
                    kit_kind_list(
                        "bar_rings",
                        role,
                        planned_slots,
                        focus_keys,
                        phase_index=phase_index,
                        session_minutes=minutes,
                        variety_odd=variety_odd,
                    ),
                    bar_rings_slots(
                        role,
                        pushups_max=_baseline_int(fitness_baseline, "pushups_max"),
                        pullups_max=_baseline_int(fitness_baseline, "pullups_max"),
                        experience_level=experience_level,
                        slots=planned_slots,
                        variety=variety,
                        focus_keys=focus_keys,
                        phase_index=phase_index,
                        pushup_variant=(
                            str((fitness_baseline or {}).get("pushup_variant") or "")
                            or None
                        ),
                        squats_max=_baseline_int(fitness_baseline, "squats_max"),
                        session_minutes=minutes,
                        variety_odd=variety_odd,
                    ),
                )
            )
        else:
            planned = gear_plan(
                kit,
                role,
                planned_slots,
                variety,
                focus_keys=focus_keys,
                phase_index=phase_index,
                session_minutes=minutes,
                variety_odd=variety_odd,
            )
        if not planned:
            continue
        keep = len(kit_anchor_slots(kit, role))
        used = {int(ex.exercise_id) for ex in day.exercises if getattr(ex, "exercise_id", None)}
        for index, (_kind, candidates) in enumerate(planned):
            if index < keep or index >= len(mains):
                continue
            ex = mains[index]
            current = int(ex.exercise_id)
            picked = list(candidates)
            if locked:
                others = 0
                for other in mains:
                    if other is ex:
                        continue
                    row_meta = (meta_by_id or {}).get(int(getattr(other, "exercise_id", 0) or 0))
                    if is_clock_unilateral(*_meta_names(row_meta)):
                        others += 1
                if others:
                    picked = [
                        pair
                        for pair in picked
                        if not is_clock_unilateral(pair[1], pair[0])
                    ]
            row = _lookup_named(db, picked, used - {current})
            if row is None:
                continue
            if current != int(row.id):
                used.discard(current)
                ex.exercise_id = int(row.id)
                ex.set_prescriptions = None
                if locked:
                    uni = is_clock_unilateral(
                        getattr(row, "name_vi", None),
                        getattr(row, "name_en", None),
                    )
                    move = str(getattr(row, "movement_role", "") or "").strip().lower()
                    if move in {"compound", "resistance"}:
                        ex.rest_seconds = 120
                    elif move == "isolation" or not move:
                        ex.rest_seconds = 90
                    ex.sets = 2 if uni and index > 0 else 3
            used.add(int(row.id))
            _remember(db, row, meta_by_id)
        _dedupe_day_exercise_ids(day)
        role_seen[role] = variety + 1
        week_role_seen[(week, role)] = local + 1


def _db_rep_bands(
    role: str, baseline: dict[str, Any] | None
) -> tuple[str, str]:
    key = {
        "push": "db_press_reps",
        "upper": "db_press_reps",
        "pull": "db_row_reps",
        "legs": "goblet_reps",
        "lower": "goblet_reps",
    }.get(role, "db_press_reps")
    n = _baseline_int(baseline, key)
    if n is None and role in {"legs", "lower"}:
        n = _baseline_int(baseline, "squats_max")
    compound = "4-8" if n is not None and n < 10 else "8-12"
    accessory = "8-12" if compound == "4-8" else "12-16"
    return compound, accessory


def _rings_rep_label(
    row: Exercise,
    baseline: dict[str, Any] | None,
    experience_level: int | None,
) -> str:
    """Per-exercise bar/rings reps. Missing test stays a narrow 8-12 window."""
    from app.services.workout_generation.bar_rings_dose import bar_rings_working_reps
    from app.services.workout_generation.dose_bounds import _four_rep_window

    wr = bar_rings_working_reps(
        row, baseline, experience_level=experience_level
    )
    if wr is None:
        return "8-12"
    lo, hi = int(wr[0]), int(wr[1])
    if hi - lo > 4:
        lo, hi = _four_rep_window(lo, hi)
    return f"{lo}-{hi}" if lo != hi else str(lo)


def _cardio_pool(month: int, *, avoid_jump: bool = False) -> list[tuple[str, str]]:
    options = [*_CARDIO_INTERVAL, *_CARDIO_RUN]
    if avoid_jump:
        options = [
            pair
            for pair in options
            if "jump" not in pair[0].lower() and "nhảy" not in pair[1].lower() and "nhay" not in pair[1].lower()
        ]
    return _cycle(options, month) if options else []


def _is_extra_abs_name(row: Exercise) -> bool:
    blob = f"{getattr(row, 'name_en', '') or ''} {getattr(row, 'name_vi', '') or ''}".lower()
    return any(
        token in blob
        for token in (
            "dead bug",
            "v-up",
            "russian twist",
            "side plank",
            "nghiêng",
            "nghieng",
            "situp",
            "sit-up",
        )
    )


def _abs_is_focus(focus_keys: list[str] | None) -> bool:
    """True when the user picked bụng, including the eo alias."""
    return "bung" in set(normalize_focus_areas(focus_keys))


def _is_named_focus_abs(row: Exercise) -> bool:
    blob = f"{getattr(row, 'name_en', '') or ''} {getattr(row, 'name_vi', '') or ''}".lower()
    return any(
        token in blob
        for token in (
            "russian twist",
            "xoay người",
            "xoay nguoi",
            "dead bug",
            "nằm ngửa",
            "nam ngua",
        )
    )


def _append_abs_extra(
    db: Session,
    pairs: list[tuple[str, Exercise]],
    occupied: set[int],
    taken: set[int],
    candidates: list[tuple[str, str]],
    meta_by_id: dict[int, Any] | None,
) -> bool:
    row = _lookup_named(db, candidates, taken)
    if row is None:
        return False
    pairs.append(("abs_extra", row))
    occupied.add(int(row.id))
    taken.add(int(row.id))
    _remember(db, row, meta_by_id)
    return True


def _inject_abs_pairs(
    db: Session,
    pairs: list[tuple[str, Exercise]],
    occupied: set[int],
    *,
    day_number: int,
    meta_by_id: dict[int, Any] | None,
    extra: bool = True,
    focus_keys: list[str] | None = None,
) -> None:
    taken = set(occupied) | {int(item.id) for _k, item in pairs}
    has_plank = any(_is_plank_name(row) for _k, row in pairs)
    has_extra = any(
        (kind == "abs_extra" or (kind == "abs" and not _is_plank_name(row)) or _is_extra_abs_name(row))
        and not _is_plank_name(row)
        for kind, row in pairs
    )
    if not has_plank:
        plank = _lookup_named(db, list(_FRONT_PLANK), taken)
        if plank is not None:
            insert_at = next(
                (
                    i
                    for i, (kind, row) in enumerate(pairs)
                    if kind in {"abs", "abs_extra"} or _is_extra_abs_name(row)
                ),
                len(pairs),
            )
            pairs.insert(insert_at, ("abs", plank))
            occupied.add(int(plank.id))
            taken.add(int(plank.id))
            _remember(db, plank, meta_by_id)
    if not extra:
        return
    if _abs_is_focus(focus_keys):
        kept: list[tuple[str, Exercise]] = []
        for kind, row in pairs:
            drop = (
                not _is_plank_name(row)
                and not _is_named_focus_abs(row)
                and (kind in {"abs", "abs_extra"} or _is_extra_abs_name(row))
            )
            if drop:
                occupied.discard(int(row.id))
                continue
            kept.append((kind, row))
        pairs[:] = kept
        taken = set(occupied) | {int(item.id) for _k, item in pairs}
        for candidates in _FOCUS_ABS_PAIR:
            _append_abs_extra(db, pairs, occupied, taken, [candidates], meta_by_id)
        return
    if has_extra:
        return
    extra_row = _lookup_named(db, _cycle(_ABS_EXTRA, int(day_number or 1)), taken)
    if extra_row is None:
        return
    pairs.append(("abs_extra", extra_row))
    occupied.add(int(extra_row.id))
    _remember(db, extra_row, meta_by_id)


def _plank_hold_reps(baseline: dict[str, Any] | None) -> str:
    from app.services.workout_generation.assemble import plank_finisher_reps

    return plank_finisher_reps(baseline)


def _is_plank_name(row: Exercise | None, *, extra: str = "") -> bool:
    blob = f"{getattr(row, 'name_en', '') or ''} {getattr(row, 'name_vi', '') or ''} {extra}".lower()
    if "side" in blob or "bên" in blob or "nghiêng" in blob:
        return False
    return "plank" in blob


def _is_core_fill_ex(ex: PlanExerciseIn, meta_by_id: dict[int, Any] | None) -> bool:
    blob = str(getattr(ex, "reps", "") or "").lower()
    if "giây" in blob or "giay" in blob:
        return True
    meta = (meta_by_id or {}).get(int(ex.exercise_id or 0))
    name = ""
    slug = ""
    if meta is not None:
        if isinstance(meta, dict):
            name = f"{meta.get('name_en') or ''} {meta.get('name_vi') or ''}"
            slug = str(meta.get("muscle_slug") or "")
        else:
            name = f"{getattr(meta, 'name_en', '') or ''} {getattr(meta, 'name_vi', '') or ''}"
            slug = str(getattr(meta, "muscle_slug", "") or "")
    low = name.lower()
    if "plank" in low or "dead bug" in low or "v-up" in low or "russian twist" in low:
        return True
    return slug in {"core", "co-bung", "abs", "waist", "bung"}


def _dedupe_day_exercise_ids(day: PlanDayIn) -> None:
    """Drop duplicate mains/cardio ids. Keep warmup primers that copy the first main."""
    seen_main: set[int] = set()
    seen_other: set[int] = set()
    kept: list[Any] = []
    for ex in day.exercises:
        section = str(getattr(ex, "section", "") or "main").strip().lower()
        try:
            eid = int(ex.exercise_id)
        except (TypeError, ValueError):
            kept.append(ex)
            continue
        if section in {"warmup", "primer"}:
            kept.append(ex)
            continue
        if section in {"main", "exercises"}:
            if eid in seen_main:
                continue
            seen_main.add(eid)
        else:
            if eid in seen_other or eid in seen_main:
                continue
            seen_other.add(eid)
        kept.append(ex)
    day.exercises = kept


def _stamp_hold(ex: PlanExerciseIn, *, sets: int, reps: str) -> None:
    from app.services.workout_generation.coach_notes import hold_note_vi

    ex.sets = sets
    ex.reps = reps
    ex.notes_vi = hold_note_vi(reps)


def _stamp_rep_abs(ex: PlanExerciseIn, row: Exercise, *, sets: int, reps: str) -> None:
    from app.services.workout_generation.coach_notes import load_kind_for_item, working_note_vi

    ex.sets = sets
    ex.reps = reps
    kind = load_kind_for_item(row)
    ex.notes_vi = working_note_vi(reps, kind=kind, include_progress=kind == "loaded")


def _dose_abs_extra(ex: PlanExerciseIn, row: Exercise) -> None:
    blob = f"{row.name_en or ''} {row.name_vi or ''}".lower()
    if "side plank" in blob or "nghiêng" in blob:
        _stamp_hold(ex, sets=2, reps="20-30 giây")
        return
    _stamp_rep_abs(ex, row, sets=2, reps="12-15")


def _is_run_name(row: Exercise) -> bool:
    blob = f"{row.name_en or ''} {row.name_vi or ''}".lower()
    return "trail run" in blob or "chạy bền" in blob or "chay ben" in blob


def _dose_abs(
    ex: PlanExerciseIn,
    row: Exercise,
    baseline: dict[str, Any] | None,
    *,
    compact: bool,
) -> None:
    if _is_plank_name(row):
        _ = compact
        _stamp_hold(ex, sets=1, reps=_plank_hold_reps(baseline))
        return
    _stamp_rep_abs(ex, row, sets=2, reps="12-15")


def _dose_cardio(
    row: Exercise, minutes: int, *, extra_minutes: int = 0
) -> PlanExerciseIn:
    if _is_run_name(row):
        hold = 6 if minutes <= 45 else 10
        hold += max(0, int(extra_minutes))
        return PlanExerciseIn(
            exercise_id=int(row.id),
            sets=1,
            reps=f"{hold} phút",
            rest_seconds=60,
            section="cardio",
        )
    sets = 2 if minutes <= 45 else 3
    if extra_minutes:
        sets += 1
    return PlanExerciseIn(
        exercise_id=int(row.id),
        sets=sets,
        reps="20-30 giây",
        rest_seconds=60,
        section="cardio",
    )


def _strip_cardio(day: PlanDayIn) -> None:
    day.exercises = [
        ex for ex in day.exercises if str(getattr(ex, "section", "") or "") != "cardio"
    ]


def _insert_cardio(day: PlanDayIn, cardio: PlanExerciseIn) -> None:
    out: list[Any] = []
    placed = False
    last_main = max(
        (i for i, ex in enumerate(day.exercises) if str(getattr(ex, "section", "") or "") == "main"),
        default=-1,
    )
    for i, ex in enumerate(day.exercises):
        out.append(ex)
        if i == last_main:
            out.append(cardio)
            placed = True
    if not placed:
        out.append(cardio)
    day.exercises = out


def _add_cardio_replacement(
    db: Session,
    pairs: list[tuple[str, Exercise]],
    *,
    kit: str,
    month: int,
    day_number: int | None,
    meta_by_id: dict[int, Any] | None,
) -> None:
    """Trade the cardio block for one ab set, or one extra chest or shoulder lift."""
    kind = ("abs", "chest", "shoulder")[(max(1, int(day_number or 1)) - 1) % 3]
    if kit == "band":
        chest, shoulder = _BAND_FLY, _BAND_FRONT
    else:
        chest, shoulder = _DB_FLY, _DB_FRONT
    pool = {"abs": _ABS_EXTRA, "chest": chest, "shoulder": shoulder}[kind]
    used = {int(row.id) for _slot, row in pairs}
    row = _lookup_named(db, _cycle(pool, month), used)
    if row is None:
        return
    _place_extra(pairs, kind, row)
    _remember(db, row, meta_by_id)
