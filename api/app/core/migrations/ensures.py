import json
import re
from functools import lru_cache
from pathlib import Path

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from app.core.migrations.common import (
    PROJECT_ROOT,
    _apply_schema_file,
    _auth_tables_exist,
    _foods_table_exists,
    _has_column,
    _seed_cooking_posts,
    _table_exists,
)

def ensure_nhapmon_public_plan(engine: Engine) -> None:
    from app.services.nhapmon_plan_seed import ensure_nhapmon_public_plan as _seed

    _seed(engine)


def sync_nhapmon_main_rest(engine: Engine) -> None:
    from app.services.nhapmon_plan_seed import sync_nhapmon_main_rest as _sync

    _sync(engine)


def ensure_base_schema(engine: Engine) -> None:
    """Apply 001_init + 002_extensions on an empty PostgreSQL database."""
    if engine.dialect.name == "sqlite":
        return
    schema_dir = PROJECT_ROOT / "schema" / "postgresql"
    init_file = schema_dir / "001_init.sql"
    extensions_file = schema_dir / "002_extensions.sql"
    if not init_file.is_file():
        return
    with engine.begin() as conn:
        if _table_exists(conn, "exercises", sqlite=False):
            return
        _apply_schema_file(conn, init_file)
        if extensions_file.is_file() and not _table_exists(conn, "user_daily_plans", sqlite=False):
            _apply_schema_file(conn, extensions_file)


def ensure_auth_extensions(engine: Engine) -> None:
    """Apply auth extension schema once if missing."""
    dialect = engine.dialect.name
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if dialect == "sqlite" else "postgresql")
    schema_file = schema_dir / "003_auth_extensions.sql"

    with engine.begin() as conn:
        if dialect == "sqlite":
            rows = conn.execute(text("PRAGMA table_info(users)")).fetchall()
            if any(row[1] == "email_verified_at" for row in rows):
                return
            conn.execute(text("ALTER TABLE users ADD COLUMN email_verified_at TEXT"))
            for statement in schema_file.read_text(encoding="utf-8").split(";"):
                lines = [
                    line.strip()
                    for line in statement.splitlines()
                    if line.strip() and not line.strip().startswith("--")
                ]
                if not lines or lines[0].upper().startswith("ALTER TABLE"):
                    continue
                conn.execute(text("\n".join(lines)))
            return

        if _auth_tables_exist(conn):
            return
        conn.execute(text(schema_file.read_text(encoding="utf-8")))


def ensure_plan_exercise_reps_text(engine: Engine) -> None:
    """Widen user_daily_plan_exercises.reps — foundation cues exceed VARCHAR(50)."""
    if engine.dialect.name == "sqlite":
        return
    with engine.begin() as conn:
        if not _table_exists(conn, "user_daily_plan_exercises", sqlite=False):
            return
        if not _has_column(conn, "user_daily_plan_exercises", "reps", sqlite=False):
            return
        limit = conn.execute(
            text(
                "SELECT character_maximum_length FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'user_daily_plan_exercises' "
                "AND column_name = 'reps'"
            )
        ).scalar()
        if limit is None:
            return
        conn.execute(text("ALTER TABLE user_daily_plan_exercises ALTER COLUMN reps TYPE TEXT"))


