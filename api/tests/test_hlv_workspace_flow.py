"""One collaborator account: promo, private exercises, a plan, and catalog macros."""

from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.security import Role, hash_password
from app.main import create_app
from app.models.base import Base
from app.models.entities import CollaboratorPromo, MuscleGroup, User


def _client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    return TestClient(app), SessionLocal


def test_hlv_workspace_covers_promo_exercises_plan_and_food_macros():
    client, SessionLocal = _client()
    now = datetime.now(UTC)
    db = SessionLocal()
    user = User(
        id=str(uuid4()),
        email="hlv.flow@example.com",
        password_hash=hash_password("Secret12"),
        display_name="HLV Flow",
        role=Role.CTV.value,
        is_active=True,
        created_at=now,
    )
    muscle = MuscleGroup(slug="nguc-flow", name_vi="Ngực", sort_order=1)
    db.add_all([user, muscle])
    db.flush()
    db.add(
        CollaboratorPromo(
            user_id=user.id,
            code="HLVFLOW",
            discount_percent=10,
            created_at=now,
            code_created_at=now,
        )
    )
    db.commit()
    muscle_id = muscle.id
    db.close()

    logged = client.post(
        "/api/v1/auth/login",
        json={"email": "hlv.flow@example.com", "password": "Secret12"},
    )
    assert logged.status_code == 200, logged.text
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200, me.text
    assert me.json()["role"] == "ctv"
    assert me.json()["email"] == "hlv.flow@example.com"

    promo = client.get("/api/v1/collaborator/promo")
    assert promo.status_code == 200, promo.text
    assert promo.json()["code"] == "HLVFLOW"
    assert promo.json()["discount_percent"] == 10

    for name, kind in (("Alpha flow", "main"), ("Zeta flow", "cardio")):
        created = client.post(
            "/api/v1/my-exercises",
            json={"name_vi": name, "muscle_group_id": muscle_id, "exercise_type": kind},
        )
        assert created.status_code == 201, created.text

    paged = client.get("/api/v1/my-exercises?page=1&page_size=1")
    assert paged.status_code == 200, paged.text
    assert paged.json()["total"] == 2
    assert paged.json()["pages"] >= 2

    found = client.get("/api/v1/my-exercises?q=alpha")
    assert [item["name_vi"] for item in found.json()["items"]] == ["Alpha flow"]

    named = client.get("/api/v1/my-exercises?sort=name")
    assert [item["name_vi"] for item in named.json()["items"]] == ["Alpha flow", "Zeta flow"]

    bad_sort = client.get("/api/v1/my-exercises?sort=nope")
    assert bad_sort.status_code == 400

    plan = client.post(
        "/api/v1/my-plans",
        json={"title_vi": "Lịch HLV flow", "source": "manual", "duration_weeks": 1, "day_count": 1, "days": []},
    )
    assert plan.status_code == 201, plan.text
    plan_id = plan.json()["id"]

    food = client.post(
        "/api/v1/admin/foods",
        json={
            "name_vi": "Cơm flow",
            "kcal_100g": 130,
            "protein_100g": 2.7,
            "carbs_100g": 28,
            "fat_100g": 0.3,
        },
    )
    assert food.status_code == 201, food.text
    food_id = food.json()["id"]
    assert food.json()["image_url"] is None

    updated = client.put(
        f"/api/v1/my-plans/{plan_id}/content",
        json={
            "sync_days": True,
            "days": [
                {
                    "day_number": 1,
                    "title_vi": "Ngày 1",
                    "exercises": [],
                    "meals": [{"food_id": food_id, "meal_type": "lunch", "servings": 1}],
                },
                {"day_number": 2, "title_vi": "Ngày 2", "exercises": [], "meals": []},
            ],
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["day_count"] == 2
    assert body["days"][0]["meals"][0]["food_id"] == food_id

    macros = client.patch(
        f"/api/v1/admin/foods/{food_id}",
        json={"kcal_100g": 140, "protein_100g": 3.1},
    )
    assert macros.status_code == 200, macros.text
    assert macros.json()["kcal_100g"] == 140
    assert macros.json()["protein_100g"] == 3.1
    assert macros.json()["name_vi"] == "Cơm flow"
    assert macros.json()["image_url"] is None

    image = client.patch(
        f"/api/v1/admin/foods/{food_id}",
        json={"image_url": "/uploads/doi-anh.png"},
    )
    assert image.status_code == 403, image.text

    client.cookies.clear()
    guest_exercises = client.get("/api/v1/my-exercises")
    assert guest_exercises.status_code == 401, guest_exercises.text
    guest_food = client.patch(
        f"/api/v1/admin/foods/{food_id}",
        json={"kcal_100g": 99},
    )
    assert guest_food.status_code == 401, guest_food.text
