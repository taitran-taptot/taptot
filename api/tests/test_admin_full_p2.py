"""P2 admin edges: step-up cookie, staff stats, phone, plans, private exercises, home gear."""

import io
import zipfile
from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.security import Role, create_access_token, decode_token, hash_password
from app.main import create_app
from app.models.base import Base
from app.models.entities import (
    Equipment,
    ExerciseEquipment,
    MuscleGroup,
    ShopProduct,
    TrainerContactRequest,
    User,
)
from app.services.shop_service import ShopService
from app.services.workout_generation.shortlist import _load_filtered_rows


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


def _login(client: TestClient, email: str, password: str = "Secret12") -> TestClient:
    session = TestClient(client.app)
    res = session.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return session


def _assert_step_up(response) -> None:
    assert response.status_code == 403, response.text
    assert response.json().get("code") == "admin_step_up"


def _home_band_ids(Session) -> set[int]:
    db = Session()
    try:
        rows = _load_filtered_rows(
            db,
            split_role=None,
            experience_level=1,
            equipment_slugs=["resistance-band"],
            no_equipment=False,
            ai_suggest_equipment=False,
            location="home",
        )
        return {int(row[0].id) for row in rows}
    finally:
        db.close()


def test_p2_admin_step_up_cookie_does_not_transfer():
    client, Session = _app_client()
    admin_a = _add_user(Session, email="admin-a@example.com", role=Role.ADMIN.value)
    _add_user(Session, email="admin-b@example.com", role=Role.ADMIN.value)
    owner = _login(client, "admin-a@example.com")
    other = _login(client, "admin-b@example.com")
    body = {
        "slug": "day-a",
        "name_vi": "Dây A",
        "category": "band",
        "is_active": True,
        "sort_order": 1,
    }
    _assert_step_up(owner.post("/api/v1/equipment", json=body))
    confirm = owner.post("/api/v1/auth/confirm-password", json={"password": "Secret12"})
    assert confirm.status_code == 200, confirm.text
    stolen = owner.cookies.get("taptot_admin")
    assert stolen
    assert decode_token(stolen)["sub"] == admin_a

    other.cookies.set("taptot_admin", stolen, domain="testserver", path="/")
    borrowed = {
        "slug": "day-b",
        "name_vi": "Dây B",
        "category": "band",
        "is_active": True,
        "sort_order": 2,
    }
    _assert_step_up(other.post("/api/v1/equipment", json=borrowed))

    created = owner.post("/api/v1/equipment", json=body)
    assert created.status_code == 201, created.text
    own = other.post("/api/v1/auth/confirm-password", json={"password": "Secret12"})
    assert own.status_code == 200, own.text
    allowed = other.post("/api/v1/equipment", json=borrowed)
    assert allowed.status_code == 201, allowed.text


