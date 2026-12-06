"""Clock and checks used only by the exact 30-minute session frame."""

from __future__ import annotations

import unicodedata
from typing import Any

_CLOCK_UNILATERAL_KEYS = (
    "mot chan",
    "single leg",
    "single-leg",
    "unilateral",
    "bulgarian",
    "split squat",
    "lunge",
    "chung chan",
    "step-up",
    "step up",
    "buoc len",
    "kickstand",
    "chan tru",
    "kickback",
    "da mong",
    "single arm",
    "single-arm",
    "mot tay",
    "one arm",
    "one-arm",
)

_DELOAD_WEEKS = {4, 8, 14}


def _fold(text: str | None) -> str:
    raw = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")


def is_clock_unilateral(*names: str | None) -> bool:
    """30-minute clock only. Does not change 45/60 unilateral notes."""
    blob = " ".join(_fold(name) for name in names if name)
    return any(key in blob for key in _CLOCK_UNILATERAL_KEYS)


def _meta_names(meta: Any) -> tuple[str, str]:
    if meta is None:
        return "", ""
    if isinstance(meta, dict):
        return str(meta.get("name_vi") or ""), str(meta.get("name_en") or "")
    return str(getattr(meta, "name_vi", "") or ""), str(getattr(meta, "name_en", "") or "")


def _meta_role(meta: Any) -> str:
    if meta is None:
        return ""
    if isinstance(meta, dict):
        return str(meta.get("movement_role") or "").strip().lower()
    return str(getattr(meta, "movement_role", "") or "").strip().lower()


def _is_hold(ex: Any) -> bool:
    reps = str(getattr(ex, "reps", "") or "").lower()
    return "giây" in reps or "giay" in reps or "sec" in reps or "phút" in reps or "phut" in reps


def _section(ex: Any) -> str:
    return str(getattr(ex, "section", None) or "main")


def _week_of(day: Any, sessions_per_week: int | None) -> int | None:
    if not sessions_per_week:
        return None
    try:
        number = int(getattr(day, "day_number", 0) or 0)
    except (TypeError, ValueError):
        return None
    if number < 1:
        return None
    return (number - 1) // int(sessions_per_week) + 1


def _is_deload(day: Any, sessions_per_week: int | None) -> bool:
    title = str(getattr(day, "title_vi", "") or "").lower()
    if "deload" in title:
        return True
    week = _week_of(day, sessions_per_week)
    return week in _DELOAD_WEEKS


def thirty_minute_problems(
    days: list[Any],
    meta_by_id: dict[int, Any] | None = None,
    *,
    sessions_per_week: int | None = None,
    template_week: bool = False,
    structure_only: bool = False,
) -> list[str]:
    """Reason codes for a 30-minute plan. Empty means the days fit the frame.

    ``template_week`` treats every day as a working week (the saved week
    template, before deload weeks are expanded).
    """
    from app.services.workout_generation.session_duration import estimate_day_minutes
    from app.services.workout_generation.split_map import normalize_split_role

    meta = meta_by_id or {}
    problems: list[str] = []
    for day in days or []:
        role = normalize_split_role(getattr(day, "split_role", None))
        deload = False if template_week else _is_deload(day, sessions_per_week)
        label = f"ngày {getattr(day, 'day_number', '?')}"
        sections = {_section(ex) for ex in (getattr(day, "exercises", None) or [])}
        if "warmup" not in sections or "cooldown" not in sections:
            problems.append(f"MISSING_BLOCK {label}")
        if role == "core" and "cardio" not in sections:
            problems.append(f"MISSING_BLOCK {label} cardio")
        mains = [ex for ex in (day.exercises or []) if _section(ex) == "main"]
        need = 2 if role == "core" else 3
        if len(mains) < need:
            problems.append(f"NO_CANDIDATE {label}")
        unilateral = 0
        for index, ex in enumerate(mains):
            row = meta.get(int(getattr(ex, "exercise_id", 0) or 0))
            names = _meta_names(row)
            uni = is_clock_unilateral(*names)
            if uni:
                unilateral += 1
            try:
                sets = int(getattr(ex, "sets", 0) or 0)
            except (TypeError, ValueError):
                sets = 0
            if structure_only:
                if sets > 3:
                    problems.append(f"SET_LOCK {label}")
            elif deload:
                if sets > 3:
                    problems.append(f"SET_LOCK {label}")
            elif uni and index > 0:
                if sets != 2:
                    problems.append(f"UNILATERAL_STILL_OVER_TIME {label}")
            elif sets != 3 and role != "core":
                problems.append(f"SET_LOCK {label}")
            elif role == "core" and sets < 2:
                problems.append(f"SET_LOCK {label}")
            if not structure_only and uni and index == 0 and role != "core":
                problems.append(f"NO_CANDIDATE {label} anchor")
            if _is_hold(ex) or role == "core":
                continue
            try:
                rest = int(getattr(ex, "rest_seconds", 0) or 0)
            except (TypeError, ValueError):
                rest = 0
            move = _meta_role(row)
            if move in {"compound", "resistance"} and rest < 120:
                problems.append(f"REST_BELOW_FLOOR {label}")
            elif move == "isolation" and rest < 90:
                problems.append(f"REST_BELOW_FLOOR {label}")
            elif not move and rest < 90:
                problems.append(f"REST_BELOW_FLOOR {label}")
        if not structure_only and unilateral > 1:
            problems.append(f"UNILATERAL_STILL_OVER_TIME {label}")
        if structure_only:
            continue
        minutes = estimate_day_minutes(day, meta_by_id=meta, session_minutes=30)
        if minutes > 30:
            problems.append(f"OVER_30_MINUTES {label} {minutes}")
        elif not deload and minutes < 27:
            problems.append(f"UNDER_MIN_DURATION {label} {minutes}")
    return problems
