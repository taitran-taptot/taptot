"""User daily plan service — nested create/list/detail + export payload."""

from __future__ import annotations

import json
import logging
import re
import secrets
from dataclasses import asdict, is_dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.entities import (
    AiGeneration,
    CookingPost,
    Exercise,
    Food,
    MuscleGroup,
    ProductRedeemCode,
    UserDailyPlan,
    UserDailyPlanDay,
    UserDailyPlanExercise,
    UserDailyPlanMeal,
    UserProfile,
)
from app.schemas.plans import (
    CreatePlanRequest,
    PlanDayIn,
    UpdatePlanContentRequest,
)
from app.services.workout_rest import default_rest_for_section
from app.services.meal_constants import VALID_MEALS
from app.services.plan_guest import (
    aware as _aware,
    is_pinned_public_plan,
    plan_days_left,
    plan_expires_at,
)
from app.services.plan_notes import (
    pack_day_notes,
    unpack_day_notes,
)

VALID_SECTIONS = frozenset({"warmup", "main", "cooldown", "cardio"})
VALID_TECHNIQUES = frozenset({"drop_set", "super_set"})
VALID_SOURCES = frozenset({"manual", "ai", "template", "imported"})
RESTORE_SNAPSHOT_KEY = "restore_snapshot"
SHARE_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,46}[a-z0-9]$")
SHARE_SLUG_TAKEN = "Link /lich/{slug} đã được dùng."
SHARE_SLUG_INVALID = (
    "Slug chỉ dùng a-z, 0-9, dấu gạch ngang; 3–48 ký tự; không bắt đầu/kết thúc bằng '-'."
)


def _jsonable_insights(data: Any) -> Any:
    def default(obj: Any) -> Any:
        if hasattr(obj, "as_insight_dict"):
            return obj.as_insight_dict()
        if hasattr(obj, "model_dump"):
            return obj.model_dump(mode="json")
        if is_dataclass(obj) and not isinstance(obj, type):
            return asdict(obj)
        if isinstance(obj, (set, frozenset)):
            return list(obj)
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")

    return json.loads(json.dumps(data, default=default))


def _is_admin_role(role: object | None) -> bool:
    value = getattr(role, "value", role)
    return str(value or "") == "admin"


def _assert_exercise_on_plan(ex: Exercise | None, exercise_id: int, plan_owner_id: str | None) -> Exercise:
    if not ex:
        raise BadRequestError(f"Unknown exercise_id: {exercise_id}")
    owner = str(ex.owner_user_id) if getattr(ex, "owner_user_id", None) else None
    if owner and str(plan_owner_id or "") != owner:
        raise BadRequestError("Bài tập riêng chỉ gán được vào lịch của HLV tạo bài đó.")
    return ex


def _row_get(row: Any, name: str, default: Any = None) -> Any:
    if isinstance(row, dict):
        return row.get(name, default)
    return getattr(row, name, default)


def _clamp_int(value: Any, lo: int, hi: int, default: int) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def _normalize_set_prescriptions(raw: Any) -> list[dict[str, Any]] | None:
    if not raw:
        return None
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError, json.JSONDecodeError):
            return None
    if not isinstance(raw, list):
        return None
    out: list[dict[str, Any]] = []
    for row in raw[:20]:
        reps = _row_get(row, "reps")
        reps_s = str(reps).strip() if reps is not None and str(reps).strip() else "12"
        rir = _row_get(row, "rir")
        try:
            rir_n = None if rir is None or rir == "" else max(0, min(5, int(rir)))
        except (TypeError, ValueError):
            rir_n = None
        rpe = _row_get(row, "rpe")
        try:
            rpe_n = None if rpe is None or rpe == "" else max(1.0, min(10.0, float(rpe)))
        except (TypeError, ValueError):
            rpe_n = None
        tempo = (_row_get(row, "tempo") or "").strip()[:16] or None
        technique = _row_get(row, "technique")
        if technique != "drop_set":
            technique = None
        load_note = (_row_get(row, "load_note_vi") or "").strip()[:64] or None
        out.append(
            {
                "reps": reps_s,
                "rest_seconds": _clamp_int(_row_get(row, "rest_seconds", 90), 0, 600, 90),
                "rir": rir_n,
                "rpe": rpe_n,
                "tempo": tempo,
                "technique": technique,
                "load_note_vi": load_note,
            }
        )
    return out or None


def _exercise_persist_fields(ex: Any) -> dict[str, Any]:
    prescriptions = _normalize_set_prescriptions(getattr(ex, "set_prescriptions", None))
    technique = getattr(ex, "technique", None)
    if technique not in VALID_TECHNIQUES:
        technique = None
    group = getattr(ex, "superset_group", None)
    reps = str(ex.reps) if getattr(ex, "reps", None) is not None else None
    rest = getattr(ex, "rest_seconds", 90)
    sets = getattr(ex, "sets", 3)
    rir = getattr(ex, "rir", None)
    rpe = getattr(ex, "rpe", None)
    tempo = (getattr(ex, "tempo", None) or "").strip()[:16] or None
    if prescriptions:
        sets = len(prescriptions)
        first = prescriptions[0]
        reps = first["reps"]
        rest = first["rest_seconds"]
        rir = first["rir"]
        rpe = first["rpe"]
        tempo = first["tempo"]
        if technique != "super_set":
            technique = None
            group = None
    if technique != "super_set":
        group = None
    return {
        "sets": sets,
        "reps": reps,
        "rest_seconds": rest,
        "rir": rir,
        "rpe": rpe,
        "tempo": tempo,
        "technique": technique,
        "superset_group": group,
        "set_prescriptions": prescriptions,
    }


def _new_share_token() -> str:
    # ~128-bit URL-safe token — capability URL for guest/public plans
    return secrets.token_urlsafe(16)


def normalize_share_slug(raw: str | None) -> str | None:
    s = (raw or "").strip().lower()
    if not s:
        return None
    if not SHARE_SLUG_RE.fullmatch(s):
        raise BadRequestError(SHARE_SLUG_INVALID)
    return s


def resolve_create_day_count(payload: CreatePlanRequest) -> int | None:
    unit = getattr(payload, "duration_unit", None)
    count = getattr(payload, "duration_count", None)
    if unit and count:
        n = int(count)
        if unit == "week":
            n *= 7
        elif unit == "month":
            n *= 28
        if n < 1:
            raise BadRequestError("Thời lượng tối thiểu 1 ngày.")
        if n > 100:
            raise BadRequestError("Tối đa 100 ngày.")
        return n
    return payload.day_count


def _reapply_ai_weekly_dose(
    days: list[Any],
    *,
    insights_json: dict[str, Any] | None,
    sessions_per_week: int,
    experience_level: int | None,
    strength_tier: str | None,
) -> list[Any]:
    """Clamp each expanded week so periodization +sets cannot exceed the budget."""
    raw = insights_json or {}
    meta_raw = raw.get("volume_meta") or {}
    if not isinstance(meta_raw, dict) or not meta_raw:
        return days
    meta_by_id: dict[int, dict[str, Any]] = {}
    for key, val in meta_raw.items():
        try:
            meta_by_id[int(key)] = dict(val) if isinstance(val, dict) else {}
        except (TypeError, ValueError):
            continue
    if not meta_by_id:
        return days
    from app.services.workout_generation.weekly_volume import apply_weekly_dose_expanded

    focus = frozenset(str(s) for s in (raw.get("focus_slugs") or []) if s)
    level = int(raw.get("effective_level") or experience_level or 1)
    tier = str(raw.get("strength_tier") or strength_tier or "ok")
    minutes = int(raw.get("session_minutes") or 45)
    conservative = bool(raw.get("conservative_volume"))
    days, _note = apply_weekly_dose_expanded(
        days,
        sessions_per_week=sessions_per_week,
        meta_by_id=meta_by_id,
        effective_level=level,
        strength_tier=tier,
        focus_slugs=focus,
        session_minutes=minutes,
        conservative_volume=conservative,
    )
    return days


