"""Auth guest-gen security: optional JWT, rate buckets, reset URLs, share tokens."""

from unittest.mock import MagicMock

import pytest
from jose import jwt
from starlette.requests import Request

from app.core.config import get_settings
from app.core.deps import get_current_user_optional
from app.core.exceptions import UnauthorizedError
from app.core.rate_limit import classify_rate_limit, client_ip
from app.core.security import create_access_token, create_refresh_token
from app.services.auth_service import AuthService
from app.services.plan_service import _new_share_token


def test_classify_rate_limit_ai_generate_stricter_than_generic():
    bucket, limit = classify_rate_limit("/api/v1/ai/generate-workout-schedule", "POST")
    assert bucket == "ai-gen"
    assert limit <= 8
    generic_bucket, generic_limit = classify_rate_limit("/api/v1/equipment", "GET")
    assert generic_bucket == "ip"
    assert generic_limit >= limit


def _request(headers: dict[str, str], client_host: str = "203.0.113.8") -> Request:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": [(key.lower().encode(), value.encode()) for key, value in headers.items()],
        "client": (client_host, 1234),
        "server": ("test", 80),
    }
    return Request(scope)


def test_client_ip_prefers_real_ip_over_forwarded_for():
    request = _request(
        {
            "X-Real-IP": "203.0.113.9",
            "X-Forwarded-For": "198.51.100.1, 203.0.113.9",
        }
    )
    assert client_ip(request, trust_forwarded=True) == "203.0.113.9"


def test_client_ip_uses_last_forwarded_hop_without_real_ip():
    request = _request({"X-Forwarded-For": "198.51.100.1, 203.0.113.9"})
    assert client_ip(request, trust_forwarded=True) == "203.0.113.9"


def test_client_ip_ignores_forwarded_headers_when_trust_off():
    request = _request(
        {
            "X-Real-IP": "198.51.100.1",
            "X-Forwarded-For": "198.51.100.2",
        },
        client_host="203.0.113.8",
    )
    assert client_ip(request, trust_forwarded=False) == "203.0.113.8"


def test_classify_rate_limit_auth_and_public_plan_create():
    assert classify_rate_limit("/api/v1/auth/login", "POST")[0] == "auth"
    assert classify_rate_limit("/api/v1/auth/confirm-password", "POST")[0] == "auth"
    assert classify_rate_limit("/api/v1/auth/forgot-password", "POST")[0] == "ip"
    assert classify_rate_limit("/api/v1/my-plans", "POST")[0] == "ip"


def test_classify_rate_limit_trainer_contact_is_separate():
    from app.core.rate_limit import rate_limit_window

    bucket, limit = classify_rate_limit("/api/v1/contact/trainer", "POST")
    assert bucket == "trainer-contact"
    assert limit == 5
    assert rate_limit_window(bucket) == 600
    assert classify_rate_limit("/api/v1/contact/trainer", "GET")[0] == "ip"


def test_verify_url_matches_frontend_route():
    service = AuthService(MagicMock())
    verify = service.build_verify_url("tok123")
    assert "/xac-thuc-email?token=tok123" in verify
    assert "/verify-email" not in verify


def _anon_request() -> MagicMock:
    req = MagicMock()
    req.cookies = {}
    return req


def test_optional_user_no_header_is_guest():
    assert get_current_user_optional(request=_anon_request(), authorization=None, db=MagicMock()) is None
    assert get_current_user_optional(request=_anon_request(), authorization="Basic abc", db=MagicMock()) is None


def test_optional_user_rejects_invalid_bearer():
    with pytest.raises(UnauthorizedError):
        get_current_user_optional(request=_anon_request(), authorization="Bearer not-a-jwt", db=MagicMock())
    with pytest.raises(UnauthorizedError):
        get_current_user_optional(request=_anon_request(), authorization="Bearer ", db=MagicMock())


def test_optional_user_rejects_refresh_token_as_access():
    refresh = create_refresh_token("user-1")
    with pytest.raises(UnauthorizedError):
        get_current_user_optional(request=_anon_request(), authorization=f"Bearer {refresh}", db=MagicMock())


def test_optional_user_rejects_unknown_subject():
    access = create_access_token("missing-user", "user")
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(UnauthorizedError):
        get_current_user_optional(request=_anon_request(), authorization=f"Bearer {access}", db=db)


def test_optional_user_accepts_staff_access():
    access = create_access_token("user-1", "hlv")
    db = MagicMock()
    user = MagicMock()
    user.id = "user-1"
    user.role = "hlv"
    user.email = "a@b.c"
    db.get.return_value = user
    current = get_current_user_optional(request=_anon_request(), authorization=f"Bearer {access}", db=db)
    assert current is not None
    assert current.id == "user-1"


def test_optional_user_ignores_customer_access():
    access = create_access_token("user-1", "user")
    db = MagicMock()
    user = MagicMock()
    user.id = "user-1"
    user.role = "user"
    user.email = "a@b.c"
    db.get.return_value = user
    assert get_current_user_optional(request=_anon_request(), authorization=f"Bearer {access}", db=db) is None


