"""Scripted answers for events, orders, tracking, and the 100-day challenge."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

def _lines(*items: str) -> str:
    return "\n".join(f"• {item}" for item in items)


_ORDER = _lines(
    "Tham gia sự kiện để nhận ưu đãi.",
    "Chọn dụng cụ và bấm Thêm vào giỏ.",
    "Mở giỏ, điền họ tên, số điện thoại, tỉnh hoặc thành phố, phường hoặc xã, và địa chỉ.",
    "Chọn thanh toán khi nhận hàng hoặc chuyển khoản QR.",
    "Đồng ý điều khoản và bấm Tiếp tục.",
    "Mã đơn có dạng TAPTOT-….",
)
_TRACK = _lines(
    "Nhập số điện thoại đã dùng khi đặt.",
    "Nhập mã đơn dạng TAPTOT-….",
)
_EVENT = _lines(
    "Vào Sự kiện.",
    "Chọn Plank giảm giá.",
    "Bật camera và giữ plank trong 1 phút.",
    "Ưu đãi tự áp khi mua dụng cụ. Plank đủ 1 phút giảm 10%.",
)
_CHALLENGE = _lines(
    "Vào Bắt đầu và chọn Thử thách 100 ngày.",
    "Nhập mã kích hoạt TT-XXXX-XXXX trên tem kèm dụng cụ.",
    "Điền tuổi, chiều cao và cân nặng.",
    "Chọn một loại dụng cụ.",
    "Nhập đủ 4 bài kiểm tra thể lực.",
    "Chọn số phút mỗi buổi và số buổi mỗi tuần.",
    "Chọn món trong kho thực phẩm cho thực đơn.",
    "Xác nhận để tạo lịch.",
)

def _faq(
    question: str,
    answer: str,
    *,
    href: str | None = None,
    action: str | None = None,
    sort_order: int = 0,
    show_in_chat: bool = True,
    title: str = "",
) -> dict[str, str | int | bool | None]:
    return {
        "question": question,
        "answer": answer,
        "href": href,
        "action": action,
        "sort_order": sort_order,
        "show_in_chat": show_in_chat,
        "title": title,
    }


DEFAULT_CHAT_GUIDES: list[dict[str, str | int | bool | None]] = [
    _faq("Cách tham gia sự kiện giảm giá", _EVENT, href="/sukien", sort_order=1, title="Sự kiện"),
    _faq(
        "Cách đặt hàng",
        _ORDER,
        href="/mua-dung-cu#danh-sach-san-pham",
        sort_order=2,
    ),
    _faq("Cách tra cứu đơn hàng", _TRACK, action="order_track", sort_order=3),
    _faq(
        "Cách tạo lịch thử thách 100 ngày",
        _CHALLENGE,
        href="/batdau",
        sort_order=4,
        title="Thử thách 100 ngày",
    ),
]

DEFAULT_FAQS: list[dict[str, str | int | bool | None]] = [
    *DEFAULT_CHAT_GUIDES,
    _faq(
        "Nếu muốn xem lại lịch thì phải làm sao?",
        "Dùng mã được cấp, điền vào taptot.vn/lich/TT-XXXX-XXXX.",
        sort_order=5,
        show_in_chat=False,
    ),
]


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
    action: str | None = None
    suggestions: list[dict[str, str]] = field(default_factory=list)


def chat_guides(guides: list[dict] | None) -> list[dict]:
    source = DEFAULT_CHAT_GUIDES if guides is None else guides
    rows = [row for row in source if row.get("show_in_chat")]
    return sorted(rows, key=lambda row: (int(row.get("sort_order") or 0), str(row.get("question") or "")))


def chat_menu(guides: list[dict] | None) -> list[dict[str, str]]:
    menu: list[dict[str, str]] = []
    for index, row in enumerate(chat_guides(guides), start=1):
        menu.append({"label": f"{index}. {row['question']}", "text": str(row["question"])})
    return menu


def answer_question(
    text: str,
    guides: list[dict] | None = None,
) -> tuple[list[AssistantHit], list[dict[str, str]]]:
    rows = chat_guides(guides)
    menu = chat_menu(guides)
    phrase = normalize_ask(text)
    for row in rows:
        if normalize_ask(str(row.get("question") or "")) != phrase:
            continue
        href = row.get("href")
        action = row.get("action")
        return [
            AssistantHit(
                kind="guide",
                title=str(row.get("title") or ""),
                body=str(row.get("answer") or ""),
                href=str(href) if href else None,
                action=str(action) if action else None,
            )
        ], menu
    return [AssistantHit(kind="empty", title="", body="Bạn cần hỏi gì?")], menu
