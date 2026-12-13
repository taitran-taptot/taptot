"""Challenge-only working-load hints from kit tests (Epley / bodyweight proxies)."""

from __future__ import annotations

import math
from typing import Any

BAND_LEVEL_ORDER = ("yellow", "red", "blue", "green", "black")
BAND_LEVEL_ALIAS = {"light": "yellow", "medium": "blue", "heavy": "black"}
BAND_LEVEL_LBS = {"yellow": 10, "red": 20, "blue": 30, "green": 40, "black": 50}
BAND_LEVEL_KG = {"yellow": "4,5", "red": "9", "blue": "13,6", "green": "18", "black": "22,7"}

_KIT_ALIASES = {
    "dumbbell": "dumbbell",
    "db": "dumbbell",
    "ta": "dumbbell",
    "tạ đơn": "dumbbell",
    "band": "band",
    "resistance-band": "band",
    "resistance_band": "band",
    "dây": "band",
    "bar_rings": "bar_rings",
    "bar-and-rings": "bar_rings",
    "bar-rings": "bar_rings",
    "xa": "bar_rings",
}


def epley_1rm(weight_kg: float, reps: int) -> float:
    """Epley 1RM = w × (1 + reps/30)."""
    return float(weight_kg) * (1.0 + max(0, int(reps)) / 30.0)


def working_8_10(one_rm: float) -> float:
    """Working load for ~8–10 reps ≈ 1RM / 1.30."""
    return float(one_rm) / 1.30


def clamp(value: float, lo: float, hi: float) -> float:
    return max(float(lo), min(float(hi), float(value)))


def round_kg(value: float) -> float:
    if value <= 0:
        return 0.0
    return round(float(value) * 2.0) / 2.0


def working_rep_band(test_max: int, *, easy: bool = False) -> tuple[int, int]:
    """70–80% of an AMRAP test (60–75% for beginners / weak tests)."""
    if test_max <= 0:
        return 1, 3
    lo_pct, hi_pct = (0.60, 0.75) if easy else (0.70, 0.80)
    lo = max(1, int(math.floor(test_max * lo_pct)))
    hi = max(lo, int(math.floor(test_max * hi_pct)))
    return lo, min(hi, test_max)


def floor_from_knee_band(test_max: int) -> tuple[int, int]:
    """Standard push-up working reps from a knee-push-up test (not 70% of knee max)."""
    if test_max <= 0:
        return 3, 5
    lo = max(3, int(math.floor(test_max * 0.40)))
    hi = max(lo, int(math.floor(test_max * 0.55)))
    return lo, min(6, max(hi, 5))


def _as_int(val: Any) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None


def _as_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        n = float(val)
    except (TypeError, ValueError):
        return None
    if n < 0 or not math.isfinite(n):
        return None
    return n


def normalize_band_level(raw: Any) -> str | None:
    key = str(raw or "").strip().lower()
    if not key:
        return None
    if key in BAND_LEVEL_ALIAS:
        return BAND_LEVEL_ALIAS[key]
    if key in BAND_LEVEL_LBS:
        return key
    return None


def band_level_label_vi(raw: Any) -> str | None:
    key = normalize_band_level(raw)
    if not key:
        return None
    return f"Dây {BAND_LEVEL_KG[key]} kg ({BAND_LEVEL_LBS[key]} lbs)"


def suggest_band_level(
    test_level: Any,
    *,
    section: str | None = None,
    role: str | None = None,
) -> str | None:
    key = normalize_band_level(test_level)
    if not key:
        return None
    idx = BAND_LEVEL_ORDER.index(key)
    sec = str(section or "").strip().lower()
    role_l = str(role or "").strip().lower()
    shift = 0
    if sec in {"warmup", "primer"} or role_l in {"primer", "warmup"}:
        shift = -2
    elif role_l in {"isolation", "accessory"}:
        shift = -1
    idx = max(0, min(len(BAND_LEVEL_ORDER) - 1, idx + shift))
    return BAND_LEVEL_ORDER[idx]


def _search_blob(item: Any) -> str:
    if item is None:
        return ""
    if isinstance(item, dict):
        pattern = str(item.get("movement_pattern") or item.get("pattern") or "")
        name = f"{item.get('name_en') or ''} {item.get('name_vi') or ''}"
    else:
        pattern = str(getattr(item, "movement_pattern", "") or "")
        name = f"{getattr(item, 'name_en', '') or ''} {getattr(item, 'name_vi', '') or ''}"
    return f"{pattern} {name}".lower()


_LEGS_FAMILY = (
    "leg curl",
    "hamstring curl",
    "cuốn đùi",
    "cuon dui",
    "calf",
    "nhón",
    "nhon",
    "bắp chân",
    "bap chan",
    "squat",
    "goblet",
    "lunge",
    "chùng",
    "chung chan",
    "bulgarian",
    "deadlift",
    "rdl",
    "romanian",
    "gập hông",
    "gap hong",
    "hinge",
    "hip thrust",
    "đẩy hông",
    "day hong",
    "glute",
    "mông",
    "mong",
    "step-up",
    "step up",
    "bước lên",
    "buoc len",
    "sumo",
)
_PULL_FAMILY = (
    "pulldown",
    "kéo xô",
    "keo xo",
    "pull-apart",
    "pull apart",
    "kéo tách",
    "keo tach",
    "face pull",
    "face-pull",
    "reverse fly",
    "rear",
    "vai sau",
    "row",
    "chèo",
    "cheo",
    "curl",
    "cuốn tay",
    "cuon tay",
    "shrug",
    "nhún vai",
    "nhun vai",
    "v_pull",
    "h_pull",
)
_PUSH_FAMILY = (
    "đẩy ngực",
    "day nguc",
    "đẩy vai",
    "day vai",
    "đẩy tay sau",
    "day tay sau",
    "đá tay sau",
    "da tay sau",
    "chest",
    "ngực",
    "nguc",
    "press",
    "fly",
    "mở ngực",
    "mo nguc",
    "ép ngực",
    "ep nguc",
    "raise",
    "nâng tay",
    "nang tay",
    "nâng vai",
    "nang vai",
    "pushdown",
    "push-down",
    "kickback",
    "skull",
    "tricep",
    "tay sau",
    "overhead",
    "h_press",
    "v_press",
    "v_push",
    "h_push",
    "push-up",
    "push up",
    "chống đẩy",
    "chong day",
    "incline",
    "dốc",
)
_SMALL_LOAD = (
    "fly",
    "mở ngực",
    "mo nguc",
    "crossover",
    "pec deck",
    "raise",
    "nâng tay",
    "nang tay",
    "nâng vai",
    "nang vai",
    "pushdown",
    "push-down",
    "đẩy tay sau",
    "day tay sau",
    "đá tay sau",
    "da tay sau",
    "kickback",
    "skull",
    "tricep",
    "tay sau",
    "curl",
    "cuốn tay",
    "cuon tay",
    "cuốn đùi",
    "cuon dui",
    "leg curl",
    "hamstring",
    "rear",
    "vai sau",
    "face pull",
    "face-pull",
    "pull-apart",
    "pull apart",
    "kéo tách",
    "keo tach",
    "reverse fly",
    "calf",
    "nhón",
    "nhon",
    "bắp chân",
    "bap chan",
)
_VARIANT_LOAD = (
    "incline",
    "dốc lên",
    "doc len",
    "dốc",
    "overhead",
    "đẩy vai",
    "day vai",
    "military",
    "shoulder press",
    "v_push",
    "floor",
    "nằm sàn",
    "nam san",
    "lunge",
    "chùng",
    "chung chan",
    "bulgarian",
    "rdl",
    "romanian",
    "deadlift",
    "gập hông",
    "gap hong",
    "hinge",
    "hip thrust",
    "đẩy hông",
    "day hong",
    "step-up",
    "step up",
    "bước lên",
    "buoc len",
)
_ONE_ARM_ROW = (
    "unilateral",
    "one-arm",
    "one arm",
    "single-arm",
    "single arm",
    "một tay",
    "mot tay",
)
_ANCHOR_LOAD = (
    "chest press",
    "bench press",
    "đẩy ngực",
    "day nguc",
    "pulldown",
    "kéo xô",
    "keo xo",
    "goblet",
    "squat",
)

