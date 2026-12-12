"""Nhân viên: tạo tài khoản, tab vận hành, và luồng trạng thái đơn một chiều."""

from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.core.security import Role, create_access_token, hash_password
from app.main import create_app
from app.models.base import Base
from app.models.entities import (
    KnowledgeArticle,
    ProductRedeemCode,
    ShopOrder,
    ShopProduct,
    TrainerContactRequest,
    User,
)
from app.services.shop_service import ShopService
import pytest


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


def _product(Session) -> int:
    db = Session()
    now = datetime.now(UTC)
    row = ShopProduct(
        slug="ta-tay",
        name_vi="Tạ tay",
        price_vnd=100000,
        stock_qty=5,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    product_id = int(row.id)
    db.close()
    return product_id


def _order(Session, product_id: int) -> int:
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
    return int(order["id"])


def test_admin_creates_employee_and_employee_logs_in():
    client, Session = _app_client()
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    created = client.post(
        "/api/v1/admin/employees",
        json={"email": "nv@example.com", "password": "Nhanvien1", "display_name": "Lan"},
        headers=_bearer(admin_id, Role.ADMIN.value),
    )
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "nv"

    listed = client.get("/api/v1/admin/employees", headers=_bearer(admin_id, Role.ADMIN.value))
    assert listed.status_code == 200, listed.text
    assert listed.json()["items"][0]["email"] == "nv@example.com"
    assert listed.json()["items"][0]["is_active"] is True
    assert listed.json()["total"] == 1

    nv_id = created.json()["id"]
    off = client.patch(
        f"/api/v1/admin/employees/{nv_id}",
        json={"is_active": False},
        headers=_bearer(admin_id, Role.ADMIN.value),
    )
    assert off.status_code == 200, off.text
    assert off.json()["is_active"] is False
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "nv@example.com", "password": "Nhanvien1"},
    )
    assert blocked.status_code == 403, blocked.text

    on = client.patch(
        f"/api/v1/admin/employees/{nv_id}",
        json={"is_active": True},
        headers=_bearer(admin_id, Role.ADMIN.value),
    )
    assert on.status_code == 200, on.text

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "nv@example.com", "password": "Nhanvien1"},
    )
    assert login.status_code == 200, login.text
    assert login.json()["role"] == "nv"

    nv_id = created.json()["id"]
    headers = _bearer(nv_id, Role.NV.value)
    assert client.get("/api/v1/admin/exercises", headers=headers).status_code == 403
    assert client.get("/api/v1/admin/shop/products", headers=headers).status_code == 403
    assert client.get("/api/v1/admin/shop/orders/export.xlsx", headers=headers).status_code == 403


