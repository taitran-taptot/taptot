"""HttpOnly session cookies. JS must not read access/refresh tokens."""

import re
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Response
from jose import JWTError
from starlette.requests import Request

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.core.security import ADMIN_STEP_UP_MINUTES, create_access_token, decode_token

settings = get_settings()

ACCESS_COOKIE = "taptot_access"
REFRESH_COOKIE = "taptot_refresh"
ADMIN_COOKIE = "taptot_admin"
GUEST_COOKIE = "taptot_guest"
GUEST_COOKIE_MAX_AGE = 400 * 86400
_GUEST_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,64}$")


def _secure() -> bool:
    return (settings.app_env or "").lower() in {"production", "prod"}


def _cookie_base(*, path: str, max_age: int) -> dict:
    return {
        "httponly": True,
        "secure": _secure(),
        "samesite": "lax",
        "path": path,
        "max_age": max_age,
    }


def read_guest_token(request: Request) -> str | None:
    raw = (request.cookies.get(GUEST_COOKIE) or "").strip()
    if _GUEST_TOKEN_RE.fullmatch(raw):
        return raw
    return None


def new_guest_token() -> str:
    return secrets.token_urlsafe(32)


def set_guest_cookie(response: Response, token: str) -> None:
    response.set_cookie(GUEST_COOKIE, token, **_cookie_base(path="/", max_age=GUEST_COOKIE_MAX_AGE))


def set_auth_cookies(response: Response, access: str, refresh: str) -> None:
    access_age = int(settings.access_token_expire_minutes * 60)
    refresh_age = int(settings.refresh_token_expire_days * 86400)
    response.set_cookie(ACCESS_COOKIE, access, **_cookie_base(path="/", max_age=access_age))
    response.set_cookie(
        REFRESH_COOKIE,
        refresh,
        **_cookie_base(path="/api/v1/auth", max_age=refresh_age),
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    response.delete_cookie(ADMIN_COOKIE, path="/")


def set_admin_cookie(response: Response, user_id: str, role: str) -> None:
    expire = datetime.now(UTC) + timedelta(minutes=ADMIN_STEP_UP_MINUTES)
    token = create_access_token(
        user_id,
        role,
        extra={"type": "admin_step", "step": "write", "exp": expire},
    )
    max_age = int(timedelta(minutes=ADMIN_STEP_UP_MINUTES).total_seconds())
    response.set_cookie(ADMIN_COOKIE, token, **_cookie_base(path="/", max_age=max_age))


def clear_admin_cookie(response: Response) -> None:
    response.delete_cookie(ADMIN_COOKIE, path="/")


def read_access_token(request: Request, authorization: str | None) -> str | None:
    cookie = request.cookies.get(ACCESS_COOKIE)
    if cookie:
        return cookie
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        if not token:
            raise UnauthorizedError("Invalid or expired access token")
        return token
    return None


def read_refresh_token(request: Request, body_token: str | None = None) -> str | None:
    if body_token and body_token.strip():
        return body_token.strip()
    cookie = request.cookies.get(REFRESH_COOKIE)
    return cookie.strip() if cookie else None


def uses_cookie_session(request: Request, authorization: str | None) -> bool:
    """Browser cookie sessions require step-up. A Bearer header does not turn them into API clients.

    Bearer-only calls, with no access cookie, stay exempt so tests and scripts keep working.
    """
    del authorization
    return bool(request.cookies.get(ACCESS_COOKIE))


def admin_step_up_valid(request: Request, user_id: str) -> bool:
    raw = request.cookies.get(ADMIN_COOKIE)
    if not raw:
        return False
    try:
        payload = decode_token(raw)
    except JWTError:
        return False
    return (
        payload.get("type") == "admin_step"
        and payload.get("sub") == user_id
        and payload.get("step") == "write"
    )