FLOOR_BAND_NOTE_VI = "Dây nhẹ nhất — rút ngắn biên độ hoặc làm chậm nếu vẫn quá nặng."
FLOOR_DB_NOTE_VI = "Tạ nhẹ nhất — dừng sớm hơn bài chính nếu form lệch."


def _has_any(blob: str, tokens: tuple[str, ...]) -> bool:
    return any(tok in blob for tok in tokens)


def pattern_family(item: Any) -> str | None:
    """push, pull, or legs. None when the lift is not a loaded pattern."""
    blob = _search_blob(item)
    if not blob.strip():
        return None
    if _has_any(blob, _LEGS_FAMILY):
        return "legs"
    if _has_any(blob, _PULL_FAMILY):
        return "pull"
    if _has_any(blob, _PUSH_FAMILY):
        return "push"
    return None


def _is_anchor_load(blob: str) -> bool:
    if _has_any(blob, ("row", "chèo", "cheo")) and not _has_any(blob, _ONE_ARM_ROW):
        return True
    return _has_any(blob, _ANCHOR_LOAD)


def _is_variant_load(blob: str) -> bool:
    """Harder variations of the test lift. Lunges and one-arm rows stay at 0.

    Those already use half a bell in ``_held_db_kg``. Another plate step
    would under-load them.
    """
    if _has_any(
        blob,
        (
            "lunge",
            "chùng",
            "chung chan",
            "bulgarian",
            "step-up",
            "step up",
            "bước lên",
            "buoc len",
            "deadlift",
            "romanian",
            "rdl",
            "hinge",
            "hip thrust",
            "đẩy hông",
            "day hong",
            "gập hông",
            "gap hong",
        ),
    ):
        return False
    if _has_any(blob, ("row", "chèo", "cheo")) and _has_any(blob, _ONE_ARM_ROW):
        return False
    return _has_any(blob, _VARIANT_LOAD)


# Lateral raise and rear-delt work sit on a long lever. One more plate
# step than fly or curl: a 14.5 kg press lands on 6 kg, not 8.5 kg.
_LONG_LEVER = (
    "lateral raise",
    "lateral-raise",
    "dang tay",
    "nang tay ngang",
    "nâng tay ngang",
    "nang vai ngang",
    "nâng vai ngang",
    "side raise",
    "rear delt",
    "vai sau",
    "reverse fly",
    "face pull",
    "face-pull",
)


def _long_lever_extra(item: Any) -> int:
    if _has_any(_search_blob(item), _LONG_LEVER):
        return 1
    return 0


def _movement_relief(blob: str, role_l: str) -> int:
    """0 = test lift, 1 = heavier variation, 2 = small muscle. Ignores warmup."""
    if _has_any(blob, _SMALL_LOAD):
        return 2
    if _is_variant_load(blob):
        return 1
    if _is_anchor_load(blob):
        return 0
    if role_l in {"isolation", "accessory"}:
        return 2
    return 0


def relief_steps(
    item: Any,
    *,
    section: str | None = None,
    role: str | None = None,
) -> int:
    """Steps lighter than the pattern's main lift. Warmup adds two, floored later."""
    blob = _search_blob(item)
    role_l = str(role or "").strip().lower()
    if not role_l and item is not None:
        _names, _pattern, item_role = _item_blob(item)
        role_l = str(item_role or "").strip().lower()
    steps = _movement_relief(blob, role_l)
    sec = str(section or "").strip().lower()
    if sec in {"warmup", "primer"} or role_l in {"primer", "warmup"}:
        steps += 2
    return steps


def shift_band_level(level: str | None, steps: int) -> str | None:
    """Move along yellow→black. Negative steps are lighter. Stops at the ends."""
    key = normalize_band_level(level)
    if not key:
        return None
    idx = BAND_LEVEL_ORDER.index(key) + int(steps)
    idx = max(0, min(len(BAND_LEVEL_ORDER) - 1, idx))
    return BAND_LEVEL_ORDER[idx]


def band_slot_for_item(item: Any) -> str:
    family = pattern_family(item)
    if family == "push":
        return "push"
    if family == "pull":
        return "pull"
    return "squat"


def slot_band_level(baseline: dict[str, Any] | None, slot: str) -> str | None:
    base = baseline or {}
    key = {
        "push": "band_level_push",
        "pull": "band_level_pull",
        "squat": "band_level_squat",
    }.get(slot, "band_level")
    return normalize_band_level(base.get(key))


def slot_test_reps(baseline: dict[str, Any] | None, slot: str) -> int | None:
    base = baseline or {}
    if slot == "push":
        return _as_int(base.get("pushups_max"))
    if slot == "pull":
        return _as_int(base.get("pullups_max"))
    return _as_int(base.get("squats_max"))


def _amrap_ladder_delta(reps: int, *, max_up: int | None = None) -> int:
    """How many load steps to add so AMRAP lands near 10–20."""
    if reps > 30:
        delta = 2
    elif reps > 20:
        delta = 1
    elif reps < 10:
        delta = -1
    else:
        delta = 0
    if max_up is not None and delta > max_up:
        return max_up
    return delta


def _upward_kg_is_covered(test_kg: float, test_reps: int, next_kg: float) -> bool:
    """True when the test's own Epley still covers the bottom of the printed rep window.

    The window is the compound span after a successful bump resets calibrated reps to 15,
    using the same width ``prescribed_rep_label`` will print for these test reps.
    Epley is a ceiling check already in this module, not a measured 1RM.
    """
    width = rep_span_width(
        section="main",
        role="compound",
        test_reps=test_reps,
        isolation=False,
    )
    floor_reps, _hi = rep_window(15, width=width, isolation=False)
    needed = float(next_kg) * (1.0 + floor_reps / 30.0)
    return epley_1rm(test_kg, test_reps) + 1e-6 >= needed


def _calibrate_step(
    idx: int,
    n_steps: int,
    test_reps: int | None,
    *,
    ladder: tuple[float, ...] | None = None,
    max_up: int | None = None,
) -> tuple[int, int]:
    """Shift ladder steps so capacity sits in 10–20; return (index, calibrated_reps).

    AMRAP >20 → +1 step, >30 → +2 steps; <10 → −1. Working reps reset to 15 after a bump.
    Dumbbell upward steps are kept only when ``_upward_kg_is_covered`` passes.
    Bands pass ``max_up=1`` and no kg ladder.
    """
    n = max(1, int(n_steps))
    idx = max(0, min(n - 1, int(idx)))
    if test_reps is None:
        return idx, 15
    reps = int(test_reps)
    delta = _amrap_ladder_delta(reps, max_up=max_up)
    if delta == 0:
        return idx, reps
    if delta < 0:
        nxt = idx + delta
        if nxt >= 0:
            return nxt, 15
        return 0, max(1, reps)
    if ladder is None:
        nxt = idx + delta
        if nxt <= n - 1:
            return nxt, 15
        return n - 1, max(10, min(20, reps))
    accepted = idx
    for step in range(1, delta + 1):
        nxt = idx + step
        if nxt > n - 1:
            break
        if not _upward_kg_is_covered(ladder[idx], reps, ladder[nxt]):
            break
        accepted = nxt
    if accepted == idx:
        if idx == n - 1:
            return n - 1, max(10, min(20, reps))
        return idx, reps
    if accepted == n - 1 and idx + delta > n - 1:
        return n - 1, max(10, min(20, reps))
    return accepted, 15


def _even_floor(n: int) -> int:
    n = int(n)
    return n - (n % 2)


