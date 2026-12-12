"""P1 admin catalog: equipment, FAQ, cooking, knowledge, exercises, products, upload, leads."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.security import Role, create_access_token, hash_password
from app.main import create_app
from app.models.base import Base
from app.models.entities import (
    Equipment,
    KnowledgeArticle,
    MuscleGroup,
    TrainerContactRequest,
    User,
)
from app.services.shop_service import ShopService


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
    return TestClient(app), Session


def _add_user(Session, *, email: str, role: str, password: str = "Secret12") -> str:
    uid = str(uuid4())
    db = Session()
    db.add(
        User(
            id=uid,
            email=email,
            password_hash=hash_password(password),
            display_name=email.split("@")[0],
            role=role,
            created_at=datetime.now(UTC),
        )
    )
    db.commit()
    db.close()
    return uid


def _bearer(user_id: str, role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, role)}"}


def _admin_cookie(client: TestClient) -> TestClient:
    admin = TestClient(client.app)
    login = admin.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "Secret12"},
    )
    assert login.status_code == 200, login.text
    return admin


def _step_up(admin: TestClient) -> None:
    confirm = admin.post("/api/v1/auth/confirm-password", json={"password": "Secret12"})
    assert confirm.status_code == 200, confirm.text


def _assert_step_up(response) -> None:
    assert response.status_code == 403, response.text
    assert response.json().get("code") == "admin_step_up"


def test_p1_admin_equipment_create_rename_and_deactivate():
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    admin = _admin_cookie(client)
    body = {
        "slug": "day-p1",
        "name_vi": "Dây P1",
        "category": "band",
        "is_active": True,
        "sort_order": 1,
    }
    _assert_step_up(admin.post("/api/v1/equipment", json=body))
    _step_up(admin)

    created = admin.post("/api/v1/equipment", json=body)
    assert created.status_code == 201, created.text
    equipment_id = created.json()["id"]
    renamed = admin.patch(
        f"/api/v1/equipment/{equipment_id}",
        json={"name_vi": "Dây đã sửa", "slug": "day-da-sua"},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name_vi"] == "Dây đã sửa"
    assert renamed.json()["slug"] == "day-da-sua"
    off = admin.patch(f"/api/v1/equipment/{equipment_id}", json={"is_active": False})
    assert off.status_code == 200, off.text
    assert off.json()["is_active"] is False

    listed = client.get("/api/v1/equipment", params={"slug": "day-da-sua"})
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["is_active"] is False
    assert listed.json()["items"][0]["name_vi"] == "Dây đã sửa"


def test_p1_admin_faq_create_update_delete_shows_on_public_page():
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    admin = _admin_cookie(client)
    body = {
        "question": "Tập mấy buổi một tuần?",
        "answer": "Ba buổi.",
        "sort_order": 1,
    }
    _assert_step_up(admin.post("/api/v1/admin/site/faqs", json=body))
    _step_up(admin)

    created = admin.post("/api/v1/admin/site/faqs", json=body)
    assert created.status_code == 200, created.text
    faq_id = created.json()["id"]
    public = client.get("/api/v1/site/faqs")
    assert public.status_code == 200, public.text
    assert public.json()["items"] == [
        {
            "id": faq_id,
            "question": "Tập mấy buổi một tuần?",
            "answer": "Ba buổi.",
            "href": None,
            "show_in_chat": False,
            "action": None,
            "sort_order": 1,
        }
    ]

    updated = admin.put(
        f"/api/v1/admin/site/faqs/{faq_id}",
        json={**body, "answer": "Bốn buổi."},
    )
    assert updated.status_code == 200, updated.text
    assert client.get("/api/v1/site/faqs").json()["items"][0]["answer"] == "Bốn buổi."

    deleted = admin.delete(f"/api/v1/admin/site/faqs/{faq_id}")
    assert deleted.status_code == 200, deleted.text
    assert client.get("/api/v1/site/faqs").json()["items"] == []


def test_p1_admin_cooking_edit_and_unpublish_hides_public_page():
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    admin = _admin_cookie(client)
    body = {
        "title_vi": "Canh P1",
        "content_md": "Nấu canh.",
        "slug": "canh-p1",
        "is_published": True,
        "servings": 2,
        "ingredients": [{"food_slug": "ca-loc", "grams": 200, "amount_label": "200g"}],
    }
    _assert_step_up(admin.post("/api/v1/admin/cooking-posts", json=body))
    _step_up(admin)

    created = admin.post("/api/v1/admin/cooking-posts", json=body)
    assert created.status_code == 201, created.text
    post_id = created.json()["id"]
    listed = client.get("/api/v1/cooking-posts")
    assert listed.status_code == 200, listed.text
    assert [item["slug"] for item in listed.json()["items"]] == ["canh-p1"]

    edited = admin.patch(
        f"/api/v1/admin/cooking-posts/{post_id}",
        json={
            "servings": 4,
            "ingredients": [{"food_slug": "rau-muong", "grams": 300, "amount_label": "300g"}],
            "is_published": False,
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["servings"] == 4
    assert edited.json()["is_published"] is False
    assert edited.json()["ingredients"][0]["food_slug"] == "rau-muong"
    assert edited.json()["ingredients"][0]["grams"] == 300

    hidden = client.get("/api/v1/cooking-posts")
    assert hidden.json()["items"] == []
    missing = client.get("/api/v1/cooking-posts/canh-p1")
    assert missing.status_code == 404, missing.text


def test_p1_admin_unpublish_knowledge_hides_public_article():
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    db = Session()
    article = KnowledgeArticle(
        slug="bai-p1-an",
        title_vi="Bài đang hiện",
        content_md="Nội dung công khai",
        sort_order=1,
        is_published=True,
    )
    db.add(article)
    db.commit()
    article_id = article.id
    db.close()

    shown = client.get("/api/v1/knowledge-articles")
    assert shown.status_code == 200, shown.text
    assert [item["slug"] for item in shown.json()["items"]] == ["bai-p1-an"]
    assert client.get(f"/api/v1/knowledge-articles/{article_id}").status_code == 200

    admin = _admin_cookie(client)
    _assert_step_up(
        admin.patch(
            f"/api/v1/knowledge-articles/{article_id}",
            json={"is_published": False},
        )
    )
    _step_up(admin)
    hidden = admin.patch(
        f"/api/v1/knowledge-articles/{article_id}",
        json={"is_published": False},
    )
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["is_published"] is False

    public = client.get("/api/v1/knowledge-articles")
    assert public.json()["items"] == []
    assert client.get(f"/api/v1/knowledge-articles/{article_id}").status_code == 404
    still = admin.get(f"/api/v1/knowledge-articles/{article_id}")
    assert still.status_code == 200, still.text
    assert still.json()["title_vi"] == "Bài đang hiện"


def test_p1_admin_exercise_edit_equipment_and_hide_leaves_public_search():
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    db = Session()
    muscle = MuscleGroup(slug="chest-p1", name_vi="Ngực", sort_order=1)
    gear = Equipment(slug="ta-don-p1", name_vi="Tạ đơn", is_active=True, sort_order=1)
    db.add_all([muscle, gear])
    db.commit()
    muscle_id = muscle.id
    gear_id = gear.id
    db.close()

    admin = _admin_cookie(client)
    body = {
        "name_vi": "Đẩy ngực P1",
        "muscle_group_id": muscle_id,
        "exercise_type": "main",
        "is_active": True,
    }
    _assert_step_up(admin.post("/api/v1/admin/exercises", json=body))
    _step_up(admin)
    created = admin.post("/api/v1/admin/exercises", json=body)
    assert created.status_code == 201, created.text
    exercise_id = created.json()["id"]

    found = client.get("/api/v1/search/exercises", params={"q": "Đẩy ngực P1"})
    assert found.status_code == 200, found.text
    assert [item["name_vi"] for item in found.json()["items"]] == ["Đẩy ngực P1"]

    renamed = admin.patch(
        f"/api/v1/admin/exercises/{exercise_id}",
        json={"name_vi": "Đẩy ngực đã sửa"},
    )
    assert renamed.status_code == 200, renamed.text
    assigned = admin.put(
        f"/api/v1/admin/exercises/{exercise_id}/equipment",
        json={"equipment_ids": [gear_id]},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["equipment_ids"] == [gear_id]
    gear_read = admin.get(f"/api/v1/admin/exercises/{exercise_id}/equipment")
    assert gear_read.status_code == 200, gear_read.text
    assert gear_read.json()["equipment_ids"] == [gear_id]

    hidden = admin.patch(
        f"/api/v1/admin/exercises/{exercise_id}",
        json={"is_active": False},
    )
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["is_active"] is False
    public = client.get("/api/v1/search/exercises", params={"q": "Đẩy ngực đã sửa"})
    assert public.json()["items"] == []
    admin_list = admin.get("/api/v1/admin/exercises", params={"q": "Đẩy ngực đã sửa", "is_active": False})
    assert admin_list.status_code == 200, admin_list.text
    assert admin_list.json()["total"] == 1
    assert admin_list.json()["items"][0]["name_vi"] == "Đẩy ngực đã sửa"


def test_p1_admin_product_create_then_delete_keeps_old_order_line():
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    admin = _admin_cookie(client)
    body = {
        "name_vi": "Tạ P1",
        "price_vnd": 250000,
        "stock_qty": 4,
        "image_url": "/media/ta-p1.png",
        "slug": "ta-p1",
        "is_active": True,
    }
    _assert_step_up(admin.post("/api/v1/admin/shop/products", json=body))
    _step_up(admin)
    created = admin.post("/api/v1/admin/shop/products", json=body)
    assert created.status_code == 201, created.text
    product = created.json()
    assert product["price_vnd"] == 250000
    assert product["stock_qty"] == 4
    assert product["is_active"] is True
    product_id = product["id"]

    shop = client.get("/api/v1/shop/products")
    assert shop.status_code == 200, shop.text
    assert [item["slug"] for item in shop.json()["items"]] == ["ta-p1"]

    db = Session()
    order = ShopService(db).checkout(
        None,
        recipient_name="Nguyen A",
        phone="0934567890",
        province_code="01",
        province_name="HN",
        district_code="1",
        district_name="D",
        ward_code="1",
        ward_name="W",
        address_line="1 Street",
        payment_method="cod",
        items=[{"product_id": product_id, "quantity": 1}],
    )
    db.close()
    order_id = int(order["id"])

    deleted = admin.delete(f"/api/v1/admin/shop/products/{product_id}")
    assert deleted.status_code == 204, deleted.text
    shop_after = client.get("/api/v1/shop/products")
    assert shop_after.json()["items"] == []

    orders = admin.get("/api/v1/admin/shop/orders")
    assert orders.status_code == 200, orders.text
    match = next(row for row in orders.json()["items"] if row["id"] == order_id)
    assert match["items"][0]["name_vi"] == "Tạ P1"
    assert match["items"][0]["unit_price_vnd"] == 250000
    assert match["items"][0]["quantity"] == 1


def test_p1_admin_media_upload_needs_step_up(monkeypatch: pytest.MonkeyPatch):
    async def _fake_save(self, file, subdir="media"):
        content = await file.read()
        return {
            "filename": "a.png",
            "url": "/media/a.png",
            "size_bytes": len(content),
            "content_type": file.content_type,
        }

    monkeypatch.setattr("app.api.v1.media.MediaService.save", _fake_save)
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    png = {"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")}
    guest = client.post("/api/v1/media/upload", files=png)
    assert guest.status_code == 401, guest.text

    admin = _admin_cookie(client)
    denied = admin.post("/api/v1/media/upload", files={"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")})
    _assert_step_up(denied)
    _step_up(admin)
    uploaded = admin.post("/api/v1/media/upload", files={"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")})
    assert uploaded.status_code == 200, uploaded.text
    assert uploaded.json()["url"] == "/media/a.png"
    assert uploaded.json()["size_bytes"] > 0


def test_p1_admin_trainer_contacts_filter_by_status_and_phone():
    client, Session = _app_client()
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    db = Session()
    db.add_all(
        [
            TrainerContactRequest(
                full_name="Mai",
                phone_zalo="0901111222",
                status="new",
                created_at=datetime.now(UTC),
            ),
            TrainerContactRequest(
                full_name="Hoa",
                phone_zalo="0903333444",
                status="contacted",
                created_at=datetime.now(UTC),
            ),
        ]
    )
    db.commit()
    db.close()
    headers = _bearer(admin_id, Role.ADMIN.value)

    by_status = client.get(
        "/api/v1/admin/trainer-contacts",
        params={"status": "contacted"},
        headers=headers,
    )
    assert by_status.status_code == 200, by_status.text
    assert by_status.json()["total"] == 1
    assert by_status.json()["items"][0]["full_name"] == "Hoa"
    assert by_status.json()["items"][0]["phone_zalo"] == "0903333444"

    by_phone = client.get(
        "/api/v1/admin/trainer-contacts",
        params={"q": "0901111222"},
        headers=headers,
    )
    assert by_phone.status_code == 200, by_phone.text
    assert by_phone.json()["total"] == 1
    assert by_phone.json()["items"][0]["full_name"] == "Mai"
    assert by_phone.json()["items"][0]["status"] == "new"
