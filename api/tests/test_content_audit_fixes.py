"""Fixes from FULL-CONTENT-DATA-AUDIT: Vietnamese cues, bar links, lekima name."""

from datetime import UTC, datetime

from sqlalchemy import create_engine, text

from app.core.migrations.ensures import ensure_food_display_names
from app.services.exercise_copy_seed import (
    apply_common_mistake_overrides,
    link_pullup_bar_exercises,
    load_common_mistake_overrides,
)


def test_mistake_overrides_cover_the_audited_english_rows():
    rows = load_common_mistake_overrides()
    assert len(rows) == 114
    assert "đạp" in rows["272"].lower()
    assert "đạp" in rows["275"].lower()
    assert "groin" not in rows["272"].lower()
    assert "hông sệ" in rows["466"].lower()
    assert "xà" not in rows["466"].lower()


def test_apply_mistakes_and_link_pullup_bar():
    engine = create_engine("sqlite:///:memory:")
    now = datetime.now(UTC).isoformat()
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE exercises (
                    id INTEGER PRIMARY KEY,
                    name_vi TEXT NOT NULL,
                    name_en TEXT,
                    common_mistakes_vi TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE equipment (
                    id INTEGER PRIMARY KEY,
                    slug TEXT NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE exercise_equipment (
                    exercise_id INTEGER NOT NULL,
                    equipment_id INTEGER NOT NULL
                )
                """
            )
        )
        conn.execute(text("INSERT INTO equipment (id, slug) VALUES (1, 'pull-up-bar')"))
        conn.execute(
            text(
                """
                INSERT INTO exercises (id, name_vi, name_en, common_mistakes_vi, updated_at)
                VALUES
                    (466, 'Chống đẩy', 'Push Up', 'Letting the hips sag', :now),
                    (464, 'Hít xà', 'Pull Ups', 'Kipping the legs', :now),
                    (9, 'Giữ nguyên', 'Other', 'Đã là tiếng Việt', :now)
                """
            ),
            {"now": now},
        )
        assert apply_common_mistake_overrides(conn) == 2
        assert link_pullup_bar_exercises(conn) == 1
        push = conn.execute(
            text("SELECT common_mistakes_vi FROM exercises WHERE id = 466")
        ).scalar()
        other = conn.execute(
            text("SELECT common_mistakes_vi FROM exercises WHERE id = 9")
        ).scalar()
        linked = conn.execute(
            text(
                """
                SELECT q.slug FROM exercise_equipment ee
                JOIN equipment q ON q.id = ee.equipment_id
                JOIN exercises e ON e.id = ee.exercise_id
                WHERE e.name_en = 'Pull Ups'
                """
            )
        ).scalar()
    assert "hông sệ" in push
    assert other == "Đã là tiếng Việt"
    assert linked == "pull-up-bar"
    with engine.begin() as conn:
        assert apply_common_mistake_overrides(conn) == 0
        assert link_pullup_bar_exercises(conn) == 0


def test_lekima_display_name_drops_egg_word():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE foods (
                    id INTEGER PRIMARY KEY,
                    slug TEXT,
                    name_vi TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                "INSERT INTO foods (id, slug, name_vi) VALUES (329, 'trung-ga-lekima', 'Trứng gà / Lekima')"
            )
        )
    ensure_food_display_names(engine)
    with engine.begin() as conn:
        name = conn.execute(text("SELECT name_vi FROM foods WHERE slug = 'trung-ga-lekima'")).scalar()
    assert name == "Lekima"
    assert "trứng gà" not in name.lower()