def rep_window(
    calibrated: int,
    *,
    width: int,
    isolation: bool = False,
) -> tuple[int, int]:
    """Even lo–hi span of 2, 4, or 6 reps from ~80% of calibrated AMRAP."""
    w = 2 if int(width) <= 2 else 4 if int(width) <= 4 else 6
    raw = int(round(0.8 * max(0, int(calibrated))))
    hi = _even_floor(max(6, raw))
    floor = 10 if isolation else 4
    cap = 20 if isolation else max(hi, floor + w)
    if isolation:
        hi = min(cap, max(floor, hi))
        hi = _even_floor(hi) or 10
    lo = hi - w
    if lo < floor:
        lo = floor
        hi = min(cap, lo + w)
    lo = max(floor, _even_floor(lo))
    hi = min(cap, lo + w)
    if isolation:
        hi = min(20, max(lo + 2, hi))
    return int(lo), int(hi)


def rep_span_width(
    *,
    section: str | None = None,
    role: str | None = None,
    test_reps: int | None = None,
    isolation: bool = False,
) -> int:
    """2 = heavy/low AMRAP compound, 4 = in-zone compound, 6 = isolation/warmup."""
    sec = str(section or "").strip().lower()
    role_l = str(role or "").strip().lower()
    if isolation or sec in {"warmup", "primer"} or role_l in {
        "primer",
        "warmup",
        "isolation",
        "accessory",
    }:
        return 6
    if test_reps is not None:
        n = int(test_reps)
        if n < 10 or _amrap_ladder_delta(n) > 0:
            return 2
    return 4


def compound_working_reps(calibrated: int) -> tuple[int, int]:
    return rep_window(calibrated, width=4, isolation=False)


def isolation_working_reps(calibrated: int) -> tuple[int, int]:
    return rep_window(calibrated, width=6, isolation=True)


def _timed_load_reps(reps: Any) -> bool:
    blob = str(reps or "").lower()
    return any(tok in blob for tok in ("phút", "phut", "giây", "giay", "min", "sec"))


def _stamp_isolation(section: str | None, role: str | None) -> bool:
    sec = str(section or "").strip().lower()
    role_l = str(role or "").strip().lower()
    return sec in {"warmup", "primer"} or role_l in {
        "primer",
        "warmup",
        "isolation",
        "accessory",
    }


def fallback_rep_label(*, isolation: bool) -> str:
    return "12-18" if isolation else "8-12"


def prescribed_rep_label(
    calibrated: int,
    *,
    section: str | None = None,
    role: str | None = None,
    test_reps: int | None = None,
    has_test: bool = True,
) -> str:
    isolation = _stamp_isolation(section, role)
    if not has_test:
        return fallback_rep_label(isolation=isolation)
    width = rep_span_width(
        section=section, role=role, test_reps=test_reps, isolation=isolation
    )
    lo, hi = rep_window(calibrated, width=width, isolation=isolation)
    return _rep_label(lo, hi)


def calibrate_band_level(
    test_level: Any,
    test_reps: int | None,
) -> tuple[str | None, int]:
    key = normalize_band_level(test_level)
    if not key:
        return None, 15
    idx, cal = _calibrate_step(
        BAND_LEVEL_ORDER.index(key),
        len(BAND_LEVEL_ORDER),
        test_reps,
        max_up=1,
    )
    return BAND_LEVEL_ORDER[idx], cal


def progress_band_prescription(
    test_level: Any,
    test_reps: int | None,
    *,
    section: str | None = None,
    role: str | None = None,
    easy: bool = False,
    item: Any = None,
) -> tuple[str | None, str | None]:
    """Main-lift colour after 10–20 calibration; accessories step down from that.

    Already-black + AMRAP >20 stacks a second tube (yellow) on the main lift only.
    L1/weak (`easy`) drops one colour on the anchor before relief steps.
    """
    started = normalize_band_level(test_level)
    working, _cal = calibrate_band_level(test_level, test_reps)
    if not working:
        return None, None
    idx = BAND_LEVEL_ORDER.index(working)
    if easy:
        idx = max(0, idx - 1)
    steps = relief_steps(item, section=section, role=role)
    if steps == 0 and _band_single_leg_relief(item):
        steps = 1
    idx = max(0, idx - steps)
    color = BAND_LEVEL_ORDER[idx]
    extra = None
    if (
        steps == 0
        and color == "black"
        and started == "black"
        and test_reps is not None
        and int(test_reps) > 20
    ):
        extra = "yellow"
    return color, extra


# Pair plates: 12×3 kg + 4×1.25 kg. Both ends of a bell match.
# Max is 3×3 kg per end (18 kg). The top step does not add a 1.25 kg plate.
DB_PLATE_KG = (2.5, 6.0, 8.5, 12.0, 14.5, 18.0)
DB_EACH_SIDE_KG = DB_PLATE_KG
DB_SQUAT_KG = DB_PLATE_KG


def _db_ladder(slot: str) -> tuple[float, ...]:
    return DB_SQUAT_KG if str(slot or "").strip().lower() == "squat" else DB_EACH_SIDE_KG


def snap_db_kg(raw: Any, slot: str = "press") -> float | None:
    kg = _as_float(raw)
    if kg is None or kg <= 0:
        return None
    ladder = _db_ladder(slot)
    return min(ladder, key=lambda step: abs(step - kg))


def _db_light_steps(section: str | None, role: str | None, item: Any = None) -> int:
    """Plate steps lighter than the pattern's main lift."""
    return relief_steps(item, section=section, role=role)


def calibrate_db_load(
    test_kg: Any,
    test_reps: int | None,
    *,
    slot: str,
) -> tuple[float | None, int]:
    snapped = snap_db_kg(test_kg, slot)
    if snapped is None:
        return None, 15
    ladder = _db_ladder(slot)
    idx, cal = _calibrate_step(
        ladder.index(snapped),
        len(ladder),
        test_reps,
        ladder=ladder,
    )
    return ladder[idx], cal


def progress_db_prescription(
    test_kg: Any,
    test_reps: int | None,
    *,
    slot: str,
    section: str | None = None,
    role: str | None = None,
    easy: bool = False,
    item: Any = None,
    gender: Any = None,
) -> tuple[float | None, int]:
    """Compound kg after 10–20 calibration; isolation/warmup and L1/weak step lighter."""
    kg, cal = calibrate_db_load(test_kg, test_reps, slot=slot)
    if kg is None:
        return None, cal
    ladder = _db_ladder(slot)
    idx = ladder.index(kg)
    steps = _db_light_steps(section, role, item) + (1 if easy else 0)
    steps += _long_lever_extra(item)
    if steps:
        idx = max(0, min(len(ladder) - 1, idx - int(steps)))
    return ladder[idx], cal


def prescription_rpe(raw: Any) -> float | None:
    """PlanSetPrescription.rpe is 1–10; engine uses 0 as “unset”."""
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if 1 <= value <= 10:
        return value
    return None


def suggest_load_note_vi(label: str | None) -> str | None:
    s = str(label or "").strip()
    if not s:
        return None
    if s.lower().startswith("gợi ý"):
        return s[:64]
    return f"Gợi ý: {s}"[:64]


def band_load_note_vi(primary: Any, extra: Any = None) -> str | None:
    main = band_level_label_vi(primary)
    if not main:
        return None
    extra_key = normalize_band_level(extra)
    if not extra_key:
        return main
    return (
        f"{main} + {BAND_LEVEL_KG[extra_key]} kg ({BAND_LEVEL_LBS[extra_key]} lbs)"
    )


def is_band_exercise(item: Any) -> bool:
    if item is None:
        return False
    if isinstance(item, dict):
        slugs = item.get("equipment_slugs") or item.get("equipment") or ()
        name = f"{item.get('name_en') or ''} {item.get('name_vi') or ''}".lower()
    else:
        slugs = getattr(item, "equipment_slugs", None) or ()
        name = f"{getattr(item, 'name_en', '') or ''} {getattr(item, 'name_vi', '') or ''}".lower()
    slug_s = {str(s or "").strip().lower() for s in slugs if str(s or "").strip()}
    if any("resistance-band" in s or s == "day-mini-band" for s in slug_s):
        return True
    return any(
        tok in name
        for tok in (
            "band",
            "dây kháng",
            "day khang",
            "dây thun",
            "day thun",
            "loop band",
        )
    )


def _as_experience_level(raw: Any) -> int:
    try:
        return max(1, min(3, int(raw)))
    except (TypeError, ValueError):
        return 2


