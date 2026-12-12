"""Per-request cache for repeated catalog reads during one plan generation."""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Any

_box: ContextVar[dict[str, Any] | None] = ContextVar("wg_request_cache", default=None)


def begin_request_cache() -> Token:
    return _box.set({})


def end_request_cache(token: Token) -> None:
    _box.reset(token)


def request_cache() -> dict[str, Any] | None:
    return _box.get()
