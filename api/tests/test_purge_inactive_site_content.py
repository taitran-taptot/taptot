from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.base import Base
from app.models.entities import (
    AiGeneration,
    CookingPost,
    Equipment,
    Exercise,
    ExerciseEquipment,
    Food,
    FoodCategory,
    FoodPortion,
    KnowledgeArticle,
    MuscleGroup,
    ProductRedeemBatch,
    ProductRedeemCode,
    ShopProduct,
    SitePageMedia,
    User,
    UserDailyPlan,
    UserDailyPlanDay,
    UserDailyPlanExercise,
    UserDailyPlanMeal,
)
from scripts.purge_inactive_site_content import (
    PurgeBlockedError,
    assert_purge_allowed,
    is_local_database_url,
    media_rel_from_url,
    purge_inactive_site_content,
    referenced_rels_in_text,
)


def test_local_url_detection():
    assert is_local_database_url("sqlite:///:memory:")
    assert is_local_database_url("postgresql+psycopg://postgres:x@localhost:5432/taptot")
    assert is_local_database_url("postgresql+psycopg://postgres:x@127.0.0.1/taptot")
    assert not is_local_database_url(
        "postgresql+psycopg://postgres:x@db.example.com:5432/taptot"
    )


def test_assert_purge_blocks_production_without_flag():
    with pytest.raises(PurgeBlockedError, match="production"):
        assert_purge_allowed(
            "production",
            "postgresql+psycopg://postgres:x@localhost:5432/taptot",
            allow_remote=True,
        )


def test_assert_purge_blocks_remote_without_flag():
    with pytest.raises(PurgeBlockedError, match="localhost"):
        assert_purge_allowed(
            "development",
            "postgresql+psycopg://postgres:x@db.example.com:5432/taptot",
            allow_production=True,
        )


def test_assert_purge_allows_local_production_and_remote_when_flagged():
    assert_purge_allowed(
        "prod",
        "postgresql+psycopg://postgres:x@127.0.0.1:5432/taptot",
        allow_production=True,
    )
    assert_purge_allowed(
        "production",
        "postgresql+psycopg://postgres:x@db.example.com:5432/taptot",
        allow_remote=True,
        allow_production=True,
    )
    assert_purge_allowed(
        "development",
        "postgresql+psycopg://postgres:x@db.example.com:5432/taptot",
        allow_remote=True,
    )


def test_media_rel_strips_query_and_ignores_youtube():
    assert media_rel_from_url("foods/active.jpg?v=2") == "foods/active.jpg"
    assert media_rel_from_url("/media/equipment/site-hero.png?v=3") == "equipment/site-hero.png"
    assert media_rel_from_url("https://www.youtube.com/watch?v=EngW7tLk6R8") is None
    found = referenced_rels_in_text(
        [
            "![TDEE](/media/knowledge/published/a.png)",
            '["equipment/shop.png?v=1"]',
        ]
    )
    assert found == {"knowledge/published/a.png", "equipment/shop.png"}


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