def ensure_plan_section_column(engine: Engine) -> None:
    """Ensure user_daily_plan_exercises.section exists (warmup/main/cooldown/cardio)."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if _has_column(conn, "user_daily_plan_exercises", "section", sqlite=is_sqlite):
            return
        if is_sqlite:
            conn.execute(
                text(
                    "ALTER TABLE user_daily_plan_exercises "
                    "ADD COLUMN section TEXT NOT NULL DEFAULT 'main'"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_user_daily_plan_exercises_section "
                    "ON user_daily_plan_exercises(plan_day_id, section, sort_order)"
                )
            )
            return
        conn.execute(
            text(
                "ALTER TABLE user_daily_plan_exercises "
                "ADD COLUMN IF NOT EXISTS section VARCHAR(20) NOT NULL DEFAULT 'main'"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_user_daily_plan_exercises_section "
                "ON user_daily_plan_exercises(plan_day_id, section, sort_order)"
            )
        )


def ensure_plan_exercise_cues(engine: Engine) -> None:
    """RIR / RPE / tempo / drop-superset columns on plan exercise rows."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    columns = (
        ("rir", "INTEGER", "INTEGER"),
        ("rpe", "REAL", "DOUBLE PRECISION"),
        ("tempo", "TEXT", "TEXT"),
        ("technique", "TEXT", "TEXT"),
        ("superset_group", "INTEGER", "INTEGER"),
        ("set_prescriptions", "TEXT", "JSONB"),
    )
    with engine.begin() as conn:
        if not _table_exists(conn, "user_daily_plan_exercises", sqlite=is_sqlite):
            return
        for name, sqlite_type, pg_type in columns:
            if _has_column(conn, "user_daily_plan_exercises", name, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(
                    text(f"ALTER TABLE user_daily_plan_exercises ADD COLUMN {name} {sqlite_type}")
                )
            else:
                conn.execute(
                    text(
                        "ALTER TABLE user_daily_plan_exercises "
                        f"ADD COLUMN IF NOT EXISTS {name} {pg_type}"
                    )
                )


def ensure_catalog_created_by(engine: Engine) -> None:
    """Staff authorship on catalog exercises and foods (HLV hide-own)."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    specs = (
        ("exercises", "idx_exercises_created_by"),
        ("foods", "idx_foods_created_by"),
    )
    with engine.begin() as conn:
        for table, index_name in specs:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, "created_by", sqlite=is_sqlite):
                if is_sqlite:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN created_by TEXT"))
                else:
                    conn.execute(
                        text(
                            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS created_by "
                            "UUID REFERENCES users(id) ON DELETE SET NULL"
                        )
                    )
            conn.execute(
                text(f"CREATE INDEX IF NOT EXISTS {index_name} ON {table}(created_by)")
            )


def ensure_exercise_owner_user_id(engine: Engine) -> None:
    """Bài tập riêng của cộng tác viên (owner_user_id); kho công khai giữ NULL."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "exercises", sqlite=is_sqlite):
            return
        if not _has_column(conn, "exercises", "owner_user_id", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(text("ALTER TABLE exercises ADD COLUMN owner_user_id TEXT"))
            else:
                conn.execute(
                    text(
                        "ALTER TABLE exercises ADD COLUMN IF NOT EXISTS owner_user_id "
                        "UUID REFERENCES users(id) ON DELETE CASCADE"
                    )
                )
        conn.execute(
            text("CREATE INDEX IF NOT EXISTS idx_exercises_owner_user ON exercises(owner_user_id)")
        )


def ensure_plan_share_token(engine: Engine) -> None:
    """Ensure user_daily_plans.share_token exists and user_id can be null (guest plans)."""
    import secrets

    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _has_column(conn, "user_daily_plans", "share_token", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(text("ALTER TABLE user_daily_plans ADD COLUMN share_token TEXT"))
            else:
                conn.execute(
                    text("ALTER TABLE user_daily_plans ADD COLUMN IF NOT EXISTS share_token VARCHAR(64)")
                )
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_user_daily_plans_share_token "
                    "ON user_daily_plans(share_token)"
                )
            )

        rows = conn.execute(
            text("SELECT id FROM user_daily_plans WHERE share_token IS NULL OR share_token = ''")
        ).fetchall()
        for (plan_id,) in rows:
            token = secrets.token_urlsafe(12)
            conn.execute(
                text("UPDATE user_daily_plans SET share_token = :t WHERE id = :id"),
                {"t": token, "id": plan_id},
            )

        if not is_sqlite:
            row = conn.execute(
                text(
                    "SELECT is_nullable FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'user_daily_plans' "
                    "AND column_name = 'user_id'"
                )
            ).scalar()
            if row == "NO":
                conn.execute(text("ALTER TABLE user_daily_plans ALTER COLUMN user_id DROP NOT NULL"))


# Seed only when specs_vi is empty so later admin edits persist.
PUBLIC_EQUIPMENT_SPECS_VI: dict[str, str] = {
    "dumbbell": (
        "12 đĩa 3 kg và 4 đĩa 1,25 kg, thanh nắm tháo được; mỗi quả tới 18 kg. "
        "Tập sàn hoặc ghế phẳng."
    ),
    "pull-up-bar": (
        "Xà đơn gắn cửa hoặc tường, chịu tải khoảng 100–150 kg, nắm cao hơn đầu."
    ),
    "parallel-bars": (
        "Xà kép song song, khoảng cách tay khoảng 50–60 cm; dip và chống đẩy có hỗ trợ."
    ),
    "jump-rope": (
        "Dây nhảy PVC/thép, chỉnh chiều dài theo chiều cao người tập, tay nắm nhẹ."
    ),
    "resistance-band": (
        "Bộ 5 dây ống ngũ sắc (tube) kèm tay cầm và neo cửa; nhiều mức lực vàng–đen."
    ),
    "resistance-band-1": (
        "Mini loop / dây vòng: mức lực nhẹ–trung, ưu tiên chân, mông, kích hoạt khớp."
    ),
    "resistance-band-2": (
        "Tube band có tay cầm: mức lực trung–nặng, ưu tiên kéo lưng và đẩy ngực tại nhà."
    ),
    "gymnastic-rings": (
        "Vòng treo gỗ/nhựa, dây chỉnh chiều cao; row, dip, support hold tại nhà."
    ),
}


def _seed_public_equipment_specs(conn, *, sqlite: bool) -> None:
    if not _table_exists(conn, "equipment", sqlite=sqlite):
        return
    if not _has_column(conn, "equipment", "specs_vi", sqlite=sqlite):
        return
    legacy_dumbbell = (
        "Bộ tạ đơn 50 kg: cặp đĩa 1,25 / 2,5 / 5 / 7,5 kg, thanh nắm tháo được; "
        "tập sàn hoặc ghế phẳng."
    )
    for slug, specs in PUBLIC_EQUIPMENT_SPECS_VI.items():
        conn.execute(
            text(
                """
                UPDATE equipment
                SET specs_vi = :specs
                WHERE slug = :slug
                  AND (specs_vi IS NULL OR specs_vi = '' OR specs_vi = :legacy)
                """
            ),
            {
                "slug": slug,
                "specs": specs,
                "legacy": legacy_dumbbell if slug == "dumbbell" else "",
            },
        )


def ensure_equipment_image_columns(engine: Engine) -> None:
    """Ensure equipment has specs_vi for AI programming."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    cols = ("specs_vi",)
    with engine.begin() as conn:
        if not _table_exists(conn, "equipment", sqlite=is_sqlite):
            return
        for col in cols:
            if _has_column(conn, "equipment", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE equipment ADD COLUMN {col} TEXT"))
            else:
                conn.execute(text(f"ALTER TABLE equipment ADD COLUMN IF NOT EXISTS {col} TEXT"))
        _seed_public_equipment_specs(conn, sqlite=is_sqlite)


def ensure_exercise_content_columns(engine: Engine) -> None:
    """Ensure exercises has dedicated content fields for the detail modal."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    # (column, sqlite_type, postgres_type)
    cols = (
        ("instruction_vi", "TEXT", "TEXT"),
        ("instruction_steps_vi", "TEXT", "JSONB"),
        ("common_mistakes_vi", "TEXT", "TEXT"),
        ("tips_vi", "TEXT", "TEXT"),
        ("gif_url", "TEXT", "TEXT"),
        ("image_url", "TEXT", "TEXT"),
        ("video_url", "TEXT", "TEXT"),
    )
    with engine.begin() as conn:
        for col, sqlite_type, pg_type in cols:
            if _has_column(conn, "exercises", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE exercises ADD COLUMN {col} {sqlite_type}"))
            else:
                conn.execute(
                    text(f"ALTER TABLE exercises ADD COLUMN IF NOT EXISTS {col} {pg_type}")
                )


def ensure_feedback_contact_tables(engine: Engine) -> None:
    """Create feedback_suggestions + trainer_contact_requests if missing."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "010_feedback_contact.sql"
    with engine.begin() as conn:
        if _table_exists(conn, "feedback_suggestions", sqlite=is_sqlite) and _table_exists(
            conn, "trainer_contact_requests", sqlite=is_sqlite
        ):
            return
        sql = schema_file.read_text(encoding="utf-8")
        for statement in sql.split(";"):
            lines = [
                line.strip()
                for line in statement.splitlines()
                if line.strip() and not line.strip().startswith("--")
            ]
            if not lines:
                continue
            conn.execute(text("\n".join(lines)))


def ensure_trainer_contact_lead_columns(engine: Engine) -> None:
    """Status + admin note for /lien-he consultation leads."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "trainer_contact_requests", sqlite=is_sqlite):
            return
        if not _has_column(conn, "trainer_contact_requests", "status", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(
                    text(
                        "ALTER TABLE trainer_contact_requests "
                        "ADD COLUMN status TEXT NOT NULL DEFAULT 'new'"
                    )
                )
            else:
                conn.execute(
                    text(
                        "ALTER TABLE trainer_contact_requests "
                        "ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'new'"
                    )
                )
        if not _has_column(conn, "trainer_contact_requests", "admin_note", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(
                    text("ALTER TABLE trainer_contact_requests ADD COLUMN admin_note TEXT")
                )
            else:
                conn.execute(
                    text(
                        "ALTER TABLE trainer_contact_requests "
                        "ADD COLUMN IF NOT EXISTS admin_note TEXT"
                    )
                )
        if not _has_column(conn, "trainer_contact_requests", "goal", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(text("ALTER TABLE trainer_contact_requests ADD COLUMN goal TEXT"))
            else:
                conn.execute(
                    text("ALTER TABLE trainer_contact_requests ADD COLUMN IF NOT EXISTS goal TEXT")
                )
        _backfill_trainer_contact_goals(conn)
        for column in ("email", "age"):
            if _has_column(conn, "trainer_contact_requests", column, sqlite=is_sqlite):
                conn.execute(text(f"ALTER TABLE trainer_contact_requests DROP COLUMN {column}"))


def _backfill_trainer_contact_goals(conn) -> None:
    """Move old 'Mục tiêu:' lines into goal and drop unused location lines."""
    rows = conn.execute(text("SELECT id, message, goal FROM trainer_contact_requests")).mappings()
    for row in rows:
        message = row["message"] or ""
        goal = row["goal"]
        kept: list[str] = []
        changed = False
        for line in message.splitlines():
            stripped = line.strip()
            if stripped.startswith("Mục tiêu:"):
                changed = True
                if not goal:
                    label = stripped.split(":", 1)[1].strip().lower()
                    if label.startswith("giảm cân"):
                        goal = "lose_fat"
                    elif label.startswith("tăng cân"):
                        goal = "gain"
                continue
            if stripped.startswith("Nơi tập:"):
                changed = True
                continue
            kept.append(line)
        new_message = "\n".join(kept).strip() or None
        old_message = message.strip() or None
        if not changed and new_message == old_message and goal == row["goal"]:
            continue
        conn.execute(
            text(
                "UPDATE trainer_contact_requests SET goal = :goal, message = :message WHERE id = :id"
            ),
            {"id": row["id"], "goal": goal, "message": new_message},
        )


def ensure_feedback_plan_url_column(engine: Engine) -> None:
    """Add plan_url on existing feedback_suggestions rows."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "feedback_suggestions", sqlite=is_sqlite):
            return
        if _has_column(conn, "feedback_suggestions", "plan_url", sqlite=is_sqlite):
            return
        if is_sqlite:
            conn.execute(text("ALTER TABLE feedback_suggestions ADD COLUMN plan_url TEXT"))
        else:
            conn.execute(
                text("ALTER TABLE feedback_suggestions ADD COLUMN IF NOT EXISTS plan_url TEXT")
            )


def ensure_feedback_user_id_nullable(engine: Engine) -> None:
    """Allow guest feedback rows (user_id may be null)."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "feedback_suggestions", sqlite=is_sqlite):
            return
        if is_sqlite:
            cols = conn.execute(text("PRAGMA table_info(feedback_suggestions)")).fetchall()
            user_col = next((row for row in cols if row[1] == "user_id"), None)
            if user_col is None or int(user_col[3] or 0) == 0:
                return
            conn.execute(
                text(
                    "CREATE TABLE feedback_suggestions__nullable ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "user_id TEXT REFERENCES users(id) ON DELETE CASCADE, "
                    "category TEXT NOT NULL, "
                    "title TEXT NOT NULL, "
                    "content TEXT NOT NULL, "
                    "plan_url TEXT, "
                    "created_at TEXT NOT NULL DEFAULT (datetime('now'))"
                    ")"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO feedback_suggestions__nullable "
                    "(id, user_id, category, title, content, plan_url, created_at) "
                    "SELECT id, user_id, category, title, content, plan_url, created_at "
                    "FROM feedback_suggestions"
                )
            )
            conn.execute(text("DROP TABLE feedback_suggestions"))
            conn.execute(
                text("ALTER TABLE feedback_suggestions__nullable RENAME TO feedback_suggestions")
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_feedback_suggestions_user "
                    "ON feedback_suggestions(user_id, created_at DESC)"
                )
            )
            return
        row = conn.execute(
            text(
                "SELECT is_nullable FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'feedback_suggestions' "
                "AND column_name = 'user_id'"
            )
        ).scalar()
        if row == "NO":
            conn.execute(text("ALTER TABLE feedback_suggestions ALTER COLUMN user_id DROP NOT NULL"))


def ensure_plan_macros_and_meal_templates(engine: Engine) -> None:
    """Add plan macro targets + meal template note columns."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        plan_cols = (
            ("target_protein_g", "REAL", "REAL"),
            ("target_carbs_g", "REAL", "REAL"),
            ("target_fat_g", "REAL", "REAL"),
        )
        for col, sqlite_type, pg_type in plan_cols:
            if _has_column(conn, "user_daily_plans", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE user_daily_plans ADD COLUMN {col} {sqlite_type}"))
            else:
                conn.execute(
                    text(f"ALTER TABLE user_daily_plans ADD COLUMN IF NOT EXISTS {col} {pg_type}")
                )

        if _table_exists(conn, "meal_plans", sqlite=is_sqlite) and not _has_column(
            conn, "meal_plans", "meal_notes_json", sqlite=is_sqlite
        ):
            if is_sqlite:
                conn.execute(
                    text("ALTER TABLE meal_plans ADD COLUMN meal_notes_json TEXT NOT NULL DEFAULT '{}'")
                )
            else:
                conn.execute(
                    text(
                        "ALTER TABLE meal_plans "
                        "ADD COLUMN IF NOT EXISTS meal_notes_json JSONB NOT NULL DEFAULT '{}'"
                    )
                )

        if _table_exists(conn, "meal_plan_items", sqlite=is_sqlite) and not _has_column(
            conn, "meal_plan_items", "notes_vi", sqlite=is_sqlite
        ):
            if is_sqlite:
                conn.execute(text("ALTER TABLE meal_plan_items ADD COLUMN notes_vi TEXT"))
            else:
                conn.execute(
                    text("ALTER TABLE meal_plan_items ADD COLUMN IF NOT EXISTS notes_vi TEXT")
                )


def ensure_phase3_polish(engine: Engine) -> None:
    """Custom foods (owner_user_id)."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _has_column(conn, "foods", "owner_user_id", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(text("ALTER TABLE foods ADD COLUMN owner_user_id TEXT"))
            else:
                conn.execute(
                    text(
                        "ALTER TABLE foods ADD COLUMN IF NOT EXISTS owner_user_id "
                        "UUID REFERENCES users(id) ON DELETE CASCADE"
                    )
                )
            conn.execute(
                text("CREATE INDEX IF NOT EXISTS idx_foods_owner_user ON foods(owner_user_id)")
            )


def ensure_plan_ai_generation(engine: Engine) -> None:
    """Add user_daily_plans.ai_generation_id so AI plans can be restored to their original output."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _has_column(conn, "user_daily_plans", "ai_generation_id", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(
                    text("ALTER TABLE user_daily_plans ADD COLUMN ai_generation_id INTEGER")
                )
            else:
                conn.execute(
                    text(
                        "ALTER TABLE user_daily_plans "
                        "ADD COLUMN IF NOT EXISTS ai_generation_id INTEGER"
                    )
                )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_user_daily_plans_ai_generation "
                "ON user_daily_plans(ai_generation_id)"
            )
        )


def ensure_ai_prompt_meta(engine: Engine) -> None:
    """Retired: prompt_version / system_prompt_hash were unused and are dropped in 038."""
    return


def ensure_drop_food_fiber(engine: Engine) -> None:
    """Remove fiber_g / fiber_100g; carbs are total carbohydrate."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "foods", sqlite=is_sqlite):
            return
        for col in ("fiber_g", "fiber_100g"):
            if not _has_column(conn, "foods", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE foods DROP COLUMN {col}"))
            else:
                conn.execute(text(f"ALTER TABLE foods DROP COLUMN IF EXISTS {col}"))


def ensure_drop_unused_food_cols(engine: Engine) -> None:
    """Drop food columns and the alias table that meal generation does not read."""
    is_sqlite = engine.dialect.name == "sqlite"
    cols = (
        "name_en",
        "sugar_g",
        "sodium_mg",
        "sugar_100g",
        "sodium_100mg",
        "density_g_per_ml",
        "description_vi",
    )
    with engine.begin() as conn:
        if _table_exists(conn, "food_aliases", sqlite=is_sqlite):
            conn.execute(text("DROP TABLE IF EXISTS food_aliases"))
        if not _table_exists(conn, "foods", sqlite=is_sqlite):
            return
        for col in cols:
            if not _has_column(conn, "foods", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE foods DROP COLUMN {col}"))
            else:
                conn.execute(text(f"ALTER TABLE foods DROP COLUMN IF EXISTS {col}"))


def ensure_drop_unused_catalog_cols(engine: Engine) -> None:
    """Drop catalog columns the public UI and plan generator do not read."""
    is_sqlite = engine.dialect.name == "sqlite"
    drops = (
        ("equipment", "name_en"),
        ("equipment", "image_url"),
        ("muscle_groups", "name_en"),
        ("knowledge_articles", "seo_title"),
        ("knowledge_articles", "level"),
    )
    with engine.begin() as conn:
        for table, col in drops:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {col}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {col}"))


def ensure_drop_unused_empty_cols(engine: Engine) -> None:
    """Drop columns that are empty and unused by the API and the UI."""
    is_sqlite = engine.dialect.name == "sqlite"
    drops = (
        ("oauth_accounts", "provider"),
        ("oauth_accounts", "provider_user_id"),
        ("oauth_accounts", "email"),
        ("exports", "export_type"),
    )
    with engine.begin() as conn:
        for table, col in drops:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {col}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {col}"))


def ensure_food_catalog_v2(engine: Engine) -> None:
    """Food kind / per-100g columns + food_portions table."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        food_cols_sqlite = (
            ("food_kind", "TEXT NOT NULL DEFAULT 'ingredient'"),
            ("prep_state", "TEXT"),
            ("status", "TEXT NOT NULL DEFAULT 'active'"),
            ("kcal_100g", "REAL"),
            ("protein_100g", "REAL"),
            ("carbs_100g", "REAL"),
            ("fat_100g", "REAL"),
            ("source_ref", "TEXT"),
            ("confidence", "TEXT NOT NULL DEFAULT 'estimated'"),
        )
        food_cols_pg = (
            ("food_kind", "VARCHAR(20) NOT NULL DEFAULT 'ingredient'"),
            ("prep_state", "VARCHAR(10)"),
            ("status", "VARCHAR(12) NOT NULL DEFAULT 'active'"),
            ("kcal_100g", "DECIMAL(7,2)"),
            ("protein_100g", "DECIMAL(6,2)"),
            ("carbs_100g", "DECIMAL(6,2)"),
            ("fat_100g", "DECIMAL(6,2)"),
            ("source_ref", "VARCHAR(120)"),
            ("confidence", "VARCHAR(10) NOT NULL DEFAULT 'estimated'"),
        )
        for col, typ in food_cols_sqlite if is_sqlite else food_cols_pg:
            if _has_column(conn, "foods", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE foods ADD COLUMN {col} {typ}"))
            else:
                conn.execute(text(f"ALTER TABLE foods ADD COLUMN IF NOT EXISTS {col} {typ}"))

        if is_sqlite:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS food_portions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        food_id INTEGER NOT NULL REFERENCES foods(id) ON DELETE CASCADE,
                        label_vi TEXT NOT NULL,
                        grams REAL NOT NULL,
                        is_default INTEGER NOT NULL DEFAULT 0,
                        sort_order INTEGER NOT NULL DEFAULT 0,
                        UNIQUE (food_id, label_vi)
                    )
                    """
                )
            )
        else:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS food_portions (
                        id SERIAL PRIMARY KEY,
                        food_id INT NOT NULL REFERENCES foods(id) ON DELETE CASCADE,
                        label_vi VARCHAR(60) NOT NULL,
                        grams DECIMAL(7,2) NOT NULL,
                        is_default BOOLEAN NOT NULL DEFAULT FALSE,
                        sort_order INT NOT NULL DEFAULT 0,
                        UNIQUE (food_id, label_vi)
                    )
                    """
                )
            )
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_food_portions_food ON food_portions(food_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_foods_kind ON foods(food_kind)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_foods_status ON foods(status)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_foods_prep_state ON foods(prep_state)"))


CATALOG_V2_CATEGORY_MAP = {
    "trai-cay-rau-cu": "rau-cu-qua",
    "thit-hai-san": "thit-gia-cam-noi-tang",
    "trung-sua": "trung-whey",
    "hat-dau": "ngu-coc-hat",
    "mon-phu-an-vat": "ngu-coc-hat",
}
SEAFOOD_PREFIXES = (
    "ca-",
    "tom-",
    "cua-",
    "ghe-",
    "muc-",
    "bach-",
    "so-",
    "ngao-",
    "hau",
    "oc-",
)


def _catalog_v2_category_slug(item: dict) -> str:
    raw = str(item.get("category_slug") or "")
    mapped = CATALOG_V2_CATEGORY_MAP.get(raw, raw or "rau-cu-qua")
    slug = str(item.get("slug") or "")
    if slug in ("dau-oliu", "dau-an", "dau-me"):
        return "gia-vi-mam-dau"
    if raw == "thit-hai-san" and slug.startswith(SEAFOOD_PREFIXES):
        return "ca-thuy-hai-san"
    return mapped or "rau-cu-qua"


def ensure_foods_catalog_v2_rows(engine: Engine) -> None:
    """Upsert ingredient rows from seeds/foods_catalog_v2.json so recipes can hydrate photos."""
    import json
    from datetime import UTC, datetime

    from sqlalchemy.orm import Session

    from app.models.entities import Food, FoodCategory, FoodPortion

    seed_path = PROJECT_ROOT / "seeds" / "foods_catalog_v2.json"
    if not seed_path.is_file():
        return
    foods = json.loads(seed_path.read_text(encoding="utf-8"))
    if not isinstance(foods, list) or not foods:
        return
    images_path = PROJECT_ROOT / "seeds" / "food_images.json"
    image_map = {}
    if images_path.is_file():
        raw_map = json.loads(images_path.read_text(encoding="utf-8"))
        if isinstance(raw_map, dict):
            image_map = raw_map

    media_root = PROJECT_ROOT / "uploads" / "media"
    now = datetime.now(UTC)
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.connect() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return
        if not _table_exists(conn, "food_categories", sqlite=is_sqlite):
            return
    with Session(engine) as db:
        wanted = {
            "rau-cu-qua": ("Rau - Củ - Quả", 1),
            "thit-gia-cam-noi-tang": ("Thịt", 2),
            "ca-thuy-hai-san": ("Cá & Thủy hải sản", 3),
            "trung-whey": ("Trứng & Whey", 4),
            "ngu-coc-hat": ("Ngũ cốc - Hạt", 5),
            "gia-vi-mam-dau": ("Gia vị - Mắm - Dầu", 6),
        }
        cat_ids: dict[str, int] = {}
        for slug, (name, order) in wanted.items():
            cat = db.query(FoodCategory).filter(FoodCategory.slug == slug).first()
            if cat is None:
                cat = FoodCategory(slug=slug, name_vi=name, sort_order=order)
                db.add(cat)
                db.flush()
            cat_ids[slug] = cat.id

        for item in foods:
            if not isinstance(item, dict):
                continue
            if str(item.get("food_kind") or "ingredient") != "ingredient":
                continue
            slug = str(item.get("slug") or "").strip()
            if not slug:
                continue
            cat_slug = _catalog_v2_category_slug(item)
            if _should_skip_purged_food_seed(
                slug=slug,
                name_vi=str(item.get("name_vi") or ""),
                category_slug=cat_slug,
            ):
                continue
            serving_grams = float(item.get("serving_grams") or 100)
            kcal_100 = float(item.get("kcal_100g") or 0)
            protein_100 = float(item.get("protein_100g") or 0)
            carbs_100 = float(item.get("carbs_100g") or 0)
            fat_100 = float(item.get("fat_100g") or 0)
            scale = serving_grams / 100.0
            cover = None
            for candidate in (
                (item.get("image_url") or "").strip().replace("\\", "/").lstrip("/"),
                str(image_map.get(slug) or "").replace("\\", "/").lstrip("/"),
                f"foods/{slug}.jpg",
            ):
                if candidate and (media_root / candidate).is_file():
                    cover = candidate
                    break
            fields = {
                "name_vi": str(item.get("name_vi") or slug),
                "category_id": cat_ids.get(cat_slug),
                "serving_size": str(item.get("serving_size") or "100g"),
                "serving_grams": serving_grams,
                "calories": round(kcal_100 * scale, 2),
                "protein_g": round(protein_100 * scale, 2),
                "carbs_g": round(carbs_100 * scale, 2),
                "fat_g": round(fat_100 * scale, 2),
                "is_common": bool(item.get("is_common", True)),
                "tags": item.get("tags") or [],
                "food_kind": "ingredient",
                "prep_state": item.get("prep_state") or "raw",
                "status": "active",
                "kcal_100g": kcal_100,
                "protein_100g": protein_100,
                "carbs_100g": carbs_100,
                "fat_100g": fat_100,
                "source_ref": item.get("source_ref") or "usda-vn-table",
                "confidence": str(item.get("confidence") or "reference"),
                "macro_roles": item.get("macro_roles") or [],
                "meal_slots": item.get("meal_slots") or ["lunch", "dinner"],
                "ai_eligible": bool(item.get("ai_eligible", True)),
                "ai_priority": int(item.get("ai_priority") or 0),
                "is_complete_meal": False,
                "default_for_ai": bool(item.get("default_for_ai", False)),
            }
            if cover:
                fields["image_url"] = cover
            row = db.query(Food).filter(Food.slug == slug).first()
            if row is None:
                db.add(Food(slug=slug, created_at=now, **fields))
                db.flush()
                row = db.query(Food).filter(Food.slug == slug).first()
            else:
                for key, value in fields.items():
                    setattr(row, key, value)
            if row is None:
                continue
            db.query(FoodPortion).filter(FoodPortion.food_id == row.id).delete()
            for i, portion in enumerate(item.get("portions") or [{"label_vi": "100g", "grams": 100, "is_default": True, "sort_order": 0}]):
                db.add(
                    FoodPortion(
                        food_id=row.id,
                        label_vi=str(portion["label_vi"]),
                        grams=float(portion["grams"]),
                        is_default=bool(portion.get("is_default")),
                        sort_order=int(portion.get("sort_order") or i),
                    )
                )
        db.commit()


def _schema_statements(schema_file: Path) -> list[str]:
    sql = schema_file.read_text(encoding="utf-8")
    statements: list[str] = []
    for statement in sql.split(";"):
        lines = [
            line.strip()
            for line in statement.splitlines()
            if line.strip() and not line.strip().startswith("--")
        ]
        if lines:
            statements.append("\n".join(lines))
    return statements


def ensure_drop_dead_schema(engine: Engine) -> None:
    """Drop unused tables/columns (038). Safe to re-run."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "038_drop_dead.sql"
    leftover_columns = (
        ("payment_transactions", "subscription_id"),
        ("ai_generations", "tokens_used"),
        ("ai_generations", "cost_usd"),
        ("ai_generations", "is_paid"),
        ("ai_generations", "prompt_version"),
        ("ai_generations", "system_prompt_hash"),
        ("foods", "vitamins_json"),
        ("foods", "alcohol_100g"),
        ("foods", "yield_factor"),
        ("equipment", "image_source"),
        ("equipment", "image_attribution"),
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            for statement in _schema_statements(schema_file):
                match = re.search(
                    r"\b(?:ALTER|DROP)\s+TABLE\s+(?:IF\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_]*)",
                    statement,
                    re.IGNORECASE,
                )
                if match and not _table_exists(conn, match.group(1), sqlite=is_sqlite):
                    continue
                conn.execute(text(statement))
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))


def ensure_drop_assigned_plans_and_profile_cols(engine: Engine) -> None:
    """Drop trainer_assigned_plans + unused user_profiles columns (040). Safe to re-run."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "040_drop_assigned_plans_and_profile_cols.sql"
    leftover_columns = (
        ("user_profiles", "birth_year"),
        ("user_profiles", "activity_level"),
        ("user_profiles", "target_weight_kg"),
        ("user_profiles", "training_location"),
        ("user_profiles", "available_equipment"),
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        if _table_exists(conn, "trainer_assigned_plans", sqlite=is_sqlite):
            conn.execute(text("DROP TABLE trainer_assigned_plans"))
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))


def ensure_drop_unused_trainer_tables(engine: Engine) -> None:
    """Drop unused HLV tables including row data (041). Safe to re-run."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "041_drop_unused_trainer_tables.sql"
    tables = (
        "trainer_credentials",
        "trainer_clients",
        "trainer_profiles",
        "trainer_assigned_plans",
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        for table in tables:
            if _table_exists(conn, table, sqlite=is_sqlite):
                conn.execute(text(f"DROP TABLE {table}"))


def ensure_drop_dead_gen_columns(engine: Engine) -> None:
    """Drop unused meal/export/exercise leftover columns (045). Safe to re-run."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "045_drop_dead_gen_columns.sql"
    leftover_columns = (
        ("meal_plans", "target_date"),
        ("exports", "template_id"),
        ("exercises", "body_part"),
        ("exercises", "equipment"),
        ("exercises", "is_beginner_friendly"),
        ("exercises", "media_id"),
        ("exercises", "attribution"),
        ("exercises", "instruction_en"),
        ("exercises", "instruction_steps_en"),
    )
    leftover_indexes = (
        "idx_exercises_body_part",
        "idx_exercises_equipment",
        "idx_exercises_beginner",
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        for index in leftover_indexes:
            conn.execute(text(f"DROP INDEX IF EXISTS {index}"))
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}"))


def ensure_drop_dead_profile_food_cols(engine: Engine) -> None:
    """Drop unused profile/food/meal leftover columns (047). Safe to re-run."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "047_drop_dead_profile_food_cols.sql"
    leftover_columns = (
        ("user_profiles", "tdee"),
        ("user_profiles", "target_calories"),
        ("user_profiles", "target_protein_g"),
        ("user_profiles", "target_carbs_g"),
        ("user_profiles", "target_fat_g"),
        ("user_profiles", "gender"),
        ("user_profiles", "height_cm"),
        ("user_profiles", "weight_kg"),
        ("user_profiles", "goal"),
        ("foods", "merged_into_id"),
        ("foods", "province_id"),
        ("meal_plan_items", "grams"),
        ("meal_plan_items", "portion_id"),
        ("user_daily_plan_meals", "grams"),
        ("user_daily_plan_meals", "portion_id"),
        ("exercises", "target_muscle"),
        ("exercises", "muscle_group"),
    )
    leftover_indexes = ("idx_foods_province_id",)
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        for index in leftover_indexes:
            conn.execute(text(f"DROP INDEX IF EXISTS {index}"))
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}"))


def ensure_drop_dead_site_story_cols(engine: Engine) -> None:
    """Drop unused two-slot success story columns (048). Safe to re-run."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "048_drop_dead_site_story_cols.sql"
    leftover_columns = (
        ("site_page_media", "success_1_image_url"),
        ("site_page_media", "success_1_name"),
        ("site_page_media", "success_1_result"),
        ("site_page_media", "success_1_quote"),
        ("site_page_media", "success_2_image_url"),
        ("site_page_media", "success_2_name"),
        ("site_page_media", "success_2_result"),
        ("site_page_media", "success_2_quote"),
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}"))


def ensure_drop_dead_unused_cols(engine: Engine) -> None:
    """Drop unused leftover columns/tables (049). Safe to re-run."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "049_drop_dead_unused_cols.sql"
    leftover_columns = (
        ("foods", "is_verified"),
        ("shop_orders", "district_code"),
        ("pushup_challenge_sessions", "ip"),
    )
    leftover_tables = ("user_checkins", "user_streaks")
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        for table in leftover_tables:
            if _table_exists(conn, table, sqlite=is_sqlite):
                conn.execute(text(f"DROP TABLE IF EXISTS {table}"))
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}"))


def ensure_drop_dead_write_only_cols(engine: Engine) -> None:
    """Drop write-only columns (050). Safe to re-run."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "050_drop_dead_write_only_cols.sql"
    leftover_columns = (
        ("payment_transactions", "currency"),
        ("payment_transactions", "description"),
        ("payment_transactions", "payment_provider"),
        ("payment_entitlements", "purpose"),
        ("pushup_challenge_sessions", "reps"),
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            for statement in _schema_statements(schema_file):
                match = re.search(
                    r"\b(?:ALTER|DROP)\s+TABLE\s+(?:IF\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_]*)",
                    statement,
                    re.IGNORECASE,
                )
                if match and not _table_exists(conn, match.group(1), sqlite=is_sqlite):
                    continue
                conn.execute(text(statement))
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}"))


def ensure_drop_dead_payment_and_product_costs(engine: Engine) -> None:
    """Drop unused challenge-payment tables and product-level cost columns (054)."""
    is_sqlite = engine.dialect.name == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "054_drop_dead_payment_and_product_costs.sql"
    leftover_columns = (
        ("shop_products", "cost_vnd"),
        ("shop_products", "marketing_vnd"),
    )
    leftover_tables = (
        "payment_entitlements",
        "payment_transactions",
        "shop_finance_settings",
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        for table in leftover_tables:
            if _table_exists(conn, table, sqlite=is_sqlite):
                conn.execute(text(f"DROP TABLE IF EXISTS {table}"))
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}"))


def ensure_drop_knowledge_published_at(engine: Engine) -> None:
    """Drop knowledge_articles.published_at (059). Visibility uses is_published."""
    is_sqlite = engine.dialect.name == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "059_drop_knowledge_published_at.sql"
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        if not _table_exists(conn, "knowledge_articles", sqlite=is_sqlite):
            return
        if not _has_column(conn, "knowledge_articles", "published_at", sqlite=is_sqlite):
            return
        if is_sqlite:
            conn.execute(text("ALTER TABLE knowledge_articles DROP COLUMN published_at"))
        else:
            conn.execute(text("ALTER TABLE knowledge_articles DROP COLUMN IF EXISTS published_at"))


def ensure_drop_dead_meal_plan_source(engine: Engine) -> None:
    """Drop meal_plans.source (058). Templates always stored one value and never read it."""
    is_sqlite = engine.dialect.name == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "058_drop_meal_plan_source.sql"
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        if not _table_exists(conn, "meal_plans", sqlite=is_sqlite):
            return
        if not _has_column(conn, "meal_plans", "source", sqlite=is_sqlite):
            return
        if is_sqlite:
            conn.execute(text("ALTER TABLE meal_plans DROP COLUMN source"))
        else:
            conn.execute(text("ALTER TABLE meal_plans DROP COLUMN IF EXISTS source"))


def ensure_drop_dead_export_generation_cols(engine: Engine) -> None:
    """Drop unread export and generation columns (057). Safe to re-run."""
    is_sqlite = engine.dialect.name == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "057_drop_dead_export_generation_cols.sql"
    leftover_columns = (
        ("exports", "source_id"),
        ("exports", "format"),
        ("exports", "file_url"),
        ("ai_generations", "generation_type"),
        ("ai_generations", "input_params"),
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
            else:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}"))


def ensure_plan_guest_ttl(engine: Engine) -> None:
    """Guest expiry flag: challenge_100_days on user_daily_plans."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if _has_column(conn, "user_daily_plans", "challenge_100_days", sqlite=is_sqlite):
            return
        if is_sqlite:
            conn.execute(
                text(
                    "ALTER TABLE user_daily_plans "
                    "ADD COLUMN challenge_100_days INTEGER NOT NULL DEFAULT 0"
                )
            )
        else:
            conn.execute(
                text(
                    "ALTER TABLE user_daily_plans "
                    "ADD COLUMN IF NOT EXISTS challenge_100_days BOOLEAN NOT NULL DEFAULT false"
                )
            )


def ensure_plan_insights_json(engine: Engine) -> None:
    """Add user_daily_plans.insights_json for AI plan knowledge toggle."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if _has_column(conn, "user_daily_plans", "insights_json", sqlite=is_sqlite):
            return
        if is_sqlite:
            conn.execute(text("ALTER TABLE user_daily_plans ADD COLUMN insights_json TEXT"))
        else:
            conn.execute(
                text(
                    "ALTER TABLE user_daily_plans "
                    "ADD COLUMN IF NOT EXISTS insights_json JSONB"
                )
            )


def ensure_plan_day_nutrition(engine: Engine) -> None:
    """Per-day calorie/macro targets on user_daily_plan_days."""
    is_sqlite = engine.dialect.name == "sqlite"
    cols = (
        ("target_calories", "INTEGER"),
        ("target_protein_g", "REAL"),
        ("target_carbs_g", "REAL"),
        ("target_fat_g", "REAL"),
    )
    with engine.begin() as conn:
        for col, typ in cols:
            if _has_column(conn, "user_daily_plan_days", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE user_daily_plan_days ADD COLUMN {col} {typ}"))
            else:
                pg_typ = "DOUBLE PRECISION" if typ == "REAL" else typ
                conn.execute(
                    text(
                        f"ALTER TABLE user_daily_plan_days "
                        f"ADD COLUMN IF NOT EXISTS {col} {pg_typ}"
                    )
                )


def ensure_food_ai_metadata(engine: Engine) -> None:
    """AI meal-generation metadata on foods (macro_roles, meal_slots, ai_priority)."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if is_sqlite:
            cols = (
                ("macro_roles", "TEXT NOT NULL DEFAULT '[]'"),
                ("meal_slots", "TEXT NOT NULL DEFAULT '[]'"),
                ("ai_eligible", "INTEGER NOT NULL DEFAULT 1"),
                ("ai_priority", "INTEGER NOT NULL DEFAULT 0"),
                ("is_complete_meal", "INTEGER"),
                ("default_for_ai", "INTEGER NOT NULL DEFAULT 0"),
            )
        else:
            cols = (
                ("macro_roles", "JSONB NOT NULL DEFAULT '[]'::jsonb"),
                ("meal_slots", "JSONB NOT NULL DEFAULT '[]'::jsonb"),
                ("ai_eligible", "BOOLEAN NOT NULL DEFAULT TRUE"),
                ("ai_priority", "SMALLINT NOT NULL DEFAULT 0"),
                ("is_complete_meal", "BOOLEAN"),
                ("default_for_ai", "BOOLEAN NOT NULL DEFAULT FALSE"),
            )
        for col, typ in cols:
            if _has_column(conn, "foods", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE foods ADD COLUMN {col} {typ}"))
            else:
                conn.execute(text(f"ALTER TABLE foods ADD COLUMN IF NOT EXISTS {col} {typ}"))
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_foods_ai_eligible_priority "
                "ON foods(ai_eligible, ai_priority DESC)"
            )
        )


def ensure_drop_unused_legacy(engine: Engine) -> None:
    """Drop unused legacy tables and leftover FK columns."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "031_drop_unused_legacy.sql"
    leftover_columns = (
        ("knowledge_articles", "series_id"),
    )
    with engine.begin() as conn:
        if schema_file.is_file():
            _apply_schema_file(conn, schema_file)
        for table, column in leftover_columns:
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, column, sqlite=is_sqlite):
                continue
            conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))


def ensure_exercise_prescription_defaults(engine: Engine) -> None:
    """Create exercise_prescription_defaults and upsert L1–L3 compound/isolation rows."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "021_exercise_prescription_defaults.sql"

    with engine.begin() as conn:
        if not _table_exists(conn, "exercise_prescription_defaults", sqlite=is_sqlite):
            sql = schema_file.read_text(encoding="utf-8")
            for statement in sql.split(";"):
                lines = [
                    line.strip()
                    for line in statement.splitlines()
                    if line.strip() and not line.strip().startswith("--")
                ]
                if not lines:
                    continue
                conn.execute(text("\n".join(lines)))

        from app.services.exercise_prescription_seed import PRESCRIPTION_SEED

        upsert = text(
            """
            INSERT INTO exercise_prescription_defaults (
                experience_level, movement_role, default_sets, default_reps
            ) VALUES (:level, :role, :sets, :reps)
            ON CONFLICT (experience_level, movement_role) DO UPDATE SET
                default_sets = excluded.default_sets,
                default_reps = excluded.default_reps
            """
        )
        for level, role, sets, reps in PRESCRIPTION_SEED:
            conn.execute(
                upsert,
                {"level": level, "role": role, "sets": sets, "reps": reps},
            )


def ensure_session_block_templates(engine: Engine) -> None:
    """Create session_block_templates and upsert L1–L3 session structure rows."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "022_session_block_templates.sql"

    with engine.begin() as conn:
        if not _table_exists(conn, "session_block_templates", sqlite=is_sqlite):
            sql = schema_file.read_text(encoding="utf-8")
            for statement in sql.split(";"):
                lines = [
                    line.strip()
                    for line in statement.splitlines()
                    if line.strip() and not line.strip().startswith("--")
                ]
                if not lines:
                    continue
                conn.execute(text("\n".join(lines)))

        from app.services.session_block_template_seed import SESSION_BLOCK_SEED

        upsert = text(
            """
            INSERT INTO session_block_templates (
                experience_level, sort_order, block_key, label_vi, plan_section,
                movement_role, count_min, count_max,
                duration_min_minutes, duration_max_minutes, is_optional
            ) VALUES (
                :level, :sort_order, :block_key, :label_vi, :plan_section,
                :movement_role, :count_min, :count_max,
                :duration_min, :duration_max, :is_optional
            )
            ON CONFLICT (experience_level, block_key) DO UPDATE SET
                sort_order = excluded.sort_order,
                label_vi = excluded.label_vi,
                plan_section = excluded.plan_section,
                movement_role = excluded.movement_role,
                count_min = excluded.count_min,
                count_max = excluded.count_max,
                duration_min_minutes = excluded.duration_min_minutes,
                duration_max_minutes = excluded.duration_max_minutes,
                is_optional = excluded.is_optional
            """
        )
        for (
            level,
            sort_order,
            block_key,
            label_vi,
            plan_section,
            movement_role,
            count_min,
            count_max,
            duration_min,
            duration_max,
            is_optional,
        ) in SESSION_BLOCK_SEED:
            optional_val = (1 if is_optional else 0) if is_sqlite else bool(is_optional)
            conn.execute(
                upsert,
                {
                    "level": level,
                    "sort_order": sort_order,
                    "block_key": block_key,
                    "label_vi": label_vi,
                    "plan_section": plan_section,
                    "movement_role": movement_role,
                    "count_min": count_min,
                    "count_max": count_max,
                    "duration_min": duration_min,
                    "duration_max": duration_max,
                    "is_optional": optional_val,
                },
            )


def ensure_exercise_movement_role(engine: Engine) -> None:
    """Add exercises.movement_role and backfill nulls via name/type heuristics."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _has_column(conn, "exercises", "movement_role", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(text("ALTER TABLE exercises ADD COLUMN movement_role TEXT"))
            else:
                conn.execute(
                    text(
                        "ALTER TABLE exercises "
                        "ADD COLUMN IF NOT EXISTS movement_role VARCHAR(20)"
                    )
                )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_exercises_movement_role "
                "ON exercises(movement_role)"
            )
        )

        # Only classify when we have the modern catalog columns.
        has_type = _has_column(conn, "exercises", "exercise_type", sqlite=is_sqlite)
        has_name_vi = _has_column(conn, "exercises", "name_vi", sqlite=is_sqlite)
        has_name_en = _has_column(conn, "exercises", "name_en", sqlite=is_sqlite)
        if not has_name_vi and not has_name_en:
            return

        select_cols = ["id"]
        if has_name_vi:
            select_cols.append("name_vi")
        if has_name_en:
            select_cols.append("name_en")
        if has_type:
            select_cols.append("exercise_type")

        rows = conn.execute(
            text(
                f"SELECT {', '.join(select_cols)} FROM exercises "
                "WHERE movement_role IS NULL OR TRIM(COALESCE(movement_role, '')) = ''"
            )
        ).mappings().all()
        if not rows:
            return

        from app.services.exercise_movement_role import infer_movement_role

        for row in rows:
            payload = dict(row)
            role = infer_movement_role(payload)
            conn.execute(
                text("UPDATE exercises SET movement_role = :role WHERE id = :id"),
                {"role": role, "id": row["id"]},
            )


