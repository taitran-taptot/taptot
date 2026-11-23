import json
from datetime import UTC, datetime

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.base import Base
from app.models.entities import Exercise, MuscleGroup
from app.services import complete_exercise_library_seed as seed_mod
from app.services.complete_exercise_library_seed import (
    _should_create_catalog_exercise,
    seed_complete_exercise_library,
)


def test_create_rule_skips_inactive_and_keeps_live_no_video_names():
    assert _should_create_catalog_exercise(
        stays_public=True, name_en="Dumbbell Squat", has_video=True
    )
    assert _should_create_catalog_exercise(
        stays_public=True, name_en="Band Squat", has_video=False
    )
    assert not _should_create_catalog_exercise(
        stays_public=False, name_en="Barbell Bench Press", has_video=True
    )
    assert not _should_create_catalog_exercise(
        stays_public=False, name_en="Inverted Row", has_video=True
    )
    assert not _should_create_catalog_exercise(
        stays_public=False, name_en="Band Pull-Apart", has_video=False
    )
    assert not _should_create_catalog_exercise(
        stays_public=True, name_en="Dumbbell Curl", has_video=False
    )


def _session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_seed_does_not_reinsert_inactive_library_rows(tmp_path, monkeypatch):
    media = tmp_path / "media"
    video_dir = media / "complete-exercise-library"
    video_dir.mkdir(parents=True)
    for name in ("dumbbell-squat.mp4", "barbell-bench.mp4", "inverted-row.mp4"):
        (video_dir / name).write_bytes(b"v")
    meta = media / "complete-exercise-library-metadata" / "metadata.json"
    meta.parent.mkdir(parents=True)
    meta.write_text(
        json.dumps(
            [
                {
                    "slug": "dumbbell-squat",
                    "name": "Dumbbell Squat",
                    "videoFile": "dumbbell-squat.mp4",
                    "equipment": ["dumbbell"],
                    "primaryMuscles": ["quadriceps"],
                    "movementPattern": ["squat"],
                    "difficulty": "beginner",
                },
                {
                    "slug": "barbell-bench",
                    "name": "Barbell Bench Press",
                    "videoFile": "barbell-bench.mp4",
                    "equipment": ["barbell"],
                    "primaryMuscles": ["chest"],
                    "movementPattern": ["push"],
                    "difficulty": "beginner",
                },
                {
                    "slug": "inverted-row",
                    "name": "Inverted Row",
                    "videoFile": "inverted-row.mp4",
                    "equipment": ["dumbbell"],
                    "primaryMuscles": ["back"],
                    "movementPattern": ["pull"],
                    "difficulty": "beginner",
                },
                {
                    "slug": "band-squat",
                    "name": "Band Squat",
                    "videoFile": "missing-band-squat.mp4",
                    "equipment": ["band"],
                    "primaryMuscles": ["quadriceps"],
                    "movementPattern": ["squat"],
                    "difficulty": "beginner",
                },
                {
                    "slug": "band-pull-apart",
                    "name": "Band Pull-Apart",
                    "videoFile": "",
                    "equipment": ["band"],
                    "primaryMuscles": ["shoulders"],
                    "movementPattern": ["pull"],
                    "difficulty": "beginner",
                },
                {
                    "slug": "dumbbell-curl",
                    "name": "Dumbbell Curl",
                    "videoFile": "missing-curl.mp4",
                    "equipment": ["dumbbell"],
                    "primaryMuscles": ["biceps"],
                    "movementPattern": ["pull"],
                    "difficulty": "beginner",
                },
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(seed_mod, "_meta_path", lambda: meta)
    monkeypatch.setattr(seed_mod, "_media_root", lambda: media)
    monkeypatch.setattr(seed_mod, "_copy_by_name", lambda: {})

    db = _session()
    for slug in (
        "quads",
        "chest-mid",
        "core-upper",
        "back-lats",
        "back-middle",
        "shoulders-lateral",
        "biceps",
        "hamstrings",
        "glutes",
    ):
        db.add(MuscleGroup(slug=slug, name_vi=slug, sort_order=0))
    db.commit()

    created = seed_complete_exercise_library(db)
    db.commit()
    names = {row.name_en for row in db.query(Exercise).all()}
    assert created == 2
    assert names == {"Dumbbell Squat", "Band Squat"}
    squat = db.query(Exercise).filter(Exercise.name_en == "Dumbbell Squat").one()
    assert squat.is_active is True

    now = datetime.now(UTC).replace(tzinfo=None)
    core = db.query(MuscleGroup).filter(MuscleGroup.slug == "core-upper").one()
    db.add(
        Exercise(
            name_vi="Inverted Row",
            name_en="Inverted Row",
            muscle_group_id=core.id,
            exercise_type="main",
            difficulty=2,
            secondary_muscles=[],
            notes_vi="seed:cel:inverted-row",
            video_url="complete-exercise-library/inverted-row.mp4",
            is_active=False,
            created_at=now,
            updated_at=now,
        )
    )
    db.commit()

    seed_complete_exercise_library(db)
    db.commit()
    rows = db.query(Exercise).all()
    names = {row.name_en for row in rows}
    assert names == {"Dumbbell Squat", "Band Squat", "Inverted Row"}
    kept = db.query(Exercise).filter(Exercise.name_en == "Inverted Row").one()
    assert kept.is_active is False
    assert db.query(Exercise).filter(Exercise.name_en == "Barbell Bench Press").count() == 0
