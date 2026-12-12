import logging
import time
from collections import defaultdict, deque

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_AUTH_SUFFIXES = (
    "/auth/login",
    "/auth/confirm-password",
)


def classify_rate_limit(path: str, method: str = "GET") -> tuple[str, int]:
    """Return (bucket_prefix, max_requests) for this path."""
    settings = get_settings()
    method = (method or "GET").upper()
    normalized = path.rstrip("/") or "/"
    if any(normalized.endswith(p) or p in normalized for p in _AUTH_SUFFIXES):
        return "auth", 20
    if method == "POST" and normalized.endswith("/ai/generate-workout-schedule"):
        return "ai-gen", max(1, int(settings.ai_generate_rate_limit))
    if method == "POST" and "/pushup-challenge/" in normalized:
        return "pushup-challenge", max(1, int(settings.public_plan_create_rate_limit))
    if method == "POST" and normalized.endswith("/shop/orders/track"):
        return "shop-track", max(1, int(settings.shop_track_rate_limit))
    if method == "POST" and normalized.endswith("/shop/orders"):
        return "shop-checkout", max(1, int(settings.shop_checkout_rate_limit))
    if method == "POST" and normalized.endswith("/contact/trainer"):
        return "trainer-contact", max(1, int(settings.trainer_contact_rate_limit))
    return "ip", settings.rate_limit_requests


def rate_limit_window(bucket: str) -> int:
    settings = get_settings()
    if bucket == "trainer-contact":
        return max(1, int(settings.trainer_contact_rate_window_seconds))
    return settings.rate_limit_window_seconds


def _bounded_ip(value: str) -> str:
    return value.strip()[:64]


def client_ip(request: Request, *, trust_forwarded: bool | None = None) -> str:
    """Client address for rate limits.

    Behind the reverse proxy, prefer X-Real-IP. Nginx sets that from the
    connection and overwrites any client-supplied value. If it is missing,
    use the last X-Forwarded-For hop (the address the proxy appended), never
    the first hop a client can prepend.
    """
    settings = get_settings()
    if trust_forwarded is None:
        trust_forwarded = bool(settings.rate_limit_trust_x_forwarded_for)
    if trust_forwarded:
        real_ip = _bounded_ip(request.headers.get("x-real-ip") or "")
        if real_ip:
            return real_ip
        hops = [hop.strip() for hop in (request.headers.get("x-forwarded-for") or "").split(",")]
        last = hops[-1] if hops else ""
        if last:
            return last[:64]
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        settings = get_settings()
        self.max_requests = settings.rate_limit_requests
        self.window = settings.rate_limit_window_seconds
        self.redis_url = settings.redis_url
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._redis = None
        if self.redis_url:
            try:
                import redis

                self._redis = redis.from_url(self.redis_url, decode_responses=True)
                self._redis.ping()
                logger.info("Rate limiter using Redis")
            except Exception as exc:
                logger.warning("Redis unavailable, using in-memory rate limit: %s", exc)
                self._redis = None

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path.startswith(("/health", "/docs", "/openapi.json", "/redoc", "/media")):
            return await call_next(request)

        bucket, max_req = classify_rate_limit(request.url.path, request.method)
        window = rate_limit_window(bucket)
        ip = client_ip(request)
        remaining = self._check_limit(f"{bucket}:{ip}", max_req, window)
        if remaining < 0:
            if bucket == "ai-gen":
                body = {
                    "detail": "Bạn thao tác quá nhanh. Vui lòng đợi khoảng 1 phút rồi thử lại.",
                    "code": "ai_gen_rate_limit",
                }
            elif bucket == "trainer-contact":
                body = {
                    "detail": "Bạn gửi liên hệ quá nhiều lần. Vui lòng đợi khoảng 10 phút rồi thử lại.",
                    "code": "trainer_contact_rate_limit",
                }
            else:
                body = {"detail": "Rate limit exceeded"}
            return JSONResponse(status_code=429, content=body)

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(max_req)
        response.headers["X-RateLimit-Remaining"] = str(max(remaining, 0))
        return response

    def _check_limit(self, client_ip: str, max_requests: int | None = None, window: int | None = None) -> int:
        limit = max_requests if max_requests is not None else self.max_requests
        win = window if window is not None else self.window
        if self._redis:
            key = f"rl:{client_ip}"
            count = int(self._redis.incr(key))
            ttl = int(self._redis.ttl(key) or -1)
            if ttl < 0:
                self._redis.expire(key, win)
            return limit - count

        now = time.time()
        self._prune_expired(now, win)
        hits = self._hits[client_ip]
        while hits and hits[0] <= now - win:
            hits.popleft()
        if not hits:
            self._hits.pop(client_ip, None)
            hits = self._hits[client_ip]
        if len(hits) >= limit:
            return -1
        hits.append(now)
        return limit - len(hits)

    def _prune_expired(self, now: float, win: int, *, min_keys: int = 256) -> None:
        if len(self._hits) < min_keys:
            return
        cutoff = now - win
        stale = [key for key, dq in self._hits.items() if not dq or dq[-1] <= cutoff]
        for key in stale:
            self._hits.pop(key, None)
