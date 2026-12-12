"""One guest walks the public shop, order tracking, activation code, and plan link."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.database import get_db
from app.services.gen_queue import get_db_for_generate
from app.core.security import Role, hash_password
from app.main import create_app
from app.models.base import Base
from app.models.entities import (
    CookingPost,
    Exercise,
    Food,
    KnowledgeArticle,
    MuscleGroup,
    ProductRedeemCode,
    ShopProduct,
    User,
    UserDailyPlan,
)

PHONE = "0901234567"
IDEMPOTENCY = "customer-flow-0001"


def _app_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_db_for_generate] = override_db
    return TestClient(app), Session


def _seed(Session) -> int:
    now = datetime.now(UTC)
    db = Session()
    db.add(
        User(
            id=str(uuid4()),
            email="khach@example.com",
            password_hash=hash_password("Secret12"),
            display_name="Khach",
            role=Role.USER.value,
            created_at=now,
        )
    )
    muscle = MuscleGroup(slug="nguc", name_vi="Ngực", sort_order=1)
    db.add(muscle)
    db.flush()
    product = ShopProduct(
        slug="day-khang-luc-khach",
        name_vi="Dây kháng lực",
        price_vnd=150000,
        stock_qty=5,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    hidden = ShopProduct(
        slug="ta-an",
        name_vi="Tạ đã ẩn",
        price_vnd=100000,
        stock_qty=5,
        is_active=False,
        created_at=now,
        updated_at=now,
    )
    db.add_all(
        [
            product,
            hidden,
            Exercise(
                name_vi="Hít đất khách",
                name_en="Push up",
                muscle_group_id=muscle.id,
                exercise_type="main",
                venue="home",
                difficulty=1,
                secondary_muscles=[],
                is_active=True,
                created_at=now,
                updated_at=now,
            ),
            Food(
                slug="uc-ga-khach",
                name_vi="Ức gà khách",
                serving_size="100g",
                calories=110,
                protein_g=23,
                carbs_g=0,
                fat_g=2,
                tags=[],
                macro_roles=[],
                meal_slots=[],
                status="active",
                created_at=now,
            ),
            CookingPost(
                slug="canh-khach",
                title_vi="Canh khách",
                content_md="Nấu canh.",
                is_published=True,
                published_at=now,
                sort_order=1,
                servings=2,
                ingredients=[],
                created_at=now,
                updated_at=now,
            ),
            KnowledgeArticle(
                slug="bai-khach",
                title_vi="Bài cho khách",
                content_md="Nội dung",
                sort_order=1,
                is_published=True,
            ),
        ]
    )
    db.commit()
    product_id = int(product.id)
    db.close()
    return product_id


def _ship(product_id: int) -> dict:
    return {
        "recipient_name": "Nguyen Van A",
        "phone": PHONE,
        "province_code": "01",
        "province_name": "Ha Noi",
        "district_name": "Ba Dinh",
        "ward_code": "0001",
        "ward_name": "Phuc Xa",
        "address_line": "12 Pho Hue",
        "payment_method": "cod",
        "items": [{"product_id": product_id, "quantity": 1}],
    }


def _stub_plan(db, user_id, payload, commit=True, include_detail=False):
    del payload, include_detail
    now = datetime.now(UTC)
    plan = UserDailyPlan(
        user_id=user_id,
        title_vi="Lịch khách",
        source="ai",
        created_at=now,
        updated_at=now,
    )
    db.add(plan)
    if commit:
        db.commit()
    else:
        db.flush()
    db.refresh(plan)
    return {
        "plan_id": plan.id,
        "plan": {"id": plan.id, "title_vi": plan.title_vi, "source": "ai"},
    }


def test_customer_browses_buys_tracks_and_opens_plan(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(get_settings(), "require_redeem_code_for_generate", True)
    monkeypatch.setattr("app.api.v1.ai.generate_workout", _stub_plan)
    client, Session = _app_client()
    product_id = _seed(Session)

    legal = client.get("/api/v1/site/legal/dieu-khoan")
    assert legal.status_code == 200, legal.text
    assert legal.json()["slug"] == "dieu-khoan"
    assert client.get("/api/v1/site/faqs").status_code == 200
    assert client.get("/api/v1/site/page-media").status_code == 200

    exercises = client.get("/api/v1/search/exercises", params={"q": "Hít đất khách"})
    assert exercises.status_code == 200, exercises.text
    assert exercises.json()["items"][0]["name_vi"] == "Hít đất khách"
    foods = client.get("/api/v1/search/foods", params={"q": "Ức gà khách"})
    assert foods.status_code == 200, foods.text
    assert foods.json()["items"][0]["name_vi"] == "Ức gà khách"
    cooking = client.get("/api/v1/cooking-posts/canh-khach")
    assert cooking.status_code == 200, cooking.text
    assert cooking.json()["title_vi"] == "Canh khách"
    article = client.get("/api/v1/knowledge-articles")
    assert article.status_code == 200, article.text
    assert [row["slug"] for row in article.json()["items"]] == ["bai-khach"]

    shop = client.get("/api/v1/shop/products")
    assert shop.status_code == 200, shop.text
    assert "taptot_guest" in client.cookies
    slugs = [item["slug"] for item in shop.json()["items"]]
    assert slugs == ["day-khang-luc-khach"]
    detail = client.get("/api/v1/shop/products/slug/day-khang-luc-khach")
    assert detail.status_code == 200, detail.text
    assert detail.json()["price_vnd"] == 150000
    assert detail.json()["stock_qty"] == 5
    hidden = client.get("/api/v1/shop/products/slug/ta-an")
    assert hidden.status_code == 404, hidden.text

    cart = client.post("/api/v1/shop/cart/items", json={"product_id": product_id, "quantity": 1})
    assert cart.status_code == 401, cart.text

    bare = TestClient(client.app)
    missing_cookie = bare.post(
        "/api/v1/shop/orders",
        json=_ship(product_id),
        headers={"Idempotency-Key": IDEMPOTENCY},
    )
    assert missing_cookie.status_code == 409, missing_cookie.text
    assert missing_cookie.json()["code"] == "guest_cookie_required"
    assert "taptot_guest" in bare.cookies

    order = bare.post(
        "/api/v1/shop/orders",
        json=_ship(product_id),
        headers={"Idempotency-Key": IDEMPOTENCY},
    )
    assert order.status_code == 201, order.text
    assert order.headers["idempotency-replayed"] == "false"
    body = order.json()
    assert body["user_id"] is None
    assert body["payment_method"] == "cod"
    assert body["payment_status"] == "cod"
    assert body["order_status"] == "awaiting_confirm"
    assert body["public_code"].startswith("TAPTOT-")
    assert body["total_vnd"] == 150000
    assert body["items"][0]["name_vi"] == "Dây kháng lực"
    assert "gift_codes" not in body
    public_code = body["public_code"]

    replay = bare.post(
        "/api/v1/shop/orders",
        json=_ship(product_id),
        headers={"Idempotency-Key": IDEMPOTENCY},
    )
    assert replay.status_code == 201, replay.text
    assert replay.headers["idempotency-replayed"] == "true"
    assert replay.json()["public_code"] == public_code
    left = client.get("/api/v1/shop/products/slug/day-khang-luc-khach")
    assert left.json()["stock_qty"] == 4

    wrong = client.post(
        "/api/v1/shop/orders/track",
        json={"phone": "0999999999", "public_code": public_code},
    )
    assert wrong.status_code == 404, wrong.text
    tracked = client.post(
        "/api/v1/shop/orders/track",
        json={"phone": PHONE, "public_code": public_code},
    )
    assert tracked.status_code == 200, tracked.text
    assert tracked.json()["public_code"] == public_code
    assert tracked.json()["items"][0]["quantity"] == 1
    assert "gift_codes" not in tracked.json()

    db = Session()
    code = (
        db.query(ProductRedeemCode)
        .filter(ProductRedeemCode.order_id == body["id"])
        .one()
        .code
    )
    db.close()
    looked = client.get("/api/v1/shop/redeem-codes/lookup", params={"code": code})
    assert looked.status_code == 200, looked.text
    assert looked.json()["valid"] is True
    assert looked.json()["status"] == "unused"
    assert looked.json()["product_name_vi"] == "Dây kháng lực"
    bad_code = client.get("/api/v1/shop/redeem-codes/lookup", params={"code": "TT-NOPE-XXXX"})
    assert bad_code.json()["valid"] is False

    blocked = client.post(
        "/api/v1/ai/generate-workout-schedule",
        json={
            "goal": "maintain",
            "gender": "male",
            "age": 28,
            "height_cm": 170,
            "weight_kg": 70,
            "activity": "moderate",
            "sessions_per_week": 3,
            "session_minutes": 45,
            "location": "home",
            "experience_level": 1,
            "duration_weeks": 4,
            "challenge_100_days": True,
            "equipment_list": ["dumbbell"],
        },
    )
    assert blocked.status_code == 403, blocked.text

    opened = client.post(
        "/api/v1/ai/generate-workout-schedule",
        json={
            "goal": "maintain",
            "gender": "male",
            "age": 28,
            "height_cm": 170,
            "weight_kg": 70,
            "activity": "moderate",
            "sessions_per_week": 3,
            "session_minutes": 45,
            "location": "home",
            "experience_level": 1,
            "duration_weeks": 4,
            "challenge_100_days": True,
            "equipment_list": ["dumbbell"],
            "redeem_code": code,
        },
    )
    assert opened.status_code == 200, opened.text
    assert opened.json()["code_applied"] is True
    assert opened.json()["view_path"] == f"/lich/{code}"
    used = client.get("/api/v1/shop/redeem-codes/lookup", params={"code": code})
    assert used.json()["valid"] is False
    assert used.json()["status"] == "redeemed"
    shared = client.get(f"/api/v1/plans/share/{code}")
    assert shared.status_code == 200, shared.text
    assert shared.json()["title_vi"] == "Lịch khách"
    assert shared.json()["is_guest"] is True
    again = client.post(
        "/api/v1/ai/generate-workout-schedule",
        json={
            "goal": "maintain",
            "gender": "male",
            "age": 28,
            "height_cm": 170,
            "weight_kg": 70,
            "experience_level": 1,
            "duration_weeks": 4,
            "challenge_100_days": True,
            "equipment_list": ["dumbbell"],
            "redeem_code": code,
        },
    )
    assert again.status_code == 403, again.text

    for path in (
        "/api/v1/my-plans",
        "/api/v1/admin/stats",
        "/api/v1/admin/shop/orders",
        "/api/v1/admin/trainer-contacts",
    ):
        denied = client.get(path)
        assert denied.status_code == 401, f"{path} {denied.text}"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "khach@example.com", "password": "Secret12"},
    )
    assert login.status_code == 403, login.text

    lead = client.post(
        "/api/v1/contact/trainer",
        json={
            "full_name": "Nguyen Van A",
            "phone_zalo": PHONE,
            "goal": "lose_fat",
            "message": "Tập buổi tối",
        },
    )
    assert lead.status_code == 201, lead.text
    assert client.get("/api/v1/admin/trainer-contacts").status_code == 401