def default_band_level(*, gender: Any = None, experience_level: Any = None) -> str:
    female = str(gender or "").strip().lower() == "female"
    level = _as_experience_level(experience_level)
    if female and level <= 1:
        return "yellow"
    if female or level <= 1:
        return "red"
    return "blue"


def default_db_kg(*, gender: Any = None, experience_level: Any = None, slot: str = "press") -> float:
    female = str(gender or "").strip().lower() == "female"
    level = _as_experience_level(experience_level)
    squat = str(slot or "").strip().lower() == "squat"
    if female and level <= 1:
        return 6.0 if squat else 2.5
    if female or level <= 1:
        return 8.5 if squat else 6.0
    return 12.0 if squat else 8.5


def _stamp_easy(baseline: dict[str, Any] | None) -> bool:
    base = baseline or {}
    flag = base.get("_easy")
    if flag is True:
        return True
    if flag is False:
        return False
    try:
        return int(base.get("experience_level")) <= 1
    except (TypeError, ValueError):
        return False


def _db_easy(baseline: dict[str, Any] | None, fallback: bool) -> bool:
    """Extra dumbbell step is for beginners only.

    A session-wide ``_easy`` flag (weak average score) must not drop plates
    for experience levels 2 and 3. Missing experience keeps ``fallback``.
    """
    base = baseline or {}
    if base.get("experience_level") is None:
        return fallback
    return _as_experience_level(base.get("experience_level")) <= 1


def attach_band_set_prescriptions(
    days: list[Any] | Any,
    *,
    meta_by_id: dict[int, Any] | None,
    fitness_baseline: dict[str, Any] | None,
) -> None:
    """Stamp per-set band color on generated band exercises."""
    base = fitness_baseline or {}
    easy = _stamp_easy(base)
    fallback = default_band_level(
        gender=base.get("gender"),
        experience_level=base.get("experience_level"),
    )
    day_list = days if isinstance(days, list) else [days]
    metas = meta_by_id or {}
    from app.schemas.plans import PlanSetPrescription

    for day in day_list:
        for ex in list(getattr(day, "exercises", None) or []):
            eid = int(getattr(ex, "exercise_id", 0) or 0)
            meta = metas.get(eid)
            existing = getattr(ex, "set_prescriptions", None)
            if existing:
                current_sets = max(1, int(getattr(ex, "sets", None) or 1))
                if len(existing) != current_sets and is_band_exercise(meta):
                    from app.services.periodization import _sync_set_prescriptions

                    ex.set_prescriptions = _sync_set_prescriptions(
                        existing,
                        sets=current_sets,
                        reps=getattr(ex, "reps", None),
                        rest_seconds=int(getattr(ex, "rest_seconds", None) or 90),
                    )
                continue
            if not is_band_exercise(meta):
                continue
            section = str(getattr(ex, "section", None) or "main")
            role = None
            if meta is not None:
                role = (
                    meta.get("movement_role")
                    if isinstance(meta, dict)
                    else getattr(meta, "movement_role", None)
                )
            slot = band_slot_for_item(meta)
            test_color = slot_band_level(base, slot)
            test_reps = slot_test_reps(base, slot)
            has_test = test_color is not None or test_reps is not None
            use_easy = easy if has_test else False
            assumed = test_color or fallback
            anchor_color, _anchor_extra = progress_band_prescription(
                assumed,
                test_reps if has_test else None,
                section="main",
                role="compound",
                easy=use_easy,
            )
            color, extra = progress_band_prescription(
                assumed,
                test_reps if has_test else None,
                section=section,
                role=role,
                easy=use_easy,
                item=meta,
            )
            label = suggest_load_note_vi(band_load_note_vi(color, extra))
            if not label:
                continue
            # A single count is already the week's target (30-minute challenge).
            # Keep it, and only attach the band color. Ranges still get a label.
            if str(getattr(ex, "reps", "") or "").strip().isdigit():
                n = max(1, int(getattr(ex, "sets", None) or 1))
                kept = str(getattr(ex, "reps")).strip()
                rest = int(getattr(ex, "rest_seconds", None) or 90)
                rpe = prescription_rpe(getattr(ex, "rpe", None))
                ex.set_prescriptions = [
                    PlanSetPrescription(
                        reps=kept,
                        rest_seconds=rest,
                        rpe=rpe,
                        load_note_vi=label,
                    )
                    for _ in range(n)
                ]
                continue
            _lv, cal = calibrate_band_level(assumed, test_reps if has_test else None)
            lighter = (
                anchor_color is not None
                and color is not None
                and BAND_LEVEL_ORDER.index(color) < BAND_LEVEL_ORDER.index(anchor_color)
            )
            relief_move = relief_steps(meta, section="main", role=role)
            if (
                str(getattr(ex, "section", "") or "") not in {"abs", "cardio", "warmup", "primer"}
                and not _timed_load_reps(getattr(ex, "reps", None))
            ):
                wide = relief_move >= 2 or _stamp_isolation(section, role)
                label_role = role
                label_section = section
                if wide and not lighter:
                    label_role = "compound"
                    label_section = "main"
                elif wide and lighter:
                    label_role = "isolation"
                ex.reps = prescribed_rep_label(
                    cal,
                    section=label_section,
                    role=label_role,
                    test_reps=test_reps if has_test else None,
                    has_test=has_test,
                )
            n = max(1, int(getattr(ex, "sets", None) or 1))
            reps = getattr(ex, "reps", None)
            rest = int(getattr(ex, "rest_seconds", None) or 90)
            rpe = prescription_rpe(getattr(ex, "rpe", None))
            ex.set_prescriptions = [
                PlanSetPrescription(
                    reps=reps if reps is not None else "12",
                    rest_seconds=rest,
                    rpe=rpe,
                    load_note_vi=label,
                )
                for _ in range(n)
            ]
            notes = str(getattr(ex, "notes_vi", None) or "").strip()
            if notes:
                kept = [
                    part.strip()
                    for part in notes.rstrip(".").split(".")
                    if part.strip()
                    and "mức dây" not in part.lower()
                    and not part.strip().lower().startswith("dây ")
                ]
                ex.notes_vi = (". ".join(kept) + ".") if kept else None
            if relief_move > 0 and not lighter and section not in {
                "abs",
                "cardio",
                "warmup",
                "primer",
            }:
                ex.notes_vi = _append_floor_note(ex.notes_vi, FLOOR_BAND_NOTE_VI)
            if ex.notes_vi:
                from app.services.workout_generation.coach_notes import align_rep_cues

                ex.notes_vi = align_rep_cues(ex.notes_vi, ex.reps)


def _append_floor_note(notes: str | None, sentence: str) -> str:
    text = str(notes or "").strip()
    if sentence in text:
        return text
    return f"{text} {sentence}".strip()


_DB_NAME_KEYS = (
    "dumbbell",
    "tạ đơn",
    "ta don",
    "goblet",
    "kettlebell",
    "tạ ấm",
    "ta am",
)
_NOT_DB_NAME_KEYS = (
    "không tạ",
    "khong ta",
    "bodyweight",
    "push-up",
    "push up",
    "chống đẩy",
    "chong day",
    "pull-up",
    "pull up",
    "kéo xà",
    "keo xa",
    "plank",
    "jumping jack",
)
_DB_LIFT_KEYS = (
    "press",
    "đẩy",
    "day nguc",
    "day vai",
    "row",
    "chèo",
    "cheo",
    "fly",
    "ép ngực",
    "ep nguc",
    "raise",
    "nâng vai",
    "nang vai",
    "curl",
    "deadlift",
    "rdl",
    "shrug",
    "pullover",
    "kickback",
    "arnold",
    "mở ngực",
    "mo nguc",
)