def _saved_plan_goal(insights: dict[str, Any] | None) -> str | None:
    """Top-level goal, else the wizard copy under inputs."""
    raw = insights or {}
    goal = str(raw.get("goal") or "").strip()
    if goal:
        return goal
    nested = raw.get("inputs")
    if isinstance(nested, dict):
        goal = str(nested.get("goal") or "").strip()
    return goal or None


def _meta_by_id_from_insights(insights_json: dict[str, Any] | None) -> dict[int, dict[str, Any]]:
    meta_raw = (insights_json or {}).get("volume_meta") or {}
    meta_by_id: dict[int, dict[str, Any]] = {}
    if not isinstance(meta_raw, dict):
        return meta_by_id
    for key, val in meta_raw.items():
        try:
            meta_by_id[int(key)] = dict(val) if isinstance(val, dict) else {}
        except (TypeError, ValueError):
            continue
    return meta_by_id


def _saved_deload_weeks(raw: dict[str, Any], challenge: bool) -> set[int] | None:
    curriculum = raw.get("curriculum") if isinstance(raw.get("curriculum"), dict) else {}
    listed = curriculum.get("deload_weeks") if isinstance(curriculum, dict) else None
    if isinstance(listed, list) and listed:
        weeks: set[int] = set()
        for item in listed:
            try:
                weeks.add(int(item))
            except (TypeError, ValueError):
                continue
        if weeks:
            return weeks
    if challenge:
        return {4, 8, 14}
    return None


def _rotate_expanded_db_accessories(
    db: Session,
    days: list[Any],
    *,
    insights_json: dict[str, Any] | None,
) -> list[Any]:
    raw = insights_json or {}
    inputs = raw.get("inputs") if isinstance(raw.get("inputs"), dict) else {}
    location = str(inputs.get("location") or "").strip().lower()
    if location != "home" or not days:
        return days
    equipment = [str(s) for s in (inputs.get("equipment_list") or []) if s]
    baseline = (
        dict(inputs.get("fitness_baseline") or {})
        if isinstance(inputs.get("fitness_baseline"), dict)
        else {}
    )
    gender = str(inputs.get("gender") or "").strip().lower()
    if gender not in {"female", "male"}:
        vi = str(inputs.get("gender_vi") or "").strip()
        gender = {"Nữ": "female", "Nam": "male"}.get(vi, "")
    if gender and not baseline.get("gender"):
        baseline["gender"] = gender
    claimed = inputs.get("claimed_experience_level")
    if claimed is None:
        claimed = inputs.get("experience_level")
    if baseline.get("experience_level") is None and claimed is not None:
        baseline["experience_level"] = claimed
    if inputs.get("experience_level") is not None:
        baseline["_gate_level"] = inputs.get("experience_level")
    minutes = int(raw.get("session_minutes") or inputs.get("session_minutes") or 45)
    sessions = int(raw.get("sessions_per_week") or inputs.get("sessions_per_week") or 3)
    challenge = bool(raw.get("challenge_100_days") or inputs.get("challenge_100_days"))
    level = int(raw.get("effective_level") or inputs.get("experience_level") or 1)
    meta_by_id: dict[int, Any] = dict(_meta_by_id_from_insights(raw))
    from app.services.workout_generation.dose_bounds import apply_challenge_leg_reps
    from app.services.workout_generation.kit_schedule import rotate_db_accessories_across_days
    from app.services.workout_generation.load_estimate import (
        attach_band_set_prescriptions,
        attach_db_set_prescriptions,
    )

    focus_raw = inputs.get("focus_areas") if isinstance(inputs, dict) else None
    focus_keys = [str(item) for item in focus_raw] if isinstance(focus_raw, list) else None
    rotate_db_accessories_across_days(
        days,
        db,
        equipment_slugs=equipment,
        fitness_baseline=baseline,
        session_minutes=minutes,
        meta_by_id=meta_by_id,
        home_session=True,
        challenge_session=challenge,
        sessions_per_week=sessions,
        focus_keys=focus_keys,
        experience_level=level,
        deload_weeks=_saved_deload_weeks(raw, challenge),
    )
    raw["volume_meta"] = {
        str(key): (
            val.as_insight_dict() if hasattr(val, "as_insight_dict") else val
        )
        for key, val in meta_by_id.items()
        if hasattr(val, "as_insight_dict") or isinstance(val, dict)
    }
    if challenge:
        apply_challenge_leg_reps(
            days,
            fitness_baseline=baseline,
            meta_by_id=meta_by_id,
            experience_level=level,
        )
    attach_band_set_prescriptions(
        days, meta_by_id=meta_by_id, fitness_baseline=baseline
    )
    attach_db_set_prescriptions(
        days, meta_by_id=meta_by_id, fitness_baseline=baseline
    )
    return days


def _as_instruction_steps(raw: Any) -> list[str] | None:
    if raw is None:
        return None
    if isinstance(raw, list):
        steps = [str(x).strip() for x in raw if str(x).strip()]
        return steps or None
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                steps = [str(x).strip() for x in parsed if str(x).strip()]
                return steps or None
        except (json.JSONDecodeError, TypeError):
            return [raw.strip()]
    return None


def _resolve_import_rest_seconds(ex: dict[str, Any]) -> int:
    raw = ex.get("rest_seconds")
    if raw is not None and raw != "":
        return int(raw)
    return default_rest_for_section(
        ex.get("section"),
        movement_role=ex.get("movement_role"),
    )