def test_employee_list_filters_and_crud():
    client, Session = _app_client()
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    headers = _bearer(admin_id, Role.ADMIN.value)
    first = client.post(
        "/api/v1/admin/employees",
        json={"email": "lan@example.com", "password": "Nhanvien1", "display_name": "Lan"},
        headers=headers,
    )
    second = client.post(
        "/api/v1/admin/employees",
        json={"email": "minh@example.com", "password": "Nhanvien1", "display_name": "Minh"},
        headers=headers,
    )
    assert first.status_code == 201 and second.status_code == 201
    by_name = client.get("/api/v1/admin/employees?q=lan&sort=name_asc", headers=headers)
    assert by_name.status_code == 200, by_name.text
    assert [row["email"] for row in by_name.json()["items"]] == ["lan@example.com"]

    today = datetime.now(timezone(timedelta(hours=7))).date().isoformat()
    by_day = client.get(
        f"/api/v1/admin/employees?created_from={today}&created_to={today}",
        headers=headers,
    )
    assert by_day.status_code == 200, by_day.text
    assert by_day.json()["total"] == 2

    nv_id = first.json()["id"]
    renamed = client.patch(
        f"/api/v1/admin/employees/{nv_id}",
        json={"display_name": "Lan Mới", "email": "lan2@example.com"},
        headers=headers,
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["display_name"] == "Lan Mới"
    assert renamed.json()["email"] == "lan2@example.com"

    removed = client.delete(f"/api/v1/admin/employees/{nv_id}", headers=headers)
    assert removed.status_code == 204, removed.text
    left = client.get("/api/v1/admin/employees", headers=headers)
    assert left.json()["total"] == 1
    gone = client.post(
        "/api/v1/auth/login",
        json={"email": "lan2@example.com", "password": "Nhanvien1"},
    )
    assert gone.status_code == 401


def test_employee_stats_omit_revenue_and_leads_are_editable():
    client, Session = _app_client()
    nv_id = _add_user(Session, email="nv@example.com", role=Role.NV.value)
    headers = _bearer(nv_id, Role.NV.value)
    product_id = _product(Session)
    _order(Session, product_id)

    stats = client.get("/api/v1/admin/stats", headers=headers)
    assert stats.status_code == 200, stats.text
    body = stats.json()
    assert "finance" not in body
    assert "revenue_vnd" not in stats.text
    assert body["order_status"]["awaiting_confirm"] == 1
    assert body["inventory"]["totals"]["remaining"] >= 0
    assert body["inventory"]["products"][0]["name_vi"] == "Tạ tay"

    db = Session()
    lead = TrainerContactRequest(
        full_name="Mai",
        phone_zalo="0901234567",
        status="new",
        created_at=datetime.now(UTC),
    )
    db.add(lead)
    db.commit()
    lead_id = lead.id
    db.close()

    patched = client.patch(
        f"/api/v1/admin/trainer-contacts/{lead_id}",
        json={"status": "contacted", "admin_note": "Đã gọi"},
        headers=headers,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["status"] == "contacted"


def test_employee_order_status_is_forward_only():
    client, Session = _app_client()
    nv_id = _add_user(Session, email="nv@example.com", role=Role.NV.value)
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    headers = _bearer(nv_id, Role.NV.value)
    product_id = _product(Session)
    order_id = _order(Session, product_id)

    listed = client.get("/api/v1/admin/shop/orders", headers=headers)
    assert listed.status_code == 200, listed.text

    back = client.patch(
        f"/api/v1/admin/shop/orders/{order_id}",
        json={"order_status": "completed"},
        headers=headers,
    )
    assert back.status_code == 400, back.text

    packing = client.patch(
        f"/api/v1/admin/shop/orders/{order_id}",
        json={"order_status": "packing"},
        headers=headers,
    )
    assert packing.status_code == 200, packing.text
    assert packing.json()["order_status"] == "packing"

    cancel_packing = client.patch(
        f"/api/v1/admin/shop/orders/{order_id}",
        json={"order_status": "cancelled"},
        headers=headers,
    )
    assert cancel_packing.status_code == 400, cancel_packing.text

    shipping = client.patch(
        f"/api/v1/admin/shop/orders/{order_id}",
        json={"order_status": "shipping"},
        headers=headers,
    )
    assert shipping.status_code == 200, shipping.text

    returned = client.patch(
        f"/api/v1/admin/shop/orders/{order_id}",
        json={"order_status": "returned"},
        headers=headers,
    )
    assert returned.status_code == 200, returned.text
    assert returned.json()["order_status"] == "returned"

    done = client.patch(
        f"/api/v1/admin/shop/orders/{order_id}",
        json={"order_status": "completed"},
        headers=headers,
    )
    assert done.status_code == 400, done.text

    other_id = _order(Session, product_id)
    bulk = client.post(
        "/api/v1/admin/shop/orders/bulk-status",
        json={"order_ids": [other_id, order_id], "order_status": "packing"},
        headers=headers,
    )
    assert bulk.status_code == 200, bulk.text
    assert bulk.json()["updated_count"] == 1
    assert bulk.json()["error_count"] == 1

    admin_order = _order(Session, product_id)
    moved = client.patch(
        f"/api/v1/admin/shop/orders/{admin_order}",
        json={"order_status": "packing"},
        headers=_bearer(admin_id, Role.ADMIN.value),
    )
    assert moved.status_code == 200, moved.text
    cancelled = client.patch(
        f"/api/v1/admin/shop/orders/{admin_order}",
        json={"order_status": "cancelled"},
        headers=_bearer(admin_id, Role.ADMIN.value),
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["order_status"] == "cancelled"


def test_employee_prints_covers_only_for_awaiting_orders():
    client, Session = _app_client()
    nv_id = _add_user(Session, email="nv@example.com", role=Role.NV.value)
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    headers = _bearer(nv_id, Role.NV.value)
    product_id = _product(Session)
    awaiting_id = _order(Session, product_id)
    packing_id = _order(Session, product_id)

    pdf = client.get(
        f"/api/v1/admin/shop/orders/{awaiting_id}/activation-covers.pdf",
        headers=headers,
    )
    assert pdf.status_code == 200, pdf.text
    assert pdf.content.startswith(b"%PDF")

    moved = client.patch(
        f"/api/v1/admin/shop/orders/{packing_id}",
        json={"order_status": "packing"},
        headers=headers,
    )
    assert moved.status_code == 200, moved.text
    denied = client.get(
        f"/api/v1/admin/shop/orders/{packing_id}/activation-covers.pdf",
        headers=headers,
    )
    assert denied.status_code == 403, denied.text

    mixed = client.post(
        "/api/v1/admin/shop/orders/activation-covers.pdf",
        json={"order_ids": [awaiting_id, packing_id]},
        headers=headers,
    )
    assert mixed.status_code == 403, mixed.text

    admin_pdf = client.get(
        f"/api/v1/admin/shop/orders/{packing_id}/activation-covers.pdf",
        headers=_bearer(admin_id, Role.ADMIN.value),
    )
    assert admin_pdf.status_code == 200, admin_pdf.text
    assert admin_pdf.content.startswith(b"%PDF")


def test_p1_deactivated_token_is_rejected_and_login_stays_forbidden():
    client, Session = _app_client()
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    nv_id = _add_user(Session, email="nv@example.com", role=Role.NV.value, password="Nhanvien1")
    admin_h = _bearer(admin_id, Role.ADMIN.value)
    created_ctv = client.post(
        "/api/v1/admin/collaborators",
        json={
            "email": "ctv@example.com",
            "password": "Secret12",
            "display_name": "CTV",
            "discount_percent": 10,
        },
        headers=admin_h,
    )
    assert created_ctv.status_code == 201, created_ctv.text
    ctv_id = created_ctv.json()["id"]
    nv_token = _bearer(nv_id, Role.NV.value)
    ctv_token = _bearer(ctv_id, Role.CTV.value)

    assert client.get("/api/v1/admin/shop/orders", headers=nv_token).status_code == 200
    assert client.get("/api/v1/my-plans", headers=ctv_token).status_code == 200

    off_nv = client.patch(
        f"/api/v1/admin/employees/{nv_id}",
        json={"is_active": False},
        headers=admin_h,
    )
    assert off_nv.status_code == 200, off_nv.text
    off_ctv = client.patch(
        f"/api/v1/admin/collaborators/{ctv_id}",
        json={"is_active": False},
        headers=admin_h,
    )
    assert off_ctv.status_code == 200, off_ctv.text

    nv_blocked = client.get("/api/v1/admin/shop/orders", headers=nv_token)
    assert nv_blocked.status_code == 401, nv_blocked.text
    assert "ngừng hoạt động" in nv_blocked.text
    ctv_blocked = client.get("/api/v1/my-plans", headers=ctv_token)
    assert ctv_blocked.status_code == 401, ctv_blocked.text
    assert "ngừng hoạt động" in ctv_blocked.text

    nv_login = client.post(
        "/api/v1/auth/login",
        json={"email": "nv@example.com", "password": "Nhanvien1"},
    )
    assert nv_login.status_code == 403, nv_login.text
    ctv_login = client.post(
        "/api/v1/auth/login",
        json={"email": "ctv@example.com", "password": "Secret12"},
    )
    assert ctv_login.status_code == 403, ctv_login.text


def test_p1_admin_cookie_writes_need_step_up_employee_does_not():
    client, Session = _app_client()
    admin_id = _add_user(Session, email="admin@example.com", role=Role.ADMIN.value)
    _add_user(Session, email="nv@example.com", role=Role.NV.value, password="Nhanvien1")
    product_id = _product(Session)
    order_id = _order(Session, product_id)
    db = Session()
    lead = TrainerContactRequest(
        full_name="Mai",
        phone_zalo="0901234567",
        status="new",
        created_at=datetime.now(UTC),
    )
    article = KnowledgeArticle(
        slug="bai-p1",
        title_vi="Bài P1",
        content_md="Nội dung",
        sort_order=1,
        is_published=True,
    )
    db.add_all([lead, article])
    db.commit()
    lead_id = lead.id
    article_id = article.id
    db.close()

    admin = TestClient(client.app)
    login = admin.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "Secret12"},
    )
    assert login.status_code == 200, login.text

    legal = {
        "updated_label": "Cập nhật lần cuối: Ngày 12 tháng 12 năm 2026.",
        "intro": "Mở đầu.",
        "agreement": "Đồng ý.",
        "sections": [{"id": "1", "title": "Mục", "paragraphs": ["Nội dung."], "bullets": []}],
    }
    denied_calls = [
        ("patch", f"/api/v1/admin/shop/orders/{order_id}", {"order_status": "packing"}),
        ("patch", f"/api/v1/admin/trainer-contacts/{lead_id}", {"status": "contacted"}),
        ("post", "/api/v1/admin/employees", {"email": "moi@example.com", "password": "Nhanvien1", "display_name": "Mới"}),
        ("patch", f"/api/v1/admin/shop/products/{product_id}", {"name_vi": "Tạ đã sửa"}),
        ("post", "/api/v1/my-plans", {"title_vi": "Lịch admin", "source": "manual", "duration_weeks": 1, "day_count": 1, "days": []}),
        ("patch", f"/api/v1/knowledge-articles/{article_id}", {"title_vi": "Bài đã sửa"}),
        ("put", "/api/v1/admin/site/legal/dieu-khoan", legal),
    ]
    for method, path, body in denied_calls:
        res = getattr(admin, method)(path, json=body)
        assert res.status_code == 403, res.text
        assert res.json().get("code") == "admin_step_up"

    confirm = admin.post("/api/v1/auth/confirm-password", json={"password": "Secret12"})
    assert confirm.status_code == 200, confirm.text
    packed = admin.patch(f"/api/v1/admin/shop/orders/{order_id}", json={"order_status": "packing"})
    assert packed.status_code == 200, packed.text
    assert packed.json()["order_status"] == "packing"
    lead_ok = admin.patch(
        f"/api/v1/admin/trainer-contacts/{lead_id}",
        json={"status": "contacted"},
    )
    assert lead_ok.status_code == 200, lead_ok.text
    employee = admin.post(
        "/api/v1/admin/employees",
        json={"email": "moi@example.com", "password": "Nhanvien1", "display_name": "Mới"},
    )
    assert employee.status_code == 201, employee.text
    product = admin.patch(
        f"/api/v1/admin/shop/products/{product_id}",
        json={"name_vi": "Tạ đã sửa"},
    )
    assert product.status_code == 200, product.text
    plan = admin.post(
        "/api/v1/my-plans",
        json={"title_vi": "Lịch admin", "source": "manual", "duration_weeks": 1, "day_count": 1, "days": []},
    )
    assert plan.status_code == 201, plan.text
    article_ok = admin.patch(
        f"/api/v1/knowledge-articles/{article_id}",
        json={"title_vi": "Bài đã sửa"},
    )
    assert article_ok.status_code == 200, article_ok.text
    saved = admin.put("/api/v1/admin/site/legal/dieu-khoan", json=legal)
    assert saved.status_code == 200, saved.text

    nv = TestClient(client.app)
    nv_login = nv.post(
        "/api/v1/auth/login",
        json={"email": "nv@example.com", "password": "Nhanvien1"},
    )
    assert nv_login.status_code == 200, nv_login.text
    nv_order = _order(Session, product_id)
    nv_packed = nv.patch(f"/api/v1/admin/shop/orders/{nv_order}", json={"order_status": "packing"})
    assert nv_packed.status_code == 200, nv_packed.text
    nv_lead = TrainerContactRequest(
        full_name="Hoa",
        phone_zalo="0900000001",
        status="new",
        created_at=datetime.now(UTC),
    )
    db = Session()
    db.add(nv_lead)
    db.commit()
    nv_lead_id = nv_lead.id
    db.close()
    nv_note = nv.patch(
        f"/api/v1/admin/trainer-contacts/{nv_lead_id}",
        json={"status": "contacted"},
    )
    assert nv_note.status_code == 200, nv_note.text


def test_p1_employee_cannot_open_catalog_or_account_apis():
    client, Session = _app_client()
    nv_id = _add_user(Session, email="nv@example.com", role=Role.NV.value)
    headers = _bearer(nv_id, Role.NV.value)
    calls = [
        ("get", "/api/v1/admin/employees", None),
        ("patch", f"/api/v1/admin/employees/{nv_id}", {"is_active": True}),
        ("get", "/api/v1/admin/collaborators", None),
        ("get", "/api/v1/collaborator/promo", None),
        ("post", "/api/v1/admin/exercises", {"name_vi": "Bài lạ", "muscle_group_id": 1}),
        ("patch", "/api/v1/admin/exercises/1", {"name_vi": "Đổi"}),
        ("put", "/api/v1/admin/exercises/1/equipment", {"equipment_ids": []}),
        ("get", "/api/v1/admin/foods", None),
        ("post", "/api/v1/admin/foods", {"name_vi": "Cơm", "kcal_100g": 130, "protein_100g": 2, "carbs_100g": 28, "fat_100g": 0.3}),
        ("post", "/api/v1/admin/shop/products", {"name_vi": "Tạ lạ", "price_vnd": 1000}),
        ("put", "/api/v1/admin/site/legal/dieu-khoan", {"updated_label": "x", "intro": "x", "agreement": "x", "sections": []}),
        ("patch", "/api/v1/knowledge-articles/1", {"title_vi": "Đổi"}),
        ("get", "/api/v1/my-plans", None),
        ("post", "/api/v1/my-plans", {"title_vi": "Lịch lạ"}),
        ("get", "/api/v1/my-exercises", None),
    ]
    for method, path, body in calls:
        res = getattr(client, method)(path, headers=headers, json=body) if body is not None else getattr(client, method)(path, headers=headers)
        assert res.status_code == 403, f"{method} {path} -> {res.status_code} {res.text}"

    assert client.get("/api/v1/admin/stats", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/shop/orders", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/trainer-contacts", headers=headers).status_code == 200


def _code_snapshot(Session, order_id: int) -> list[tuple[str, str]]:
    db = Session()
    rows = (
        db.query(ProductRedeemCode)
        .filter(ProductRedeemCode.order_id == order_id)
        .order_by(ProductRedeemCode.id.asc())
        .all()
    )
    snap = [(row.code, row.status) for row in rows]
    db.close()
    return snap


def test_p1_mixed_bulk_status_leaves_rejected_order_stock_and_codes():
    client, Session = _app_client()
    nv_id = _add_user(Session, email="nv@example.com", role=Role.NV.value)
    headers = _bearer(nv_id, Role.NV.value)
    product_id = _product(Session)
    allowed_id = _order(Session, product_id)
    rejected_id = _order(Session, product_id)

    for status in ("packing", "shipping", "returned"):
        moved = client.patch(
            f"/api/v1/admin/shop/orders/{rejected_id}",
            json={"order_status": status},
            headers=headers,
        )
        assert moved.status_code == 200, moved.text

    db = Session()
    stock_before = int(db.get(ShopProduct, product_id).stock_qty)
    db.close()
    allowed_codes = _code_snapshot(Session, allowed_id)
    rejected_codes = _code_snapshot(Session, rejected_id)
    assert allowed_codes
    assert rejected_codes
    assert {status for _, status in allowed_codes} == {"unused"}
    assert {status for _, status in rejected_codes} == {"void"}

    bulk = client.post(
        "/api/v1/admin/shop/orders/bulk-status",
        json={"order_ids": [allowed_id, rejected_id], "order_status": "packing"},
        headers=headers,
    )
    assert bulk.status_code == 200, bulk.text
    assert bulk.json()["updated_count"] == 1
    assert bulk.json()["error_count"] == 1
    assert bulk.json()["updated_ids"] == [allowed_id]

    db = Session()
    assert db.get(ShopOrder, allowed_id).order_status == "packing"
    assert db.get(ShopOrder, rejected_id).order_status == "returned"
    assert int(db.get(ShopProduct, product_id).stock_qty) == stock_before
    db.close()
    assert _code_snapshot(Session, allowed_id) == allowed_codes
    assert _code_snapshot(Session, rejected_id) == rejected_codes


def test_strict_service_rejects_reverse_and_admin_can_return_completed():
    client, Session = _app_client()
    product_id = _product(Session)
    order_id = _order(Session, product_id)
    db = Session()
    service = ShopService(db)
    service.update_order_status(order_id, "packing")
    service.update_order_status(order_id, "shipping")
    service.update_order_status(order_id, "completed")
    with pytest.raises(BadRequestError):
        service.update_order_status(order_id, "returned", strict=True)
    returned = service.update_order_status(order_id, "returned")
    assert returned["order_status"] == "returned"
    db.close()
    client.close()