def is_dumbbell_exercise(item: Any) -> bool:
    """True for named DB lifts, or slug=dumbbell plus a loaded-lift name — never BW."""
    if item is None or is_band_exercise(item):
        return False
    if isinstance(item, dict):
        name = f"{item.get('name_en') or ''} {item.get('name_vi') or ''}".lower()
        slugs = item.get("equipment_slugs") or item.get("equipment") or ()
    else:
        name = f"{getattr(item, 'name_en', '') or ''} {getattr(item, 'name_vi', '') or ''}".lower()
        slugs = getattr(item, "equipment_slugs", None) or ()
    if any(tok in name for tok in _NOT_DB_NAME_KEYS):
        return False
    if any(tok in name for tok in _DB_NAME_KEYS):
        return True
    linked = {str(s).strip().lower() for s in (slugs or ()) if str(s).strip()}
    if "dumbbell" not in linked:
        return False
    return any(tok in name for tok in _DB_LIFT_KEYS)


def should_stamp_db_load(item: Any, *, section: str | None = None) -> bool:
    sec = str(section or "main").strip().lower()
    if sec in {"cardio", "cooldown"}:
        return False
    if item is None or is_band_exercise(item):
        return False
    names, _pattern, role = _item_blob(item)
    if role in {"cardio", "conditioning", "core"}:
        return False
    from app.services.workout_generation.effort_mode import exercise_effort_mode

    mode = exercise_effort_mode(item, plan_section=sec)
    if mode in {"hold", "continuous"}:
        return False
    if "plank" in names or "hollow" in names:
        return False
    return is_dumbbell_exercise(item)


_ONE_ARM_KEYS = (
    "one-arm",
    "one arm",
    "single-arm",
    "single arm",
    "một tay",
    "mot tay",
    "suitcase",
)
_ONE_BELL_KEYS = (
    "goblet",
    "ôm tạ",
    "om ta",
    "front squat",
    "sumo squat",
    "skullcrusher",
    "skull crusher",
    "overhead tricep",
    "seated overhead tricep",
    "situp",
    "sit-up",
    "sit up",
    "leg curl",
    "hamstring curl",
    "cuốn đùi sau",
)
_SPLIT_LOAD_KEYS = (
    "lunge",
    "step-up",
    "step up",
    "kickstand",
    "single-leg",
    "single leg",
    "một chân",
    "mot chan",
    "kickback",
    "concentration",
    "unilateral",
    "one-arm",
    "one arm",
    "single-arm",
    "single arm",
    "một tay",
    "mot tay",
    "single leg calf",
)


def _is_one_arm_db(item: Any) -> bool:
    names, _pattern, _role = _item_blob(item)
    return any(tok in names for tok in _ONE_ARM_KEYS)


def _db_hold_kind(item: Any) -> str:
    """one_bell = two hands on one DB; split = one arm/leg; pair = a DB in each hand."""
    names, _pattern, _role = _item_blob(item)
    if any(tok in names for tok in _SPLIT_LOAD_KEYS):
        return "split"
    if any(tok in names for tok in _ONE_BELL_KEYS):
        return "one_bell"
    return "pair"


def _halve_db_kg(kg: Any, slot: str) -> float | None:
    raw = _as_float(kg)
    if raw is None or raw <= 0:
        return None
    return snap_db_kg(raw / 2.0, slot)


def _db_slot_for_item(item: Any) -> str:
    family = pattern_family(item)
    if family == "pull":
        return "row"
    if family == "legs":
        return "squat"
    if family == "push":
        return "press"
    names, pattern, _role = _item_blob(item)
    if pattern in {"squat", "hinge"} or _has_any(
        names, ("squat", "goblet", "lunge", "bulgarian", "deadlift")
    ):
        return "squat"
    if pattern == "h_pull" or _has_any(names, ("row", "chèo", "cheo")):
        return "row"
    return "press"


def attach_db_set_prescriptions(
    days: list[Any] | Any,
    *,
    meta_by_id: dict[int, Any] | None,
    fitness_baseline: dict[str, Any] | None,
) -> None:
    """Stamp per-set dumbbell kg as a suggestion, not a hard prescription."""
    base = fitness_baseline or {}
    easy = _db_easy(base, _stamp_easy(base))
    day_list = days if isinstance(days, list) else [days]
    metas = meta_by_id or {}
    from app.schemas.plans import PlanSetPrescription

    for day in day_list:
        for ex in list(getattr(day, "exercises", None) or []):
            eid = int(getattr(ex, "exercise_id", 0) or 0)
            meta = metas.get(eid)
            if not should_stamp_db_load(meta, section=str(getattr(ex, "section", None) or "main")):
                continue
            section = str(getattr(ex, "section", None) or "main")
            role = None
            if meta is not None:
                role = (
                    meta.get("movement_role")
                    if isinstance(meta, dict)
                    else getattr(meta, "movement_role", None)
                )
            slot = _db_slot_for_item(meta)
            if slot == "squat":
                test_kg = _as_float(base.get("goblet_kg"))
                test_reps = _as_int(base.get("goblet_reps")) or _as_int(base.get("squats_max"))
            elif slot == "row":
                test_kg = _as_float(base.get("db_row_kg"))
                test_reps = _as_int(base.get("db_row_reps"))
            else:
                test_kg = _as_float(base.get("db_press_kg"))
                test_reps = _as_int(base.get("db_press_reps"))
            used_test = test_kg is not None
            if not used_test:
                test_kg = default_db_kg(
                    gender=base.get("gender"),
                    experience_level=base.get("experience_level"),
                    slot=slot,
                )
                test_reps = None
            use_easy = easy if used_test else False
            anchor_work, _anchor_cal = progress_db_prescription(
                test_kg,
                test_reps,
                slot=slot,
                section="main",
                role="compound",
                easy=use_easy,
            )
            work, cal = progress_db_prescription(
                test_kg,
                test_reps,
                slot=slot,
                section=section,
                role=role,
                easy=use_easy,
                item=meta,
                gender=base.get("gender"),
            )
            if not work:
                continue
            family = pattern_family(meta)
            anchor_hold = "one_bell" if family == "legs" else "pair"
            anchor_kg = _held_db_kg(anchor_work, anchor_hold, slot)
            hold = _db_hold_kind(meta)
            work = _held_db_kg(work, hold, slot)
            if not work:
                continue
            kg = round_kg(work)
            lighter = anchor_kg is not None and kg < anchor_kg
            relief_move = relief_steps(meta, section="main", role=role)
            per_hand = hold == "pair" or (hold == "split" and slot in {"press", "row"})
            suffix = "kg mỗi tay" if per_hand else "kg"
            label = suggest_load_note_vi(f"{kg:g}{suffix}")
            if not label:
                continue
            existing = getattr(ex, "set_prescriptions", None)
            if existing:
                for prescribed in existing:
                    if hasattr(prescribed, "load_note_vi"):
                        prescribed.load_note_vi = label
                continue
            if str(getattr(ex, "reps", "") or "").strip().isdigit():
                n = max(1, int(getattr(ex, "sets", None) or 1))
                kept = str(getattr(ex, "reps")).strip()
                rest = int(getattr(ex, "rest_seconds", None) or 90)
                rpe = prescription_rpe(getattr(ex, "rpe", None))
                ex.set_prescriptions = [
                    PlanSetPrescription(
                        reps=kept,
                        rest_seconds=rest,
                        rpe=rpe,
                        load_note_vi=label,
                    )
                    for _ in range(n)
                ]
                continue
            from app.services.workout_generation.effort_mode import exercise_effort_mode

            if (
                str(getattr(ex, "section", "") or "") not in {"abs", "cardio", "warmup", "primer"}
                and not (
                    _timed_load_reps(getattr(ex, "reps", None))
                    and exercise_effort_mode(meta) == "hold"
                )
            ):
                wide = relief_move >= 2 or _stamp_isolation(section, role)
                label_role = role
                label_section = section
                if wide and not lighter:
                    label_role = "compound"
                    label_section = "main"
                elif wide and lighter:
                    label_role = "isolation"
                ex.reps = prescribed_rep_label(
                    cal,
                    section=label_section,
                    role=label_role,
                    test_reps=test_reps,
                    has_test=used_test,
                )
            n = max(1, int(getattr(ex, "sets", None) or 1))
            reps = getattr(ex, "reps", None)
            rest = int(getattr(ex, "rest_seconds", None) or 90)
            rpe = prescription_rpe(getattr(ex, "rpe", None))
            ex.set_prescriptions = [
                PlanSetPrescription(
                    reps=reps if reps is not None else "12",
                    rest_seconds=rest,
                    rpe=rpe,
                    load_note_vi=label,
                )
                for _ in range(n)
            ]
            notes = str(getattr(ex, "notes_vi", None) or "").strip()
            if notes:
                kept = [
                    part.strip()
                    for part in notes.rstrip(".").split(".")
                    if part.strip()
                    and "gợi ý tạ" not in part.lower()
                    and "kg mỗi tay" not in part.lower()
                    and "kg tổng" not in part.lower()
                ]
                ex.notes_vi = (". ".join(kept) + ".") if kept else None
            if relief_move > 0 and not lighter and section not in {
                "abs",
                "cardio",
                "warmup",
                "primer",
            }:
                ex.notes_vi = _append_floor_note(ex.notes_vi, FLOOR_DB_NOTE_VI)
            if ex.notes_vi:
                from app.services.workout_generation.coach_notes import align_rep_cues

                ex.notes_vi = align_rep_cues(ex.notes_vi, ex.reps)


