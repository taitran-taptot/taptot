"""Scripted chat: seven fixed questions about orders, events, gear, and the 100-day plan."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import client_ip
from app.services.assistant_answer import answer_question
from app.services.assistant_limits import admit
from app.services.site_faq import SiteFaqService

router = APIRouter(prefix="/assistant", tags=["assistant"])


class AskIn(BaseModel):
    chat_id: str = Field(min_length=36, max_length=36)
    text: str = Field(min_length=1, max_length=300)


class AskHitOut(BaseModel):
    kind: str
    title: str
    body: str
    href: str | None = None
    action: str | None = None


class AskSuggestionOut(BaseModel):
    label: str
    text: str


class AskOut(BaseModel):
    hits: list[AskHitOut]
    suggestions: list[AskSuggestionOut]
    remaining_in_chat: int


@router.post("/ask", response_model=AskOut)
def ask(
    payload: AskIn,
    request: Request,
    db: Session = Depends(get_db),
    device_id: str | None = Header(default=None, alias="X-Device-Id"),
) -> AskOut:
    remaining = admit(device_id, client_ip(request), payload.chat_id, payload.text)
    hits, suggestions = answer_question(payload.text, SiteFaqService(db).chat_guides())
    return AskOut(
        hits=[
            AskHitOut(
                kind=hit.kind,
                title=hit.title,
                body=hit.body,
                href=hit.href,
                action=hit.action,
            )
            for hit in hits
        ],
        suggestions=[AskSuggestionOut(**item) for item in suggestions],
        remaining_in_chat=remaining,
    )
