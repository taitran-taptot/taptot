"""Upsert shop orders to a Google Sheet via Apps Script.

Payload ``kind`` is ``order``. The script finds the row by ``public_code`` and
updates it, or appends a row when the code is new. See
``api/scripts/google_order_sheet.gs``.
"""

from __future__ import annotations

import logging
import queue
import threading
from typing import Any

import httpx

from app.core.config import get_settings
from app.models.entities import ShopOrder, ShopOrderItem

logger = logging.getLogger(__name__)
_SHEET_TIMEOUT = 5.0
_QUEUE: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue()
_WORKER: threading.Thread | None = None
_WORKER_LOCK = threading.Lock()


def _sheet_ok(response: httpx.Response) -> bool:
    if response.status_code >= 400:
        return False
    try:
        return response.json().get("ok") is True
    except Exception:
        return False

_STATUS_LABELS = {
    "awaiting_confirm": "Chờ xác nhận",
    "placed": "Chờ xác nhận",
    "packing": "Đang đóng gói",
    "shipping": "Đang giao",
    "completed": "Hoàn thành",
    "cancelled": "Đã hủy",
    "returned": "Khách trả hàng",
}

_PAYMENT_LABELS = {
    "cod": "COD",
    "bank_transfer": "Chuyển khoản",
    "unpaid": "Chưa thanh toán",
    "awaiting_transfer": "Chờ chuyển khoản",
    "paid": "Đã thanh toán",
    "refund_due": "Cần hoàn tiền",
}


def _post_sheet(url: str, payload: dict[str, Any]) -> None:
    try:
        response = httpx.post(url, json=payload, timeout=_SHEET_TIMEOUT, follow_redirects=True)
        if not _sheet_ok(response):
            logger.warning(
                "Order sheet webhook HTTP %s body %s",
                response.status_code,
                (getattr(response, "text", "") or "")[:180],
            )
    except Exception:
        logger.exception("Order sheet webhook failed")


def _worker() -> None:
    while True:
        url, payload = _QUEUE.get()
        try:
            _post_sheet(url, payload)
        finally:
            _QUEUE.task_done()


def _ensure_worker() -> None:
    global _WORKER
    with _WORKER_LOCK:
        if _WORKER is not None and _WORKER.is_alive():
            return
        _WORKER = threading.Thread(target=_worker, name="order-sheet", daemon=True)
        _WORKER.start()


def schedule_order_sync(order: ShopOrder, items: list[ShopOrderItem]) -> None:
    """Queue the sheet update so checkout and status changes are not blocked.

    One worker keeps updates for the same order in the order they were queued.
    The payload is copied now, while the database row is still loaded.
    """
    settings = get_settings()
    url = (settings.order_sheets_webhook_url or "").strip()
    if not url:
        logger.warning("Order sheet skipped for %s: ORDER_SHEETS_WEBHOOK_URL is empty", order.public_code)
        return
    payload = _payload(order, items, settings.order_sheets_secret or "")
    _QUEUE.put((url, payload))
    _ensure_worker()


def flush_order_sheet_queue(timeout: float = 5.0) -> bool:
    """Wait until queued sheet posts finish. Used by tests."""
    _ensure_worker()
    done = threading.Event()

    def _mark() -> None:
        _QUEUE.join()
        done.set()

    threading.Thread(target=_mark, daemon=True).start()
    return done.wait(timeout)


def sync_order_row(order: ShopOrder, items: list[ShopOrderItem]) -> None:
    settings = get_settings()
    url = (settings.order_sheets_webhook_url or "").strip()
    if not url:
        logger.warning("Order sheet skipped for %s: ORDER_SHEETS_WEBHOOK_URL is empty", order.public_code)
        return
    payload = _payload(order, items, settings.order_sheets_secret or "")
    _post_sheet(url, payload)


def _payload(order: ShopOrder, items: list[ShopOrderItem], secret: str) -> dict[str, Any]:
    method = _PAYMENT_LABELS.get(order.payment_method or "", order.payment_method or "")
    pay = _PAYMENT_LABELS.get(order.payment_status or "", order.payment_status or "")
    payment = " · ".join(part for part in (method, pay) if part)
    address = ", ".join(
        part
        for part in (
            order.address_line,
            order.ward_name,
            order.district_name,
            order.province_name,
        )
        if part
    )
    products = "; ".join(f"{item.name_vi} × {item.quantity}" for item in items)
    created = order.created_at.isoformat(timespec="seconds") if order.created_at else ""
    return {
        "secret": secret,
        "kind": "order",
        "time": created,
        "public_code": order.public_code or "",
        "status": _STATUS_LABELS.get(order.order_status or "", order.order_status or ""),
        "recipient_name": order.recipient_name or "",
        "phone": order.phone or "",
        "address": address,
        "products": products,
        "total_vnd": int(order.total_vnd or 0),
        "discount_vnd": int(order.discount_vnd or 0),
        "promo_code": order.promo_code or "",
        "promo_discount_vnd": int(order.promo_discount_vnd or 0),
        "payment": payment,
        "note": order.note or "",
    }