def _held_db_kg(work: float | None, hold: str, slot: str) -> float | None:
    if not work:
        return None
    # Press and row tests are already kg per hand. Only a one-bell squat total is halved.
    if slot == "squat" and hold in {"split", "pair"}:
        work = _halve_db_kg(work, slot)
    if not work:
        return None
    return round_kg(work)


def _band_single_leg_relief(item: Any) -> bool:
    """Lunges are not halved on a band, so they take the same one-color drop as a hinge."""
    return _has_any(
        _search_blob(item),
        (
            "lunge",
            "chùng",
            "chung chan",
            "bulgarian",
            "step-up",
            "step up",
            "bước lên",
            "buoc len",
        ),
    )


def infer_test_kit(baseline: dict[str, Any] | None, equipment_list: list[str] | None) -> str:
    """Return dumbbell, band, or bar_rings only when the gear list or test kit matches."""
    slugs = {str(s or "").strip().lower() for s in (equipment_list or []) if str(s or "").strip()}
    if "dumbbell" in slugs:
        return "dumbbell"
    if any("resistance-band" in s or s == "day-mini-band" for s in slugs):
        return "band"
    if slugs & {"pull-up-bar", "gymnastic-rings"}:
        return "bar_rings"
    raw = str((baseline or {}).get("test_kit") or "").strip().lower()
    if raw in _KIT_ALIASES:
        return _KIT_ALIASES[raw]
    return ""


def _rep_label(lo: int, hi: int) -> str:
    return f"{lo}-{hi}" if lo != hi else str(lo)


def _hint(
    pattern: str,
    *,
    working_reps: str,
    load_kg_each: float | None = None,
    note_vi: str,
    band_level: str | None = None,
    load_note_vi: str | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "pattern": pattern,
        "working_reps": working_reps,
        "note_vi": note_vi,
    }
    if load_kg_each is not None and load_kg_each > 0:
        row["load_kg_each"] = round_kg(load_kg_each)
    if load_note_vi:
        row["load_note_vi"] = load_note_vi
    elif band_level:
        row["band_level"] = band_level
        label = band_level_label_vi(band_level)
        if label:
            row["load_note_vi"] = label
    if band_level:
        row["band_level"] = band_level
    return row


def build_tests_vi(kit: str, baseline: dict[str, Any], gender: str | None = None) -> list[str]:
    """Vietnamese sentences naming the tests the user actually did."""
    out: list[str] = []
    female = str(gender or "").strip().lower() == "female"
    plank = _as_int(baseline.get("plank_seconds"))

    if kit == "dumbbell":
        press_r = _as_int(baseline.get("db_press_reps"))
        press_kg = _as_float(baseline.get("db_press_kg"))
        row_r = _as_int(baseline.get("db_row_reps"))
        row_kg = _as_float(baseline.get("db_row_kg"))
        gob_r = _as_int(baseline.get("goblet_reps"))
        gob_kg = _as_float(baseline.get("goblet_kg"))
        if press_r is not None:
            if press_kg:
                out.append(f"đẩy ngực tạ đơn {press_r} cái × {press_kg:g} kg")
            else:
                out.append(f"đẩy ngực tạ đơn {press_r} cái")
        if row_r is not None:
            if row_kg:
                out.append(f"chèo tạ đơn {row_r} cái × {row_kg:g} kg")
            else:
                out.append(f"chèo tạ đơn {row_r} cái")
        if gob_r is not None:
            if gob_kg:
                out.append(f"goblet squat {gob_r} cái × {gob_kg:g} kg")
            else:
                out.append(f"goblet squat {gob_r} cái")
        elif _as_int(baseline.get("squats_max")) is not None:
            out.append(f"squat {_as_int(baseline.get('squats_max'))} cái")
    elif kit == "band":
        push = _as_int(baseline.get("pushups_max"))
        pull = _as_int(baseline.get("pullups_max"))
        squat = _as_int(baseline.get("squats_max"))
        if push is not None:
            out.append(f"đẩy ngực dây {push} cái")
        if pull is not None:
            out.append(f"kéo xô dây {pull} cái")
        if squat is not None:
            out.append(f"squat {squat} cái")
        for slot, title in (("push", "đẩy"), ("pull", "kéo"), ("squat", "squat")):
            color = slot_band_level(baseline, slot)
            if not color:
                continue
            label = band_level_label_vi(color) or color
            out.append(f"cân nặng dây {title} {label}")
        level = str(baseline.get("band_level") or "").strip()
        if level and not any(
            slot_band_level(baseline, slot) for slot in ("push", "pull", "squat")
        ):
            label = band_level_label_vi(level) or level
            out.append(f"cân nặng dây {label}")
    elif kit == "bar_rings":
        push = _as_int(baseline.get("pushups_max"))
        if push is not None:
            variant = str(baseline.get("pushup_variant") or "")
            name = "chống đẩy gối" if variant == "knee" else "chống đẩy"
            out.append(f"{name} {push} cái")
        hang = _as_int(baseline.get("pull_hold_seconds"))
        inv = _as_int(baseline.get("inverted_rows_max"))
        pull = _as_int(baseline.get("pullups_max"))
        variant = str(baseline.get("pull_test_variant") or "")
        if variant == "hang" or (hang is not None and pull is None and inv is None):
            if hang is not None:
                out.append(f"treo xà {hang} giây")
        elif variant.startswith("inverted") or inv is not None:
            if inv is not None:
                out.append(f"chèo vòng treo {inv} cái")
        elif pull is not None:
            out.append("treo xà" if female and pull == 0 else f"kéo xà {pull} cái")
        squat = _as_int(baseline.get("squats_max"))
        if squat is not None:
            out.append(f"squat {squat} cái")

    if plank is not None:
        out.append(f"plank {plank} giây")
    return out


