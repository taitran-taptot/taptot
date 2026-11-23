"""Liệt kê các route REST của FastAPI (không khởi động server, không kết nối DB)."""

from __future__ import annotations

import inspect
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
API_DIR = ROOT / "api"


def load_routes() -> list[dict]:
    sys.path.insert(0, str(API_DIR))
    cwd = os.getcwd()
    os.chdir(API_DIR)
    try:
        from fastapi.routing import APIRoute

        from app.main import app
    finally:
        os.chdir(cwd)

    rows: list[dict] = []
    for prefix, r in _walk(app.routes, "", APIRoute):
        module = inspect.getmodule(r.endpoint)
        mod_name = module.__name__ if module else ""
        router = mod_name.rsplit(".", 1)[-1] if mod_name.startswith("app.api") else mod_name
        doc = (inspect.getdoc(r.endpoint) or "").strip().split("\n")[0]
        for method in sorted(r.methods - {"HEAD", "OPTIONS"}):
            rows.append(
                {
                    "method": method,
                    "path": prefix + r.path,
                    "router": router,
                    "handler": r.endpoint.__name__,
                    "summary": r.summary or doc,
                    "deps": _dep_names(r),
                }
            )
    rows.sort(key=lambda x: (x["router"], x["path"], x["method"]))
    return rows


def _walk(routes, prefix: str, api_route_cls):
    """FastAPI >= 0.139 gói router con trong _IncludedRouter, cần đi đệ quy."""
    for r in routes:
        if isinstance(r, api_route_cls):
            yield prefix, r
        elif hasattr(r, "original_router"):
            ctx = getattr(r, "include_context", None)
            sub_prefix = getattr(ctx, "prefix", "") or ""
            yield from _walk(r.original_router.routes, prefix + sub_prefix, api_route_cls)


def _dep_names(route) -> set[str]:
    names: set[str] = set()

    def walk(dep):
        for sub in dep.dependencies:
            if sub.call is not None:
                names.add(getattr(sub.call, "__name__", str(sub.call)))
            walk(sub)

    walk(route.dependant)
    return names


if __name__ == "__main__":
    routes = load_routes()
    print(len(routes), "endpoint")
    for r in routes:
        print(r["method"], r["path"], r["router"], sorted(r["deps"]))
