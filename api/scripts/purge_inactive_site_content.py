"""Delete plans, catalog rows, and media files that are not on the public site.

Keeps the pinned /lich/nhapmon plan, plans attached to a product redeem code,
the active public exercise and food catalogs, published cooking posts and
knowledge articles, and any exercise or food those kept plans still reference.

Default is dry-run. Refuses production unless --allow-production, and refuses
non-localhost database hosts unless --allow-remote.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

API_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = API_DIR.parent
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from sqlalchemy import func, or_
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session

from app.models.entities import (
    AiGeneration,
    CookingPost,
    Equipment,
    Exercise,
    ExerciseEquipment,
    Food,
    FoodPortion,
    KnowledgeArticle,
    ProductRedeemCode,
    ShopProduct,
    SiteLegalDocument,
    SitePageMedia,
    UserDailyPlan,
    UserDailyPlanDay,
    UserDailyPlanExercise,
    UserDailyPlanMeal,
)

PINNED_SHARE_TOKEN = "nhapmon"
PROD_ENVS = frozenset({"production", "prod"})
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
CHUNK = 400
MEDIA_SUFFIXES = {".mp4", ".webm", ".mov", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".pdf"}
_SAFE_REL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_./-]*$")
PROTECTED_PREFIX = "complete-exercise-library-metadata/"
PURGED_JSON = PROJECT_ROOT / "seeds" / "purged_food_slugs.json"

_MEDIA_REF = re.compile(
    r"""(?ix)
    (?:https?://[^\s"'()<>]+)?(?:/media/|media/)
    [^\s"'()<>]+?\.(?:mp4|webm|mov|jpe?g|png|webp|gif|pdf)
    (?:\?[^\s"'()<>]*)?
    |
    (?:complete-exercise-library(?:-posters)?|foods|equipment|knowledge)
    /[^\s"'()<>]+?\.(?:mp4|webm|mov|jpe?g|png|webp|gif|pdf)
    (?:\?[^\s"'()<>]*)?
    |
    (?:/media/)?[0-9a-f]{16,}\.(?:jpe?g|png|webp|gif|pdf)
    (?:\?[^\s"'()<>]*)?
    """
)


class PurgeBlockedError(RuntimeError):
    """Raised when the target database is not a safe local/dev instance."""


def is_local_database_url(url: str) -> bool:
    parsed = make_url(url)
    driver = (parsed.drivername or "").lower()
    if driver.startswith("sqlite"):
        return True
    host = (parsed.host or "").lower()
    return host in LOCAL_HOSTS


def assert_purge_allowed(
    app_env: str,
    database_url: str,
    *,
    allow_remote: bool = False,
    allow_production: bool = False,
) -> None:
    env = (app_env or "").strip().lower()
    if env in PROD_ENVS and not allow_production:
        raise PurgeBlockedError(
            "Refusing to purge: app_env is production. Pass --allow-production."
        )
    if not is_local_database_url(database_url) and not allow_remote:
        raise PurgeBlockedError(
            "Refusing to purge: database host is not localhost. "
            "Pass --allow-remote for non-prod remotes."
        )


def media_rel_from_url(raw: str | None) -> str | None:
    text = (raw or "").strip()
    if not text:
        return None
    if text.lower().startswith(("http://", "https://")):
        from urllib.parse import urlparse

        parsed = urlparse(text)
        if "/media/" not in parsed.path:
            return None
        text = parsed.path[parsed.path.lower().find("/media/") :]
    path = text.split("?", 1)[0].split("#", 1)[0].replace("\\", "/")
    lower = path.lower()
    marker = "/media/"
    if marker in lower:
        path = path[lower.find(marker) + len(marker) :]
    path = path.lstrip("/")
    if path.lower().startswith("media/"):
        path = path[len("media/") :]
    parts = [part for part in path.split("/") if part and part not in {".", ".."}]
    if not parts:
        return None
    rel = "/".join(parts)
    if not _SAFE_REL.fullmatch(rel):
        return None
    if Path(rel).suffix.lower() not in MEDIA_SUFFIXES:
        return None
    return rel


def referenced_rels_in_text(blobs: list[str]) -> set[str]:
    found: set[str] = set()
    for blob in blobs:
        direct = media_rel_from_url(blob)
        if direct:
            found.add(direct)
        for match in _MEDIA_REF.finditer(blob):
            rel = media_rel_from_url(match.group(0))
            if rel:
                found.add(rel)
    return found


def _chunks(ids: list[int] | set[int], size: int = CHUNK):
    items = list(ids)
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _flatten_text(value: Any) -> list[str]:
    if value is None or isinstance(value, (int, float, bool)):
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        out: list[str] = []
        for item in value.values():
            out.extend(_flatten_text(item))
        return out
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            out.extend(_flatten_text(item))
        return out
    return []


def _row_blobs(row: Any) -> list[str]:
    blobs: list[str] = []
    for col in row.__table__.columns:
        blobs.extend(_flatten_text(getattr(row, col.key, None)))
    return blobs


def _query_in(query, column, ids: set[int] | list[int]):
    items = list(ids)
    if not items:
        return []
    rows: list[Any] = []
    for chunk in _chunks(items):
        rows.extend(query.filter(column.in_(chunk)).all())
    return rows


def _delete_in(db: Session, model, column, ids: set[int] | list[int]) -> int:
    total = 0
    items = list(ids)
    if not items:
        return 0
    for chunk in _chunks(items):
        total += db.query(model).filter(column.in_(chunk)).delete(synchronize_session=False)
    return total


def _kept_plan_ids(db: Session) -> set[int]:
    pinned = {
        int(plan_id)
        for (plan_id,) in db.query(UserDailyPlan.id).filter(
            func.lower(UserDailyPlan.share_token) == PINNED_SHARE_TOKEN
        )
    }
    linked = {
        int(plan_id)
        for (plan_id,) in db.query(ProductRedeemCode.plan_id).filter(
            ProductRedeemCode.plan_id.isnot(None)
        )
    }
    return pinned | linked


def _plan_child_ids(db: Session, plan_ids: set[int]) -> tuple[list[int], list[int], list[int]]:
    if not plan_ids:
        return [], [], []
    day_ids = [
        int(day_id)
        for (day_id,) in _query_in(
            db.query(UserDailyPlanDay.id),
            UserDailyPlanDay.plan_id,
            plan_ids,
        )
    ]
    if not day_ids:
        return day_ids, [], []
    exercise_line_ids = [
        int(row_id)
        for (row_id,) in _query_in(
            db.query(UserDailyPlanExercise.id),
            UserDailyPlanExercise.plan_day_id,
            day_ids,
        )
    ]
    meal_line_ids = [
        int(row_id)
        for (row_id,) in _query_in(
            db.query(UserDailyPlanMeal.id),
            UserDailyPlanMeal.plan_day_id,
            day_ids,
        )
    ]
    return day_ids, exercise_line_ids, meal_line_ids


def _generation_ids(db: Session, plan_ids: set[int]) -> set[int]:
    if not plan_ids:
        return set()
    found: set[int] = set()
    for (gen_id,) in _query_in(
        db.query(UserDailyPlan.ai_generation_id),
        UserDailyPlan.id,
        plan_ids,
    ):
        if gen_id is not None:
            found.add(int(gen_id))
    return found


def _referenced_exercise_ids(db: Session, day_ids: list[int]) -> set[int]:
    if not day_ids:
        return set()
    return {
        int(exercise_id)
        for (exercise_id,) in _query_in(
            db.query(UserDailyPlanExercise.exercise_id),
            UserDailyPlanExercise.plan_day_id,
            day_ids,
        )
    }


def _referenced_food_ids(db: Session, day_ids: list[int]) -> set[int]:
    if not day_ids:
        return set()
    return {
        int(food_id)
        for (food_id,) in _query_in(
            db.query(UserDailyPlanMeal.food_id),
            UserDailyPlanMeal.plan_day_id,
            day_ids,
        )
    }


def _select(db: Session) -> dict[str, Any]:
    kept_plans = _kept_plan_ids(db)
    all_plans = {int(plan_id) for (plan_id,) in db.query(UserDailyPlan.id).all()}
    drop_plans = all_plans - kept_plans
    drop_days, drop_exercise_lines, drop_meal_lines = _plan_child_ids(db, drop_plans)
    kept_days, _, _ = _plan_child_ids(db, kept_plans)
    drop_gens = _generation_ids(db, drop_plans) - _generation_ids(db, kept_plans)
    referenced_exercises = _referenced_exercise_ids(db, kept_days)
    drop_exercises = [
        int(exercise_id)
        for (exercise_id,) in db.query(Exercise.id)
        .filter(or_(Exercise.is_active.is_(False), Exercise.owner_user_id.isnot(None)))
        .all()
        if int(exercise_id) not in referenced_exercises
    ]
    equipment_links = 0
    if drop_exercises:
        for chunk in _chunks(drop_exercises):
            equipment_links += (
                db.query(ExerciseEquipment)
                .filter(ExerciseEquipment.exercise_id.in_(chunk))
                .count()
            )
    referenced_foods = _referenced_food_ids(db, kept_days)
    drop_food_rows = [
        (int(food_id), str(slug))
        for food_id, slug in db.query(Food.id, Food.slug)
        .filter(Food.owner_user_id.is_(None), Food.status != "active")
        .all()
        if int(food_id) not in referenced_foods
    ]
    drop_foods = [food_id for food_id, _slug in drop_food_rows]
    food_slugs = sorted({slug.strip().lower() for _food_id, slug in drop_food_rows if slug.strip()})
    alias_count = 0
    portion_count = 0
    if drop_foods:
        for chunk in _chunks(drop_foods):
            portion_count += db.query(FoodPortion).filter(FoodPortion.food_id.in_(chunk)).count()
    drop_cooking = [
        int(post_id)
        for (post_id,) in db.query(CookingPost.id).filter(CookingPost.is_published.is_(False)).all()
    ]
    drop_knowledge = [
        int(article_id)
        for (article_id,) in db.query(KnowledgeArticle.id)
        .filter(KnowledgeArticle.is_published.is_(False))
        .all()
    ]
    return {
        "kept_plans": kept_plans,
        "drop_plans": drop_plans,
        "drop_days": drop_days,
        "drop_exercise_lines": drop_exercise_lines,
        "drop_meal_lines": drop_meal_lines,
        "drop_gens": drop_gens,
        "drop_exercises": drop_exercises,
        "equipment_links": equipment_links,
        "drop_foods": drop_foods,
        "food_slugs": food_slugs,
        "alias_count": alias_count,
        "portion_count": portion_count,
        "drop_cooking": drop_cooking,
        "drop_knowledge": drop_knowledge,
    }


def _deleted_counts(selected: dict[str, Any], media_count: int) -> dict[str, int]:
    return {
        "user_daily_plans": len(selected["drop_plans"]),
        "user_daily_plan_days": len(selected["drop_days"]),
        "user_daily_plan_exercises": len(selected["drop_exercise_lines"]),
        "user_daily_plan_meals": len(selected["drop_meal_lines"]),
        "ai_generations": len(selected["drop_gens"]),
        "exercises": len(selected["drop_exercises"]),
        "exercise_equipment": int(selected["equipment_links"]),
        "foods": len(selected["drop_foods"]),
        "food_aliases": int(selected["alias_count"]),
        "food_portions": int(selected["portion_count"]),
        "cooking_posts": len(selected["drop_cooking"]),
        "knowledge_articles": len(selected["drop_knowledge"]),
        "media_files": media_count,
    }


def _apply_deletes(db: Session, selected: dict[str, Any]) -> None:
    _delete_in(db, UserDailyPlanExercise, UserDailyPlanExercise.id, selected["drop_exercise_lines"])
    _delete_in(db, UserDailyPlanMeal, UserDailyPlanMeal.id, selected["drop_meal_lines"])
    _delete_in(db, UserDailyPlanDay, UserDailyPlanDay.id, selected["drop_days"])
    _delete_in(db, UserDailyPlan, UserDailyPlan.id, selected["drop_plans"])
    _delete_in(db, AiGeneration, AiGeneration.id, selected["drop_gens"])
    _delete_in(db, ExerciseEquipment, ExerciseEquipment.exercise_id, selected["drop_exercises"])
    _delete_in(db, Exercise, Exercise.id, selected["drop_exercises"])
    _delete_in(db, FoodPortion, FoodPortion.food_id, selected["drop_foods"])
    _delete_in(db, Food, Food.id, selected["drop_foods"])
    _delete_in(db, CookingPost, CookingPost.id, selected["drop_cooking"])
    _delete_in(db, KnowledgeArticle, KnowledgeArticle.id, selected["drop_knowledge"])


def _blobs_for(db: Session, model, id_column, ids: set[int] | list[int] | None) -> list[str]:
    if ids is not None and not list(ids):
        return []
    query = db.query(model)
    rows = query.all() if ids is None else _query_in(query, id_column, ids)
    blobs: list[str] = []
    for row in rows:
        blobs.extend(_row_blobs(row))
    return blobs


def collect_referenced_media(
    db: Session,
    *,
    plan_ids: set[int] | None = None,
    exercise_ids: set[int] | None = None,
    food_ids: set[int] | None = None,
    cooking_ids: set[int] | None = None,
    knowledge_ids: set[int] | None = None,
) -> set[str]:
    """Media paths still named by rows that will remain.

    None means every current row of that table. An empty set means none.
    Equipment, shop products, page media, and legal documents are always scanned.
    """
    blobs: list[str] = []
    blobs.extend(_blobs_for(db, UserDailyPlan, UserDailyPlan.id, plan_ids))
    if plan_ids is None:
        day_ids = [int(day_id) for (day_id,) in db.query(UserDailyPlanDay.id).all()]
    elif plan_ids:
        day_ids = [
            int(day_id)
            for (day_id,) in _query_in(db.query(UserDailyPlanDay.id), UserDailyPlanDay.plan_id, plan_ids)
        ]
    else:
        day_ids = []
    if day_ids:
        for row in _query_in(db.query(UserDailyPlanDay), UserDailyPlanDay.id, day_ids):
            blobs.extend(_row_blobs(row))
        for row in _query_in(
            db.query(UserDailyPlanExercise),
            UserDailyPlanExercise.plan_day_id,
            day_ids,
        ):
            blobs.extend(_row_blobs(row))
        for row in _query_in(db.query(UserDailyPlanMeal), UserDailyPlanMeal.plan_day_id, day_ids):
            blobs.extend(_row_blobs(row))
    blobs.extend(_blobs_for(db, Exercise, Exercise.id, exercise_ids))
    blobs.extend(_blobs_for(db, Food, Food.id, food_ids))
    blobs.extend(_blobs_for(db, CookingPost, CookingPost.id, cooking_ids))
    blobs.extend(_blobs_for(db, KnowledgeArticle, KnowledgeArticle.id, knowledge_ids))
    for model in (Equipment, ShopProduct, SitePageMedia, SiteLegalDocument):
        for row in db.query(model).all():
            blobs.extend(_row_blobs(row))
    return referenced_rels_in_text(blobs)


def _remaining_ids(db: Session, model, drop_ids: list[int] | set[int]) -> set[int]:
    drop = {int(item) for item in drop_ids}
    return {int(row_id) for (row_id,) in db.query(model.id).all() if int(row_id) not in drop}


def orphan_media_files(media_root: Path, referenced: set[str]) -> list[Path]:
    root = media_root.resolve()
    if not root.is_dir():
        return []
    doomed: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(root):
            continue
        rel = resolved.relative_to(root).as_posix()
        if rel.startswith(PROTECTED_PREFIX):
            continue
        if Path(rel).suffix.lower() not in MEDIA_SUFFIXES:
            continue
        if rel not in referenced:
            doomed.append(resolved)
    doomed.sort()
    return doomed


def _load_purged_slugs(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw = raw.get("slugs") or []
    if not isinstance(raw, list):
        return set()
    return {str(item).strip().lower() for item in raw if str(item).strip()}


def _save_purged_slugs(path: Path, slugs: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(slug for slug in slugs if slug)
    path.write_text(
        json.dumps({"slugs": ordered}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def record_purged_food_slugs(slugs: list[str], path: Path) -> None:
    merged = _load_purged_slugs(path)
    merged.update(slug.strip().lower() for slug in slugs if slug.strip())
    _save_purged_slugs(path, merged)
    try:
        from app.core.migrations.ensures import _purged_food_slugs_from_file

        _purged_food_slugs_from_file.cache_clear()
    except Exception:
        pass


def _default_media_root() -> Path:
    from app.core.config import get_settings

    return Path(get_settings().upload_dir) / "media"


def purge_inactive_site_content(
    db: Session,
    *,
    execute: bool,
    media_root: Path | None = None,
    purged_slugs_path: Path | None = None,
) -> dict[str, Any]:
    root = media_root if media_root is not None else _default_media_root()
    slug_path = purged_slugs_path if purged_slugs_path is not None else PURGED_JSON
    selected = _select(db)
    if not execute:
        remaining_exercises = _remaining_ids(db, Exercise, selected["drop_exercises"])
        remaining_foods = _remaining_ids(db, Food, selected["drop_foods"])
        remaining_cooking = _remaining_ids(db, CookingPost, selected["drop_cooking"])
        remaining_knowledge = _remaining_ids(db, KnowledgeArticle, selected["drop_knowledge"])
        referenced = collect_referenced_media(
            db,
            plan_ids=set(selected["kept_plans"]),
            exercise_ids=remaining_exercises,
            food_ids=remaining_foods,
            cooking_ids=remaining_cooking,
            knowledge_ids=remaining_knowledge,
        )
        orphans = orphan_media_files(root, referenced)
        rels = [path.relative_to(root.resolve()).as_posix() for path in orphans]
        return {
            "dry_run": True,
            "kept_plans": len(selected["kept_plans"]),
            "deleted": _deleted_counts(selected, len(rels)),
            "media_files": rels,
            "purged_food_slugs": list(selected["food_slugs"]),
        }

    _apply_deletes(db, selected)
    db.commit()
    if selected["food_slugs"]:
        record_purged_food_slugs(list(selected["food_slugs"]), slug_path)
    referenced = collect_referenced_media(db)
    orphans = orphan_media_files(root, referenced)
    rels: list[str] = []
    root_resolved = root.resolve()
    for path in orphans:
        path.unlink()
        rels.append(path.relative_to(root_resolved).as_posix())
    return {
        "dry_run": False,
        "kept_plans": len(selected["kept_plans"]),
        "deleted": _deleted_counts(selected, len(rels)),
        "media_files": rels,
        "purged_food_slugs": list(selected["food_slugs"]),
    }


def _print_report(result: dict[str, Any]) -> None:
    mode = "dry-run" if result["dry_run"] else "executed"
    print(f"purge_inactive_site_content ({mode})")
    print(f"  kept_plans={result['kept_plans']}")
    for key, count in result["deleted"].items():
        print(f"  {key}: {count}")
    if result["dry_run"]:
        return
    for rel in result["media_files"]:
        print(f"  file {rel}")
    for slug in result["purged_food_slugs"]:
        print(f"  food_slug {slug}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually delete rows and orphan files. Without this flag, only counts are printed.",
    )
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Allow non-localhost hosts. Still refused when APP_ENV is production unless --allow-production.",
    )
    parser.add_argument(
        "--allow-production",
        action="store_true",
        help="Allow APP_ENV=production. Remote production still needs --allow-remote.",
    )
    args = parser.parse_args(argv)

    from app.core.config import get_settings
    from app.core.database import SessionLocal

    settings = get_settings()
    assert_purge_allowed(
        settings.app_env,
        settings.database_url,
        allow_remote=args.allow_remote,
        allow_production=args.allow_production,
    )
    db = SessionLocal()
    try:
        result = purge_inactive_site_content(db, execute=args.execute)
    finally:
        db.close()
    _print_report(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