def build_load_hints(
    kit: str,
    baseline: dict[str, Any],
    weight_kg: Any = None,
    *,
    easy: bool = False,
) -> list[dict[str, Any]]:
    hints: list[dict[str, Any]] = []
    bw = _as_float(weight_kg) or 0.0
    pct_note = "60–75% max test" if easy else "70–80% max test"

    def _wr(n: int) -> tuple[int, int]:
        return working_rep_band(n, easy=easy)

    if kit == "dumbbell":
        easy = _db_easy(baseline, easy)
        pct_note = "60–75% max test" if easy else "70–80% max test"

        def _wr(n: int) -> tuple[int, int]:
            return working_rep_band(n, easy=easy)

        press_r = _as_int(baseline.get("db_press_reps"))
        press_kg = _as_float(baseline.get("db_press_kg"))
        if press_r is not None and press_kg:
            work, cal = progress_db_prescription(
                press_kg,
                press_r,
                slot="press",
                section="main",
                role="compound",
                easy=easy,
            )
            wr = compound_working_reps(cal)
            iso_kg, _ = progress_db_prescription(
                press_kg,
                press_r,
                slot="press",
                section="isolation",
                role="isolation",
                easy=easy,
            )
            inc_kg, _ = progress_db_prescription(
                press_kg,
                press_r,
                slot="press",
                section="main",
                role="compound",
                easy=easy,
                item={"name_en": "incline press", "name_vi": "đẩy ngực dốc lên"},
            )
            iso_wr = isolation_working_reps(cal)
            hints.append(
                _hint(
                    "h_press",
                    working_reps=_rep_label(*wr),
                    load_kg_each=work,
                    load_note_vi=f"{round_kg(work or 0):g}kg",
                    note_vi=(
                        f"Đẩy ngực tạ đơn: {round_kg(work or 0):g} kg mỗi tay "
                        f"({_rep_label(*wr)} cái)."
                    ),
                )
            )
            hints.append(
                _hint(
                    "h_press_incline",
                    working_reps=_rep_label(*wr),
                    load_kg_each=inc_kg,
                    load_note_vi=f"{round_kg(inc_kg or 0):g}kg",
                    note_vi=(
                        f"Đẩy ngực dốc tạ đơn: {round_kg(inc_kg or 0):g} kg mỗi tay "
                        f"(nhẹ hơn đẩy phẳng 1 nấc)."
                    ),
                )
            )
            hints.append(
                _hint(
                    "iso_chest",
                    working_reps=_rep_label(*iso_wr),
                    load_kg_each=iso_kg,
                    load_note_vi=(
                        f"{round_kg(iso_kg or 0):g}kg"
                    ),
                    note_vi=(
                        f"Isolation/fly ngực {round_kg(iso_kg or 0):g} kg, "
                        f"{_rep_label(*iso_wr)} cái ({pct_note})."
                    ),
                )
            )
        elif press_r is not None:
            wr = _wr(press_r)
            hints.append(
                _hint(
                    "h_press",
                    working_reps=_rep_label(*wr),
                    note_vi=f"Đẩy ngực: {_rep_label(*wr)} cái ({pct_note}).",
                )
            )
        row_r = _as_int(baseline.get("db_row_reps"))
        row_kg = _as_float(baseline.get("db_row_kg"))
        if row_r is not None and row_kg:
            work, cal = progress_db_prescription(
                row_kg,
                row_r,
                slot="row",
                section="main",
                role="compound",
                easy=easy,
            )
            wr = compound_working_reps(cal)
            hints.append(
                _hint(
                    "h_pull",
                    working_reps=_rep_label(*wr),
                    load_kg_each=work,
                    load_note_vi=f"{round_kg(work or 0):g}kg",
                    note_vi=(
                        f"Chèo tạ đơn hai tay: {round_kg(work or 0):g} kg mỗi tay "
                        f"({_rep_label(*wr)} cái)."
                    ),
                )
            )
            hints.append(
                _hint(
                    "h_pull_one_arm",
                    working_reps=_rep_label(*wr),
                    load_kg_each=work,
                    load_note_vi=f"{round_kg(work or 0):g}kg",
                    note_vi=(
                        f"Chèo tạ đơn một tay: {round_kg(work or 0):g} kg mỗi tay "
                        f"({_rep_label(*wr)} cái)."
                    ),
                )
            )
        elif row_r is not None:
            wr = _wr(row_r)
            hints.append(
                _hint(
                    "h_pull",
                    working_reps=_rep_label(*wr),
                    note_vi=f"Chèo: {_rep_label(*wr)} cái ({pct_note}).",
                )
            )
        gob_r = _as_int(baseline.get("goblet_reps")) or _as_int(baseline.get("squats_max"))
        gob_kg = _as_float(baseline.get("goblet_kg"))
        if gob_r is not None and gob_kg:
            work, cal = progress_db_prescription(
                gob_kg,
                gob_r,
                slot="squat",
                section="main",
                role="compound",
                easy=easy,
            )
            wr = compound_working_reps(cal)
            hints.append(
                _hint(
                    "squat",
                    working_reps=_rep_label(*wr),
                    load_kg_each=work,
                    load_note_vi=f"{round_kg(work or 0):g}kg",
                    note_vi=(
                        f"Goblet squat: {round_kg(work or 0):g} kg "
                        f"({_rep_label(*wr)} cái)."
                    ),
                )
            )
        elif gob_r is not None:
            wr = _wr(gob_r)
            hints.append(
                _hint(
                    "squat",
                    working_reps=_rep_label(*wr),
                    note_vi=f"Squat: {_rep_label(*wr)} cái ({pct_note}).",
                )
            )
        return hints

    if kit == "band":

        def _slot_hint(slot: str) -> tuple[str | None, str, str | None, int]:
            reps = slot_test_reps(baseline, slot)
            color, extra = progress_band_prescription(
                slot_band_level(baseline, slot),
                reps,
                section="main",
                role="compound",
                easy=easy,
            )
            _lv, cal = calibrate_band_level(slot_band_level(baseline, slot), reps)
            note = band_load_note_vi(color, extra)
            extra_txt = f" ({note})" if note else ""
            return color, extra_txt, note, cal

        push_lv, push_extra, push_note, push_cal = _slot_hint("push")
        pull_lv, pull_extra, pull_note, pull_cal = _slot_hint("pull")
        squat_lv, squat_extra, squat_note, squat_cal = _slot_hint("squat")
        push = _as_int(baseline.get("pushups_max"))
        if push is not None:
            wr = compound_working_reps(push_cal)
            hints.append(
                _hint(
                    "h_press",
                    working_reps=_rep_label(*wr),
                    note_vi=f"Band Chest Press / đẩy ngực dây: {_rep_label(*wr)} cái — không bịa kg.{push_extra}",
                    band_level=push_lv,
                    load_note_vi=push_note,
                )
            )
            iso_lv, _ = progress_band_prescription(
                slot_band_level(baseline, "push"),
                push,
                section="main",
                role="isolation",
                easy=easy,
            )
            iso_wr = isolation_working_reps(push_cal)
            iso_note = band_load_note_vi(iso_lv, None)
            hints.append(
                _hint(
                    "iso_chest",
                    working_reps=_rep_label(*iso_wr),
                    note_vi=f"Isolation ngực dây: {_rep_label(*iso_wr)} cái.{(' (' + iso_note + ')') if iso_note else ''}",
                    band_level=iso_lv,
                    load_note_vi=iso_note,
                )
            )
        pull = _as_int(baseline.get("pullups_max"))
        if pull is not None:
            wr = compound_working_reps(pull_cal)
            note = f"Kéo xô/chèo dây: {_rep_label(*wr)} cái — không bịa kg{pull_extra}."
            hints.append(
                _hint(
                    "v_pull",
                    working_reps=_rep_label(*wr),
                    note_vi=note,
                    band_level=pull_lv,
                    load_note_vi=pull_note,
                )
            )
            hints.append(
                _hint(
                    "h_pull",
                    working_reps=_rep_label(*wr),
                    note_vi=note,
                    band_level=pull_lv,
                    load_note_vi=pull_note,
                )
            )
        squat = _as_int(baseline.get("squats_max"))
        if squat is not None:
            wr = compound_working_reps(squat_cal)
            hints.append(
                _hint(
                    "squat",
                    working_reps=_rep_label(*wr),
                    note_vi=f"Squat dây: {_rep_label(*wr)} cái.{squat_extra}",
                    band_level=squat_lv,
                    load_note_vi=squat_note,
                )
            )
        return hints

    if kit != "bar_rings":
        return hints

    push = _as_int(baseline.get("pushups_max"))
    variant = str(baseline.get("pushup_variant") or "")
    if push is not None:
        wr = _wr(push)
        bench_kg = None
        db_press = None
        if bw > 0 and variant != "knee":
            load = 0.66 * bw
            factor = clamp(push / 20.0, 0.45, 1.3)
            bench_kg = load * factor
            db_press = 0.40 * bench_kg
        name = "Chống đẩy gối" if variant == "knee" else "Chống đẩy"
        note = f"{name}: {_rep_label(*wr)} cái."
        if db_press:
            note += (
                f" Nếu lịch có tạ: bench 8–10 ~{round_kg(bench_kg or 0):g} kg; "
                f"DB press mỗi tay ~{round_kg(db_press):g} kg."
            )
        hints.append(
            _hint("h_press", working_reps=_rep_label(*wr), load_kg_each=db_press, note_vi=note)
        )
        if variant == "knee":
            fl = floor_from_knee_band(push)
            hints.append(
                _hint(
                    "h_press_floor",
                    working_reps=_rep_label(*fl),
                    note_vi=f"Chống đẩy sàn (từ test quỳ): {_rep_label(*fl)} cái.",
                )
            )

    pull_variant = str(baseline.get("pull_test_variant") or "").strip().lower()
    inv = _as_int(baseline.get("inverted_rows_max"))
    pullups = _as_int(baseline.get("pullups_max"))
    inverted = pull_variant.startswith("inverted") or (inv is not None and pullups is None)
    if inverted and inv is not None:
        wr = _wr(inv)
        hints.append(
            _hint(
                "h_pull",
                working_reps=_rep_label(*wr),
                note_vi=f"Chèo vòng treo: {_rep_label(*wr)} cái — không gắn kg kéo xà.",
            )
        )
    elif pullups is not None:
        wr = _wr(pullups)
        pulldown = None
        db_row = None
        if bw > 0:
            one_rm = bw * (1.0 + pullups / 30.0)
            pulldown = working_8_10(one_rm)
            db_row = 0.40 * pulldown
        note = f"Kéo xà: {_rep_label(*wr)} cái."
        if pulldown:
            note += (
                f" Pulldown 8–10 ~{round_kg(pulldown):g} kg; "
                f"DB row mỗi tay ~{round_kg(db_row or 0):g} kg."
            )
        hints.append(_hint("v_pull", working_reps=_rep_label(*wr), load_kg_each=pulldown, note_vi=note))
        hints.append(_hint("h_pull", working_reps=_rep_label(*wr), load_kg_each=db_row, note_vi=note))

    squat = _as_int(baseline.get("squats_max"))
    if squat is not None:
        wr = _wr(squat)
        hints.append(
            _hint("squat", working_reps=_rep_label(*wr), note_vi=f"Squat thể trọng: {_rep_label(*wr)} cái.")
        )
    return hints