def test_share_token_entropy():
    token = _new_share_token()
    assert len(token) >= 20


def test_jwt_secret_used_for_access_tokens():
    token = create_access_token("u1", "user")
    payload = jwt.decode(token, get_settings().secret_key, algorithms=[get_settings().algorithm])
    assert payload["type"] == "access"
    assert payload["sub"] == "u1"


_GEN_BODY = {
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
}


def test_generate_schedule_requires_code_for_guest(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setattr(get_settings(), "require_redeem_code_for_generate", True)

    def fake_gen(*_args, **_kwargs):
        raise AssertionError("must not generate without a code")

    monkeypatch.setattr("app.api.v1.ai.generate_workout", fake_gen)
    client = TestClient(create_app())
    res = client.post("/api/v1/ai/generate-workout-schedule", json=_GEN_BODY)
    assert res.status_code == 403
    assert "mã TAPTOT" in res.json()["detail"]


def test_generate_schedule_rejects_bad_bearer(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setattr(get_settings(), "require_redeem_code_for_generate", True)
    monkeypatch.setattr(
        "app.api.v1.ai.generate_workout",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("must not generate")),
    )
    client = TestClient(create_app())
    res = client.post(
        "/api/v1/ai/generate-workout-schedule",
        json=_GEN_BODY,
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert res.status_code == 401


def test_generate_challenge_without_code_is_rejected(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setattr(get_settings(), "require_redeem_code_for_generate", True)
    called = {"n": 0}

    def fake_gen(*_a, **_k):
        called["n"] += 1
        raise AssertionError("must not generate")

    monkeypatch.setattr("app.api.v1.ai.generate_workout", fake_gen)
    client = TestClient(create_app())
    res = client.post(
        "/api/v1/ai/generate-workout-schedule",
        json={**_GEN_BODY, "challenge_100_days": True},
    )
    assert res.status_code == 403
    assert "mã TAPTOT" in res.json()["detail"]
    assert called["n"] == 0


def test_generate_curriculum_alias_without_code_is_rejected(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setattr(get_settings(), "require_redeem_code_for_generate", True)
    monkeypatch.setattr(
        "app.api.v1.ai.generate_workout",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("must not generate")),
    )
    client = TestClient(create_app())
    res = client.post(
        "/api/v1/ai/generate-workout-schedule",
        json={**_GEN_BODY, "curriculum_12_weeks": True},
    )
    assert res.status_code == 403
    assert "mã TAPTOT" in res.json()["detail"]


def test_generate_schedule_hides_exception_text(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setattr(get_settings(), "require_redeem_code_for_generate", False)

    def fake_gen(*_args, **_kwargs):
        raise RuntimeError("psycopg.OperationalError: password=secret-db")

    monkeypatch.setattr("app.api.v1.ai.generate_workout", fake_gen)
    client = TestClient(create_app(), raise_server_exceptions=False)
    res = client.post("/api/v1/ai/generate-workout-schedule", json=_GEN_BODY)
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert detail == "Không tạo được lịch tập. Vui lòng thử lại."
    assert "secret-db" not in detail
    assert "psycopg" not in detail


def test_refresh_garbage_token_is_unauthorized():
    with pytest.raises(UnauthorizedError):
        AuthService(MagicMock()).refresh("not-a-jwt")


def test_rate_limit_http_is_429_not_500(monkeypatch):
    from fastapi.testclient import TestClient

    from app.core.config import get_settings
    from app.main import create_app

    monkeypatch.setattr(get_settings(), "rate_limit_requests", 1)
    client = TestClient(create_app())
    first = client.get("/")
    assert first.status_code == 200
    denied = client.get("/")
    assert denied.status_code == 429
    assert denied.json()["detail"] == "Rate limit exceeded"
    assert denied.headers["x-content-type-options"] == "nosniff"


def test_rate_limit_drops_expired_ip_keys():
    import time
    from collections import deque

    from fastapi import FastAPI

    from app.core.rate_limit import RateLimitMiddleware

    limiter = RateLimitMiddleware(FastAPI())
    old = time.time() - 120
    limiter._hits["a"] = deque([old])
    limiter._hits["b"] = deque([old])
    limiter._prune_expired(time.time(), 60, min_keys=2)
    assert limiter._hits == {}


def test_guest_checkout_without_cookie_sets_cookie_on_409():
    from fastapi.testclient import TestClient

    from app.main import create_app

    client = TestClient(create_app())
    res = client.post(
        "/api/v1/shop/orders",
        json={
            "recipient_name": "Nguyen A",
            "phone": "0901234567",
            "province_name": "Ha Noi",
            "ward_name": "Phuong 1",
            "address_line": "1 Duong A",
            "payment_method": "cod",
            "items": [{"product_id": 1, "quantity": 1}],
        },
        headers={"Idempotency-Key": "guest-cookie-missing-01"},
    )
    assert res.status_code == 409
    assert res.json()["code"] == "guest_cookie_required"
    assert "taptot_guest=" in (res.headers.get("set-cookie") or "")