def ensure_exercise_movement_pattern(engine: Engine) -> None:
    """Add exercises.movement_pattern and backfill nulls via name heuristics."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _has_column(conn, "exercises", "movement_pattern", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(text("ALTER TABLE exercises ADD COLUMN movement_pattern TEXT"))
            else:
                conn.execute(
                    text(
                        "ALTER TABLE exercises "
                        "ADD COLUMN IF NOT EXISTS movement_pattern VARCHAR(20)"
                    )
                )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_exercises_movement_pattern "
                "ON exercises(movement_pattern)"
            )
        )

        has_type = _has_column(conn, "exercises", "exercise_type", sqlite=is_sqlite)
        has_name_vi = _has_column(conn, "exercises", "name_vi", sqlite=is_sqlite)
        has_name_en = _has_column(conn, "exercises", "name_en", sqlite=is_sqlite)
        if not has_name_vi and not has_name_en:
            return

        select_cols = ["id"]
        if has_name_vi:
            select_cols.append("name_vi")
        if has_name_en:
            select_cols.append("name_en")
        if has_type:
            select_cols.append("exercise_type")

        rows = conn.execute(
            text(
                f"SELECT {', '.join(select_cols)} FROM exercises "
                "WHERE movement_pattern IS NULL OR TRIM(COALESCE(movement_pattern, '')) = ''"
            )
        ).mappings().all()
        if not rows:
            return

        from app.services.exercise_movement_pattern import infer_movement_pattern

        for row in rows:
            payload = dict(row)
            pattern = infer_movement_pattern(payload)
            conn.execute(
                text("UPDATE exercises SET movement_pattern = :pattern WHERE id = :id"),
                {"pattern": pattern, "id": row["id"]},
            )


def ensure_exercise_secondary_muscles(engine: Engine) -> None:
    """Ensure exercises.secondary_muscles JSON column exists."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if _has_column(conn, "exercises", "secondary_muscles", sqlite=is_sqlite):
            return
        if is_sqlite:
            conn.execute(
                text(
                    "ALTER TABLE exercises "
                    "ADD COLUMN secondary_muscles TEXT NOT NULL DEFAULT '[]'"
                )
            )
        else:
            conn.execute(
                text(
                    "ALTER TABLE exercises "
                    "ADD COLUMN IF NOT EXISTS secondary_muscles "
                    "JSONB NOT NULL DEFAULT '[]'::jsonb"
                )
            )