def test_p2_employee_stats_ignore_year_and_month():
    client, Session = _app_client()
    nv_id = _add_user(Session, email="nv@example.com", role=Role.NV.value)
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    db = Session()
    now = datetime.now(UTC)
    db.add(
        ShopProduct(
            slug="ta-p2",
            name_vi="Tạ P2",
            price_vnd=100000,
            stock_qty=3,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
    )
    db.commit()
    product_id = int(db.query(ShopProduct).one().id)
    ShopService(db).checkout(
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

    params = {"year": 2026, "month": 12}
    staff = client.get("/api/v1/admin/stats", params=params, headers=_bearer(nv_id, Role.NV.value))
    assert staff.status_code == 200, staff.text
    body = staff.json()
    assert set(body) == {"order_status", "inventory"}
    assert "finance" not in body
    assert "revenue" not in staff.text
    assert body["order_status"]["awaiting_confirm"] == 1

    admin = client.get(
        "/api/v1/admin/stats",
        params=params,
        headers=_bearer(admin_id, Role.ADMIN.value),
    )
    assert admin.status_code == 200, admin.text
    assert "finance" in admin.json()


def test_p2_customer_phone_stays_on_orders_leads_and_shipping_file():
    client, Session = _app_client()
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    headers = _bearer(admin_id, Role.ADMIN.value)
    order_phone = "0909999888"
    lead_phone = "0907777666"
    db = Session()
    now = datetime.now(UTC)
    product = ShopProduct(
        slug="ta-phone",
        name_vi="Tạ điện thoại",
        price_vnd=100000,
        stock_qty=3,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(product)
    db.flush()
    ShopService(db).checkout(
        None,
        recipient_name="Nguyen A",
        phone=order_phone,
        province_code="01",
        province_name="HN",
        district_code="1",
        district_name="D",
        ward_code="1",
        ward_name="W",
        address_line="1 Street",
        payment_method="cod",
        items=[{"product_id": int(product.id), "quantity": 1}],
    )
    db.add(
        TrainerContactRequest(
            full_name="Mai",
            phone_zalo=lead_phone,
            status="new",
            created_at=now,
        )
    )
    db.commit()
    db.close()

    quiet = [
        "/api/v1/admin/stats",
        "/api/v1/admin/employees",
        "/api/v1/admin/collaborators",
        "/api/v1/admin/exercises",
        "/api/v1/knowledge-articles",
    ]
    for path in quiet:
        res = client.get(path, headers=headers)
        assert res.status_code == 200, f"{path} {res.text}"
        assert order_phone not in res.text
        assert lead_phone not in res.text

    orders = client.get("/api/v1/admin/shop/orders", headers=headers)
    assert orders.status_code == 200, orders.text
    assert order_phone in orders.text
    assert lead_phone not in orders.text

    leads = client.get("/api/v1/admin/trainer-contacts", headers=headers)
    assert leads.status_code == 200, leads.text
    assert lead_phone in leads.text
    assert order_phone not in leads.text

    exported = client.get("/api/v1/admin/shop/orders/export.xlsx", headers=headers)
    assert exported.status_code == 200, exported.text
    with zipfile.ZipFile(io.BytesIO(exported.content)) as book:
        packed = b"".join(book.read(name) for name in book.namelist())
    assert order_phone.encode() in packed
    assert lead_phone.encode() not in packed


def test_p2_admin_edits_deletes_and_copies_own_plans():
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    admin = _login(client, "admin@example.com")
    create_body = {
        "title_vi": "Lịch admin P2",
        "source": "manual",
        "duration_weeks": 1,
        "day_count": 1,
        "days": [],
    }
    _assert_step_up(admin.post("/api/v1/my-plans", json=create_body))
    confirm = admin.post("/api/v1/auth/confirm-password", json={"password": "Secret12"})
    assert confirm.status_code == 200, confirm.text

    created = admin.post("/api/v1/my-plans", json=create_body)
    assert created.status_code == 201, created.text
    plan_id = created.json()["id"]
    edited = admin.put(
        f"/api/v1/my-plans/{plan_id}/content",
        json={
            "title_vi": "Lịch đã sửa",
            "sync_days": True,
            "days": [{"day_number": 1, "title_vi": "Ngày 1", "exercises": [], "meals": []}],
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["title_vi"] == "Lịch đã sửa"
    assert edited.json()["days"][0]["title_vi"] == "Ngày 1"

    saved = admin.post(
        f"/api/v1/my-plans/{plan_id}/save-as-template",
        json={"title_vi": "Mẫu admin P2"},
    )
    assert saved.status_code == 201, saved.text
    template_id = saved.json()["id"]
    assert saved.json()["is_template"] is True
    listed = admin.get("/api/v1/my-plans/templates")
    assert listed.status_code == 200, listed.text
    assert template_id in [row["id"] for row in listed.json()]

    copied = admin.post(
        f"/api/v1/my-plans/templates/{template_id}/copy",
        json={"title_vi": "Lịch sao chép", "share_slug": "lich-sao-chep-p2"},
    )
    assert copied.status_code == 201, copied.text
    copy_id = copied.json()["id"]
    assert copied.json()["is_template"] is False
    assert copied.json()["title_vi"] == "Lịch sao chép"
    assert copied.json()["share_token"] == "lich-sao-chep-p2"

    removed = admin.delete(f"/api/v1/my-plans/{copy_id}")
    assert removed.status_code == 204, removed.text
    assert admin.get(f"/api/v1/my-plans/{copy_id}").status_code == 404
    still = admin.get(f"/api/v1/my-plans/{template_id}")
    assert still.status_code == 200, still.text
    assert still.json()["title_vi"] == "Mẫu admin P2"

    gone = admin.delete(f"/api/v1/my-plans/{plan_id}")
    assert gone.status_code == 204, gone.text
    assert admin.get(f"/api/v1/my-plans/{plan_id}").status_code == 404


def test_p2_admin_private_exercise_stays_out_of_catalog():
    client, Session = _app_client()
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    db = Session()
    muscle = MuscleGroup(slug="chest-p2", name_vi="Ngực", sort_order=1)
    db.add(muscle)
    db.commit()
    muscle_id = muscle.id
    db.close()

    admin = _login(client, "admin@example.com")
    body = {"name_vi": "Bài riêng admin", "muscle_group_id": muscle_id, "exercise_type": "main"}
    _assert_step_up(admin.post("/api/v1/my-exercises", json=body))
    confirm = admin.post("/api/v1/auth/confirm-password", json={"password": "Secret12"})
    assert confirm.status_code == 200, confirm.text

    created = admin.post("/api/v1/my-exercises", json=body)
    assert created.status_code == 201, created.text
    exercise_id = created.json()["id"]
    assert created.json()["owner_user_id"] == admin_id
    catalog = admin.get("/api/v1/admin/exercises", params={"q": "Bài riêng admin"})
    assert catalog.status_code == 200, catalog.text
    assert catalog.json()["total"] == 0
    hidden = admin.patch(f"/api/v1/admin/exercises/{exercise_id}", json={"name_vi": "Lọt kho"})
    assert hidden.status_code == 404, hidden.text

    renamed = admin.patch(f"/api/v1/my-exercises/{exercise_id}", json={"name_vi": "Bài riêng đã sửa"})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name_vi"] == "Bài riêng đã sửa"
    removed = admin.delete(f"/api/v1/my-exercises/{exercise_id}")
    assert removed.status_code == 204, removed.text
    mine = admin.get("/api/v1/my-exercises")
    assert mine.status_code == 200, mine.text
    assert mine.json()["items"] == []


def test_p2_home_plan_drops_exercise_after_admin_changes_venue_or_gear():
    client, Session = _app_client()
    _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    db = Session()
    muscle = MuscleGroup(slug="chest-gear", name_vi="Ngực", sort_order=1)
    band = Equipment(slug="resistance-band", name_vi="Dây", is_active=True, sort_order=1)
    barbell = Equipment(slug="barbell", name_vi="Tạ đòn", is_active=True, sort_order=2)
    db.add_all([muscle, band, barbell])
    db.commit()
    muscle_id = muscle.id
    barbell_id = barbell.id
    db.close()

    admin = _login(client, "admin@example.com")
    confirm = admin.post("/api/v1/auth/confirm-password", json={"password": "Secret12"})
    assert confirm.status_code == 200, confirm.text
    created = admin.post(
        "/api/v1/admin/exercises",
        json={
            "name_vi": "Bài nhà P2",
            "muscle_group_id": muscle_id,
            "exercise_type": "main",
            "venue": "home",
            "difficulty": 1,
            "is_active": True,
        },
    )
    assert created.status_code == 201, created.text
    exercise_id = created.json()["id"]
    assert exercise_id in _home_band_ids(Session)

    gym = admin.patch(f"/api/v1/admin/exercises/{exercise_id}", json={"venue": "gym"})
    assert gym.status_code == 200, gym.text
    assert exercise_id not in _home_band_ids(Session)

    home = admin.patch(f"/api/v1/admin/exercises/{exercise_id}", json={"venue": "home"})
    assert home.status_code == 200, home.text
    assert exercise_id in _home_band_ids(Session)

    linked = admin.put(
        f"/api/v1/admin/exercises/{exercise_id}/equipment",
        json={"equipment_ids": [barbell_id]},
    )
    assert linked.status_code == 200, linked.text
    db = Session()
    pair = (
        db.query(ExerciseEquipment)
        .filter(ExerciseEquipment.exercise_id == exercise_id, ExerciseEquipment.equipment_id == barbell_id)
        .one()
    )
    assert pair.equipment_id == barbell_id
    db.close()
    assert exercise_id not in _home_band_ids(Session)