class PlanService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _experience_level_for_user(
        self,
        user_id: str | None,
        payload_level: int | None,
    ) -> int:
        if payload_level is not None:
            return max(1, min(5, int(payload_level)))
        if not user_id:
            return 2
        profile = self.db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
        if not profile:
            return 2
        mapping = {"beginner": 2, "intermediate": 3, "advanced": 5}
        return mapping.get(str(profile.experience_level or "").lower(), 2)

    def count_user_plans(self, user_id: str) -> int:
        return (
            self.db.query(UserDailyPlan)
            .filter(
                UserDailyPlan.user_id == user_id,
                UserDailyPlan.is_template.is_(False),
            )
            .count()
        )

    def get_quota(self, user_id: str) -> dict[str, Any]:
        """Informational only — no plan-count cap."""
        used = self.count_user_plans(user_id)
        return {"used": used, "limit": None, "remaining": None, "unlimited": True}

    def list_plans(self, user_id: str, *, role: object | None = None) -> list[dict[str, Any]]:
        query = self.db.query(UserDailyPlan).filter(UserDailyPlan.is_template.is_(False))
        if not _is_admin_role(role):
            query = query.filter(UserDailyPlan.user_id == user_id)
        plans = query.order_by(UserDailyPlan.created_at.desc()).all()
        return self._summaries(plans)

    def get_plan(self, user_id: str, plan_id: int, *, role: object | None = None) -> dict[str, Any]:
        plan = self._get_owned(user_id, plan_id, role=role)
        return self._detail(plan)

    def get_by_share_token(self, token: str) -> dict[str, Any]:
        raw = (token or "").strip()
        if not raw:
            raise NotFoundError("UserDailyPlan", token)
        plan = self._plan_by_public_slug(raw)
        if not plan:
            raise NotFoundError("UserDailyPlan", token)
        return self._detail(plan)

    def _plan_by_public_slug(self, raw: str) -> UserDailyPlan | None:
        from app.services.redeem_code_service import is_test_code, normalize_code

        if not is_test_code(raw):
            code = normalize_code(raw)
            if code:
                redeem = (
                    self.db.query(ProductRedeemCode)
                    .filter(
                        ProductRedeemCode.code == code,
                        ProductRedeemCode.plan_id.isnot(None),
                    )
                    .first()
                )
                if redeem and redeem.plan_id:
                    plan = self.db.get(UserDailyPlan, redeem.plan_id)
                    if plan:
                        return plan
        plan = (
            self.db.query(UserDailyPlan)
            .filter(UserDailyPlan.share_token == raw)
            .first()
        )
        if plan:
            return plan
        lowered = raw.lower()
        if lowered != raw:
            return (
                self.db.query(UserDailyPlan)
                .filter(UserDailyPlan.share_token == lowered)
                .first()
            )
        return None

    def _share_slug_taken(self, slug: str, *, exclude_plan_id: int | None = None) -> bool:
        from app.services.redeem_code_service import is_test_code, normalize_code

        if is_test_code(slug):
            return True
        q = self.db.query(UserDailyPlan.id).filter(func.lower(UserDailyPlan.share_token) == slug)
        if exclude_plan_id is not None:
            q = q.filter(UserDailyPlan.id != exclude_plan_id)
        if q.first():
            return True
        if (
            self.db.query(ProductRedeemCode.id)
            .filter(func.lower(ProductRedeemCode.code) == slug)
            .first()
        ):
            return True
        canon = normalize_code(slug)
        if canon and (
            self.db.query(ProductRedeemCode.id)
            .filter(ProductRedeemCode.code == canon)
            .first()
        ):
            return True
        return False

    def _token_for_create(self, share_slug: str | None) -> str:
        slug = normalize_share_slug(share_slug)
        if not slug:
            return _new_share_token()
        if self._share_slug_taken(slug):
            raise ConflictError(SHARE_SLUG_TAKEN.format(slug=slug))
        return slug

    def _apply_share_slug(self, plan: UserDailyPlan, share_slug: str | None) -> None:
        raw = (share_slug or "").strip()
        current = (plan.share_token or "").strip()
        if not raw or raw == current or raw.lower() == current.lower():
            lowered = raw.lower() if raw else ""
            if lowered and lowered != current and SHARE_SLUG_RE.fullmatch(lowered):
                plan.share_token = lowered
            return
        slug = normalize_share_slug(raw)
        if not slug:
            return
        if self._share_slug_taken(slug, exclude_plan_id=plan.id):
            raise ConflictError(SHARE_SLUG_TAKEN.format(slug=slug))
        plan.share_token = slug

    def _staff_insights_from_create(self, payload: CreatePlanRequest) -> dict[str, Any]:
        blob: dict[str, Any] = {}
        if payload.client is not None:
            blob["client"] = payload.client.model_dump()
        return blob

    def _merge_staff_insights(self, plan: UserDailyPlan, payload: UpdatePlanContentRequest) -> None:
        touches = (
            payload.overview_summary_vi is not None
            or payload.overview_session_groups_vi is not None
            or payload.staff_knowledge is not None
            or payload.client is not None
        )
        if not touches:
            return
        blob = dict(plan.insights_json or {})
        snapshot = blob.pop(RESTORE_SNAPSHOT_KEY, None)
        if payload.overview_summary_vi is not None:
            ov = dict(blob.get("overview") or {}) if isinstance(blob.get("overview"), dict) else {}
            text = (payload.overview_summary_vi or "").strip()
            ov["summary_vi"] = text or None
            blob["overview"] = ov
        if payload.overview_session_groups_vi is not None:
            ov = dict(blob.get("overview") or {}) if isinstance(blob.get("overview"), dict) else {}
            groups = " ".join((payload.overview_session_groups_vi or "").split())
            ov["session_groups_vi"] = groups[:160] or None
            blob["overview"] = ov
        if payload.staff_knowledge is not None:
            refs: list[dict[str, str]] = []
            seen: set[str] = set()
            for item in payload.staff_knowledge:
                slug = (item.slug or "").strip()
                if not slug or slug in seen:
                    continue
                seen.add(slug)
                refs.append({"slug": slug, "title_vi": (item.title_vi or "").strip()})
            blob["staff_knowledge"] = refs
        if payload.client is not None:
            blob["client"] = payload.client.model_dump()
        if snapshot is not None:
            blob[RESTORE_SNAPSHOT_KEY] = snapshot
        plan.insights_json = blob or None

    def create_plan(
        self,
        user_id: str | None,
        payload: CreatePlanRequest,
        *,
        ai_generation_id: int | None = None,
        insights_json: dict[str, Any] | None = None,
        commit: bool = True,
        include_detail: bool = True,
    ) -> dict[str, Any]:
        if payload.source not in VALID_SOURCES:
            raise BadRequestError("Invalid plan source")
        days = list(payload.days)
        day_count = resolve_create_day_count(payload)
        if not days and day_count:
            days = [
                PlanDayIn(day_number=i, title_vi=f"Ngày {i}")
                for i in range(1, int(day_count) + 1)
            ]
            payload = payload.model_copy(update={"days": days, "duration_weeks": 1})
        duration_weeks = getattr(payload, "duration_weeks", 1) or 1
        if duration_weeks > 1 and days:
            from app.services.periodization import (
                expand_plan_days_for_weeks,
                periodization_description_note,
                resolve_overload_profile,
            )

            experience_level = self._experience_level_for_user(user_id, payload.experience_level)
            strength_tier = getattr(payload, "strength_tier", None)
            profile = resolve_overload_profile(experience_level, strength_tier=strength_tier)
            template_len = len(days)
            insights = insights_json or {}
            curriculum = bool(
                insights.get("challenge_100_days")
                or insights.get("curriculum")
                or insights.get("curriculum_12_weeks")
            )
            gen_mode = str(insights.get("generation_mode") or "").strip().lower()
            familiarization = gen_mode in {
                "familiarization",
                "fitness_advanced",
                "fitness_soldier",
            }
            week_templates = None
            raw_templates = insights.get("week_templates")
            if curriculum and isinstance(raw_templates, list) and raw_templates:
                week_templates = []
                for phase in raw_templates:
                    if isinstance(phase, dict) and ("a" in phase or "b" in phase):
                        a_days = [
                            PlanDayIn(**d) if isinstance(d, dict) else d
                            for d in (phase.get("a") or [])
                        ]
                        b_days = [
                            PlanDayIn(**d) if isinstance(d, dict) else d
                            for d in (phase.get("b") or [])
                        ]
                        week_templates.append({"a": a_days, "b": b_days or a_days})
                    elif isinstance(phase, list):
                        week_templates.append(
                            [
                                PlanDayIn(**d) if isinstance(d, dict) else d
                                for d in phase
                            ]
                        )
            if familiarization:
                from app.services.workout_generation.familiarization_curriculum import (
                    expand_familiarization_weeks,
                )

                raw_weeks = insights.get("familiarization_week_templates")
                parsed_weeks: list[list[PlanDayIn]] = []
                if isinstance(raw_weeks, list):
                    for raw_week in raw_weeks:
                        if not isinstance(raw_week, list):
                            continue
                        parsed_weeks.append(
                            [
                                PlanDayIn(**day) if isinstance(day, dict) else day
                                for day in raw_week
                            ]
                        )
                if not parsed_weeks:
                    raise BadRequestError("Lịch Làm quen thiếu mẫu tuần.")
                days = expand_familiarization_weeks(parsed_weeks)
            else:
                raw_minutes = insights.get("session_minutes")
                if raw_minutes is None and isinstance(insights.get("inputs"), dict):
                    raw_minutes = insights["inputs"].get("session_minutes")
                try:
                    saved_minutes = int(raw_minutes) if raw_minutes is not None else None
                except (TypeError, ValueError):
                    saved_minutes = None
                days = expand_plan_days_for_weeks(
                    days,
                    duration_weeks,
                    is_dict=False,
                    experience_level=experience_level,
                    strength_tier=strength_tier,
                    week_templates=week_templates,
                    curriculum=curriculum,
                    goal=_saved_plan_goal(insights),
                    session_minutes=saved_minutes,
                )
                days = _reapply_ai_weekly_dose(
                    days,
                    insights_json=insights_json,
                    sessions_per_week=template_len,
                    experience_level=experience_level,
                    strength_tier=strength_tier,
                )
                days = _rotate_expanded_db_accessories(
                    self.db,
                    days,
                    insights_json=insights,
                )
                if saved_minutes is not None:
                    from app.services.schedule_spec_master import session_frame

                    meta_raw = insights.get("volume_meta") or {}
                    meta_by_id: dict[int, dict] = {}
                    if isinstance(meta_raw, dict):
                        for key, val in meta_raw.items():
                            try:
                                meta_by_id[int(key)] = val if isinstance(val, dict) else {}
                            except (TypeError, ValueError):
                                continue
                    if session_frame(saved_minutes).get("lockSets"):
                        from app.services.workout_generation.minute_frame import (
                            thirty_minute_problems,
                        )

                        problems = thirty_minute_problems(
                            days,
                            meta_by_id,
                            sessions_per_week=template_len,
                            structure_only=not meta_by_id,
                        )
                        if problems:
                            logging.getLogger(__name__).warning(
                                "Buổi 30 phút sau khi giãn tuần lệch khung, vẫn giữ lịch: %s",
                                "; ".join(problems[:8]),
                            )
                    elif meta_by_id:
                        from app.services.workout_generation.session_duration import (
                            clamp_session_to_target,
                        )

                        days = clamp_session_to_target(
                            days,
                            session_minutes=int(saved_minutes),
                            meta_by_id=meta_by_id,
                            location="home",
                            trim_only=True,
                            sessions_per_week=template_len,
                            deload_weeks=_saved_deload_weeks(insights, bool(curriculum)),
                        )
            nb = insights.get("nutrition_blocks")
            spw = insights.get("sessions_per_week")
            bs = int(insights.get("nutrition_block_size") or 2)
            if nb and spw:
                from app.services.workout_generation.meal_engine import (
                    apply_nutrition_blocks_to_expanded_days,
                )

                cur = insights.get("curriculum") or {}
                deload_weeks = cur.get("deload_weeks") if curriculum else None
                days = apply_nutrition_blocks_to_expanded_days(
                    days,
                    nb,
                    sessions_per_week=int(spw),
                    block_size=bs,
                    deload_weeks=deload_weeks,
                )
            desc = payload.description_vi or ""
            payload = payload.model_copy(update={"days": days})
            if payload.source != "ai":
                note = periodization_description_note(
                    profile, duration_weeks, curriculum=curriculum
                )
                if note not in desc:
                    payload = payload.model_copy(
                        update={"description_vi": (desc + "\n" + note).strip() if desc else note}
                    )
        stored_insights = _jsonable_insights(insights_json) if insights_json else None
        staff_blob = self._staff_insights_from_create(payload)
        if staff_blob:
            stored_insights = {**(stored_insights or {}), **staff_blob}
        if payload.source == "ai":
            stored_insights = dict(stored_insights or {})
            stored_insights[RESTORE_SNAPSHOT_KEY] = {
                "days": [d.model_dump(mode="json") for d in payload.days]
            }
        title = payload.title_vi.strip()
        if user_id and not bool(payload.is_template):
            self._assert_unique_client_title(user_id, title)
        now = datetime.now(UTC)
        token = self._token_for_create(payload.share_slug)
        plan = UserDailyPlan(
            user_id=user_id,
            title_vi=title,
            description_vi=payload.description_vi,
            start_date=payload.start_date,
            end_date=payload.end_date,
            target_calories=payload.target_calories,
            target_protein_g=payload.target_protein_g,
            target_carbs_g=payload.target_carbs_g,
            target_fat_g=payload.target_fat_g,
            source=payload.source,
            is_template=bool(payload.is_template),
            share_token=token,
            ai_generation_id=ai_generation_id,
            insights_json=stored_insights,
            challenge_100_days=bool(getattr(payload, "challenge_100_days", False)),
            created_at=now,
            updated_at=now,
        )
        self.db.add(plan)
        self.db.flush()
        self._add_days(plan.id, payload.days, plan_owner_id=str(plan.user_id) if plan.user_id else None)
        if payload.source == "ai" and user_id and not plan.ai_generation_id:
            snapshot = (stored_insights or {}).get(RESTORE_SNAPSHOT_KEY) or {
                "days": [d.model_dump(mode="json") for d in payload.days]
            }
            gen = AiGeneration(
                user_id=user_id,
                output_data=snapshot,
                created_at=now,
            )
            self.db.add(gen)
            self.db.flush()
            plan.ai_generation_id = gen.id
        if commit:
            self.db.commit()
        else:
            self.db.flush()
        if not include_detail:
            return {
                "id": plan.id,
                "title_vi": plan.title_vi,
                "source": plan.source,
                "share_token": plan.share_token,
            }
        return self._detail(plan)

    def claim_guest_plans(self, user_id: str, share_tokens: list[str]) -> dict[str, Any]:
        """Attach orphan (guest) plans to the logged-in user."""
        tokens = []
        seen: set[str] = set()
        for raw in share_tokens:
            t = (raw or "").strip()
            if not t or t in seen:
                continue
            seen.add(t)
            tokens.append(t)

        claimed_plans: list[UserDailyPlan] = []
        not_found: list[str] = []
        already_owned: list[str] = []
        mutated = False

        for token in tokens:
            plan = (
                self.db.query(UserDailyPlan)
                .filter(UserDailyPlan.share_token == token)
                .first()
            )
            if not plan:
                not_found.append(token)
                continue
            if is_pinned_public_plan(plan):
                not_found.append(token)
                continue
            if plan.user_id is not None:
                if str(plan.user_id) == str(user_id):
                    already_owned.append(token)
                else:
                    # Belonging to another account — cannot claim
                    not_found.append(token)
                continue
            plan.user_id = user_id
            plan.updated_at = datetime.now(UTC)
            mutated = True
            claimed_plans.append(plan)

        if mutated:
            self.db.commit()

        claimed = self._summaries(claimed_plans)

        return {
            "claimed_count": len(claimed),
            "claimed": claimed,
            "skipped_full": [],
            "not_found": not_found,
            "already_owned": already_owned,
            "quota": self.get_quota(user_id),
        }

    def delete_plan(self, user_id: str, plan_id: int, *, role: object | None = None) -> None:
        plan = self._get_owned(user_id, plan_id, role=role)
        self.db.delete(plan)
        self.db.commit()

    def update_plan_content(
        self,
        user_id: str,
        plan_id: int,
        payload: UpdatePlanContentRequest,
        *,
        role: object | None = None,
    ) -> dict[str, Any]:
        """Update title/days/exercises/meals. sync_days adds/removes days."""
        plan = self._get_owned(user_id, plan_id, role=role)
        if payload.title_vi:
            title = payload.title_vi.strip()
            if title and not bool(getattr(plan, "is_template", False)):
                self._assert_unique_client_title(user_id, title, exclude_plan_id=plan.id)
            plan.title_vi = title
        if payload.description_vi is not None:
            plan.description_vi = payload.description_vi
        if payload.share_slug is not None:
            self._apply_share_slug(plan, payload.share_slug)
        self._merge_staff_insights(plan, payload)
        existing_days = (
            self.db.query(UserDailyPlanDay)
            .filter(UserDailyPlanDay.plan_id == plan.id)
            .all()
        )
        by_number = {d.day_number: d for d in existing_days}
        if not by_number and not payload.sync_days:
            raise BadRequestError("Plan has no days to edit")

        seen: set[int] = set()
        for day_in in payload.days:
            if day_in.day_number in seen:
                raise BadRequestError(f"Duplicate day_number: {day_in.day_number}")
            seen.add(day_in.day_number)
            day = by_number.get(day_in.day_number)
            if not day:
                if not payload.sync_days:
                    raise BadRequestError(
                        f"Không thể thêm ngày mới — chỉ sửa ngày đã có (ngày {day_in.day_number} không tồn tại)."
                    )
                day = UserDailyPlanDay(
                    plan_id=plan.id,
                    day_number=day_in.day_number,
                    title_vi=day_in.title_vi or f"Ngày {day_in.day_number}",
                )
                self.db.add(day)
                self.db.flush()
                by_number[day_in.day_number] = day

            if day_in.title_vi is not None:
                day.title_vi = day_in.title_vi
            if (
                day_in.meal_notes is not None
                or day_in.section_notes is not None
                or day_in.notes_vi is not None
                or day_in.split_role is not None
                or day_in.meals_flexible is not None
            ):
                old_mn, old_sn, free, old_role, old_flex = unpack_day_notes(day.notes_vi)
                day.notes_vi = pack_day_notes(
                    meal_notes=day_in.meal_notes if day_in.meal_notes is not None else old_mn,
                    section_notes=day_in.section_notes if day_in.section_notes is not None else old_sn,
                    free_text=day_in.notes_vi if day_in.notes_vi is not None else free,
                    split_role=day_in.split_role if day_in.split_role is not None else old_role,
                    meals_flexible=day_in.meals_flexible if day_in.meals_flexible is not None else old_flex,
                )

            self.db.query(UserDailyPlanExercise).filter(
                UserDailyPlanExercise.plan_day_id == day.id
            ).delete(synchronize_session=False)
            self.db.query(UserDailyPlanMeal).filter(
                UserDailyPlanMeal.plan_day_id == day.id
            ).delete(synchronize_session=False)

            for idx, ex in enumerate(day_in.exercises):
                section = ex.section if ex.section in VALID_SECTIONS else "main"
                _assert_exercise_on_plan(
                    self.db.get(Exercise, ex.exercise_id),
                    ex.exercise_id,
                    str(plan.user_id) if plan.user_id else None,
                )
                self.db.add(
                    UserDailyPlanExercise(
                        plan_day_id=day.id,
                        exercise_id=ex.exercise_id,
                        sort_order=ex.sort_order if ex.sort_order is not None else idx,
                        section=section,
                        notes_vi=ex.notes_vi,
                        **_exercise_persist_fields(ex),
                    )
                )

            for idx, meal in enumerate(day_in.meals):
                meal_type = meal.meal_type if meal.meal_type in VALID_MEALS else "lunch"
                if not self.db.get(Food, meal.food_id):
                    raise BadRequestError(f"Unknown food_id: {meal.food_id}")
                self.db.add(
                    UserDailyPlanMeal(
                        plan_day_id=day.id,
                        meal_type=meal_type,
                        food_id=meal.food_id,
                        servings=meal.servings,
                        sort_order=meal.sort_order if meal.sort_order is not None else idx,
                        notes_vi=meal.notes_vi,
                    )
                )

        if payload.sync_days:
            for num, day in list(by_number.items()):
                if num in seen:
                    continue
                self.db.query(UserDailyPlanExercise).filter(
                    UserDailyPlanExercise.plan_day_id == day.id
                ).delete(synchronize_session=False)
                self.db.query(UserDailyPlanMeal).filter(
                    UserDailyPlanMeal.plan_day_id == day.id
                ).delete(synchronize_session=False)
                self.db.delete(day)
            self.db.flush()

        plan.updated_at = datetime.now(UTC)
        self.db.commit()
        return self.get_plan(user_id, plan_id, role=role)

    def restore_ai(self, user_id: str, plan_id: int, *, role: object | None = None) -> dict[str, Any]:
        """Replace edited days with the original TAPTOT snapshot."""
        plan = self._get_owned(user_id, plan_id, role=role)
        snapshot = self._ai_restore_snapshot(plan, user_id, role=role)
        raw_days = snapshot.get("days") if isinstance(snapshot, dict) else None
        if not isinstance(raw_days, list) or not raw_days:
            raise BadRequestError("Bản TAPTOT gốc không hợp lệ.")
        try:
            days = [
                d if isinstance(d, PlanDayIn) else PlanDayIn.model_validate(d)
                for d in raw_days
            ]
        except Exception as exc:
            raise BadRequestError("Bản TAPTOT gốc không hợp lệ.") from exc
        self._replace_plan_days(plan, days)
        plan.updated_at = datetime.now(UTC)
        self.db.commit()
        return self.get_plan(user_id, plan_id, role=role)

    def _ai_restore_snapshot(
        self, plan: UserDailyPlan, user_id: str, *, role: object | None = None
    ) -> dict[str, Any]:
        if plan.ai_generation_id:
            gen = self.db.get(AiGeneration, plan.ai_generation_id)
            if not gen:
                raise NotFoundError("AiGeneration", plan.ai_generation_id)
            if str(gen.user_id) != str(user_id) and not _is_admin_role(role):
                raise ForbiddenError("Not your plan")
            data = gen.output_data if isinstance(gen.output_data, dict) else None
            if data:
                return data
        insights = plan.insights_json if isinstance(plan.insights_json, dict) else {}
        stored = insights.get(RESTORE_SNAPSHOT_KEY)
        if isinstance(stored, dict) and stored.get("days"):
            return stored
        raise NotFoundError("AiGeneration", "original")

    def _replace_plan_days(self, plan: UserDailyPlan, days: list[PlanDayIn]) -> None:
        existing = (
            self.db.query(UserDailyPlanDay)
            .filter(UserDailyPlanDay.plan_id == plan.id)
            .all()
        )
        day_ids = [int(d.id) for d in existing]
        if day_ids:
            self.db.query(UserDailyPlanExercise).filter(
                UserDailyPlanExercise.plan_day_id.in_(day_ids)
            ).delete(synchronize_session=False)
            self.db.query(UserDailyPlanMeal).filter(
                UserDailyPlanMeal.plan_day_id.in_(day_ids)
            ).delete(synchronize_session=False)
            self.db.query(UserDailyPlanDay).filter(
                UserDailyPlanDay.plan_id == plan.id
            ).delete(synchronize_session=False)
            self.db.flush()
            for day in existing:
                if day in self.db:
                    self.db.expunge(day)
        self._add_days(plan.id, days, plan_owner_id=str(plan.user_id) if plan.user_id else None)

    def _add_days(self, plan_id: int, days: list[PlanDayIn], *, plan_owner_id: str | None = None) -> None:
        seen_days: set[int] = set()
        for day_in in days:
            if day_in.day_number in seen_days:
                raise BadRequestError(f"Duplicate day_number: {day_in.day_number}")
            seen_days.add(day_in.day_number)
            day = UserDailyPlanDay(
                plan_id=plan_id,
                day_number=day_in.day_number,
                title_vi=day_in.title_vi,
                notes_vi=pack_day_notes(
                    meal_notes=day_in.meal_notes,
                    section_notes=day_in.section_notes,
                    free_text=day_in.notes_vi,
                    split_role=day_in.split_role,
                    meals_flexible=day_in.meals_flexible,
                ),
                target_calories=day_in.target_calories,
                target_protein_g=day_in.target_protein_g,
                target_carbs_g=day_in.target_carbs_g,
                target_fat_g=day_in.target_fat_g,
            )
            self.db.add(day)
            self.db.flush()

            for idx, ex in enumerate(day_in.exercises):
                section = ex.section if ex.section in VALID_SECTIONS else "main"
                _assert_exercise_on_plan(
                    self.db.get(Exercise, ex.exercise_id),
                    ex.exercise_id,
                    plan_owner_id,
                )
                self.db.add(
                    UserDailyPlanExercise(
                        plan_day_id=day.id,
                        exercise_id=ex.exercise_id,
                        sort_order=ex.sort_order if ex.sort_order is not None else idx,
                        section=section,
                        notes_vi=ex.notes_vi,
                        **_exercise_persist_fields(ex),
                    )
                )

            for idx, meal in enumerate(day_in.meals):
                meal_type = meal.meal_type if meal.meal_type in VALID_MEALS else "lunch"
                if not self.db.get(Food, meal.food_id):
                    raise BadRequestError(f"Unknown food_id: {meal.food_id}")
                self.db.add(
                    UserDailyPlanMeal(
                        plan_day_id=day.id,
                        meal_type=meal_type,
                        food_id=meal.food_id,
                        servings=meal.servings,
                        sort_order=meal.sort_order if meal.sort_order is not None else idx,
                        notes_vi=meal.notes_vi,
                    )
                )

    def _assert_unique_client_title(
        self,
        user_id: str,
        title: str,
        *,
        exclude_plan_id: int | None = None,
    ) -> None:
        """Client plans (non-templates) must have unique titles per owner."""
        normalized = (title or "").strip().casefold()
        if not normalized:
            raise BadRequestError("Tên lịch không được để trống.")
        query = self.db.query(UserDailyPlan).filter(
            UserDailyPlan.user_id == user_id,
            UserDailyPlan.is_template.is_(False),
        )
        if exclude_plan_id is not None:
            query = query.filter(UserDailyPlan.id != exclude_plan_id)
        for row in query.all():
            if (row.title_vi or "").strip().casefold() == normalized:
                raise ConflictError("Tên lịch khách đã được dùng. Hãy chọn tên khác.")

    def _get_owned(
        self, user_id: str, plan_id: int, *, role: object | None = None
    ) -> UserDailyPlan:
        plan = self.db.get(UserDailyPlan, plan_id)
        if not plan:
            raise NotFoundError("UserDailyPlan", plan_id)
        if _is_admin_role(role):
            return plan
        if str(plan.user_id) != str(user_id):
            raise ForbiddenError("Not your plan")
        return plan

    def _plan_summary_stats(self, plan_ids: list[int]) -> dict[int, tuple[int, int, int]]:
        """plan_id -> (day_count, exercise_count, meal_count)."""
        if not plan_ids:
            return {}
        day_counts = {
            int(pid): int(n)
            for pid, n in (
                self.db.query(UserDailyPlanDay.plan_id, func.count(UserDailyPlanDay.id))
                .filter(UserDailyPlanDay.plan_id.in_(plan_ids))
                .group_by(UserDailyPlanDay.plan_id)
                .all()
            )
        }
        ex_counts = {
            int(pid): int(n)
            for pid, n in (
                self.db.query(UserDailyPlanDay.plan_id, func.count(UserDailyPlanExercise.id))
                .join(
                    UserDailyPlanExercise,
                    UserDailyPlanExercise.plan_day_id == UserDailyPlanDay.id,
                )
                .filter(UserDailyPlanDay.plan_id.in_(plan_ids))
                .group_by(UserDailyPlanDay.plan_id)
                .all()
            )
        }
        meal_counts = {
            int(pid): int(n)
            for pid, n in (
                self.db.query(UserDailyPlanDay.plan_id, func.count(UserDailyPlanMeal.id))
                .join(
                    UserDailyPlanMeal,
                    UserDailyPlanMeal.plan_day_id == UserDailyPlanDay.id,
                )
                .filter(UserDailyPlanDay.plan_id.in_(plan_ids))
                .group_by(UserDailyPlanDay.plan_id)
                .all()
            )
        }
        return {
            pid: (
                day_counts.get(pid, 0),
                ex_counts.get(pid, 0),
                meal_counts.get(pid, 0),
            )
            for pid in plan_ids
        }

    def _summaries(self, plans: list[UserDailyPlan]) -> list[dict[str, Any]]:
        stats = self._plan_summary_stats([p.id for p in plans])
        codes = self._redeem_codes_by_plan([p.id for p in plans])
        return [
            self._summary(
                p,
                stats=stats.get(p.id, (0, 0, 0)),
                redeem_code=codes.get(p.id),
            )
            for p in plans
        ]

    def _redeem_codes_by_plan(self, plan_ids: list[int]) -> dict[int, str]:
        if not plan_ids:
            return {}
        rows = (
            self.db.query(ProductRedeemCode.plan_id, ProductRedeemCode.code)
            .filter(ProductRedeemCode.plan_id.in_(plan_ids))
            .all()
        )
        return {int(pid): code for pid, code in rows if pid and code}

    def _summary(
        self,
        plan: UserDailyPlan,
        *,
        stats: tuple[int, int, int] | None = None,
        redeem_code: str | None = None,
    ) -> dict[str, Any]:
        if stats is None:
            stats = self._plan_summary_stats([plan.id]).get(plan.id, (0, 0, 0))
        if redeem_code is None:
            redeem_code = self._redeem_codes_by_plan([plan.id]).get(plan.id)
        day_count, exercise_count, meal_count = stats
        token = getattr(plan, "share_token", None)
        view_slug = redeem_code or token
        is_guest = getattr(plan, "user_id", None) is None
        return {
            "id": plan.id,
            "title_vi": plan.title_vi,
            "description_vi": plan.description_vi,
            "source": plan.source,
            "target_calories": plan.target_calories,
            "target_protein_g": getattr(plan, "target_protein_g", None),
            "target_carbs_g": getattr(plan, "target_carbs_g", None),
            "target_fat_g": getattr(plan, "target_fat_g", None),
            "is_template": bool(getattr(plan, "is_template", False)),
            "start_date": plan.start_date,
            "end_date": plan.end_date,
            "ai_generation_id": getattr(plan, "ai_generation_id", None),
            "share_token": token,
            "redeem_code": redeem_code,
            "share_url_path": f"/lich/{view_slug}" if view_slug else None,
            "day_count": day_count,
            "exercise_count": exercise_count,
            "meal_count": meal_count,
            "created_at": plan.created_at,
            "updated_at": plan.updated_at,
            "is_guest": is_guest,
            "challenge_100_days": bool(getattr(plan, "challenge_100_days", False)),
            "expires_at": plan_expires_at(plan),
            "days_left": plan_days_left(plan),
            "owner_user_id": str(plan.user_id) if getattr(plan, "user_id", None) else None,
        }

    def _cook_slugs_for_foods(self, foods: dict[int, Food]) -> dict[str, str]:
        slugs = [f.slug for f in foods.values() if getattr(f, "slug", None)]
        if not slugs:
            return {}
        posts = (
            self.db.query(CookingPost)
            .filter(
                CookingPost.is_published.is_(True),
                or_(CookingPost.slug.in_(slugs), CookingPost.dish_slug.in_(slugs)),
            )
            .all()
        )
        mapping: dict[str, str] = {}
        slug_set = set(slugs)
        for post in posts:
            if post.slug in slug_set:
                mapping[post.slug] = post.slug
        for post in posts:
            dish = (post.dish_slug or "").strip()
            if dish and dish in slug_set:
                mapping.setdefault(dish, post.slug)
        return mapping

    @staticmethod
    def _is_prepared_dish(food: Food | None) -> bool:
        if food is None:
            return False
        if bool(getattr(food, "is_complete_meal", False)):
            return True
        return str(getattr(food, "food_kind", "") or "").lower() == "dish"

    @staticmethod
    def _menu_servings(food: Food | None, servings: float) -> float:
        """Prepared dishes stay one catalog serving; other foods keep the scaled amount."""
        if PlanService._is_prepared_dish(food):
            return 1.0
        return servings if servings > 0 else 1.0

    @staticmethod
    def _food_catalog_fields(food: Food | None, cook_map: dict[str, str]) -> dict[str, Any]:
        if food is None:
            return {
                "slug": None,
                "food_kind": None,
                "is_complete_meal": None,
                "cook_slug": None,
            }
        slug = getattr(food, "slug", None)
        return {
            "slug": slug,
            "food_kind": getattr(food, "food_kind", None),
            "is_complete_meal": getattr(food, "is_complete_meal", None),
            "cook_slug": cook_map.get(slug) if slug else None,
        }

    def _detail(self, plan: UserDailyPlan) -> dict[str, Any]:
        days = (
            self.db.query(UserDailyPlanDay)
            .filter(UserDailyPlanDay.plan_id == plan.id)
            .order_by(UserDailyPlanDay.day_number.asc())
            .all()
        )
        day_ids = [d.id for d in days]
        exercises_by_day: dict[int, list[UserDailyPlanExercise]] = {d.id: [] for d in days}
        meals_by_day: dict[int, list[UserDailyPlanMeal]] = {d.id: [] for d in days}
        if day_ids:
            for ex in (
                self.db.query(UserDailyPlanExercise)
                .filter(UserDailyPlanExercise.plan_day_id.in_(day_ids))
                .order_by(UserDailyPlanExercise.sort_order.asc())
                .all()
            ):
                exercises_by_day.setdefault(ex.plan_day_id, []).append(ex)
            for meal in (
                self.db.query(UserDailyPlanMeal)
                .filter(UserDailyPlanMeal.plan_day_id.in_(day_ids))
                .order_by(UserDailyPlanMeal.sort_order.asc())
                .all()
            ):
                meals_by_day.setdefault(meal.plan_day_id, []).append(meal)

        all_ex_ids = {
            ex.exercise_id
            for items in exercises_by_day.values()
            for ex in items
        }
        all_food_ids = {
            m.food_id for items in meals_by_day.values() for m in items
        }
        exercises_map: dict[int, Exercise] = {}
        if all_ex_ids:
            exercises_map = {
                e.id: e
                for e in self.db.query(Exercise).filter(Exercise.id.in_(all_ex_ids)).all()
            }
        mg_ids = {e.muscle_group_id for e in exercises_map.values() if e.muscle_group_id}
        mg_map: dict[int, MuscleGroup] = {}
        if mg_ids:
            mg_map = {
                m.id: m
                for m in self.db.query(MuscleGroup).filter(MuscleGroup.id.in_(mg_ids)).all()
            }
        foods_map: dict[int, Food] = {}
        if all_food_ids:
            foods_map = {
                f.id: f for f in self.db.query(Food).filter(Food.id.in_(all_food_ids)).all()
            }
        insights = self._resolve_insights(plan)
        if insights:
            self._ensure_rest_meal_foods(insights, foods_map)
        cook_map = self._cook_slugs_for_foods(foods_map)

        day_payload = []
        for day in days:
            exercises = exercises_by_day.get(day.id) or []
            meals = meals_by_day.get(day.id) or []
            ex_out = []
            for ex in exercises:
                exercise = exercises_map.get(ex.exercise_id)
                mg = mg_map.get(exercise.muscle_group_id) if exercise and exercise.muscle_group_id else None
                name_vi = (exercise.name_vi if exercise else None) or str(ex.exercise_id)
                steps = _as_instruction_steps(
                    getattr(exercise, "instruction_steps_vi", None) if exercise else None
                )
                instruction = getattr(exercise, "instruction_vi", None) if exercise else None
                if not steps and instruction:
                    steps = [instruction]
                ex_out.append(
                    {
                        "id": ex.id,
                        "exercise_id": ex.exercise_id,
                        "name_vi": name_vi,
                        "name_en": exercise.name_en if exercise else None,
                        "body_part": mg.slug if mg else None,
                        "gif_url": getattr(exercise, "gif_url", None) if exercise else None,
                        "image_url": getattr(exercise, "image_url", None) if exercise else None,
                        "video_url": getattr(exercise, "video_url", None) if exercise else None,
                        "instruction_vi": instruction,
                        "instruction_steps_vi": steps,
                        "section": getattr(ex, "section", None) or "main",
                        "sets": ex.sets,
                        "reps": ex.reps,
                        "rest_seconds": ex.rest_seconds,
                        "sort_order": ex.sort_order,
                        "notes_vi": ex.notes_vi,
                        "rir": getattr(ex, "rir", None),
                        "rpe": getattr(ex, "rpe", None),
                        "tempo": getattr(ex, "tempo", None),
                        "technique": getattr(ex, "technique", None),
                        "superset_group": getattr(ex, "superset_group", None),
                        "set_prescriptions": _normalize_set_prescriptions(
                            getattr(ex, "set_prescriptions", None)
                        ),
                    }
                )
            meal_out = []
            for meal in meals:
                food = foods_map.get(meal.food_id)
                servings = self._menu_servings(food, float(meal.servings or 1))
                cal = int(round((food.calories or 0) * servings)) if food else 0
                meal_out.append(
                    {
                        "id": meal.id,
                        "food_id": meal.food_id,
                        "name_vi": food.name_vi if food else f"#{meal.food_id}",
                        "meal_type": meal.meal_type,
                        "servings": servings,
                        "calories": cal,
                        "protein_g": (food.protein_g * servings) if food and food.protein_g is not None else None,
                        "carbs_g": (food.carbs_g * servings) if food and food.carbs_g is not None else None,
                        "fat_g": (food.fat_g * servings) if food and food.fat_g is not None else None,
                        "serving_size": food.serving_size if food else None,
                        "serving_grams": food.serving_grams if food else None,
                        "sort_order": meal.sort_order,
                        "notes_vi": meal.notes_vi,
                        "image_url": getattr(food, "image_url", None) if food else None,
                        **self._food_catalog_fields(food, cook_map),
                    }
                )
            meal_notes, section_notes, free_text, split_role, meals_flexible = unpack_day_notes(day.notes_vi)
            day_payload.append(
                {
                    "id": day.id,
                    "day_number": day.day_number,
                    "title_vi": day.title_vi,
                    "notes_vi": free_text,
                    "split_role": split_role,
                    "meal_notes": meal_notes,
                    "section_notes": section_notes,
                    "meals_flexible": meals_flexible,
                    "target_calories": getattr(day, "target_calories", None),
                    "target_protein_g": getattr(day, "target_protein_g", None),
                    "target_carbs_g": getattr(day, "target_carbs_g", None),
                    "target_fat_g": getattr(day, "target_fat_g", None),
                    "exercises": ex_out,
                    "meals": meal_out,
                }
            )

        summary = self._summary(plan)
        summary["days"] = day_payload
        if insights:
            self._attach_rest_meal_images(insights, foods_map, cook_map)
        summary["insights"] = insights
        return summary

    def _rest_meal_lists(self, insights: dict[str, Any]) -> list[list[Any]]:
        found: list[list[Any]] = []
        top = insights.get("rest_day_meals")
        if isinstance(top, list) and top:
            found.append(top)
        blocks = insights.get("nutrition_blocks")
        if isinstance(blocks, list):
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                for key in ("rest_day_meals", "deload_rest_day_meals"):
                    meals = block.get(key)
                    if isinstance(meals, list) and meals:
                        found.append(meals)
        return found

    def _ensure_rest_meal_foods(self, insights: dict[str, Any], foods_map: dict[int, Food]) -> None:
        missing: list[int] = []
        for meals in self._rest_meal_lists(insights):
            for meal in meals:
                if not isinstance(meal, dict) or meal.get("food_id") is None:
                    continue
                food_id = int(meal["food_id"])
                if food_id not in foods_map:
                    missing.append(food_id)
        if not missing:
            return
        extra = {
            f.id: f for f in self.db.query(Food).filter(Food.id.in_(missing)).all()
        }
        foods_map.update(extra)

    def _attach_rest_meal_images(
        self,
        insights: dict[str, Any],
        foods_map: dict[int, Food],
        cook_map: dict[str, str] | None = None,
    ) -> None:
        meal_lists = self._rest_meal_lists(insights)
        if not meal_lists:
            return
        self._ensure_rest_meal_foods(insights, foods_map)
        cook_map = cook_map if cook_map is not None else self._cook_slugs_for_foods(foods_map)
        for meals in meal_lists:
            self._hydrate_rest_meals(meals, foods_map, cook_map)

    def _hydrate_rest_meals(
        self,
        meals: list[Any],
        foods_map: dict[int, Food],
        cook_map: dict[str, str],
    ) -> None:
        for meal in meals:
            fid = meal.get("food_id")
            if fid is None:
                continue
            food = foods_map.get(int(fid))
            if food is not None:
                meal["image_url"] = getattr(food, "image_url", None)
                meal["serving_size"] = food.serving_size
                meal["serving_grams"] = food.serving_grams
                if not meal.get("name_vi"):
                    meal["name_vi"] = food.name_vi
                meal.update(self._food_catalog_fields(food, cook_map))
                if self._is_prepared_dish(food):
                    meal["servings"] = 1.0
                    meal["calories"] = int(round(food.calories or 0))
                    meal["protein_g"] = food.protein_g
                    meal["carbs_g"] = food.carbs_g
                    meal["fat_g"] = food.fat_g

    def _resolve_insights(self, plan: UserDailyPlan) -> dict[str, Any] | None:
        """Return stored insights for AI and staff-written overview blobs."""
        raw = getattr(plan, "insights_json", None)
        if not raw or not isinstance(raw, dict):
            return None
        raw = {k: v for k, v in raw.items() if k != RESTORE_SNAPSHOT_KEY}
        if not raw:
            return None
        if plan.source == "ai":
            if "overview" not in raw or not isinstance(raw.get("overview"), dict):
                bits = []
                if raw.get("frame_code"):
                    bits.append(f"Frame `{raw['frame_code']}`")
                if raw.get("session_minutes"):
                    bits.append(f"{raw['session_minutes']} phút/buổi")
                if raw.get("generator"):
                    bits.append(str(raw["generator"]))
                raw = {
                    **raw,
                    "overview": {
                        "summary_vi": " · ".join(bits) if bits else "Lịch AI TAPTOT",
                        "schedule_vi": bits[0] if bits else None,
                        "nutrition_vi": None,
                        "periodization_vi": None,
                    },
                    "advice_vi": list(raw.get("advice_vi") or []),
                    "days": list(raw.get("days") or []),
                }
            return raw
        ov = raw.get("overview") if isinstance(raw.get("overview"), dict) else {}
        has_overview = any(str(v or "").strip() for v in ov.values())
        knowledge = raw.get("staff_knowledge")
        has_knowledge = isinstance(knowledge, list) and len(knowledge) > 0
        client = raw.get("client") if isinstance(raw.get("client"), dict) else None
        has_client = bool(client) and any(v not in (None, "", []) for v in client.values())
        if not (has_overview or has_knowledge or has_client):
            return None
        out = dict(raw)
        if "overview" not in out or not isinstance(out.get("overview"), dict):
            out["overview"] = {}
        return out

    def save_as_template(
        self,
        user_id: str,
        plan_id: int,
        title_vi: str | None = None,
        *,
        role: object | None = None,
    ) -> dict[str, Any]:
        """Clone an owned plan into a reusable template (is_template=True)."""
        source = self._get_owned(user_id, plan_id, role=role)
        if bool(getattr(source, "is_template", False)):
            raise BadRequestError("Lịch này đã là template.")
        return self._clone_plan(
            user_id,
            source,
            title_vi=(title_vi or f"Mẫu — {source.title_vi}").strip()[:255],
            source_kind="template",
            is_template=True,
        )

    def copy_template(
        self,
        user_id: str,
        template_id: int,
        *,
        title_vi: str,
        share_slug: str | None = None,
        client: Any | None = None,
        role: object | None = None,
    ) -> dict[str, Any]:
        """Create an independent customer plan from an owned template."""
        source = self._get_owned(user_id, template_id, role=role)
        if not bool(getattr(source, "is_template", False)):
            raise BadRequestError("Lịch được chọn không phải template.")
        return self._clone_plan(
            user_id,
            source,
            title_vi=title_vi.strip()[:255],
            source_kind="manual",
            is_template=False,
            share_slug=share_slug,
            client=client,
        )

    def _clone_plan(
        self,
        user_id: str,
        source: UserDailyPlan,
        *,
        title_vi: str,
        source_kind: str,
        is_template: bool,
        share_slug: str | None = None,
        client: Any | None = None,
    ) -> dict[str, Any]:
        detail = self._detail(source)
        days_in: list[PlanDayIn] = []
        from app.schemas.plans import PlanExerciseIn, PlanMealIn

        for day in detail["days"]:
            days_in.append(
                PlanDayIn(
                    day_number=day["day_number"],
                    title_vi=day.get("title_vi"),
                    notes_vi=day.get("notes_vi"),
                    split_role=day.get("split_role"),
                    meal_notes=day.get("meal_notes") or {},
                    section_notes=day.get("section_notes") or {},
                    meals_flexible=bool(day.get("meals_flexible")),
                    target_calories=day.get("target_calories"),
                    target_protein_g=day.get("target_protein_g"),
                    target_carbs_g=day.get("target_carbs_g"),
                    target_fat_g=day.get("target_fat_g"),
                    exercises=[
                        PlanExerciseIn(
                            exercise_id=ex["exercise_id"],
                            sets=ex["sets"],
                            reps=ex.get("reps"),
                            rest_seconds=_resolve_import_rest_seconds(ex),
                            section=ex.get("section") or "main",
                            notes_vi=ex.get("notes_vi"),
                            sort_order=ex.get("sort_order"),
                            rir=ex.get("rir"),
                            rpe=ex.get("rpe"),
                            tempo=ex.get("tempo"),
                            technique=ex.get("technique"),
                            superset_group=ex.get("superset_group"),
                            set_prescriptions=ex.get("set_prescriptions"),
                        )
                        for ex in day.get("exercises") or []
                    ],
                    meals=[
                        PlanMealIn(
                            food_id=m["food_id"],
                            meal_type=m.get("meal_type") or "lunch",
                            servings=m.get("servings") or 1,
                            notes_vi=m.get("notes_vi"),
                            sort_order=m.get("sort_order"),
                        )
                        for m in day.get("meals") or []
                    ],
                )
            )
        req = CreatePlanRequest(
            title_vi=title_vi,
            description_vi=source.description_vi,
            target_calories=source.target_calories,
            target_protein_g=getattr(source, "target_protein_g", None),
            target_carbs_g=getattr(source, "target_carbs_g", None),
            target_fat_g=getattr(source, "target_fat_g", None),
            source=source_kind,
            is_template=is_template,
            share_slug=share_slug,
            client=client,
            days=days_in,
        )
        created = self.create_plan(user_id, req)

        source_insights = source.insights_json if isinstance(source.insights_json, dict) else {}
        copied_insights: dict[str, Any] = {}
        for key in ("overview", "staff_knowledge"):
            value = source_insights.get(key)
            if value is not None:
                copied_insights[key] = json.loads(json.dumps(value))
        if client is not None:
            copied_insights["client"] = client.model_dump(mode="json", exclude_none=True)

        if copied_insights:
            clone = self.db.get(UserDailyPlan, created["id"])
            if clone is not None:
                clone.insights_json = copied_insights
                clone.updated_at = datetime.now(UTC)
                self.db.commit()
                return self._detail(clone)
        return created

    def list_templates(self, user_id: str, *, role: object | None = None) -> list[dict[str, Any]]:
        query = self.db.query(UserDailyPlan).filter(UserDailyPlan.is_template.is_(True))
        if not _is_admin_role(role):
            query = query.filter(UserDailyPlan.user_id == user_id)
        plans = query.order_by(UserDailyPlan.updated_at.desc()).all()
        return self._summaries(plans)