def ensure_exercise_venue_and_difficulty_v2(engine: Engine) -> None:
    """Add exercises.venue, clamp difficulty to 1–4, default NULL venue to both."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if not _has_column(conn, "exercises", "venue", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(text("ALTER TABLE exercises ADD COLUMN venue TEXT"))
            else:
                conn.execute(
                    text(
                        "ALTER TABLE exercises "
                        "ADD COLUMN IF NOT EXISTS venue VARCHAR(10)"
                    )
                )
        conn.execute(
            text("CREATE INDEX IF NOT EXISTS idx_exercises_venue ON exercises(venue)")
        )

        if _has_column(conn, "exercises", "difficulty", sqlite=is_sqlite):
            conn.execute(text("UPDATE exercises SET difficulty = 4 WHERE difficulty > 4"))
            conn.execute(text("UPDATE exercises SET difficulty = 1 WHERE difficulty < 1"))

        conn.execute(
            text(
                "UPDATE exercises SET venue = 'both' "
                "WHERE venue IS NULL OR TRIM(COALESCE(venue, '')) = ''"
            )
        )
        if _has_column(conn, "exercises", "name_vi", sqlite=is_sqlite):
            name_en_expr = (
                "LOWER(COALESCE(name_en, ''))"
                if _has_column(conn, "exercises", "name_en", sqlite=is_sqlite)
                else "''"
            )
            conn.execute(
                text(
                    "UPDATE exercises SET venue = 'gym' "
                    f"WHERE {name_en_expr} LIKE '%sled%' "
                    "OR LOWER(COALESCE(name_vi, '')) LIKE '%xe trượt%' "
                    "OR LOWER(COALESCE(name_vi, '')) LIKE '%xe truot%'"
                )
            )
            if _has_column(conn, "exercises", "name_en", sqlite=is_sqlite):
                conn.execute(
                    text(
                        "UPDATE exercises SET name_vi = COALESCE("
                        "NULLIF(TRIM(COALESCE(name_en, '')), ''), "
                        "'Bài tập ' || CAST(id AS TEXT)"
                        ") "
                        "WHERE name_vi IS NULL OR TRIM(COALESCE(name_vi, '')) = '' "
                        "OR LOWER(TRIM(name_vi)) = 'none'"
                    )
                )
            else:
                conn.execute(
                    text(
                        "UPDATE exercises SET name_vi = 'Bài tập ' || CAST(id AS TEXT) "
                        "WHERE name_vi IS NULL OR TRIM(COALESCE(name_vi, '')) = '' "
                        "OR LOWER(TRIM(name_vi)) = 'none'"
                    )
                )


def ensure_cooking_posts(engine: Engine) -> None:
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    with engine.begin() as conn:
        if not _table_exists(conn, "cooking_posts", sqlite=is_sqlite):
            _apply_schema_file(conn, schema_dir / "025_cooking_posts.sql")
        recipe_cols = (
            (
                ("dish_slug", "TEXT"),
                ("servings", "INTEGER NOT NULL DEFAULT 1"),
                ("yield_grams", "REAL"),
                ("ingredients", "TEXT NOT NULL DEFAULT '[]'"),
            )
            if is_sqlite
            else (
                ("dish_slug", "VARCHAR(150)"),
                ("servings", "INT NOT NULL DEFAULT 1"),
                ("yield_grams", "DECIMAL(8,2)"),
                ("ingredients", "JSONB NOT NULL DEFAULT '[]'::jsonb"),
            )
        )
        for col, typ in recipe_cols:
            if _has_column(conn, "cooking_posts", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE cooking_posts ADD COLUMN {col} {typ}"))
            else:
                conn.execute(text(f"ALTER TABLE cooking_posts ADD COLUMN IF NOT EXISTS {col} {typ}"))
        source_cols = (
            ("source_url", "TEXT", "TEXT"),
            ("source_title", "TEXT", "TEXT"),
            ("yield_note", "TEXT", "TEXT"),
        )
        for col, sqlite_type, pg_type in source_cols:
            if _has_column(conn, "cooking_posts", col, sqlite=is_sqlite):
                continue
            typ = sqlite_type if is_sqlite else pg_type
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE cooking_posts ADD COLUMN {col} {typ}"))
            else:
                conn.execute(text(f"ALTER TABLE cooking_posts ADD COLUMN IF NOT EXISTS {col} {typ}"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_cooking_posts_dish_slug ON cooking_posts(dish_slug)"))
    _seed_cooking_posts(engine)


def ensure_cooking_recipe_fixes(engine: Engine) -> None:
    """Keep broth bones out of calories and correct two impossible yields."""
    from sqlalchemy.orm import Session
    from sqlalchemy.orm.attributes import flag_modified

    from app.models.entities import CookingPost, Food
    from app.services.cooking_recipe_fixes import apply_cooking_post_fixes
    from app.services.recipe_nutrition import (
        cooked_profile,
        food_per_100g,
        nutrition_grams,
        scale_line,
        sum_lines,
    )

    def _food_for(slug: str, foods: dict[str, Food]) -> Food | None:
        row = foods.get(slug)
        if row is not None:
            return row
        dest = DEPRECATED_FOOD_MERGES.get(slug)
        return foods.get(dest) if dest else None

    with Session(engine) as db:
        posts = (
            db.query(CookingPost)
            .filter(CookingPost.is_published.is_(True))
            .all()
        )
        changed_slugs: list[str] = []
        for row in posts:
            payload = {
                "slug": row.slug,
                "content_md": row.content_md,
                "ingredients": list(row.ingredients or []),
                "yield_grams": float(row.yield_grams) if row.yield_grams is not None else None,
                "servings": int(row.servings or 1),
            }
            fixed, changes = apply_cooking_post_fixes(payload)
            if not changes:
                continue
            row.ingredients = fixed["ingredients"]
            flag_modified(row, "ingredients")
            if fixed.get("yield_grams") is not None:
                row.yield_grams = float(fixed["yield_grams"])
            changed_slugs.append(row.slug)

        if not changed_slugs:
            return

        needed: set[str] = set()
        changed_rows = [row for row in posts if row.slug in changed_slugs]
        for row in changed_rows:
            for item in row.ingredients or []:
                if isinstance(item, dict) and item.get("food_slug"):
                    slug = str(item["food_slug"])
                    needed.add(slug)
                    dest = DEPRECATED_FOOD_MERGES.get(slug)
                    if dest:
                        needed.add(dest)
            if row.dish_slug:
                needed.add(row.dish_slug)
        foods = {
            food.slug: food
            for food in db.query(Food).filter(Food.slug.in_(needed)).all()
        }
        for row in changed_rows:
            dish = foods.get(row.dish_slug or "")
            if dish is None or dish.source_ref != "recipe-bom":
                continue
            lines = []
            for item in row.ingredients or []:
                if not isinstance(item, dict):
                    continue
                eaten = nutrition_grams(item)
                if not eaten or eaten <= 0:
                    continue
                food = _food_for(str(item.get("food_slug") or ""), foods)
                per100 = food_per_100g(food)
                if per100 is None:
                    continue
                lines.append(scale_line(per100, eaten))
            yield_grams = float(row.yield_grams or 0)
            if not lines or yield_grams <= 0:
                continue
            profile = cooked_profile(sum_lines(lines), int(row.servings or 1), yield_grams)
            serving = profile["serving"]
            per100 = profile["per_100g"]
            old_grams = float(dish.serving_grams or 0)
            new_grams = float(serving["grams"])
            dish.calories = serving["calories"]
            dish.protein_g = serving["protein_g"]
            dish.carbs_g = serving["carbs_g"]
            dish.fat_g = serving["fat_g"]
            dish.serving_grams = new_grams
            dish.kcal_100g = per100["kcal_100g"]
            dish.protein_100g = per100["protein_100g"]
            dish.carbs_100g = per100["carbs_100g"]
            dish.fat_100g = per100["fat_100g"]
            label = dish.serving_size or ""
            if old_grams and abs(old_grams - new_grams) > 0.1 and f"{old_grams:g}" in label:
                dish.serving_size = (
                    label.replace(f"~{old_grams:g}g", f"~{new_grams:g}g")
                    .replace(", chưa tính sốt", "")
                )
        db.commit()


def ensure_knowledge_from_markdown(engine: Engine) -> None:
    """Insert knowledge articles whose slug is not in the database yet.

    Markdown files only seed new slugs. Existing rows keep the title, body,
    and publish flag saved in admin.
    """
    from sqlalchemy.orm import Session

    from app.services.repair_public_content import repair_knowledge

    with Session(engine) as db:
        repair_knowledge(db)
        db.commit()


def ensure_site_page_media(engine: Engine) -> None:
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    extra_cols = (
        "about_hero_image_url",
        "about_founder_image_url",
        "about_trainer_image_url",
        "contact_trainer_image_url",
        "success_stories",
        "success_stories_visible",
        "bo_cong_thuong_url",
        "footer_phone_href",
        "footer_email_href",
        "footer_facebook_href",
        "footer_tiktok_href",
        "page_headers",
        "site_copy",
    )
    with engine.begin() as conn:
        if not _table_exists(conn, "site_page_media", sqlite=is_sqlite):
            _apply_schema_file(conn, schema_dir / "039_site_page_media.sql")
        for col in extra_cols:
            if _has_column(conn, "site_page_media", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE site_page_media ADD COLUMN {col} TEXT"))
            else:
                conn.execute(text(f"ALTER TABLE site_page_media ADD COLUMN IF NOT EXISTS {col} TEXT"))


def ensure_site_legal_documents(engine: Engine) -> None:
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    with engine.begin() as conn:
        if _table_exists(conn, "site_legal_documents", sqlite=is_sqlite):
            return
        if is_sqlite:
            conn.execute(
                text(
                    "CREATE TABLE IF NOT EXISTS site_legal_documents ("
                    "slug TEXT PRIMARY KEY, body TEXT NOT NULL, updated_at TIMESTAMP NOT NULL)"
                )
            )
            return
        _apply_schema_file(conn, PROJECT_ROOT / "schema" / "postgresql" / "056_site_legal_documents.sql")


def ensure_site_faqs(engine: Engine) -> None:
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    created = False
    with engine.begin() as conn:
        if not _table_exists(conn, "site_faqs", sqlite=is_sqlite):
            created = True
            if is_sqlite:
                conn.execute(
                    text(
                        "CREATE TABLE IF NOT EXISTS site_faqs ("
                        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                        "question TEXT NOT NULL, "
                        "answer TEXT NOT NULL, "
                        "href TEXT, "
                        "show_in_chat INTEGER NOT NULL DEFAULT 0, "
                        "action TEXT, "
                        "sort_order INTEGER NOT NULL DEFAULT 0, "
                        "updated_at TIMESTAMP NOT NULL)"
                    )
                )
            else:
                _apply_schema_file(conn, PROJECT_ROOT / "schema" / "postgresql" / "057_site_faqs.sql")
    if not created:
        return
    from sqlalchemy.orm import Session

    from app.services.site_faq import seed_site_faqs

    with Session(engine) as db:
        seed_site_faqs(db)


def ensure_shop_tables(engine: Engine) -> None:
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    with engine.begin() as conn:
        if _table_exists(conn, "shop_products", sqlite=is_sqlite) and _table_exists(
            conn, "shop_orders", sqlite=is_sqlite
        ):
            return
        _apply_schema_file(conn, schema_dir / "026_shop.sql")


SHOP_DEFAULT_YOUTUBE_URL = "https://www.youtube.com/watch?v=EngW7tLk6R8"
SHOP_DEFAULT_GALLERY_COUNT = 5


def ensure_shop_product_detail_columns(engine: Engine) -> None:
    """Product detail copy + extra photos + usage YouTube. Seed usage/video when empty."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "shop_products", sqlite=is_sqlite):
            return
        for col in ("usage_vi", "gallery_json", "youtube_url"):
            if _has_column(conn, "shop_products", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE shop_products ADD COLUMN {col} TEXT"))
            else:
                conn.execute(text(f"ALTER TABLE shop_products ADD COLUMN IF NOT EXISTS {col} TEXT"))
        has_usage = _has_column(conn, "shop_products", "usage_vi", sqlite=is_sqlite)
        for kit in SHOP_THREE_KITS:
            conn.execute(
                text(
                    """
                    UPDATE shop_products
                    SET description_vi = :description_vi
                    WHERE slug = :slug
                    """
                ),
                {"slug": kit["slug"], "description_vi": kit["description_vi"]},
            )
            if has_usage and kit.get("usage_vi"):
                conn.execute(
                    text(
                        """
                        UPDATE shop_products
                        SET usage_vi = :usage_vi
                        WHERE slug = :slug
                        """
                    ),
                    {"slug": kit["slug"], "usage_vi": kit["usage_vi"]},
                )
        if _has_column(conn, "shop_products", "youtube_url", sqlite=is_sqlite):
            conn.execute(
                text(
                    """
                    UPDATE shop_products
                    SET youtube_url = :youtube_url
                    WHERE youtube_url IS NULL OR youtube_url = ''
                    """
                ),
                {"youtube_url": SHOP_DEFAULT_YOUTUBE_URL},
            )
        if _has_column(conn, "shop_products", "gallery_json", sqlite=is_sqlite):
            rows = conn.execute(
                text("SELECT id, image_url, gallery_json FROM shop_products")
            ).fetchall()
            for row in rows:
                image = str(row.image_url or "").strip()
                if not image or not _shop_gallery_blank(row.gallery_json):
                    continue
                conn.execute(
                    text(
                        """
                        UPDATE shop_products
                        SET gallery_json = :gallery_json
                        WHERE id = :id
                        """
                    ),
                    {
                        "id": row.id,
                        "gallery_json": json.dumps(
                            [image] * SHOP_DEFAULT_GALLERY_COUNT,
                            ensure_ascii=False,
                        ),
                    },
                )


def _shop_gallery_blank(raw: object) -> bool:
    if raw is None:
        return True
    text_value = str(raw).strip()
    if text_value in ("", "[]", "null"):
        return True
    try:
        data = json.loads(text_value)
    except json.JSONDecodeError:
        return False
    if not isinstance(data, list):
        return False
    return not any(str(item or "").strip() for item in data)


def ensure_shop_product_cost_columns(engine: Engine) -> None:
    """Retired: product cost columns are dropped in 054."""
    return


def ensure_shop_month_costs(engine: Engine) -> None:
    """Retired: month cost tables are dropped. The stats screen does not read them."""
    return


def ensure_shop_finance_settings(engine: Engine) -> None:
    """Retired: shop_finance_settings is dropped in 054."""
    return


def ensure_shop_checkout(engine: Engine) -> None:
    """Guest checkout fields: shipping, payment, public_code; nullable user_id."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"

    cols = [
        ("public_code", "TEXT", "VARCHAR(32)"),
        ("recipient_name", "TEXT", "VARCHAR(120)"),
        ("phone", "TEXT", "VARCHAR(20)"),
        ("province_code", "TEXT", "VARCHAR(20)"),
        ("province_name", "TEXT", "VARCHAR(120)"),
        ("district_name", "TEXT", "VARCHAR(120)"),
        ("ward_code", "TEXT", "VARCHAR(20)"),
        ("ward_name", "TEXT", "VARCHAR(120)"),
        ("address_line", "TEXT", "TEXT"),
        ("payment_method", "TEXT", "VARCHAR(30)"),
        ("payment_status", "TEXT", "VARCHAR(30)"),
        ("sepay_transaction_id", "TEXT", "VARCHAR(64)"),
        ("shipping_fee_vnd", "INTEGER NOT NULL DEFAULT 0", "INT NOT NULL DEFAULT 0"),
        ("discount_percent", "INTEGER NOT NULL DEFAULT 0", "NUMERIC(4,1) NOT NULL DEFAULT 0"),
        ("discount_vnd", "INTEGER NOT NULL DEFAULT 0", "INT NOT NULL DEFAULT 0"),
    ]

    with engine.begin() as conn:
        if not _table_exists(conn, "shop_orders", sqlite=is_sqlite):
            return

        for col, sqlite_type, pg_type in cols:
            if _has_column(conn, "shop_orders", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE shop_orders ADD COLUMN {col} {sqlite_type}"))
            else:
                conn.execute(
                    text(f"ALTER TABLE shop_orders ADD COLUMN IF NOT EXISTS {col} {pg_type}")
                )

        if not is_sqlite and _has_column(conn, "shop_orders", "discount_percent", sqlite=False):
            data_type = conn.execute(
                text(
                    """
                    SELECT data_type FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'shop_orders'
                      AND column_name = 'discount_percent'
                    """
                )
            ).scalar()
            if str(data_type or "").lower() not in {"numeric", "decimal"}:
                conn.execute(
                    text(
                        "ALTER TABLE shop_orders ALTER COLUMN discount_percent "
                        "TYPE NUMERIC(4,1) USING discount_percent::numeric(4,1)"
                    )
                )

        if not is_sqlite:
            # Allow guest orders (nullable user_id).
            null_ok = conn.execute(
                text(
                    """
                    SELECT is_nullable FROM information_schema.columns
                    WHERE table_name = 'shop_orders' AND column_name = 'user_id'
                    """
                )
            ).scalar()
            if null_ok == "NO":
                conn.execute(text("ALTER TABLE shop_orders ALTER COLUMN user_id DROP NOT NULL"))

        conn.execute(
            text("UPDATE shop_orders SET order_status = 'awaiting_confirm' WHERE order_status = 'placed'")
        )
        conn.execute(
            text(
                """
                UPDATE shop_orders
                SET payment_method = COALESCE(payment_method, 'cod'),
                    payment_status = COALESCE(payment_status, 'cod')
                WHERE payment_method IS NULL OR payment_status IS NULL
                """
            )
        )

        if is_sqlite:
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_shop_orders_phone_code "
                    "ON shop_orders (phone, public_code)"
                )
            )
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_shop_orders_public_code "
                    "ON shop_orders (public_code)"
                )
            )
        else:
            conn.execute(
                text(
                    """
                    CREATE UNIQUE INDEX IF NOT EXISTS uq_shop_orders_public_code
                    ON shop_orders (public_code)
                    WHERE public_code IS NOT NULL
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE INDEX IF NOT EXISTS idx_shop_orders_phone_code
                    ON shop_orders (phone, public_code)
                    """
                )
            )

        if _has_column(conn, "shop_orders", "sepay_transaction_id", sqlite=is_sqlite):
            if is_sqlite:
                conn.execute(
                    text(
                        "CREATE UNIQUE INDEX IF NOT EXISTS uq_shop_orders_sepay_transaction_id "
                        "ON shop_orders (sepay_transaction_id) "
                        "WHERE sepay_transaction_id IS NOT NULL"
                    )
                )
            else:
                conn.execute(
                    text(
                        """
                        CREATE UNIQUE INDEX IF NOT EXISTS uq_shop_orders_sepay_transaction_id
                        ON shop_orders (sepay_transaction_id)
                        WHERE sepay_transaction_id IS NOT NULL
                        """
                    )
                )


def ensure_collaborator_promo(engine: Engine) -> None:
    """Collaborator promo table plus shop_orders snapshot columns."""
    is_sqlite = engine.dialect.name == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    order_cols = [
        ("promo_code", "TEXT", "VARCHAR(32)"),
        ("promo_owner_user_id", "TEXT", "UUID"),
        ("promo_percent", "INTEGER NOT NULL DEFAULT 0", "INT NOT NULL DEFAULT 0"),
        ("promo_discount_vnd", "INTEGER NOT NULL DEFAULT 0", "INT NOT NULL DEFAULT 0"),
    ]
    with engine.begin() as conn:
        if not _table_exists(conn, "users", sqlite=is_sqlite):
            return
        if not _table_exists(conn, "collaborator_promos", sqlite=is_sqlite):
            _apply_schema_file(conn, schema_dir / "046_collaborator_promo.sql")
        if not _table_exists(conn, "shop_orders", sqlite=is_sqlite):
            return
        for col, sqlite_type, pg_type in order_cols:
            if _has_column(conn, "shop_orders", col, sqlite=is_sqlite):
                continue
            col_type = sqlite_type if is_sqlite else pg_type
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE shop_orders ADD COLUMN {col} {col_type}"))
            else:
                conn.execute(
                    text(f"ALTER TABLE shop_orders ADD COLUMN IF NOT EXISTS {col} {col_type}")
                )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_shop_orders_promo_owner "
                "ON shop_orders (promo_owner_user_id)"
            )
        )


def ensure_shop_cart_option_key(engine: Engine) -> None:
    """Drop size choices so each product is one cart line."""
    is_sqlite = engine.dialect.name == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    with engine.begin() as conn:
        if _table_exists(conn, "shop_cart_items", sqlite=is_sqlite):
            if is_sqlite:
                if _has_column(conn, "shop_cart_items", "option_key", sqlite=True):
                    conn.execute(
                        text(
                            """
                            CREATE TABLE shop_cart_items_new (
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                user_id TEXT NOT NULL,
                                product_id INTEGER NOT NULL,
                                quantity INTEGER NOT NULL DEFAULT 1,
                                UNIQUE (user_id, product_id)
                            )
                            """
                        )
                    )
                    conn.execute(
                        text(
                            """
                            INSERT INTO shop_cart_items_new (id, user_id, product_id, quantity)
                            SELECT MIN(id), user_id, product_id, SUM(quantity)
                            FROM shop_cart_items
                            GROUP BY user_id, product_id
                            """
                        )
                    )
                    conn.execute(text("DROP TABLE shop_cart_items"))
                    conn.execute(text("ALTER TABLE shop_cart_items_new RENAME TO shop_cart_items"))
                    conn.execute(
                        text(
                            "CREATE INDEX IF NOT EXISTS idx_shop_cart_user "
                            "ON shop_cart_items(user_id)"
                        )
                    )
            elif _has_column(conn, "shop_cart_items", "option_key", sqlite=False):
                conn.execute(
                    text(
                        """
                        UPDATE shop_cart_items AS target
                        SET quantity = summed.quantity
                        FROM (
                            SELECT user_id, product_id, SUM(quantity) AS quantity, MIN(id) AS keep_id
                            FROM shop_cart_items
                            GROUP BY user_id, product_id
                        ) AS summed
                        WHERE target.id = summed.keep_id
                        """
                    )
                )
                conn.execute(
                    text(
                        """
                        DELETE FROM shop_cart_items AS row
                        USING (
                            SELECT user_id, product_id, MIN(id) AS keep_id
                            FROM shop_cart_items
                            GROUP BY user_id, product_id
                        ) AS kept
                        WHERE row.user_id = kept.user_id
                          AND row.product_id = kept.product_id
                          AND row.id <> kept.keep_id
                        """
                    )
                )
                conn.execute(text("DROP INDEX IF EXISTS uq_shop_cart_user_product_option"))
                names = conn.execute(
                    text(
                        """
                        SELECT con.conname
                        FROM pg_constraint con
                        JOIN pg_class rel ON rel.oid = con.conrelid
                        WHERE rel.relname = 'shop_cart_items' AND con.contype = 'u'
                        """
                    )
                ).fetchall()
                for (name,) in names:
                    conn.execute(
                        text(f'ALTER TABLE shop_cart_items DROP CONSTRAINT IF EXISTS "{name}"')
                    )
                indexes = conn.execute(
                    text(
                        """
                        SELECT indexname
                        FROM pg_indexes
                        WHERE tablename = 'shop_cart_items'
                          AND indexdef ILIKE '%option_key%'
                        """
                    )
                ).fetchall()
                for (name,) in indexes:
                    conn.execute(text(f'DROP INDEX IF EXISTS "{name}"'))
                conn.execute(text("ALTER TABLE shop_cart_items DROP COLUMN IF EXISTS option_key"))
            conn.execute(
                text(
                    """
                    CREATE UNIQUE INDEX IF NOT EXISTS uq_shop_cart_user_product
                    ON shop_cart_items (user_id, product_id)
                    """
                )
            )
        schema_file = schema_dir / "055_drop_shop_product_options.sql"
        if schema_file.is_file() and _table_exists(conn, "shop_products", sqlite=is_sqlite):
            if _has_column(conn, "shop_products", "options_json", sqlite=is_sqlite):
                conn.execute(text("ALTER TABLE shop_products DROP COLUMN options_json"))
            elif not is_sqlite:
                _apply_schema_file(conn, schema_file)


def ensure_shop_product_options(engine: Engine) -> None:
    """Kept so startup does not recreate product choice columns."""
    ensure_shop_cart_option_key(engine)


def ensure_shop_checkout_idempotency(engine: Engine) -> None:
    """Persist checkout request keys so retries cannot create duplicate orders."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "044_shop_checkout_idempotency.sql"
    with engine.begin() as conn:
        if not _table_exists(conn, "shop_orders", sqlite=is_sqlite):
            return
        _apply_schema_file(conn, schema_file)


def ensure_muscle_groups_hierarchy(engine: Engine) -> None:
    """Add parent_id/is_filter_only, seed region taxonomy, remap coarse exercises."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "028_muscle_groups_hierarchy.sql"

    with engine.begin() as conn:
        if not _table_exists(conn, "muscle_groups", sqlite=is_sqlite):
            return

        if is_sqlite:
            if not _has_column(conn, "muscle_groups", "parent_id", sqlite=True):
                conn.execute(text("ALTER TABLE muscle_groups ADD COLUMN parent_id INTEGER"))
            if not _has_column(conn, "muscle_groups", "is_filter_only", sqlite=True):
                conn.execute(
                    text(
                        "ALTER TABLE muscle_groups "
                        "ADD COLUMN is_filter_only INTEGER NOT NULL DEFAULT 0"
                    )
                )
        else:
            if schema_file.is_file():
                _apply_schema_file(conn, schema_file)
            else:
                if not _has_column(conn, "muscle_groups", "parent_id", sqlite=False):
                    conn.execute(
                        text(
                            "ALTER TABLE muscle_groups "
                            "ADD COLUMN parent_id INT REFERENCES muscle_groups(id) "
                            "ON DELETE SET NULL"
                        )
                    )
                if not _has_column(conn, "muscle_groups", "is_filter_only", sqlite=False):
                    conn.execute(
                        text(
                            "ALTER TABLE muscle_groups "
                            "ADD COLUMN IF NOT EXISTS is_filter_only "
                            "BOOLEAN NOT NULL DEFAULT FALSE"
                        )
                    )

        from app.services.muscle_group_hierarchy_seed import (
            remap_exercises_to_leaf_regions,
            seed_muscle_group_hierarchy,
        )

        seed_muscle_group_hierarchy(conn, is_sqlite=is_sqlite)
        remap_exercises_to_leaf_regions(conn, is_sqlite=is_sqlite)


def ensure_drop_meal_timing(engine: Engine) -> None:
    """Remove meal timing column — users schedule workout times outside the app."""
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    schema_file = schema_dir / "029_drop_meal_timing.sql"

    with engine.begin() as conn:
        for table in ("user_daily_plan_meals", "meal_plan_items"):
            if not _table_exists(conn, table, sqlite=is_sqlite):
                continue
            if not _has_column(conn, table, "timing", sqlite=is_sqlite):
                continue
            if schema_file.is_file():
                _apply_schema_file(conn, schema_file)
                return
            conn.execute(text(f"ALTER TABLE {table} DROP COLUMN timing"))


def ensure_deactivate_plate_equipment(engine: Engine) -> None:
    """Deactivate plate (bánh tạ) equipment and all exercises linked to it."""
    is_sqlite = engine.dialect.name == "sqlite"
    inactive = "0" if is_sqlite else "FALSE"
    with engine.begin() as conn:
        if not _table_exists(conn, "equipment", sqlite=is_sqlite):
            return
        conn.execute(text(f"UPDATE equipment SET is_active = {inactive} WHERE slug = 'plate'"))
        if not (
            _table_exists(conn, "exercise_equipment", sqlite=is_sqlite)
            and _table_exists(conn, "exercises", sqlite=is_sqlite)
        ):
            return
        conn.execute(
            text(
                f"""
                UPDATE exercises SET is_active = {inactive}
                WHERE id IN (
                  SELECT ee.exercise_id
                  FROM exercise_equipment ee
                  JOIN equipment eq ON eq.id = ee.equipment_id
                  WHERE eq.slug = 'plate'
                )
                """
            )
        )


def ensure_home_equipment_catalog_v2(engine: Engine) -> None:
    """Deactivate retired home gear; upsert gymnastic-rings for the public catalog."""
    is_sqlite = engine.dialect.name == "sqlite"
    active = "1" if is_sqlite else "TRUE"
    inactive = "0" if is_sqlite else "FALSE"
    with engine.begin() as conn:
        if not _table_exists(conn, "equipment", sqlite=is_sqlite):
            return
        conn.execute(
            text(
                f"UPDATE equipment SET is_active = {inactive} "
                "WHERE slug IN ('parallel-bars', 'jump-rope')"
            )
        )
        exists = conn.execute(
            text("SELECT 1 FROM equipment WHERE slug = :slug LIMIT 1"),
            {"slug": "gymnastic-rings"},
        ).fetchone()
        if exists:
            conn.execute(
                text(
                    f"""
                    UPDATE equipment
                    SET name_vi = :name_vi,
                        category = :category,
                        is_active = {active}
                    WHERE slug = :slug
                    """
                ),
                {
                    "slug": "gymnastic-rings",
                    "name_vi": "Vòng treo",
                    "category": "Body Weight",
                },
            )
        else:
            conn.execute(
                text(
                    f"""
                    INSERT INTO equipment
                        (slug, name_vi, category, is_active, sort_order)
                    VALUES
                        (:slug, :name_vi, :category, {active}, :sort_order)
                    """
                ),
                {
                    "slug": "gymnastic-rings",
                    "name_vi": "Vòng treo",
                    "category": "Body Weight",
                    "sort_order": 35,
                },
            )

        # Shop SKUs are owned by ensure_shop_three_kits (not a separate rings product).


SHOP_SLUG_RENAMES = (
    ("resistance-band", "day-khang-luc"),
    ("dumbbell", "ta-don"),
    ("bar-and-rings", "xa-don-va-vong-treo"),
)
SHOP_THREE_KIT_SLUGS = ("day-khang-luc", "ta-don", "xa-don-va-vong-treo")
SHOP_THREE_KITS = (
    {
        "slug": "day-khang-luc",
        "name_vi": "Dây kháng lực ngũ sắc",
        "description_vi": (
            "Bộ **5 dây ống ngũ sắc** (kèm tay cầm, dây nối và neo cửa) để tập sức mạnh"
            " tại nhà: kéo, đẩy, squat, kick-back — không cần ghế tạ.\n\n"
            "- **Năm mức lực** theo màu: đổi dây khi bài trở nên dễ, không cần mua thêm tạ.\n"
            "- **Gọn, êm khớp** hơn tạ rời; phù hợp người mới, tập phục hồi, hoặc ngày không ra phòng gym.\n"
            "- Dùng được với lịch 100 ngày TAPTOT: quét tem mã sau khi nhận hàng để nhận giáo án."
        ),
        "usage_vi": (
            "- **Lắp neo:** kẹp neo vào khe cửa chắc, đóng cửa hoàn toàn, kéo thử 2–3 cái"
            " trước khi tập. Không neo vào khung cửa yếu hoặc kính.\n"
            "- **Chọn màu:** bắt đầu mức làm được 8–12 lần với form đẹp. Nếu run tay hoặc"
            " gù lưng thì xuống màu nhẹ hơn.\n"
            "- **Form:** ngực mở, vai hạ, cổ trung lập. Kéo/đẩy **chậm**, giữ 1 giây ở điểm"
            " siết, về vị trí ban đầu có kiểm soát — đừng bật dây.\n"
            "- **An toàn:** kiểm tra ống dây, móc và tay cầm mỗi buổi. Dây nứt hoặc móc lỏng thì dừng ngay."
        ),
        "image_url": "equipment/resistance-band-2/01.png",
    },
    {
        "slug": "ta-don",
        "name_vi": "Tạ đơn",
        "description_vi": (
            "Cặp **tạ đơn** cho buổi tập toàn thân tại nhà: squat, lunges, row, press,"
            " deadlift Romania — một món đủ cả đẩy và kéo.\n\n"
            "- Tăng sức mạnh và săn chắc mà không cần khung tạ.\n"
            "- Dễ chia tải hai tay, sửa lệch phải/trái.\n"
            "- Đi cùng lịch 100 ngày TAPTOT khi bạn kích hoạt tem mã trên sản phẩm."
        ),
        "usage_vi": (
            "- **Chọn mức tạ:** làm được 8–12 lần, 2–3 lần cuối hơi nặng nhưng vẫn giữ form."
            " Không chọn mức phải hất người hoặc ưỡn thắt lưng.\n"
            "- **Form:** cổ tay thẳng (không gãy cổ tay), vai hạ, bụng siết, lưng trung lập."
            " Hạ **chậm hơn** lúc nâng.\n"
            "- **Sàn nhà:** đặt tạ xuống khi nghỉ; không để rơi. Dùng thảm nếu sàn gỗ/gạch men.\n"
            "- **Tiến bộ:** khi 12 lần còn dễ, tăng tạ hoặc thêm 1 hiệp — đừng tăng cả hai cùng lúc."
        ),
        "image_url": "equipment/dumbbell/tadon.png?v=20261022b",
    },
    {
        "slug": "xa-don-va-vong-treo",
        "name_vi": "Xà đơn treo tường và Vòng treo",
        "description_vi": (
            "Bộ **xà đơn treo tường/cửa** và **vòng treo (gymnastic rings)** — hai dụng cụ"
            " kéo thân trên trong một kiện.\n\n"
            "- **Xà đơn:** hít xà, treo người, nâng gối — xây sức kéo và độ bám.\n"
            "- **Vòng treo:** row, dip, tuck hold, tiến tới muscle-up; khớp vai được xoay tự nhiên hơn xà cố định.\n"
            "- Phù hợp góc nhà/cửa chắc; kích hoạt tem mã để nhận lịch 100 ngày TAPTOT."
        ),
        "usage_vi": (
            "- **Xà đơn:** lắp đúng hướng dẫn, siết ốc, kéo thử bằng hai tay **trước** khi treo người."
            " Không lắp lên cửa thạch cao, khung nhôm yếu hoặc nẹp chỉ để trang trí.\n"
            "- **Mỗi buổi:** kiểm tra thanh, ốc, cao su chống trượt. Có kêu lạ hoặc xê dịch thì tháo ra lắp lại.\n"
            "- **Vòng treo:** chỉnh hai dây **cùng chiều cao**, siết khóa cam. Bắt đầu **treo thụ động**"
            " và **row**, rồi mới dip. Chưa đủ sức thì gập gối, chân chạm nhẹ đất.\n"
            "- **Tiến bộ:** treo 20–30 giây → hít xà trợ lực → hít xà → row vòng → dip nông."
            " Không nhảy lên xà khi vai còn lạnh."
        ),
        "image_url": "equipment/pull-up-bar/xadon.png?v=20261022b",
    },
)


def _referenced_shop_product_sql(conn, *, sqlite: bool) -> str | None:
    """Product ids that must survive catalog cleanup. None when those tables are absent."""
    parts: list[str] = []
    if _table_exists(conn, "shop_order_items", sqlite=sqlite):
        parts.append("SELECT product_id FROM shop_order_items WHERE product_id IS NOT NULL")
    if _table_exists(conn, "product_redeem_batches", sqlite=sqlite):
        parts.append(
            "SELECT product_id FROM product_redeem_batches WHERE product_id IS NOT NULL"
        )
    if not parts:
        return None
    return " UNION ".join(parts)


def ensure_shop_three_kits(engine: Engine) -> None:
    """Insert a missing wizard kit at 500_000 VND.

    Stored price, name, and is_active of a kit that already exists are left
    alone. A product outside the three kits is removed only when no order
    line and no redeem batch still point at it. shop_order_items.product_id
    is ON DELETE SET NULL, so a delete would otherwise drop that link.
    """
    is_sqlite = engine.dialect.name == "sqlite"
    active = "1" if is_sqlite else "TRUE"
    slug_list = ", ".join(f"'{slug}'" for slug in SHOP_THREE_KIT_SLUGS)
    with engine.begin() as conn:
        if not _table_exists(conn, "shop_products", sqlite=is_sqlite):
            return
        protected = _referenced_shop_product_sql(conn, sqlite=is_sqlite)
        keep = f" AND id NOT IN ({protected})" if protected else ""
        for old, new in SHOP_SLUG_RENAMES:
            old_row = conn.execute(
                text("SELECT 1 FROM shop_products WHERE slug = :slug LIMIT 1"),
                {"slug": old},
            ).fetchone()
            new_row = conn.execute(
                text("SELECT 1 FROM shop_products WHERE slug = :slug LIMIT 1"),
                {"slug": new},
            ).fetchone()
            if old_row and not new_row:
                conn.execute(
                    text("UPDATE shop_products SET slug = :new WHERE slug = :old"),
                    {"old": old, "new": new},
                )
            elif old_row and new_row:
                conn.execute(
                    text(f"DELETE FROM shop_products WHERE slug = :old{keep}"),
                    {"old": old},
                )
        conn.execute(
            text(f"DELETE FROM shop_products WHERE slug NOT IN ({slug_list}){keep}")
        )
        for kit in SHOP_THREE_KITS:
            exists = conn.execute(
                text("SELECT 1 FROM shop_products WHERE slug = :slug LIMIT 1"),
                {"slug": kit["slug"]},
            ).fetchone()
            if exists:
                continue
            payload = {**kit, "price_vnd": 500_000}
            conn.execute(
                text(
                    f"""
                    INSERT INTO shop_products
                        (slug, name_vi, description_vi, price_vnd, stock_qty,
                         image_url, is_active, created_at, updated_at)
                    VALUES
                        (:slug, :name_vi, :description_vi, :price_vnd, 30,
                         :image_url, {active}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    ON CONFLICT (slug) DO NOTHING
                    """
                ),
                payload,
            )


def ensure_gymnastic_rings_exercises(engine: Engine) -> None:
    """Upsert ring exercises (no video yet) and link to gymnastic-rings equipment."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        from app.services.gymnastic_rings_exercise_seed import seed_gymnastic_rings_exercises

        seed_gymnastic_rings_exercises(conn, is_sqlite=is_sqlite)


def ensure_resistance_band_2_exercises(engine: Engine) -> None:
    """Upsert tube-band (resistance-band-2) exercises such as band front raise."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        from app.services.gymnastic_rings_exercise_seed import seed_resistance_band_2_exercises

        seed_resistance_band_2_exercises(conn, is_sqlite=is_sqlite)


def ensure_complete_exercise_library(engine: Engine) -> None:
    """Upsert the 400+ clip library from uploads/media metadata when present."""
    from sqlalchemy.orm import Session

    from app.services.complete_exercise_library_seed import seed_complete_exercise_library

    with Session(engine) as db:
        seed_complete_exercise_library(db)
        db.commit()


def ensure_purge_exercises_missing_video(engine: Engine) -> None:
    """Drop catalog rows with no video except the keep-list (band placeholders + chin hold)."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        from app.services.exercise_video_policy import purge_exercises_missing_video

        purge_exercises_missing_video(conn, is_sqlite=is_sqlite)


def ensure_deactivate_exercises_outside_home_gear(engine: Engine) -> None:
    """Hide public gym-only exercises; keep bodyweight and the five home-gear filters."""
    is_sqlite = engine.dialect.name == "sqlite"
    active = "1" if is_sqlite else "TRUE"
    with engine.begin() as conn:
        from app.services.exercise_video_policy import deactivate_exercises_outside_home_gear

        deactivate_exercises_outside_home_gear(conn, is_sqlite=is_sqlite)
        if _table_exists(conn, "exercises", sqlite=is_sqlite):
            conn.execute(
                text(
                    f"UPDATE exercises SET is_active = {active} "
                    "WHERE name_en = 'Dumbbell Leg Curl'"
                )
            )


def ensure_deactivate_retired_catalog_exercises(engine: Engine) -> None:
    """Hide retired public-library names after later seeds re-activate rows."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        from app.services.exercise_video_policy import deactivate_retired_catalog_exercises

        deactivate_retired_catalog_exercises(conn, is_sqlite=is_sqlite)


def ensure_familiarization_exercises(engine: Engine) -> None:
    """Deactivate legacy seed:familiarization:* rows; gen uses the live catalog."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        from app.services.familiarization_exercise_seed import (
            deactivate_familiarization_exercises,
        )

        deactivate_familiarization_exercises(conn, is_sqlite=is_sqlite)


# Library rows that must not appear under xà đơn / vòng treo filters.
_BAR_RINGS_LIBRARY_UNLINK_NAMES = (
    ("Pull-up Bar Inverted Row", "Kéo người nằm trên xà"),
    ("Machine Assisted Pull Up", "Hít xà trợ lực máy"),
    ("Band Assisted Pull-Up", "Hít xà trợ lực dây"),
    ("Wide-Grip Pull-Up", "Hít xà tay rộng"),
    ("Neutral-Grip Pull-Up", "Hít xà nắm dọc"),
)


def ensure_unlink_bar_rings_library_mismatches(engine: Engine) -> None:
    """Drop pull-up-bar / gymnastic-rings links for inverted-row and assisted pull-ups."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not (
            _table_exists(conn, "exercises", sqlite=is_sqlite)
            and _table_exists(conn, "equipment", sqlite=is_sqlite)
            and _table_exists(conn, "exercise_equipment", sqlite=is_sqlite)
        ):
            return
        for name_en, name_vi in _BAR_RINGS_LIBRARY_UNLINK_NAMES:
            conn.execute(
                text(
                    """
                    DELETE FROM exercise_equipment
                    WHERE equipment_id IN (
                        SELECT id FROM equipment
                        WHERE slug IN ('pull-up-bar', 'gymnastic-rings')
                    )
                    AND exercise_id IN (
                        SELECT id FROM exercises
                        WHERE name_en = :name_en OR name_vi = :name_vi
                    )
                    """
                ),
                {"name_en": name_en, "name_vi": name_vi},
            )


def ensure_exercise_copy_vi(engine: Engine) -> None:
    """Overlay beginner-friendly Vietnamese how-to copy onto catalog rows."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        from app.services.exercise_copy_seed import (
            apply_common_mistake_overrides,
            link_pullup_bar_exercises,
            seed_exercise_copy,
        )

        if _table_exists(conn, "exercises", sqlite=is_sqlite):
            conn.execute(
                text(
                    "UPDATE exercises SET name_en = 'Dumbbell Hamstring Curl' "
                    "WHERE name_en = 'Hamstring Curl'"
                )
            )
        seed_exercise_copy(conn, is_sqlite=is_sqlite)
        if _table_exists(conn, "exercises", sqlite=is_sqlite):
            apply_common_mistake_overrides(conn)
        if (
            _table_exists(conn, "exercises", sqlite=is_sqlite)
            and _table_exists(conn, "equipment", sqlite=is_sqlite)
            and _table_exists(conn, "exercise_equipment", sqlite=is_sqlite)
        ):
            link_pullup_bar_exercises(conn)
        if _table_exists(conn, "exercises", sqlite=is_sqlite):
            conn.execute(
                text(
                    "UPDATE exercises SET name_vi = :name_vi "
                    "WHERE name_en = :name_en"
                ),
                {
                    "name_vi": "Đẩy ngực tạ đơn",
                    "name_en": "Dumbbell Bench Press",
                },
            )


