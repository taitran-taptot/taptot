"""Scripted answers for events, orders, tracking, and the 100-day challenge."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

def _lines(*items: str) -> str:
    return "\n".join(f"• {item}" for item in items)


_ORDER = _lines(
    "Thêm sản phẩm vào giỏ.",
    "Điền họ tên, số điện thoại, tỉnh hoặc thành phố, phường hoặc xã, và địa chỉ.",
    "Chọn thanh toán khi nhận hàng hoặc chuyển khoản.",
    "Đọc lại đơn và bấm Xác nhận thì đơn mới được tạo.",
    "Mã đơn có dạng TAPTOT-….",
)
_TRACK = _lines(
    "Nhập số điện thoại đã dùng khi đặt.",
    "Nhập mã đơn dạng TAPTOT-….",
)
_EVENT = _lines(
    "Vào Sự kiện.",
    "Chọn Chống đẩy giảm giá hoặc Plank giảm giá.",
    "Bật camera và làm bài theo hướng dẫn.",
    "Ưu đãi dùng khi mua dụng cụ.",
)
_CHALLENGE = _lines(
    "Vào Bắt đầu, chọn Thử thách 100 ngày.",
    "Nếu được hỏi mã tem, nhập mã TT- trên sản phẩm.",
    "Chọn một bộ dụng cụ.",
    "Chọn món để lên thực đơn.",
    "Lịch mở sau khi tạo xong.",
)

MENU: list[dict[str, str]] = [
    {"label": "1. Cách tham gia sự kiện giảm giá", "text": "Cách tham gia sự kiện giảm giá"},
    {"label": "2. Cách đặt hàng", "text": "Cách đặt hàng"},
    {"label": "3. Cách tra cứu đơn hàng", "text": "Cách tra cứu đơn hàng"},
    {"label": "4. Cách tạo lịch thử thách 100 ngày", "text": "Cách tạo lịch thử thách 100 ngày"},
]

_GUIDES = {
    "cach tham gia su kien giam gia": ("Sự kiện", _EVENT, "/sukien"),
    "cach dat hang": ("", _ORDER, "/mua-dung-cu#danh-sach-san-pham"),
    "cach tra cuu don hang": ("", _TRACK, None),
    "cach tao lich thu thach 100 ngay": ("Thử thách 100 ngày", _CHALLENGE, "/batdau"),
}


def fold_vi(text: str) -> str:
    raw = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d").replace("Đ", "d"))
    return "".join(c for c in raw if unicodedata.category(c) != "Mn")


def normalize_ask(text: str) -> str:
    folded = fold_vi(text)
    folded = re.sub(r"[^a-z0-9\s]", " ", folded)
    folded = re.sub(r"\s+", " ", folded).strip()
    return re.sub(r"^\d+\s+", "", folded)


@dataclass
class AssistantHit:
    kind: str
    title: str
    body: str
    href: str | None = None
    suggestions: list[dict[str, str]] = field(default_factory=list)


def _menu_reply(body: str) -> tuple[list[AssistantHit], list[dict[str, str]]]:
    return [AssistantHit(kind="empty", title="", body=body)], list(MENU)


def answer_question(text: str) -> tuple[list[AssistantHit], list[dict[str, str]]]:
    phrase = normalize_ask(text)
    guide = _GUIDES.get(phrase)
    if guide:
        title, body, href = guide
        return [AssistantHit(kind="guide", title=title, body=body, href=href)], list(MENU)
    return _menu_reply("Bạn cần hỏi gì?")
