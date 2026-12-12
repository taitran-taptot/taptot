import logging
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.assistant import router as assistant_router
from app.api.v1.auth import router as auth_router
from app.api.v1.ai import router as ai_router
from app.api.v1.domain import build_domain_routers
from app.api.v1.registry import build_resource_routers
from app.core.auth_cookies import new_guest_token, read_guest_token, set_guest_cookie
from app.core.config import get_settings
from app.core.csrf import CsrfOriginMiddleware
from app.core.database import engine
from app.core.exceptions import AppException
from app.core.migrations import run_startup_migrations
from app.core.rate_limit import RateLimitMiddleware
from app.core.security_headers import SecurityHeadersMiddleware
from app.core.startup_checks import assert_security_settings

settings = get_settings()
logging.basicConfig(level=logging.INFO if settings.debug else logging.WARNING)
logger = logging.getLogger(__name__)


_migrations = {"state": "pending"}


def _run_startup_migrations() -> None:
    try:
        run_startup_migrations(engine, logger=logger)
        _migrations["state"] = "ok"
        logger.info("Startup migrations finished")
    except Exception:
        _migrations["state"] = "failed"
        logger.exception("Startup migrations failed")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    assert_security_settings(settings)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    # Bind the HTTP port before schema work so the reverse-proxy healthcheck is not 502.
    threading.Thread(
        target=_run_startup_migrations, name="startup-migrations", daemon=True
    ).start()
    yield


def create_app() -> FastAPI:
    show_docs = settings.debug and settings.app_env.lower() not in {"production", "prod"}
    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        docs_url="/docs" if show_docs else None,
        redoc_url="/redoc" if show_docs else None,
        openapi_url="/openapi.json" if show_docs else None,
        lifespan=lifespan,
    )
    # Dev: allow any localhost/127.0.0.1 port (Next may run on 3001+). Prod: use CORS_ORIGINS.
    cors_origins = settings.cors_origin_list
    cors_origin_regex = None
    if (settings.app_env or "").lower() in {"development", "dev", "local"}:
        cors_origin_regex = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(CsrfOriginMiddleware)
    # Added last so it is outermost and 429 responses still get CORS headers.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins or ["http://localhost:3000"],
        allow_origin_regex=cors_origin_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            "X-Signature",
            "X-Device-Id",
            "Idempotency-Key",
        ],
        expose_headers=["Idempotency-Replayed"],
    )

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        content: dict[str, str] = {"detail": exc.message}
        if exc.code:
            content["code"] = exc.code
        response = JSONResponse(status_code=exc.status_code, content=content)
        # Raising discards cookies set on the route response, so the retry cookie lives here.
        if exc.code == "guest_cookie_required" and read_guest_token(request) is None:
            set_guest_cookie(response, new_guest_token())
        return response

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "app": settings.app_name,
            "status": "ok",
            "docs": "/docs",
            "frontend": "http://localhost:3000",
            "cooking_posts": "/api/v1/cooking-posts",
            "shop_products": "/api/v1/shop/products",
        }

    @app.get("/health")
    def root_health():
        state = _migrations["state"]
        body = {"status": "ok", "migrations": state, "env": settings.app_env}
        if state == "failed":
            body["status"] = "degraded"
            return JSONResponse(status_code=503, content=body)
        if state == "pending":
            body["status"] = "starting"
        return body

    class RevalidatingStaticFiles(StaticFiles):
        def file_response(self, *args, **kwargs):
            response = super().file_response(*args, **kwargs)
            response.headers["Cache-Control"] = "public, max-age=3600, stale-while-revalidate=86400"
            return response

    # Only expose user media publicly — exports stay private (served via FileResponse)
    media_public = Path(settings.upload_dir) / "media"
    media_public.mkdir(parents=True, exist_ok=True)
    app.mount("/media", RevalidatingStaticFiles(directory=str(media_public)), name="media")

    api_router = APIRouter(prefix=settings.api_v1_prefix)
    api_router.include_router(auth_router)
    api_router.include_router(ai_router)
    api_router.include_router(assistant_router)
    api_router.include_router(build_domain_routers())
    api_router.include_router(build_resource_routers())
    app.include_router(api_router)

    return app


app = create_app()
