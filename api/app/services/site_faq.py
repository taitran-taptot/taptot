from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.entities import SiteFaq
from app.services.assistant_answer import DEFAULT_FAQS

_ACTIONS = {"order_track"}


def clean_href(raw: Any) -> str | None:
    text = str(raw or "").strip()
    if not text:
        return None
    if len(text) > 500:
        raise BadRequestError("Link tối đa 500 ký tự")
    if text.startswith("/") and not text.startswith("//"):
        return text
    if text.startswith("https://") or text.startswith("http://"):
        return text
    raise BadRequestError("Link phải bắt đầu bằng / hoặc http")


def clean_action(raw: Any, *, show_in_chat: bool) -> str | None:
    text = str(raw or "").strip()
    if not text or not show_in_chat:
        return None
    if text not in _ACTIONS:
        raise BadRequestError("Hành động không hợp lệ")
    return text


def faq_public(row: SiteFaq) -> dict[str, Any]:
    return {
        "id": row.id,
        "question": row.question,
        "answer": row.answer,
        "href": row.href or None,
        "show_in_chat": bool(row.show_in_chat),
        "action": row.action or None,
        "sort_order": row.sort_order,
    }


def faq_guide(row: SiteFaq) -> dict[str, Any]:
    return {
        "question": row.question,
        "answer": row.answer,
        "href": row.href or None,
        "show_in_chat": bool(row.show_in_chat),
        "action": row.action or None,
        "sort_order": row.sort_order,
        "title": "",
    }


class SiteFaqService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_rows(self) -> list[SiteFaq]:
        return list(self.db.scalars(select(SiteFaq).order_by(SiteFaq.sort_order, SiteFaq.id)))

    def public_items(self) -> dict[str, Any]:
        try:
            rows = self.list_rows()
        except SQLAlchemyError:
            self.db.rollback()
            return {"items": []}
        return {"items": [faq_public(row) for row in rows]}

    def chat_guides(self) -> list[dict[str, Any]] | None:
        """None means the table is missing or still empty, so the scripted menu stays."""
        try:
            rows = self.list_rows()
        except SQLAlchemyError:
            self.db.rollback()
            return None
        if not rows:
            return None
        return [faq_guide(row) for row in rows]

    def create(self, raw: dict[str, Any]) -> dict[str, Any]:
        row = SiteFaq(question="", answer="")
        self._apply(row, raw)
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return faq_public(row)

    def update(self, faq_id: int, raw: dict[str, Any]) -> dict[str, Any]:
        row = self.db.get(SiteFaq, faq_id)
        if row is None:
            raise NotFoundError("FAQ", faq_id)
        self._apply(row, raw)
        self.db.commit()
        self.db.refresh(row)
        return faq_public(row)

    def delete(self, faq_id: int) -> dict[str, Any]:
        row = self.db.get(SiteFaq, faq_id)
        if row is None:
            raise NotFoundError("FAQ", faq_id)
        self.db.delete(row)
        self.db.commit()
        return {"ok": True}

    def _apply(self, row: SiteFaq, raw: dict[str, Any]) -> None:
        question = str(raw.get("question") or "").strip()
        answer = str(raw.get("answer") or "").strip()
        if not question or len(question) > 300:
            raise BadRequestError("Câu hỏi cần từ 1 đến 300 ký tự")
        if not answer or len(answer) > 4000:
            raise BadRequestError("Câu trả lời cần từ 1 đến 4000 ký tự")
        show_in_chat = bool(raw.get("show_in_chat"))
        sort_order = raw.get("sort_order", 0)
        try:
            order = int(sort_order)
        except (TypeError, ValueError) as exc:
            raise BadRequestError("Thứ tự không hợp lệ") from exc
        if order < 0 or order > 9999:
            raise BadRequestError("Thứ tự từ 0 đến 9999")
        row.question = question
        row.answer = answer
        row.href = clean_href(raw.get("href"))
        row.show_in_chat = show_in_chat
        row.action = clean_action(raw.get("action"), show_in_chat=show_in_chat)
        row.sort_order = order
        row.updated_at = datetime.now(UTC)


def seed_site_faqs(db: Session) -> None:
    if db.scalar(select(SiteFaq.id).limit(1)) is not None:
        return
    now = datetime.now(UTC)
    for item in DEFAULT_FAQS:
        db.add(
            SiteFaq(
                question=str(item["question"]),
                answer=str(item["answer"]),
                href=item.get("href") or None,
                show_in_chat=bool(item.get("show_in_chat")),
                action=item.get("action") or None,
                sort_order=int(item.get("sort_order") or 0),
                updated_at=now,
            )
        )
    db.commit()