def ensure_exercise_names_vi(engine: Engine) -> None:
    """Translate leftover English in public catalog name_vi."""
    from sqlalchemy.orm import Session

    from app.services.exercise_name_vi import apply_catalog_names_vi

    with Session(engine) as db:
        apply_catalog_names_vi(db)
        db.commit()


SPEC_LIBRARY_REACTIVATE_NAMES = (
    "Freestyle Swim",
    "Backstroke Swim",
    "Breaststroke Swim",
    "Butterfly Swim",
    "Swim Kick Drill",
    "Swim Pull Drill",
    "Swim Sprint Intervals",
    "Hiking",
)


def ensure_reactivate_spec_library_exercises(engine: Engine) -> None:
    """Reactivate outdoor sport + bodyweight rows that have videos for /bai-tap specs."""
    is_sqlite = engine.dialect.name == "sqlite"
    active = "1" if is_sqlite else "TRUE"
    with engine.begin() as conn:
        if not _table_exists(conn, "exercises", sqlite=is_sqlite):
            return
        conn.execute(
            text(
                f"""
                UPDATE exercises
                SET is_active = {active}
                WHERE name_en IN :names
                """
            ).bindparams(bindparam("names", expanding=True)),
            {"names": list(SPEC_LIBRARY_REACTIVATE_NAMES)},
        )


