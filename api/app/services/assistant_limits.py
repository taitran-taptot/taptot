"""In-memory caps for the catalog chat: one device, one IP, one chat segment."""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from dataclasses import dataclass

from app.core.exceptions import BadRequestError, TooManyRequestsError
from app.services.fam_gen_cap import normalize_device_id

WINDOW_SECONDS = 10 * 60
CHAT_TTL_SECONDS = 12 * 3600
DEVICE_LIMIT = 30
IP_LIMIT = 40
CHAT_LIMIT = 20
MIN_GAP_SECONDS = 2.0

_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)

_lock = threading.Lock()
_device_hits: dict[str, deque[float]] = {}
_ip_hits: dict[str, deque[float]] = {}


@dataclass
class _Chat:
    count: int = 0
    last_at: float = 0.0
    last_text: str = ""


_chats: dict[str, _Chat] = {}


def reset_limits() -> None:
    with _lock:
        _device_hits.clear()
        _ip_hits.clear()
        _chats.clear()


def normalize_chat_id(raw: str | None) -> str:
    value = (raw or "").strip()
    if not _UUID_RE.match(value):
        raise BadRequestError("Đoạn chat không hợp lệ. Hãy mở lại ô chat.", code="chat_id_invalid")
    return value.lower()


def _prune(now: float) -> None:
    device_cutoff = now - WINDOW_SECONDS
    for bucket in (_device_hits, _ip_hits):
        for key, hits in list(bucket.items()):
            while hits and hits[0] <= device_cutoff:
                hits.popleft()
            if not hits:
                bucket.pop(key, None)
    chat_cutoff = now - CHAT_TTL_SECONDS
    for key, chat in list(_chats.items()):
        if chat.last_at <= chat_cutoff:
            _chats.pop(key, None)


def _trim(hits: deque[float], now: float) -> None:
    cutoff = now - WINDOW_SECONDS
    while hits and hits[0] <= cutoff:
        hits.popleft()


def admit(device_raw: str | None, ip: str, chat_raw: str | None, text: str) -> int:
    """Accept one question. Returns how many messages remain in this chat."""
    device_id = normalize_device_id(device_raw)
    chat_id = normalize_chat_id(chat_raw)
    cleaned = " ".join((text or "").split())
    if not cleaned:
        raise BadRequestError("Nhập câu hỏi.")
    now = time.monotonic()
    with _lock:
        _prune(now)
        chat = _chats.get(chat_id) or _Chat()
        if chat.last_text and chat.last_text == cleaned:
            raise BadRequestError("Bạn vừa gửi câu này.", code="assistant_repeat")
        if chat.last_at and now - chat.last_at < MIN_GAP_SECONDS:
            raise TooManyRequestsError("Đợi một chút rồi gửi tiếp.", code="assistant_gap")
        if chat.count >= CHAT_LIMIT:
            raise TooManyRequestsError(
                "Đoạn chat đã đủ 20 tin. Hãy bắt đầu đoạn mới.",
                code="assistant_chat_full",
            )
        device_hits = _device_hits.setdefault(device_id, deque())
        _trim(device_hits, now)
        if len(device_hits) >= DEVICE_LIMIT:
            raise TooManyRequestsError(
                "Máy này đã hỏi đủ 30 câu trong 10 phút. Hãy đợi rồi hỏi tiếp.",
                code="assistant_device_limit",
            )
        ip_key = (ip or "unknown").strip()[:64] or "unknown"
        ip_hits = _ip_hits.setdefault(ip_key, deque())
        _trim(ip_hits, now)
        if len(ip_hits) >= IP_LIMIT:
            raise TooManyRequestsError(
                "Mạng này đã hỏi đủ 40 câu trong 10 phút. Hãy đợi rồi hỏi tiếp.",
                code="assistant_ip_limit",
            )
        device_hits.append(now)
        ip_hits.append(now)
        chat.count += 1
        chat.last_at = now
        chat.last_text = cleaned
        _chats[chat_id] = chat
        return CHAT_LIMIT - chat.count