def _kits_for_load_hints(
    baseline: dict[str, Any],
    equipment_list: list[str] | None,
    primary: str,
) -> list[str]:
    slugs = {str(s or "").strip().lower() for s in (equipment_list or []) if str(s or "").strip()}
    has_db = (
        primary == "dumbbell"
        or "dumbbell" in slugs
        or any(baseline.get(k) not in (None, "") for k in ("db_press_kg", "db_row_kg", "goblet_kg"))
    )
    has_band = (
        primary == "band"
        or any("resistance-band" in s or s == "day-mini-band" for s in slugs)
        or any(
            baseline.get(k) not in (None, "")
            for k in ("band_level", "band_level_push", "band_level_pull", "band_level_squat")
        )
    )
    has_bar = primary == "bar_rings" or bool(
        slugs & {"pull-up-bar", "gymnastic-rings"}
    )
    kits: list[str] = []
    if has_db:
        kits.append("dumbbell")
    if has_band:
        kits.append("band")
    if has_bar:
        kits.append("bar_rings")
    return kits


def apply_challenge_load(
    baseline: dict[str, Any] | None,
    *,
    weight_kg: Any = None,
    gender: str | None = None,
    experience_level: Any = None,
    equipment_list: list[str] | None = None,
    easy: bool = False,
) -> dict[str, Any]:
    """Attach test_kit, tests_vi, load_hints onto a fitness_baseline copy."""
    out = dict(baseline or {})
    if gender and not out.get("gender"):
        out["gender"] = str(gender).strip().lower()
    if experience_level is not None and out.get("experience_level") is None:
        out["experience_level"] = experience_level
    out["_easy"] = bool(easy)
    kit = infer_test_kit(out, equipment_list)
    out["test_kit"] = kit
    tests = build_tests_vi(kit, out, gender)
    hints: list[dict[str, Any]] = []
    for extra_kit in _kits_for_load_hints(out, equipment_list, kit):
        hints.extend(build_load_hints(extra_kit, out, weight_kg, easy=easy))
    out["_tests_vi"] = tests
    out["_load_hints"] = hints
    return out


def _item_blob(item: Any) -> tuple[str, str, str]:
    if isinstance(item, dict):
        names = f"{item.get('name_vi') or ''} {item.get('name_en') or ''}".strip().lower()
        pattern = str(item.get("movement_pattern") or "").strip().lower()
        role = str(item.get("movement_role") or "").strip().lower()
        return names, pattern, role
    names = f"{getattr(item, 'name_vi', '') or ''} {getattr(item, 'name_en', '') or ''}".strip().lower()
    pattern = str(getattr(item, "movement_pattern", "") or "").strip().lower()
    role = str(getattr(item, "movement_role", "") or "").strip().lower()
    return names, pattern, role


def hint_for_item(item: Any, hints: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """Pick the load hint whose pattern best matches an exercise."""
    if not hints:
        return None
    dict_hints = [h for h in hints if isinstance(h, dict)]
    if is_band_exercise(item):
        dict_hints = [
            h
            for h in dict_hints
            if h.get("band_level")
            or (h.get("load_note_vi") and not h.get("load_kg_each"))
        ]
    elif is_dumbbell_exercise(item):
        dict_hints = [h for h in dict_hints if h.get("load_kg_each")]
    else:
        dict_hints = [
            h
            for h in dict_hints
            if not h.get("load_kg_each") and not h.get("band_level")
        ]
    if not dict_hints:
        return None
    hints = dict_hints
    names, pattern, role = _item_blob(item)
    want: str | None = None
    knee = any(k in names for k in ("knee", "gối", "goi", "quỳ", "quy"))
    pullupish = any(
        k in names
        for k in ("pull-up", "pullup", "pull up", "kéo xà", "hít xà", "chin-up", "chinup")
    ) and not any(k in names for k in ("inverted", "row", "chèo", "scapular", "assisted", "1/3"))
    iso_name = any(
        k in names
        for k in ("fly", "mở ngực", "mo nguc", "raise", "crossover", "curl", "kickback", "skull")
    )
    press_name = any(k in names for k in ("press", "đẩy", "day nguc"))
    if (role == "isolation" or iso_name) and not (press_name and not iso_name):
        want = "iso_chest"
    elif any(k in names for k in ("incline", "dốc", "doc ")) and (
        pattern in {"h_push", "v_push"} or "press" in names or "đẩy" in names
    ):
        want = "h_press_incline"
    elif pattern in {"h_push", "v_push"} or any(
        k in names for k in ("press", "push-up", "push up", "chống đẩy", "bench", "đẩy ngực")
    ):
        want = "h_press"
    elif pattern == "v_pull" or any(
        k in names for k in ("pulldown", "pull-up", "kéo xà", "kéo xô", "chin")
    ):
        want = "v_pull"
    elif pattern == "h_pull" or any(k in names for k in ("row", "chèo", "face pull")):
        want = "h_pull_one_arm" if _is_one_arm_db(item) else "h_pull"
    elif pattern == "squat" or "squat" in names or "goblet" in names:
        want = "squat"
    elif pattern == "hinge":
        want = "squat"
    by_pat = {str(h.get("pattern") or ""): h for h in hints if isinstance(h, dict)}
    if want and want in by_pat:
        return by_pat[want]
    if want == "h_pull_one_arm" and "h_pull" in by_pat:
        return by_pat["h_pull"]
    if want == "h_press_incline" and "h_press" in by_pat:
        return by_pat["h_press"]
    if want == "h_press_floor" and "h_press" in by_pat:
        return by_pat["h_press"]
    if want == "v_pull" and "h_pull" in by_pat and not pullupish:
        return by_pat["h_pull"]
    if want == "h_pull" and "v_pull" in by_pat:
        return by_pat["v_pull"]
    if role == "isolation" or iso_name:
        for key in ("iso_chest", "h_press", "h_pull"):
            if key in by_pat:
                return by_pat[key]
    return None