def ensure_stretch_library_from_videos(engine: Engine) -> None:
    """Upsert cooldown stretches from unassigned complete-library mp4s."""
    from sqlalchemy.orm import Session

    from app.services.stretch_library_seed import seed_stretch_library_from_videos

    with Session(engine) as db:
        seed_stretch_library_from_videos(db)
        db.commit()


def ensure_jefferson_curl_is_cooldown(engine: Engine) -> None:
    """Cuộn cột sống Jefferson không tạ is a stretch (giãn cơ), not a main lift."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "exercises", sqlite=is_sqlite):
            return
        if not _has_column(conn, "exercises", "exercise_type", sqlite=is_sqlite):
            return
        conn.execute(
            text(
                """
                UPDATE exercises
                SET exercise_type = 'cooldown',
                    movement_role = 'mobility'
                WHERE name_en = :name_en
                   OR name_vi = :name_vi
                """
            ),
            {
                "name_en": "Bodyweight Spinal Jefferson Curl",
                "name_vi": "Cuộn Cột Sống Jefferson Không Tạ",
            },
        )


def ensure_product_redeem_codes(engine: Engine) -> None:
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    with engine.begin() as conn:
        if not (
            _table_exists(conn, "product_redeem_codes", sqlite=is_sqlite)
            and _table_exists(conn, "product_redeem_batches", sqlite=is_sqlite)
        ):
            _apply_schema_file(conn, schema_dir / "030_product_redeem_codes.sql")

        reservation_columns = (
            ("reservation_token", "TEXT", "VARCHAR(64)"),
            ("reserved_at", "TEXT", "TIMESTAMPTZ"),
        )
        for column, sqlite_type, postgres_type in reservation_columns:
            if _has_column(conn, "product_redeem_codes", column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(
                    text(f"ALTER TABLE product_redeem_codes ADD COLUMN {column} {sqlite_type}")
                )
            else:
                conn.execute(
                    text(
                        "ALTER TABLE product_redeem_codes "
                        f"ADD COLUMN IF NOT EXISTS {column} {postgres_type}"
                    )
                )


def ensure_order_redeem_codes(engine: Engine) -> None:
    """Link gift codes to shop orders; allow guest-created batches."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "product_redeem_codes", sqlite=is_sqlite):
            return
        cols = (
            ("order_id", "INTEGER", "INT"),
            ("order_item_id", "INTEGER", "INT"),
        )
        for column, sqlite_type, postgres_type in cols:
            if _has_column(conn, "product_redeem_codes", column, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(
                    text(f"ALTER TABLE product_redeem_codes ADD COLUMN {column} {sqlite_type}")
                )
            else:
                conn.execute(
                    text(
                        "ALTER TABLE product_redeem_codes "
                        f"ADD COLUMN IF NOT EXISTS {column} {postgres_type}"
                    )
                )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_product_redeem_codes_order "
                "ON product_redeem_codes(order_id, id)"
            )
        )
        if not is_sqlite:
            conn.execute(text("ALTER TABLE product_redeem_batches ALTER COLUMN created_by DROP NOT NULL"))