def _touch(root, rel: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")


def _food(db, cat_id, now, *, slug, status, image_url, owner_user_id=None):
    row = Food(
        slug=slug,
        name_vi=slug,
        serving_size="100g",
        calories=100,
        protein_g=10,
        carbs_g=10,
        fat_g=1,
        tags=[],
        image_url=image_url,
        status=status,
        owner_user_id=owner_user_id,
        created_at=now,
        category_id=cat_id,
    )
    db.add(row)
    db.flush()
    return row


def _exercise(db, mg_id, now, *, name, active, video, owner_user_id=None):
    row = Exercise(
        name_vi=name,
        name_en=name,
        muscle_group_id=mg_id,
        exercise_type="main",
        difficulty=2,
        secondary_muscles=[],
        video_url=video,
        is_active=active,
        owner_user_id=owner_user_id,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.flush()
    return row


def _plan(db, now, *, title, token, user_id, gen_id, exercise_id, food_id):
    plan = UserDailyPlan(
        user_id=user_id,
        title_vi=title,
        source="ai",
        share_token=token,
        ai_generation_id=gen_id,
        created_at=now,
        updated_at=now,
    )
    db.add(plan)
    db.flush()
    day = UserDailyPlanDay(plan_id=plan.id, day_number=1, title_vi="Ngày 1")
    db.add(day)
    db.flush()
    db.add(
        UserDailyPlanExercise(
            plan_day_id=day.id,
            exercise_id=exercise_id,
            sort_order=0,
            sets=3,
            reps="8",
            rest_seconds=60,
            section="main",
        )
    )
    db.add(
        UserDailyPlanMeal(
            plan_day_id=day.id,
            meal_type="lunch",
            food_id=food_id,
            servings=1,
            sort_order=0,
        )
    )
    db.flush()
    return plan


def _seed(db, media):
    now = datetime.now(UTC)
    user_id = str(uuid4())
    db.add(
        User(
            id=user_id,
            email="dev@test.com",
            password_hash="x",
            display_name="Dev",
            role="user",
            created_at=now,
        )
    )
    mg = MuscleGroup(slug="chest", name_vi="Ngực", sort_order=0)
    cat = FoodCategory(slug="protein", name_vi="Đạm", sort_order=0)
    eq = Equipment(
        slug="dumbbell",
        name_vi="Tạ đơn",
        is_active=True,
        sort_order=0,
    )
    db.add_all([mg, cat, eq])
    db.flush()

    for rel in (
        "complete-exercise-library/active.mp4",
        "complete-exercise-library/retired-kept.mp4",
        "complete-exercise-library/retired-drop.mp4",
        "complete-exercise-library/private.mp4",
        "foods/active.jpg",
        "foods/deprecated-kept.jpg",
        "foods/deprecated-drop.jpg",
        "knowledge/published/a.png",
        "knowledge/draft/b.png",
        "equipment/dumbbell.png",
        "equipment/shop.png",
        "equipment/site-hero.png",
        "orphan.mp4",
    ):
        _touch(media, rel)
    meta = media / "complete-exercise-library-metadata"
    meta.mkdir(parents=True, exist_ok=True)
    (meta / "metadata.json").write_text("{}", encoding="utf-8")

    active_ex = _exercise(
        db, mg.id, now, name="Active Press", active=True, video="complete-exercise-library/active.mp4"
    )
    kept_inactive = _exercise(
        db,
        mg.id,
        now,
        name="Retired Kept",
        active=False,
        video="complete-exercise-library/retired-kept.mp4",
    )
    drop_inactive = _exercise(
        db,
        mg.id,
        now,
        name="Retired Drop",
        active=False,
        video="complete-exercise-library/retired-drop.mp4",
    )
    private = _exercise(
        db,
        mg.id,
        now,
        name="Private",
        active=True,
        video="complete-exercise-library/private.mp4",
        owner_user_id=user_id,
    )
    db.add(ExerciseEquipment(exercise_id=active_ex.id, equipment_id=eq.id))
    db.add(ExerciseEquipment(exercise_id=drop_inactive.id, equipment_id=eq.id))

    active_food = _food(
        db, cat.id, now, slug="active-food", status="active", image_url="foods/active.jpg?v=2"
    )
    kept_food = _food(
        db,
        cat.id,
        now,
        slug="deprecated-kept",
        status="deprecated",
        image_url="foods/deprecated-kept.jpg",
    )
    drop_food = _food(
        db,
        cat.id,
        now,
        slug="deprecated-drop",
        status="deprecated",
        image_url="foods/deprecated-drop.jpg",
    )
    owned_food = _food(
        db,
        cat.id,
        now,
        slug="owned-food",
        status="deprecated",
        image_url=None,
        owner_user_id=user_id,
    )
    db.add(FoodPortion(food_id=drop_food.id, label_vi="bat", grams=100, is_default=True, sort_order=0))

    shared = AiGeneration(user_id=user_id, output_data={"keep": True}, created_at=now)
    only = AiGeneration(user_id=user_id, output_data={"drop": True}, created_at=now)
    orphan = AiGeneration(user_id=user_id, output_data={"orphan": True}, created_at=now)
    db.add_all([shared, only, orphan])
    db.flush()

    nhapmon = _plan(
        db,
        now,
        title="Nhập môn",
        token="NhapMon",
        user_id=None,
        gen_id=shared.id,
        exercise_id=kept_inactive.id,
        food_id=kept_food.id,
    )
    redeem_plan = _plan(
        db,
        now,
        title="Lịch sản phẩm",
        token="san-pham",
        user_id=user_id,
        gen_id=shared.id,
        exercise_id=active_ex.id,
        food_id=active_food.id,
    )
    account = _plan(
        db,
        now,
        title="Lịch tài khoản",
        token=None,
        user_id=user_id,
        gen_id=only.id,
        exercise_id=active_ex.id,
        food_id=drop_food.id,
    )
    other = _plan(
        db,
        now,
        title="Lịch public khác",
        token="khac",
        user_id=user_id,
        gen_id=None,
        exercise_id=drop_inactive.id,
        food_id=active_food.id,
    )
    batch = ProductRedeemBatch(qty=1, created_at=now)
    db.add(batch)
    db.flush()
    code = ProductRedeemCode(batch_id=batch.id, code="TT-KEEP-PLAN", status="redeemed", plan_id=redeem_plan.id)
    db.add(code)

    db.add(
        CookingPost(
            slug="published-dish",
            title_vi="Món đăng",
            content_md="ok",
            cover_image_url="foods/active.jpg",
            is_published=True,
            ingredients=[],
            created_at=now,
            updated_at=now,
        )
    )
    db.add(
        CookingPost(
            slug="draft-dish",
            title_vi="Món nháp",
            content_md="draft",
            cover_image_url="knowledge/draft/b.png",
            is_published=False,
            ingredients=[],
            created_at=now,
            updated_at=now,
        )
    )
    db.add(
        KnowledgeArticle(
            slug="published-article",
            title_vi="Bài đăng",
            content_md="![TDEE](/media/knowledge/published/a.png)",
            is_published=True,
        )
    )
    db.add(
        KnowledgeArticle(
            slug="draft-article",
            title_vi="Bài nháp",
            content_md="nháp",
            is_published=False,
        )
    )
    db.add(
        ShopProduct(
            slug="ta-don",
            name_vi="Tạ đơn",
            price_vnd=1000,
            image_url="equipment/shop.png?v=1",
            is_active=True,
            created_at=now,
            updated_at=now,
        )
    )
    db.add(
        SitePageMedia(
            id=1,
            home_challenge_youtube_id="EngW7tLk6R8",
            shop_guide_youtube_id="EngW7tLk6R8",
            service_lo_trinh_image_url="/media/equipment/site-hero.png?v=3",
            updated_at=now,
        )
    )
    db.commit()
    return {
        "user_id": user_id,
        "nhapmon_id": nhapmon.id,
        "redeem_plan_id": redeem_plan.id,
        "account_id": account.id,
        "other_id": other.id,
        "code_id": code.id,
        "shared_gen": shared.id,
        "only_gen": only.id,
        "orphan_gen": orphan.id,
        "active_ex": active_ex.id,
        "kept_inactive": kept_inactive.id,
        "drop_inactive": drop_inactive.id,
        "private": private.id,
        "active_food": active_food.id,
        "kept_food": kept_food.id,
        "drop_food": drop_food.id,
        "owned_food": owned_food.id,
        "eq_id": eq.id,
    }


def test_dry_run_does_not_delete(tmp_path):
    db = _session()
    media = tmp_path / "media"
    ids = _seed(db, media)
    purged = tmp_path / "purged.json"
    result = purge_inactive_site_content(
        db,
        execute=False,
        media_root=media,
        purged_slugs_path=purged,
    )
    assert result["dry_run"] is True
    assert result["kept_plans"] == 2
    assert result["deleted"]["user_daily_plans"] == 2
    assert result["deleted"]["foods"] == 1
    assert result["purged_food_slugs"] == ["deprecated-drop"]
    assert db.query(UserDailyPlan).count() == 4
    assert (media / "orphan.mp4").is_file()
    assert not purged.exists()
    assert db.query(UserDailyPlan).filter(UserDailyPlan.id == ids["account_id"]).count() == 1


def test_execute_keeps_public_rows_and_deletes_the_rest(tmp_path):
    db = _session()
    media = tmp_path / "media"
    ids = _seed(db, media)
    purged = tmp_path / "purged.json"
    result = purge_inactive_site_content(
        db,
        execute=True,
        media_root=media,
        purged_slugs_path=purged,
    )
    assert result["dry_run"] is False
    assert result["kept_plans"] == 2
    assert result["deleted"]["user_daily_plans"] == 2
    assert result["deleted"]["ai_generations"] == 1
    assert result["deleted"]["exercises"] == 2
    assert result["deleted"]["foods"] == 1
    assert result["deleted"]["cooking_posts"] == 1
    assert result["deleted"]["knowledge_articles"] == 1

    remaining_tokens = {
        (row.share_token or "").lower()
        for row in db.query(UserDailyPlan).all()
    }
    assert remaining_tokens == {"nhapmon", "san-pham"}
    assert db.query(UserDailyPlan).filter(UserDailyPlan.id == ids["account_id"]).count() == 0
    assert db.query(UserDailyPlan).filter(UserDailyPlan.id == ids["other_id"]).count() == 0
    code = db.get(ProductRedeemCode, ids["code_id"])
    assert code.plan_id == ids["redeem_plan_id"]
    assert db.get(AiGeneration, ids["shared_gen"]) is not None
    assert db.get(AiGeneration, ids["orphan_gen"]) is not None
    assert db.get(AiGeneration, ids["only_gen"]) is None

    assert db.get(Exercise, ids["active_ex"]) is not None
    assert db.get(Exercise, ids["kept_inactive"]) is not None
    assert db.get(Exercise, ids["drop_inactive"]) is None
    assert db.get(Exercise, ids["private"]) is None
    assert (
        db.query(ExerciseEquipment)
        .filter(ExerciseEquipment.exercise_id == ids["drop_inactive"])
        .count()
        == 0
    )
    assert (
        db.query(ExerciseEquipment)
        .filter(ExerciseEquipment.exercise_id == ids["active_ex"])
        .count()
        == 1
    )

    assert db.get(Food, ids["active_food"]) is not None
    assert db.get(Food, ids["kept_food"]) is not None
    assert db.get(Food, ids["owned_food"]) is not None
    assert db.get(Food, ids["drop_food"]) is None
    assert db.query(FoodPortion).count() == 0
    assert db.query(CookingPost).filter(CookingPost.slug == "published-dish").count() == 1
    assert db.query(CookingPost).filter(CookingPost.slug == "draft-dish").count() == 0
    assert db.query(KnowledgeArticle).filter(KnowledgeArticle.slug == "published-article").count() == 1
    assert db.query(KnowledgeArticle).filter(KnowledgeArticle.slug == "draft-article").count() == 0
    assert db.query(User).filter(User.id == ids["user_id"]).count() == 1
    assert db.query(ShopProduct).count() == 1

    kept_files = [
        "complete-exercise-library/active.mp4",
        "complete-exercise-library/retired-kept.mp4",
        "foods/active.jpg",
        "foods/deprecated-kept.jpg",
        "knowledge/published/a.png",
        "equipment/shop.png",
        "equipment/site-hero.png",
        "complete-exercise-library-metadata/metadata.json",
    ]
    for rel in kept_files:
        assert (media / rel).is_file(), rel
    for rel in (
        "complete-exercise-library/retired-drop.mp4",
        "complete-exercise-library/private.mp4",
        "foods/deprecated-drop.jpg",
        "knowledge/draft/b.png",
        "equipment/dumbbell.png",
        "orphan.mp4",
    ):
        assert not (media / rel).exists(), rel

    saved = purged.read_text(encoding="utf-8")
    assert "deprecated-drop" in saved
    assert "deprecated-kept" not in saved