def ensure_food_region_metadata(engine: Engine) -> None:
    """region_slug for traditional dishes."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        cols = (("region_slug", "TEXT"),)
        for col, typ in cols:
            if _has_column(conn, "foods", col, sqlite=is_sqlite):
                continue
            if is_sqlite:
                conn.execute(text(f"ALTER TABLE foods ADD COLUMN {col} {typ}"))
            else:
                conn.execute(text(f"ALTER TABLE foods ADD COLUMN IF NOT EXISTS {col} {typ}"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_foods_region_slug ON foods(region_slug)"))


def ensure_traditional_dish_seeds(engine: Engine) -> None:
    """Upsert traditional dishes from seed file (optional; catalog Excel is primary).

    Empty seed is intentional after Excel catalog import — dishes live in
    foods_catalog_v2 under category mon-an-truyen-thong.
    """
    from datetime import UTC, datetime

    from sqlalchemy.orm import Session

    from app.models.entities import Food, FoodCategory

    seed_path = PROJECT_ROOT / "seeds" / "foods_traditional_dishes.json"
    if not seed_path.is_file():
        return

    import json

    dishes = json.loads(seed_path.read_text(encoding="utf-8"))
    if not isinstance(dishes, list) or not dishes:
        # Catalog is owned by Excel import; do not recreate legacy mon-an rows.
        return

    with Session(engine) as db:
        cat = (
            db.query(FoodCategory)
            .filter(FoodCategory.slug.in_(["mon-an-truyen-thong", "mon-an"]))
            .order_by(FoodCategory.sort_order.asc())
            .first()
        )
        if not cat:
            cat = FoodCategory(
                slug="mon-an-truyen-thong",
                name_vi="Suất ăn",
                sort_order=5,
            )
            db.add(cat)
            db.flush()
        else:
            cat.name_vi = "Suất ăn"

        now = datetime.now(UTC)
        for item in dishes:
            slug = str(item.get("slug") or "").strip()
            if not slug:
                continue
            if _should_skip_purged_food_seed(
                slug=slug,
                name_vi=str(item.get("name_vi") or ""),
                category_slug=cat.slug if cat else None,
            ):
                continue
            row = db.query(Food).filter(Food.slug == slug).first()
            serving_grams = float(item.get("serving_grams") or 400)
            calories = float(item.get("calories") or 0)
            protein_g = float(item.get("protein_g") or 0)
            carbs_g = float(item.get("carbs_g") or 0)
            fat_g = float(item.get("fat_g") or 0)
            scale = 100.0 / serving_grams if serving_grams else 0.25
            kcal_100 = item.get("kcal_100g")
            protein_100 = item.get("protein_100g")
            carbs_100 = item.get("carbs_100g")
            fat_100 = item.get("fat_100g")
            fields = {
                "name_vi": str(item.get("name_vi") or slug),
                "category_id": cat.id,
                "serving_size": str(item.get("serving_size") or "1 phần"),
                "serving_grams": serving_grams,
                "calories": calories,
                "protein_g": protein_g,
                "carbs_g": carbs_g,
                "fat_g": fat_g,
                "is_common": bool(item.get("is_common", True)),
                "tags": item.get("tags") or ["viet-nam", "complete_meal"],
                "food_kind": "dish",
                "prep_state": item.get("prep_state") or "cooked",
                "status": "active",
                "kcal_100g": round(float(kcal_100), 2) if kcal_100 is not None else round(calories * scale, 2),
                "protein_100g": (
                    round(float(protein_100), 2) if protein_100 is not None else round(protein_g * scale, 2)
                ),
                "carbs_100g": round(float(carbs_100), 2) if carbs_100 is not None else round(carbs_g * scale, 2),
                "fat_100g": round(float(fat_100), 2) if fat_100 is not None else round(fat_g * scale, 2),
                "source_ref": item.get("source_ref") or "traditional-mvp",
                "confidence": "estimated",
                "macro_roles": item.get("macro_roles") or ["carb", "protein"],
                "meal_slots": item.get("meal_slots") or ["lunch", "dinner"],
                "ai_eligible": True,
                "ai_priority": int(item.get("ai_priority") or 20),
                "is_complete_meal": True,
                "default_for_ai": False,
                "region_slug": item.get("region_slug"),
            }
            seed_image = item.get("image_url")
            if seed_image:
                fields["image_url"] = seed_image
            if row is None:
                db.add(Food(slug=slug, created_at=now, **fields))
            else:
                for key, value in fields.items():
                    setattr(row, key, value)
        db.commit()


def ensure_food_catalog_images(engine: Engine) -> None:
    """Set foods.image_url from seeds/food_images.json when the media file exists."""
    import json

    mapping_path = PROJECT_ROOT / "seeds" / "food_images.json"
    if not mapping_path.is_file():
        return
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    if not isinstance(mapping, dict) or not mapping:
        return

    media_root = PROJECT_ROOT / "uploads" / "media"
    src_plain = media_root / "foods" / "sua-chua-khong-duong.jpg"
    dest_sweet = media_root / "foods" / "sua-chua-co-duong.jpg"
    if src_plain.is_file() and not dest_sweet.is_file():
        import shutil

        dest_sweet.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_plain, dest_sweet)
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return
        if not _has_column(conn, "foods", "image_url", sqlite=is_sqlite):
            return
        for slug, rel in mapping.items():
            if not isinstance(slug, str) or not isinstance(rel, str):
                continue
            rel_norm = rel.replace("\\", "/").lstrip("/")
            # Allow cache-bust query (?v=...) in the stored URL; check file without it.
            file_rel = rel_norm.split("?", 1)[0]
            dest = media_root / file_rel
            if not dest.is_file():
                continue
            conn.execute(
                text("UPDATE foods SET image_url = :url WHERE slug = :slug"),
                {"url": rel_norm, "slug": slug},
            )


# Pantry slugs that duplicate live TapTot ingredients (longer catalog slugs).
DEPRECATED_FOOD_MERGES = {
    "toi": "toi-ta-toi-tia",
    "toi-tay": "toi-tay-poireau",
    "hanh-tim": "hanh-tim-kho",
    "gung": "gung-gia",
    "rieng": "cu-rieng",
    "nghe": "nghe-vang",
    "can-tay": "can-tay-da-lat",
    "hen": "hen-song-trung-truc",
    "luon": "luon-dong",
    "ca-linh": "ca-linh-mua-nuoc-noi",
    "chan-gio-heo": "bap-gio-heo-chan-gio-truoc",
    "canh-ga": "canh-ga-nguyen-chiec-canh-tien",
    "bac-ha-rau": "doc-mung-bac-ha",
    "ngo-gai": "mui-tau-ngo-gai",
    "gau-bo": "gau-gion-bo-gau-pho",
    "gio-bo": "gan-bo-gan-chu-y-gan-trong",
    "ca-chua": "ca-chua-thuong",
    "thit-lon-than-nac-song": "than-noi-heo-than-chuot",
    "thit-lon-nac-vai-song": "nac-vai-heo-nac-vai-dau-gion",
    "thit-nac-dam-heo": "nac-dam-lon-nac-dam-co",
    "gia-do": "gia-do-xanh",
    "dua-leo": "dua-chuot-ta-dua-leo",
    "ngo-ri": "rau-mui-ngo-ri",
    "dua-thom": "dua-thom-khom",
    "ca-rot-song": "ca-rot",
    "hanh-tay": "hanh-tay-trang-vang",
    "kho-qua-muop-dang": "muop-dang-kho-qua",
    "mong-toi": "rau-mong-toi",
    "dau-bap-luoc": "dau-bap",
    "tom-su-song": "tom-su-bien-nuoi",
    "tom-the-song": "tom-the-chan-trang",
    "muc-ong-song": "muc-ong",
    "cua-bien-thit": "cua-bien-ca-mau-thit",
    "ghe-thit": "ghe-xanh-phan-thiet",
    "ngao-ngheu": "ngao-trang-ngheu",
    "ca-chep-song": "ca-chep",
    "ca-dieu-hong-song": "ca-dieu-hong",
    "ca-thu-song": "ca-thu-thu-phan",
    "ca-basa-ca-tra-fillet-song": "ca-tra-basa-phi-le",
    "thit-bo-than-song": "than-noi-bo-tenderloin-than-chuot",
    "thit-bo-bap-song": "bap-bo-thong-thuong-bap-chan",
    "thit-bo-nam-song": "nam-bo-thit-ba-chi-bo",
    # Catalog v2 vs Excel: same display name on /thuc-an after stripping "(sống)".
    "uc-ga-khong-da-song": "uc-ga-khong-da",
    "ca-ro-phi-song": "ca-ro-phi",
    "bach-tuoc-song": "bach-tuoc",
    "ca-nuc-song": "ca-nuc-nuc-chuoi-gai",
    "thanh-long": "thanh-long-ruot-trang",
    "du-du": "du-du-chin",
    "xoai": "xoai-chin-cat-hoa-loc",
    "oi": "oi-oi-gang-oi-le",
    "xuong-ong-bo": "xuong-ong-bo-chua-tuy-vang",
    "ca-bong": "ca-bong-bong-dua-cat",
    "ca-mu": "ca-mu-mu-cop-do",
    "ca-tre": "ca-tre-tre-dong-lai",
    "tom-hum": "tom-hum-bong-xanh",
    # Audit 2026-09: usda-vn-table short rows ≡ excel longer names (same 100g macros).
    "bi-ngoi": "bi-ngoi-xanh-zucchini",
    "cam": "cam-sanh",
    "chuoi": "chuoi-tieu-chuoi-tay",
    "le": "le-mac-cop",
    "nam-bao-ngu": "nam-bao-ngu-so",
    "nhan": "nhan-long",
    "nho": "nho-do-ninh-thuan",
    "quyt": "quyt-duong-quyt-tieu",
    "rau-chan-vit-cai-bo-xoi": "cai-bo-xoi-bina",
    "roi-man": "roi-man-do-an-phuoc",
    "tao": "tao-tay-envy-fuji",
    "vai": "vai-thieu-luc-ngan",
    "bo": "bo-sap",
    "trung-ga": "trung-ga-ca-qua-song",
    "cai-be-xanh-cai-cay": "cai-be-xanh",
    "buoi-da-xanh-nam-roi": "buoi",
    "rau-muong-nuoc": "rau-muong",
    "rau-muong-can-hat": "rau-muong",
    "yen-mach-can-det-song": "yen-mach",
    "banh-xeo-mien-trung-banh-nho": "banh-xeo-mien-tay",
}
# Cooked dishes that are not a single meal serving (sides, snacks, specialty meats).
NON_MEAL_DISH_SLUGS = (
    "com-trang-gao-te",
    "dau-phu-tam-hanh-ran",
    "dau-phu-sot-ca-chua",
    "ga-rang-gung-la-chanh",
    "rau-muong-xao-toi",
    "rau-muong-luoc-dam-sau-chanh",
    "nem-ran-cha-gio-chien",
    "thit-ba-chi-rang-chay-canh",
    "thit-kho-tau-nuoc-dua",
    "cha-la-lot-ran",
    "ca-ba-sa-tra-kho-to",
    "ca-kho-to-ca-loc-tram-den",
    "bo-xao-can-toi-tay",
    "thit-chan-gio-luoc",
    "canh-cua-mong-toi-rau-day",
    "canh-chua-ca-loc-nam-bo",
    "canh-suon-nau-chua-sau-me",
    "nem-chua-thanh-hoa",
    "thit-trau-gac-bep-dien-bien",
    "hai-san-hoang-sa",
    "de-nui-ninh-binh",
    "ga-dong-tao-hung-yen",
    "ca-nuong-truong-sa",
    "bo-kho",
    "thang-co-lai-chau",
    "ca-suoi-nuong-son-la",
    "thit-chua-lao-cai",
    "vit-quay-7-vi-cao-bang",
    "vit-quay-lang-son",
    "cha-muc-ha-long",
    "ram-bap-ha-tinh",
    "ga-nuong-gia-lai",
    "cha-ca-la-vong",
    "lau-ca-linh-dong-thap",
    "lau-mam-ca-mau",
    "banh-trang-nuong-da-lat",
    "banh-beo-chen-hue-5-chen",
    "banh-beo-chen-da-nang",
    "banh-nam-hue",
    "banh-bot-loc-hue",
    "banh-chung-luoc-truyen-thong",
    "banh-chung-ran",
    "banh-tet-nhan-thit-dau-xanh",
    "banh-tet-vinh-long",
    "banh-khot-vung-tau",
    "banh-can-da-lat",
    "banh-tai-phu-tho",
    "banh-phu-the-bac-ninh",
)
DEPRECATED_FOOD_SLUGS = (
    "ca-ro-dong",
    "ca-keo",
    "ca-liet",
    "ba-chi-rut-suon-ba-roi-rut-suon",
    "com-trang",  # Cơm trắng nấu — hide from catalog / AI meals
    "uc-ga-tay-song",  # Ức gà tây — hide from catalog / AI meals
    "banh-xeo-toc-tien",  # removed from traditional catalog
    "ca-bo-kho-quang-ngai",  # removed from traditional catalog
    "pho-bo-ha-noi",
    "com-tam-sai-gon",
    "sua-bo-2-beo",
    "sua-bo-tuoi-3-5-beo",
    "sua-tach-beo",
    "sua-chua-hy-lap-khong-duong",
    "ngo-sen",  # Bản sao macro của củ sen (lotus root), không phải ngó sen tươi.
    *NON_MEAL_DISH_SLUGS,
    *DEPRECATED_FOOD_MERGES,
)
DEPRECATED_FOOD_CATEGORY_SLUGS = ("an-vat-do-uong",)

# Hard-deleted near-duplicate catalog rows (kept a sibling food that already has an image).
PURGED_DUPLICATE_FOOD_SLUGS = frozenset(
    {
        "hau",
        "cai-kale",
        "rau-den",
        "dau-tay",
        "kiwi",
        "chanh-day",
        "mit",
        "cai-cuc",
        "cu-den",
        "cu-nang",
        "vu-sua",
        "hong-xiem",
        "khe",
        "coc",
        "dua-com-tuoi",
        "ma-dui-ga-rut-xuong-bo-da",
    }
)


@lru_cache(maxsize=1)
def _purged_food_slugs_from_file() -> frozenset[str]:
    path = PROJECT_ROOT / "seeds" / "purged_food_slugs.json"
    if not path.is_file():
        return frozenset()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return frozenset()
    if isinstance(raw, dict):
        raw = raw.get("slugs") or []
    if not isinstance(raw, list):
        return frozenset()
    return frozenset(str(s).strip().lower() for s in raw if str(s).strip())


def _should_skip_purged_food_seed(
    *,
    slug: str,
    name_vi: str = "",
    category_slug: str | None = None,
) -> bool:
    """Skip upserting foods that were hard-purged (deprecated list or boiled 'luộc')."""
    s = (slug or "").strip().lower()
    name = (name_vi or "").casefold()
    if not s and not name:
        return False
    if s in DEPRECATED_FOOD_SLUGS or s in DEPRECATED_FOOD_MERGES:
        return True
    if s in PURGED_DUPLICATE_FOOD_SLUGS or s in _purged_food_slugs_from_file():
        return True
    if "luộc" in name or "luoc" in s:
        return True
    cat = (category_slug or "").strip().lower()
    if cat and cat in DEPRECATED_FOOD_CATEGORY_SLUGS:
        return True
    return False


def ensure_deprecated_foods(engine: Engine) -> None:
    """Hide foods that should not appear in /thuc-an or AI meals."""
    is_sqlite = engine.dialect.name == "sqlite"
    ai_off = "0" if is_sqlite else "FALSE"
    with engine.begin() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return
        if not _has_column(conn, "foods", "status", sqlite=is_sqlite):
            return
        ai_sql = ""
        if _has_column(conn, "foods", "ai_eligible", sqlite=is_sqlite):
            ai_sql = f", ai_eligible = {ai_off}"
        for slug in DEPRECATED_FOOD_SLUGS:
            conn.execute(
                text(f"UPDATE foods SET status = 'deprecated'{ai_sql} WHERE slug = :slug"),
                {"slug": slug},
            )
        for src, dest in DEPRECATED_FOOD_MERGES.items():
            dest_exists = conn.execute(
                text("SELECT id FROM foods WHERE slug = :slug"),
                {"slug": dest},
            ).scalar()
            if dest_exists is None:
                continue
            conn.execute(
                text(f"UPDATE foods SET status = 'deprecated'{ai_sql} WHERE slug = :src"),
                {"src": src},
            )
        # Unpublish cooking posts tied to removed / non-meal dishes.
        from sqlalchemy import inspect as sa_inspect

        if sa_inspect(conn).has_table("cooking_posts"):
            published_off = "0" if is_sqlite else "FALSE"
            for slug in DEPRECATED_FOOD_SLUGS:
                conn.execute(
                    text(
                        f"UPDATE cooking_posts SET is_published = {published_off} "
                        "WHERE slug = :slug OR dish_slug = :slug"
                    ),
                    {"slug": slug},
                )
        if _table_exists(conn, "food_categories", sqlite=is_sqlite):
            conn.execute(
                text("UPDATE food_categories SET name_vi = 'Suất ăn' WHERE slug = 'mon-an-truyen-thong'")
            )
            conn.execute(
                text("UPDATE food_categories SET name_vi = 'Thịt' WHERE slug = 'thit-gia-cam-noi-tang'")
            )
            egg_cat = conn.execute(
                text("SELECT id FROM food_categories WHERE slug = 'trung-whey'")
            ).scalar()
            if egg_cat is not None:
                conn.execute(
                    text("UPDATE foods SET category_id = :egg_cat WHERE slug = 'trung-muoi'"),
                    {"egg_cat": egg_cat},
                )
        SHORT_FOOD_DISPLAY_NAMES = {
            "buoi": "Bưởi",
            "rau-muong": "Rau muống",
            "yen-mach": "Yến mạch",
            "banh-xeo-mien-tay": "Bánh xèo",
        }
        for slug, name in SHORT_FOOD_DISPLAY_NAMES.items():
            conn.execute(
                text("UPDATE foods SET name_vi = :name WHERE slug = :slug"),
                {"name": name, "slug": slug},
            )
        if not _table_exists(conn, "food_categories", sqlite=is_sqlite):
            return
        for cat_slug in DEPRECATED_FOOD_CATEGORY_SLUGS:
            conn.execute(
                text(
                    f"""
                    UPDATE foods SET status = 'deprecated'{ai_sql}
                    WHERE category_id IN (
                      SELECT id FROM food_categories WHERE slug = :slug
                    )
                    """
                ),
                {"slug": cat_slug},
            )


# Staples kept in the gen-lịch pool (ngũ cốc - hạt). Other aisle items stay in /thuc-an.
AI_MEAL_CARB_KEEP_SLUGS = frozenset(
    {
        "banh-mi",
        "banh-pho-tuoi",
        "bun-tuoi",
        "com-gao-lut-nau",
        "gao-lut",
        "gao-nep",
        "gao-te",
        "hat-dieu",
        "yen-mach",
    }
)
AI_MEAL_MILK_INELIGIBLE_SLUGS = frozenset(
    {
        "sua-bo-2-beo",
        "sua-bo-tuoi-3-5-beo",
        "sua-tach-beo",
    }
)
# Cuts the gen-lịch meat chip may offer. Short catalog slugs were merged into these.
AI_MEAL_LEAN_MEAT_SLUGS = frozenset(
    {
        "uc-ga-khong-da",
        "uc-ga-con-da",
        "uc-vit-khong-da-song",
        "dui-ga-khong-da-song",
        "ma-dui-ga-con-da",
        "toi-dui-ga-dui-ga-duoi",
        "canh-ga-nguyen-chiec-canh-tien",
        "canh-ga-khuc-giua-mid-joint-wing",
        "than-noi-heo-than-chuot",
        "than-ngoai-heo-than-lung",
        "nac-vai-heo-nac-vai-dau-gion",
        "nac-dam-lon-nac-dam-co",
        "nac-mong-heo",
        "thit-nac-nong-heo-phan-nac-loc-o-ma",
        "than-noi-bo-tenderloin-than-chuot",
        "than-ngoai-bo-sirloin-striploin",
        "than-vai-bo-chuck-eye-ribeye-dau-vai",
        "dau-than-ngoai-bo-ribeye-nac-lung",
        "bap-bo-thong-thuong-bap-chan",
        "bap-hoa-bo-bap-hoa-bap-rua",
        "thit-mong-bo-rump-topside",
        "thit-than-la-co-bo-flank-steak",
        "thit-de-nac-song",
        "thit-cuu-nac",
        "thit-trau",
        "thit-tho",
        "suon-non-lon-suon-sun-de-non",
        "suon-lon-song",
        "suon-gia-lon-suon-cong-lon",
        "ba-chi-ba-roi-thuong",
        "nam-bo-thit-ba-chi-bo",
        "gau-mem-bo",
        "gau-gion-bo-gau-pho",
        "thit-vit-co-da",
        "thit-ngan",
        "thit-nong-bo-uc-bo-brisket",
        "de-suon-bo-short-ribs",
        "bo-to-cu-chi-thit-be-bo-non-tuoi",
    }
)
# Fatty or skin-on cuts: stay on /thuc-an, skip the gen-lịch meat chip.
AI_MEAL_FATTY_MEAT_SLUGS = frozenset(
    {
        "be-non-thui-rom-thit-be-ca-da",
        "suon-bo-co-xuong-t-bone-tomahawk",
        "suon-que-suon-cong-cat-khuc",
        "thit-giau-dam-it-fat",
        "thit-lon-ba-chi-song",
    }
)
AI_MEAL_MEAT_INELIGIBLE_SLUGS = frozenset(
    {
        "bap-gio-heo-chan-gio-truoc",
        "bi-heo",
        "cha-lua",
        "cha-trung",
        "cat-bo-than-bo",
        "cat-heo-than-lon",
        "chan-ga-chan-ga-ta-chan-rut-xuong",
        "da-day-heo-bao-tu-heo",
        "doi-truong-heo-tu-cung-heo-nai-to",
        "duoi-bo",
        "ga-xay-nac-song",
        "gan-bo-gan-chu-y-gan-trong",
        "gan-ga",
        "gan-heo",
        "la-lach-bo-ti-bo",
        "la-lach-heo",
        "la-sach-bo-khan-long-tang-1",
        "long-bo-non-pheo-bo",
        "long-gia-khau-duoi-thu-linh",
        "long-heo",
        "long-non-pheo-non",
        "luoi-bo",
        "me-ga-bao-tu-ga",
        "mong-gio-heo-chan-gio-sau",
        "mui-heo-mom-heo",
        "ngoc-ke-ga-tinh-hoan-ga-trong",
        "pate-gan",
        "phao-cau-ga",
        "phoi-heo",
        "sun-non-suon-sun-cuong-hong",
        "sun-uc-ga-sun-hinh-chu-v",
        "tai-heo-tai-lon",
        "thit-bo-xay-80-nac-song",
        "thit-bo-xay-90-nac-song",
        "thit-lon-xay-song",
        "tim-bo",
        "tim-ga",
        "tim-heo",
        "to-ong-bo-da-day-to-ong-tang-2",
        "tuy-xuong-heo-phan-tuy-trang-trong-ong",
        "xuong-bay-heo-xuong-ba-vai",
        "xuong-ong-bo-chua-tuy-vang",
        "xuong-ong-xuong-duoi-lon",
    }
)
AI_MEAL_SNAIL_INELIGIBLE_SLUGS = frozenset(
    {
        "oc-huong",
        "oc-mit-nhoi",
        "oc-mong-tay",
        "oc-van-oc-da",
        "bun-oc-giam-bong",
    }
)
AI_MEAL_SPICE_INELIGIBLE_SLUGS = frozenset(
    {
        "cu-rieng",
        "dia-lien",
        "diep-ca",
        "gung-gia",
        "gung-gio",
        "gung-non",
        "hanh-la",
        "hanh-tam-cu-nen",
        "hanh-tay-tim",
        "hanh-tay-trang-vang",
        "hanh-tim-kho",
        "he",
        "hung-lui-hung-chanh",
        "hung-que",
        "kinh-gioi",
        "la-chanh",
        "la-lot",
        "mui-tau-ngo-gai",
        "nghe-den",
        "nghe-trang-nghe-rung",
        "nghe-vang",
        "ngo-om",
        "rau-mui-ngo-ri",
        "rau-ram",
        "sa",
        "thi-la",
        "tia-to",
        "toi-co-don",
        "toi-ta-toi-tia",
        "toi-tay-poireau",
    }
)


def _ai_meal_ineligible(slug: str, category_slug: str | None) -> bool:
    from app.services.food_picker_roles import HIDDEN_PICKER_CARB_SLUGS, HIDDEN_PICKER_FOOD_SLUGS

    s = (slug or "").strip().lower()
    cat = (category_slug or "").strip().lower()
    if s in AI_MEAL_LEAN_MEAT_SLUGS:
        return False
    if s in HIDDEN_PICKER_CARB_SLUGS or s in HIDDEN_PICKER_FOOD_SLUGS:
        return True
    if s in AI_MEAL_MILK_INELIGIBLE_SLUGS:
        return True
    if s in AI_MEAL_MEAT_INELIGIBLE_SLUGS or s in AI_MEAL_FATTY_MEAT_SLUGS:
        return True
    if s in AI_MEAL_SPICE_INELIGIBLE_SLUGS:
        return True
    if s in AI_MEAL_SNAIL_INELIGIBLE_SLUGS or s.startswith("oc-"):
        return True
    if cat == "ngu-coc-hat" and s not in AI_MEAL_CARB_KEEP_SLUGS:
        return True
    return False


def ensure_ai_meal_food_pool(engine: Engine) -> None:
    """Mark foods the meal-gen picker / AI pool should skip. Catalog stays active."""
    is_sqlite = engine.dialect.name == "sqlite"
    ai_off = "0" if is_sqlite else "FALSE"
    ai_on = "1" if is_sqlite else "TRUE"
    with engine.begin() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return
        if not _has_column(conn, "foods", "ai_eligible", sqlite=is_sqlite):
            return
        rows = conn.execute(
            text(
                """
                SELECT f.slug, c.slug AS cat_slug, f.status
                FROM foods f
                LEFT JOIN food_categories c ON c.id = f.category_id
                """
            )
        ).fetchall()
        off_slugs: list[str] = []
        on_slugs: list[str] = []
        for slug, cat_slug, status in rows:
            s = str(slug or "")
            if (status or "") == "deprecated":
                continue
            if _ai_meal_ineligible(s, cat_slug):
                off_slugs.append(s)
            else:
                on_slugs.append(s)
        for slug in off_slugs:
            conn.execute(
                text(f"UPDATE foods SET ai_eligible = {ai_off} WHERE slug = :slug"),
                {"slug": slug},
            )
        for slug in on_slugs:
            conn.execute(
                text(f"UPDATE foods SET ai_eligible = {ai_on} WHERE slug = :slug"),
                {"slug": slug},
            )
        if _table_exists(conn, "food_categories", sqlite=is_sqlite):
            meat_cat = conn.execute(
                text("SELECT id FROM food_categories WHERE slug = 'thit-gia-cam-noi-tang'")
            ).scalar()
            if meat_cat is not None:
                aisle = (
                    AI_MEAL_LEAN_MEAT_SLUGS
                    | AI_MEAL_MEAT_INELIGIBLE_SLUGS
                    | AI_MEAL_FATTY_MEAT_SLUGS
                )
                for slug in aisle:
                    conn.execute(
                        text(
                            "UPDATE foods SET category_id = :cat "
                            "WHERE slug = :slug AND status != 'deprecated'"
                        ),
                        {"cat": meat_cat, "slug": slug},
                    )
            oil_cat = conn.execute(
                text("SELECT id FROM food_categories WHERE slug = 'gia-vi-mam-dau'")
            ).scalar()
            if oil_cat is not None:
                conn.execute(
                    text(
                        "UPDATE foods SET category_id = :cat "
                        "WHERE slug = 'dau-oliu' AND status != 'deprecated'"
                    ),
                    {"cat": oil_cat},
                )
        from app.services.food_catalog_audit_cleanup import scale_serving_from_100g

        whey_size = "1 muỗng (~20g)"
        whey_serving_grams = 20.0
        for slug in ("whey-protein-isolate", "whey-protein-concentrate"):
            row = conn.execute(
                text("SELECT id FROM foods WHERE slug = :slug"),
                {"slug": slug},
            ).mappings().first()
            if row is None or not _table_exists(conn, "food_portions", sqlite=is_sqlite):
                continue
            conn.execute(
                text(
                    """
                    UPDATE food_portions SET label_vi = :size, grams = :grams
                    WHERE food_id = :fid
                    """
                ),
                {
                    "size": whey_size,
                    "grams": whey_serving_grams,
                    "fid": row["id"],
                },
            )

        yogurt_size = "1 hũ 100g"
        yogurt_grams = 100.0
        for slug in ("sua-chua-khong-duong", "sua-chua-co-duong"):
            row = conn.execute(
                text(
                    "SELECT id, kcal_100g, protein_100g, carbs_100g, fat_100g "
                    "FROM foods WHERE slug = :slug"
                ),
                {"slug": slug},
            ).mappings().first()
            if row is None:
                continue
            serving = scale_serving_from_100g(
                kcal_100g=float(row["kcal_100g"] or 0),
                protein_100g=float(row["protein_100g"] or 0),
                carbs_100g=float(row["carbs_100g"] or 0),
                fat_100g=float(row["fat_100g"] or 0),
                serving_grams=yogurt_grams,
            )
            conn.execute(
                text(
                    """
                    UPDATE foods SET
                      serving_grams = :grams,
                      serving_size = :size,
                      calories = :kcal,
                      protein_g = :p,
                      carbs_g = :c,
                      fat_g = :f
                    WHERE slug = :slug
                    """
                ),
                {
                    "grams": yogurt_grams,
                    "size": yogurt_size,
                    "kcal": serving["calories"],
                    "p": serving["protein_g"],
                    "c": serving["carbs_g"],
                    "f": serving["fat_g"],
                    "slug": slug,
                },
            )


def ensure_grain_nut_foods(engine: Engine) -> None:
    """Upsert ngũ cốc / hạt staples and their catalog photos."""
    import json
    from datetime import UTC, datetime

    from sqlalchemy.orm import Session

    from app.models.entities import Food, FoodCategory, FoodPortion

    seed_path = PROJECT_ROOT / "seeds" / "grain_nut_foods.json"
    if not seed_path.is_file():
        return
    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    cat_meta = payload.get("category") or {}
    foods = payload.get("foods") or []
    if not cat_meta.get("slug") or not isinstance(foods, list):
        return

    media_root = PROJECT_ROOT / "uploads" / "media"
    now = datetime.now(UTC)
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.connect() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return
        if not _table_exists(conn, "food_categories", sqlite=is_sqlite):
            return
    with Session(engine) as db:
        for slug, order in (("mon-an-truyen-thong", 6), ("an-vat-do-uong", 7)):
            row = db.query(FoodCategory).filter(FoodCategory.slug == slug).first()
            if row:
                row.sort_order = order
        cat_slug = str(cat_meta["slug"])
        cat = db.query(FoodCategory).filter(FoodCategory.slug == cat_slug).first()
        if cat is None:
            cat = FoodCategory(
                slug=cat_slug,
                name_vi=str(cat_meta.get("name_vi") or "Ngũ cốc - Hạt"),
                sort_order=int(cat_meta.get("sort_order") or 5),
            )
            db.add(cat)
            db.flush()
        else:
            cat.name_vi = str(cat_meta.get("name_vi") or cat.name_vi)
            cat.sort_order = int(cat_meta.get("sort_order") or cat.sort_order)

        for item in foods:
            slug = str(item.get("slug") or "").strip()
            if not slug:
                continue
            if _should_skip_purged_food_seed(
                slug=slug,
                name_vi=str(item.get("name_vi") or ""),
                category_slug=cat_slug,
            ):
                continue
            serving_grams = float(item.get("serving_grams") or 100)
            kcal_100 = float(item["kcal_100g"])
            protein_100 = float(item["protein_100g"])
            carbs_100 = float(item["carbs_100g"])
            fat_100 = float(item["fat_100g"])
            scale = serving_grams / 100.0
            cover = f"foods/{slug}.jpg"
            if not (media_root / cover).is_file():
                cover = None
            fields = {
                "name_vi": str(item["name_vi"]),
                "category_id": cat.id,
                "serving_size": str(item.get("serving_size") or "100g"),
                "serving_grams": serving_grams,
                "calories": round(kcal_100 * scale, 2),
                "protein_g": round(protein_100 * scale, 2),
                "carbs_g": round(carbs_100 * scale, 2),
                "fat_g": round(fat_100 * scale, 2),
                "is_common": True,
                "tags": item.get("tags") or [],
                "food_kind": "ingredient",
                "prep_state": item.get("prep_state") or "raw",
                "status": "active",
                "kcal_100g": kcal_100,
                "protein_100g": protein_100,
                "carbs_100g": carbs_100,
                "fat_100g": fat_100,
                "source_ref": item.get("source_ref") or "usda",
                "confidence": "reference",
                "macro_roles": item.get("macro_roles") or ["carb"],
                "meal_slots": item.get("meal_slots") or ["breakfast", "lunch", "dinner"],
                "ai_eligible": True,
                "ai_priority": int(item.get("ai_priority") or 0),
                "is_complete_meal": False,
                "default_for_ai": bool(item.get("default_for_ai", False)),
            }
            if cover:
                fields["image_url"] = cover
            row = db.query(Food).filter(Food.slug == slug).first()
            if row is None:
                db.add(Food(slug=slug, created_at=now, **fields))
                db.flush()
                row = db.query(Food).filter(Food.slug == slug).first()
            else:
                for key, value in fields.items():
                    setattr(row, key, value)
            if row is None:
                continue
            db.query(FoodPortion).filter(FoodPortion.food_id == row.id).delete()
            for i, portion in enumerate(item.get("portions") or []):
                db.add(
                    FoodPortion(
                        food_id=row.id,
                        label_vi=str(portion["label_vi"]),
                        grams=float(portion["grams"]),
                        is_default=bool(portion.get("is_default")),
                        sort_order=int(portion.get("sort_order") or i),
                    )
                )
        db.commit()


def ensure_cooking_pantry_foods(engine: Engine) -> None:
    """Upsert Vietnamese cooking pantry ingredients used by recipe posts."""
    import json
    from datetime import UTC, datetime

    from sqlalchemy.orm import Session

    from app.models.entities import Food, FoodCategory, FoodPortion

    seed_path = PROJECT_ROOT / "seeds" / "foods_cooking_pantry.json"
    if not seed_path.is_file():
        return
    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    foods = payload.get("foods") or []
    categories_meta = payload.get("categories") or []
    if not isinstance(foods, list) or not foods:
        return

    media_root = PROJECT_ROOT / "uploads" / "media"
    now = datetime.now(UTC)
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.connect() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return
        if not _table_exists(conn, "food_categories", sqlite=is_sqlite):
            return
    with Session(engine) as db:
        cat_ids: dict[str, int] = {}
        for meta in categories_meta:
            slug = str((meta or {}).get("slug") or "").strip()
            if not slug:
                continue
            cat = db.query(FoodCategory).filter(FoodCategory.slug == slug).first()
            if cat is None:
                cat = FoodCategory(
                    slug=slug,
                    name_vi=str(meta.get("name_vi") or slug),
                    sort_order=int(meta.get("sort_order") or 20),
                )
                db.add(cat)
                db.flush()
            else:
                if meta.get("name_vi"):
                    cat.name_vi = str(meta["name_vi"])
                if meta.get("sort_order") is not None:
                    cat.sort_order = int(meta["sort_order"])
            cat_ids[slug] = cat.id
        for slug in (
            "rau-cu-qua",
            "thit-gia-cam-noi-tang",
            "ca-thuy-hai-san",
            "trung-whey",
            "ngu-coc-hat",
            "gia-vi-mam-dau",
        ):
            if slug in cat_ids:
                continue
            row = db.query(FoodCategory).filter(FoodCategory.slug == slug).first()
            if row:
                cat_ids[slug] = row.id

        for item in foods:
            slug = str(item.get("slug") or "").strip()
            if not slug:
                continue
            cat_slug_item = str(item.get("category_slug") or "gia-vi-mam-dau")
            if _should_skip_purged_food_seed(
                slug=slug,
                name_vi=str(item.get("name_vi") or ""),
                category_slug=cat_slug_item,
            ):
                continue
            serving_grams = float(item.get("serving_grams") or 100)
            kcal_100 = float(item["kcal_100g"])
            protein_100 = float(item["protein_100g"])
            carbs_100 = float(item["carbs_100g"])
            fat_100 = float(item["fat_100g"])
            scale = serving_grams / 100.0
            cover = (item.get("image_url") or "").strip().replace("\\", "/").lstrip("/") or f"foods/{slug}.jpg"
            if not (media_root / cover).is_file():
                cover = None
            cat_slug = cat_slug_item
            fields = {
                "name_vi": str(item["name_vi"]),
                "category_id": cat_ids.get(cat_slug),
                "serving_size": str(item.get("serving_size") or "100g"),
                "serving_grams": serving_grams,
                "calories": round(kcal_100 * scale, 2),
                "protein_g": round(protein_100 * scale, 2),
                "carbs_g": round(carbs_100 * scale, 2),
                "fat_g": round(fat_100 * scale, 2),
                "is_common": True,
                "tags": item.get("tags") or ["gia-vi"],
                "food_kind": "ingredient",
                "prep_state": item.get("prep_state") or "raw",
                "status": "active",
                "kcal_100g": kcal_100,
                "protein_100g": protein_100,
                "carbs_100g": carbs_100,
                "fat_100g": fat_100,
                "source_ref": item.get("source_ref") or "usda-vn-table",
                "confidence": str(item.get("confidence") or "estimated"),
                "macro_roles": item.get("macro_roles") or ["produce"],
                "meal_slots": item.get("meal_slots") or ["lunch", "dinner"],
                "ai_eligible": bool(item.get("ai_eligible", True)),
                "ai_priority": int(item.get("ai_priority") or 0),
                "is_complete_meal": False,
                "default_for_ai": bool(item.get("default_for_ai", False)),
            }
            if cover:
                fields["image_url"] = cover
            row = db.query(Food).filter(Food.slug == slug).first()
            if row is None:
                db.add(Food(slug=slug, created_at=now, **fields))
                db.flush()
                row = db.query(Food).filter(Food.slug == slug).first()
            else:
                for key, value in fields.items():
                    setattr(row, key, value)
            if row is None:
                continue
            db.query(FoodPortion).filter(FoodPortion.food_id == row.id).delete()
            portions = item.get("portions") or [
                {"label_vi": "100g", "grams": 100, "is_default": True, "sort_order": 0}
            ]
            for i, portion in enumerate(portions):
                db.add(
                    FoodPortion(
                        food_id=row.id,
                        label_vi=str(portion["label_vi"]),
                        grams=float(portion["grams"]),
                        is_default=bool(portion.get("is_default")),
                        sort_order=int(portion.get("sort_order") or i),
                    )
                )
        db.commit()


def ensure_pushup_challenge_sessions(engine: Engine) -> None:
    dialect = engine.dialect.name
    is_sqlite = dialect == "sqlite"
    schema_dir = PROJECT_ROOT / "schema" / ("sqlite" if is_sqlite else "postgresql")
    with engine.begin() as conn:
        if _table_exists(conn, "pushup_challenge_sessions", sqlite=is_sqlite):
            return
        _apply_schema_file(conn, schema_dir / "033_pushup_challenge_sessions.sql")


def ensure_bank_transfer_unpaid_totals_are_zero(engine: Engine) -> None:
    """Unpaid bank-transfer orders enter management at 0 VND until SePay matches."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "shop_orders", sqlite=is_sqlite):
            return
        conn.execute(
            text(
                """
                UPDATE shop_orders
                SET total_vnd = 0
                WHERE payment_method = 'bank_transfer'
                  AND payment_status = 'awaiting_transfer'
                  AND total_vnd <> 0
                """
            )
        )


def ensure_drop_ui_unreferenced_tables(engine: Engine) -> None:
    """Drop tables no longer read or written by the UI request path."""
    is_sqlite = engine.dialect.name == "sqlite"
    tables = (
        "meal_plan_items",
        "meal_plans",
        "shop_month_product_costs",
        "shop_month_costs",
        "oauth_accounts",
        "exports",
    )
    with engine.begin() as conn:
        for table in tables:
            if _table_exists(conn, table, sqlite=is_sqlite):
                conn.execute(text(f"DROP TABLE {table}"))


def ensure_drop_password_reset_tokens(engine: Engine) -> None:
    """Forgot-password tokens are no longer issued."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if _table_exists(conn, "password_reset_tokens", sqlite=is_sqlite):
            conn.execute(text("DROP TABLE IF EXISTS password_reset_tokens"))


def ensure_user_is_active(engine: Engine) -> None:
    """Staff accounts can be turned off without deleting the row."""
    sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "users", sqlite=sqlite):
            return
        if _has_column(conn, "users", "is_active", sqlite=sqlite):
            return
        ddl = (
            "ALTER TABLE users ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1"
            if sqlite
            else "ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE"
        )
        conn.execute(text(ddl))


def ensure_user_roles_normalized(engine: Engine) -> None:
    """Map leftover trainer/hlv → ctv. Do not coerce ctv down to user."""
    with engine.begin() as conn:
        if not _table_exists(conn, "users", sqlite=engine.dialect.name == "sqlite"):
            return
        conn.execute(text("UPDATE users SET role = 'ctv' WHERE role IN ('hlv', 'trainer')"))


def ensure_merge_hlv_into_ctv(engine: Engine) -> None:
    """Give every collaborator a promo row after trainer accounts fold into ctv."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "users", sqlite=is_sqlite):
            return
        conn.execute(text("UPDATE users SET role = 'ctv' WHERE role IN ('hlv', 'trainer')"))
        if not _table_exists(conn, "collaborator_promos", sqlite=is_sqlite):
            return
        conn.execute(
            text(
                """
                INSERT INTO collaborator_promos (user_id, code, discount_percent, created_at)
                SELECT u.id, NULL, 10, CURRENT_TIMESTAMP
                FROM users u
                WHERE u.role = 'ctv'
                  AND NOT EXISTS (
                    SELECT 1 FROM collaborator_promos p WHERE p.user_id = u.id
                  )
                """
            )
        )


def ensure_food_catalog_audit_cleanup(engine: Engine) -> None:
    """Repair catalog issues found in the 501-row active-foods audit.

    When seeds/foods_catalog_perfect_v1.xlsx is present, skip nutrient patches and
    dish scaling — the perfect catalog ensure that runs after this is authoritative.
    Still fills prep-state labels and the olive-oil category.
    """
    from sqlalchemy.orm import Session

    from app.models.entities import Food, FoodCategory
    from app.services.food_catalog_audit_cleanup import (
        NUTRIENT_100G_PATCHES,
        PREP_STATE_PATCHES,
        correct_inflated_dish_serving,
        scale_serving_from_100g,
        serving_to_100g,
    )

    perfect_xlsx = PROJECT_ROOT / "seeds" / "foods_catalog_perfect_v1.xlsx"
    perfect_present = perfect_xlsx.is_file()

    is_sqlite = engine.dialect.name == "sqlite"
    with engine.connect() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return

    with Session(engine) as db:
        # Nutrient / dish patches only when perfect catalog is absent.
        if not perfect_present:
            for slug, patch in NUTRIENT_100G_PATCHES.items():
                row = db.query(Food).filter(Food.slug == slug).first()
                if row is None:
                    continue
                kcal = float(patch["kcal_100g"])
                protein = float(patch["protein_100g"])
                carbs = float(patch["carbs_100g"])
                fat = float(patch["fat_100g"])
                serving_grams = float(patch.get("serving_grams") or 100)
                row.kcal_100g = kcal
                row.protein_100g = protein
                row.carbs_100g = carbs
                row.fat_100g = fat
                row.serving_size = str(patch.get("serving_size") or row.serving_size or "100g")
                row.serving_grams = serving_grams
                if patch.get("prep_state"):
                    row.prep_state = str(patch["prep_state"])
                if patch.get("confidence"):
                    row.confidence = str(patch["confidence"])
                if patch.get("source_ref"):
                    row.source_ref = str(patch["source_ref"])
                serving = scale_serving_from_100g(
                    kcal_100g=kcal,
                    protein_100g=protein,
                    carbs_100g=carbs,
                    fat_100g=fat,
                    serving_grams=serving_grams,
                )
                row.calories = serving["calories"]
                row.protein_g = serving["protein_g"]
                row.carbs_g = serving["carbs_g"]
                row.fat_g = serving["fat_g"]

            for slug, prep in PREP_STATE_PATCHES.items():
                row = db.query(Food).filter(Food.slug == slug).first()
                if row is not None:
                    row.prep_state = prep

            dish_q = db.query(Food).filter(
                Food.owner_user_id.is_(None),
                Food.food_kind == "dish",
            )
            for row in dish_q.all():
                src = (row.source_ref or "").lower()
                if "viet-nam-dishes" in src or row.prep_state is None:
                    row.prep_state = "cooked"
                if "viet-nam-dishes" not in src:
                    continue
                if row.slug in NUTRIENT_100G_PATCHES:
                    continue
                fixed = correct_inflated_dish_serving(
                    calories=float(row.calories or 0),
                    protein_g=float(row.protein_g or 0),
                    carbs_g=float(row.carbs_g or 0),
                    fat_g=float(row.fat_g or 0),
                    serving_grams=float(row.serving_grams or 400),
                )
                if fixed is None:
                    continue
                row.calories = fixed["calories"]
                row.protein_g = fixed["protein_g"]
                row.carbs_g = fixed["carbs_g"]
                row.fat_g = fixed["fat_g"]
                per100 = serving_to_100g(
                    calories=float(fixed["calories"] or 0),
                    protein_g=float(fixed["protein_g"] or 0),
                    carbs_g=float(fixed["carbs_g"] or 0),
                    fat_g=float(fixed["fat_g"] or 0),
                    serving_grams=float(row.serving_grams or 400),
                )
                row.kcal_100g = per100["kcal_100g"]
                row.protein_100g = per100["protein_100g"]
                row.carbs_100g = per100["carbs_100g"]
                row.fat_100g = per100["fat_100g"]
                row.confidence = "estimated"

        oil = db.query(Food).filter(Food.slug == "dau-oliu").first()
        oil_cat = (
            db.query(FoodCategory).filter(FoodCategory.slug == "gia-vi-mam-dau").first()
        )
        if oil is not None and oil_cat is not None:
            oil.category_id = oil_cat.id
            if oil.prep_state in (None, "raw"):
                oil.prep_state = "processed"

        db.commit()


def ensure_food_catalog_perfect_v1(engine: Engine) -> None:
    """Apply seeds/foods_catalog_perfect_v1.xlsx Master as catalog source of truth."""
    from sqlalchemy.orm import Session

    from app.services.food_catalog_perfect_import import (
        apply_perfect_catalog,
        default_perfect_xlsx_path,
        load_perfect_master_rows,
    )

    xlsx_path = default_perfect_xlsx_path(PROJECT_ROOT)
    if not xlsx_path.is_file():
        return

    is_sqlite = engine.dialect.name == "sqlite"
    with engine.connect() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return

    rows = load_perfect_master_rows(xlsx_path)
    if not rows:
        return

    with Session(engine) as db:
        apply_perfect_catalog(db, rows)


_EN_GLOSS_WORD = re.compile(r"[A-Za-z]{3,}")
_NAME_PAREN = re.compile(r"\s*\([^)]*\)")


def clean_food_name_vi(name: str | None) -> str:
    """Drop parentheticals that contain an English gloss. Keep Vietnamese-only notes."""
    text_name = str(name or "")

    def _drop_english_paren(match: re.Match[str]) -> str:
        if _EN_GLOSS_WORD.search(match.group(0)):
            return ""
        return match.group(0)

    cleaned = _NAME_PAREN.sub(_drop_english_paren, text_name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -/")
    return cleaned


def ensure_food_display_names(engine: Engine) -> None:
    """Strip English glosses from food names after the perfect catalog import."""
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return
        rows = conn.execute(text("SELECT id, name_vi FROM foods WHERE name_vi IS NOT NULL")).fetchall()
        for food_id, name_vi in rows:
            cleaned = clean_food_name_vi(name_vi)
            if not cleaned or cleaned == name_vi:
                continue
            conn.execute(
                text("UPDATE foods SET name_vi = :name WHERE id = :id"),
                {"name": cleaned, "id": food_id},
            )
        if _has_column(conn, "foods", "slug", sqlite=is_sqlite):
            conn.execute(
                text(
                    "UPDATE foods SET name_vi = :name "
                    "WHERE slug = 'trung-ga-lekima' AND name_vi <> :name"
                ),
                {"name": "Lekima"},
            )


def ensure_food_energy_alignment(engine: Engine) -> None:
    """Published kcal stays. 4P+4C+9F is not written onto foods."""
    del engine


def ensure_fruit_tags(engine: Engine) -> None:
    """Keep `trai-cay` on fruit rows so the Hoa quả picker chip is not empty."""
    from sqlalchemy.orm import Session
    from sqlalchemy.orm.attributes import flag_modified

    from app.models.entities import Food
    from app.services.food_picker_roles import (
        food_looks_like_fruit,
        fruit_slugs_from_catalog_v2,
        strip_fruit_place_name,
        with_fruit_tag,
    )

    is_sqlite = engine.dialect.name == "sqlite"
    with engine.connect() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return

    seed_slugs = fruit_slugs_from_catalog_v2()
    with Session(engine) as db:
        changed = False
        for row in (
            db.query(Food)
            .filter(Food.owner_user_id.is_(None), Food.status == "active")
            .all()
        ):
            slug = str(row.slug or "").strip()
            if slug not in seed_slugs and not food_looks_like_fruit(
                slug=slug, name_vi=row.name_vi, tags=row.tags
            ):
                continue
            new_tags = with_fruit_tag(row.tags)
            old = [str(t) for t in (row.tags or [])]
            if new_tags != old:
                row.tags = new_tags
                flag_modified(row, "tags")
                changed = True
            cleaned = strip_fruit_place_name(row.name_vi)
            prev = str(row.name_vi or "").strip()
            if cleaned and cleaned != prev:
                row.name_vi = cleaned
                changed = True
        if changed:
            db.commit()


def ensure_starchy_vegetable_aisle(engine: Engine) -> None:
    """Potatoes and corn stay on the produce shelf, but meals treat them as starch."""
    from sqlalchemy.orm import Session
    from sqlalchemy.orm.attributes import flag_modified

    from app.models.entities import Food, FoodCategory
    from app.services.food_picker_roles import is_starchy_vegetable

    is_sqlite = engine.dialect.name == "sqlite"
    with engine.connect() as conn:
        if not _foods_table_exists(conn, sqlite=is_sqlite):
            return
    with Session(engine) as db:
        produce = db.query(FoodCategory).filter(FoodCategory.slug == "rau-cu-qua").first()
        if produce is None:
            return
        changed = False
        for row in db.query(Food).filter(Food.owner_user_id.is_(None)).all():
            if not is_starchy_vegetable(slug=row.slug, name_vi=row.name_vi):
                continue
            if row.category_id != produce.id:
                row.category_id = produce.id
                changed = True
            roles = [str(r) for r in (row.macro_roles or []) if str(r) not in {"produce", "fruit"}]
            if "carb" not in roles:
                roles.append("carb")
            if roles != list(row.macro_roles or []):
                row.macro_roles = roles
                flag_modified(row, "macro_roles")
                changed = True
            tags = [str(t) for t in (row.tags or []) if str(t) not in {"produce", "rau", "fruit"}]
            if "carb" not in tags:
                tags.append("carb")
            if tags != [str(t) for t in (row.tags or [])]:
                row.tags = tags
                flag_modified(row, "tags")
                changed = True
        if changed:
            db.commit()


def ensure_dumbbell_kit_muscles(engine: Engine) -> None:
    """Pin deadlift to hamstrings and raise/fly rows to the matching shoulder head."""
    pins = (
        ("Dumbbell Deadlift", "hamstrings"),
        ("Dumbbell Front Raise", "shoulders-front"),
        ("Dumbbell Rear Delt Fly", "shoulders-rear"),
        ("Dumbbell Seated Rear Delt Fly", "shoulders-rear"),
    )
    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if not _table_exists(conn, "exercises", sqlite=is_sqlite):
            return
        if not _table_exists(conn, "muscle_groups", sqlite=is_sqlite):
            return
        for name_en, slug in pins:
            mg = conn.execute(
                text("SELECT id FROM muscle_groups WHERE slug = :slug"),
                {"slug": slug},
            ).fetchone()
            if mg is None:
                continue
            conn.execute(
                text(
                    "UPDATE exercises SET muscle_group_id = :mg "
                    "WHERE lower(name_en) = lower(:name)"
                ),
                {"mg": mg[0], "name": name_en},
            )

