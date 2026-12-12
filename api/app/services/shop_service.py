from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import secrets
import string
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

from sqlalchemy import exists, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException, BadRequestError, ConflictError, NotFoundError, UnauthorizedError
from app.core.pagination import PaginatedResponse, PaginationParams
from app.models.entities import (
    ShopCartItem,
    ShopCheckoutRequest,
    ShopOrder,
    ShopOrderItem,
    ShopProduct,
)
from app.services.slug import unique_slug

logger = logging.getLogger(__name__)

ORDER_AWAITING = "awaiting_confirm"
ORDER_PACKING = "packing"
ORDER_SHIPPING = "shipping"
ORDER_COMPLETED = "completed"
ORDER_CANCELLED = "cancelled"
ORDER_RETURNED = "returned"

PAYMENT_COD = "cod"
PAYMENT_BANK = "bank_transfer"

_ORDER_STATUS_VI = {
    "awaiting_confirm": "Chờ xác nhận",
    "placed": "Chờ xác nhận",
    "packing": "Đang đóng gói",
    "shipping": "Đang giao",
    "completed": "Hoàn thành",
    "cancelled": "Đã hủy",
    "returned": "Khách trả hàng",
}
_PAY_VI = {
    "cod": "COD",
    "bank_transfer": "Chuyển khoản",
    "unpaid": "Chưa thanh toán",
    "awaiting_transfer": "Chờ CK",
    "paid": "Đã nhận CK",
    "refund_due": "Cần hoàn tiền",
}
_GIFT_STATUS_VI = {
    "unused": "Chưa dùng",
    "processing": "Đang tạo lịch",
    "redeemed": "Đã dùng",
    "void": "Đã hủy",
}

PAY_STATUS_AWAITING = "awaiting_transfer"
PAY_STATUS_PAID = "paid"
PAY_STATUS_COD = "cod"
PAY_STATUS_REFUND_DUE = "refund_due"

FULFILLMENT_FLOW = (
    ORDER_AWAITING,
    ORDER_PACKING,
    ORDER_SHIPPING,
    ORDER_COMPLETED,
)
CANCELLABLE = {ORDER_AWAITING, "placed", ORDER_PACKING, ORDER_SHIPPING}
RETURNABLE = {ORDER_SHIPPING, ORDER_COMPLETED}
CLOSED_ORDERS = {ORDER_CANCELLED, ORDER_RETURNED}
# Nhân viên chỉ đi tới, không nhảy bước và không quay lại.
NV_NEXT_STATUS = {
    ORDER_AWAITING: frozenset({ORDER_PACKING, ORDER_CANCELLED}),
    "placed": frozenset({ORDER_PACKING, ORDER_CANCELLED}),
    ORDER_PACKING: frozenset({ORDER_SHIPPING}),
    ORDER_SHIPPING: frozenset({ORDER_COMPLETED, ORDER_RETURNED}),
}

PHONE_RE = re.compile(r"^0\d{9}$")
IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9._:-]{16,128}$")
PUBLIC_CODE_ALPHABET = string.ascii_uppercase + string.digits
TRANSFER_CODE_RE = re.compile(r"TAPTOT-?[A-Z0-9]{5}")


VN_TZ = timezone(timedelta(hours=7))


def _now() -> datetime:
    return datetime.now(UTC)


def _vn_day_start(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=VN_TZ)


def _is_sqlite(db: Session) -> bool:
    bind = db.get_bind()
    return bool(bind is not None and bind.dialect.name == "sqlite")


def normalize_vn_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", (raw or "").strip())
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return digits


def validate_vn_phone(raw: str) -> str:
    phone = normalize_vn_phone(raw)
    if not PHONE_RE.match(phone):
        raise BadRequestError("Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0")
    return phone


def validate_idempotency_key(raw: str) -> str:
    key = (raw or "").strip()
    if not IDEMPOTENCY_KEY_RE.fullmatch(key):
        raise BadRequestError(
            "Idempotency-Key phải dài 16-128 ký tự và chỉ gồm chữ, số, . _ : -",
            code="idempotency_key_invalid",
        )
    return key


def require_sepay_api_key(authorization: str | None) -> None:
    expected = (get_settings().sepay_webhook_api_key or "").strip()
    if not expected:
        raise UnauthorizedError("SePay webhook is not configured")
    raw = (authorization or "").strip()
    provided = raw[7:].strip() if raw.lower().startswith("apikey ") else ""
    if not provided or len(provided) != len(expected) or not hmac.compare_digest(provided, expected):
        raise UnauthorizedError("Invalid SePay API key")


def transfer_memo(public_code: str) -> str:
    """Bank transfer text. VietinBank only notifies SePay when the memo starts with SEVQR, and rejects a hyphen."""
    compact = (public_code or "").replace("-", "").upper()
    return f"SEVQR {compact}"


def canonical_order_code(raw: str) -> str | None:
    match = TRANSFER_CODE_RE.search((raw or "").upper())
    if not match:
        return None
    compact = match.group(0).replace("-", "")
    return f"TAPTOT-{compact[6:]}"


def sepay_order_code(payload: dict) -> str | None:
    raw_code = str(payload.get("code") or "").strip().upper()
    if TRANSFER_CODE_RE.fullmatch(raw_code):
        return canonical_order_code(raw_code)
    blob = " ".join(str(payload.get(key) or "") for key in ("content", "description"))
    return canonical_order_code(blob)


GALLERY_MAX = 12

SHOP_PATH_BY_KIT = {
    "resistance-band": "day-khang-luc",
    "dumbbell": "ta-don",
    "bar-and-rings": "xa-don-va-vong-treo",
}
SHOP_SLUG_LOOKUP = {
    **SHOP_PATH_BY_KIT,
    **{path: path for path in SHOP_PATH_BY_KIT.values()},
    **{path: kit for kit, path in SHOP_PATH_BY_KIT.items()},
}


def shop_slug_candidates(slug: str) -> list[str]:
    key = (slug or "").strip()
    if not key:
        return []
    out: list[str] = []
    for item in (key, SHOP_SLUG_LOOKUP.get(key)):
        if item and item not in out:
            out.append(item)
    return out


def parse_gallery(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    out: list[str] = []
    for item in data:
        url = str(item or "").strip()
        if url:
            out.append(url)
        if len(out) >= GALLERY_MAX:
            break
    return out


def dump_gallery(urls: list[str] | None) -> str | None:
    cleaned = parse_gallery(json.dumps(urls or []))
    return json.dumps(cleaned, ensure_ascii=False) if cleaned else None


def product_to_dict(row: ShopProduct) -> dict:
    return {
        "id": row.id,
        "slug": row.slug,
        "name_vi": row.name_vi,
        "description_vi": row.description_vi,
        "usage_vi": row.usage_vi,
        "gallery_urls": parse_gallery(row.gallery_json),
        "youtube_url": row.youtube_url,
        "price_vnd": row.price_vnd,
        "stock_qty": row.stock_qty,
        "image_url": row.image_url,
        "is_active": bool(row.is_active),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def order_item_to_dict(row: ShopOrderItem) -> dict:
    return {
        "id": row.id,
        "product_id": row.product_id,
        "name_vi": row.name_vi,
        "unit_price_vnd": row.unit_price_vnd,
        "quantity": row.quantity,
        "line_total_vnd": row.unit_price_vnd * row.quantity,
    }


def amount_due_vnd(row: ShopOrder, items: list[ShopOrderItem] | None) -> int:
    """What the customer must transfer: line totals minus stored discounts."""
    if not items:
        return max(int(row.total_vnd or 0), 0)
    gross = sum(int(item.unit_price_vnd or 0) * int(item.quantity or 0) for item in items)
    due = gross - int(row.discount_vnd or 0) - int(row.promo_discount_vnd or 0)
    return max(due, 0)


def bank_transfer_info(total_vnd: int, public_code: str) -> dict:
    settings = get_settings()
    bin_code = (settings.shop_bank_bin or "").strip()
    account = (settings.shop_bank_account or "").strip()
    name = (settings.shop_bank_account_name or "").strip()
    bank_name = (settings.shop_bank_name or "").strip()
    memo = transfer_memo(public_code)
    qr_url = None
    if bin_code and account:
        qr_url = (
            f"https://img.vietqr.io/image/{bin_code}-{account}-compact2.png"
            f"?amount={int(total_vnd)}"
            f"&addInfo={quote(memo)}"
            f"&accountName={quote(name or 'TAPTOT')}"
        )
    return {
        "bank_name": bank_name or None,
        "bank_bin": bin_code or None,
        "account_number": account or None,
        "account_name": name or None,
        "transfer_content": memo,
        "amount_vnd": int(total_vnd),
        "qr_image_url": qr_url,
    }


def order_to_dict(
    row: ShopOrder,
    items: list[ShopOrderItem] | None = None,
    *,
    include_payment_details: bool = False,
    gift_codes: list[dict[str, Any]] | None = None,
) -> dict:
    payload: dict[str, Any] = {
        "id": row.id,
        "user_id": str(row.user_id) if row.user_id else None,
        "public_code": row.public_code,
        "order_status": row.order_status,
        "fulfillment_status": row.order_status,
        "total_vnd": row.total_vnd,
        "amount_due_vnd": amount_due_vnd(row, items),
        "shipping_fee_vnd": int(row.shipping_fee_vnd or 0),
        "note": row.note,
        "recipient_name": row.recipient_name,
        "phone": row.phone,
        "province_code": row.province_code,
        "province_name": row.province_name,
        "district_name": row.district_name,
        "ward_code": row.ward_code,
        "ward_name": row.ward_name,
        "address_line": row.address_line,
        "payment_method": row.payment_method,
        "payment_status": row.payment_status,
        "discount_percent": round(float(row.discount_percent or 0), 1),
        "discount_vnd": int(row.discount_vnd or 0),
        "promo_code": row.promo_code,
        "promo_percent": int(row.promo_percent or 0),
        "promo_discount_vnd": int(row.promo_discount_vnd or 0),
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }
    if items is not None:
        payload["items"] = [order_item_to_dict(i) for i in items]
    if gift_codes is not None:
        payload["gift_codes"] = gift_codes
    if include_payment_details and row.payment_method == PAYMENT_BANK and row.public_code:
        payload["bank_transfer"] = bank_transfer_info(amount_due_vnd(row, items), row.public_code)
    return payload


class ShopService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_public_products(self, pagination: PaginationParams) -> PaginatedResponse[dict]:
        query = self.db.query(ShopProduct).filter(ShopProduct.is_active.is_(True))
        total = query.count()
        rows = (
            query.order_by(ShopProduct.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
            .all()
        )
        return PaginatedResponse.create(
            [product_to_dict(r) for r in rows],
            total,
            pagination.page,
            pagination.page_size,
        )

    def get_product_by_slug(self, slug: str, *, include_inactive: bool = False) -> dict:
        keys = shop_slug_candidates(slug)
        if not keys:
            raise NotFoundError("ShopProduct", slug)
        row = self.db.query(ShopProduct).filter(ShopProduct.slug.in_(keys)).first()
        if not row or (not row.is_active and not include_inactive):
            raise NotFoundError("ShopProduct", slug)
        return product_to_dict(row)

    def list_admin_products(
        self,
        pagination: PaginationParams,
        *,
        q: str | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[dict]:
        query = self.db.query(ShopProduct)
        if q and q.strip():
            term = f"%{q.strip()}%"
            query = query.filter(
                (ShopProduct.name_vi.ilike(term)) | (ShopProduct.slug.ilike(term))
            )
        if is_active is not None:
            query = query.filter(ShopProduct.is_active.is_(is_active))
        total = query.count()
        rows = (
            query.order_by(ShopProduct.updated_at.desc(), ShopProduct.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
            .all()
        )
        return PaginatedResponse.create(
            [product_to_dict(r) for r in rows],
            total,
            pagination.page,
            pagination.page_size,
        )

    def create_product(self, data: dict) -> dict:
        name = (data.get("name_vi") or "").strip()
        if not name:
            raise BadRequestError("name_vi không được trống")
        price = int(data.get("price_vnd") or 0)
        stock = int(data.get("stock_qty") or 0)
        if price < 0:
            raise BadRequestError("price_vnd phải ≥ 0")
        if stock < 0:
            raise BadRequestError("stock_qty phải ≥ 0")
        now = _now()
        row = ShopProduct(
            slug=unique_slug(
                self.db, ShopProduct, data.get("slug") or name, fallback="san-pham"
            ),
            name_vi=name,
            description_vi=(data.get("description_vi") or "").strip() or None,
            usage_vi=(data.get("usage_vi") or "").strip() or None,
            gallery_json=dump_gallery(data.get("gallery_urls")),
            youtube_url=(data.get("youtube_url") or "").strip() or None,
            price_vnd=price,
            stock_qty=stock,
            image_url=(data.get("image_url") or "").strip() or None,
            is_active=bool(data.get("is_active", True)),
            created_at=now,
            updated_at=now,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return product_to_dict(row)

    def update_product(self, product_id: int, data: dict) -> dict:
        row = self.db.get(ShopProduct, product_id)
        if not row:
            raise NotFoundError("ShopProduct", product_id)
        if "name_vi" in data and data["name_vi"] is not None:
            name = str(data["name_vi"]).strip()
            if not name:
                raise BadRequestError("name_vi không được trống")
            row.name_vi = name
        if "description_vi" in data:
            desc = (data["description_vi"] or "").strip() if data["description_vi"] else ""
            row.description_vi = desc or None
        if "usage_vi" in data:
            usage = (data["usage_vi"] or "").strip() if data["usage_vi"] else ""
            row.usage_vi = usage or None
        if "gallery_urls" in data:
            row.gallery_json = dump_gallery(data.get("gallery_urls") or [])
        if "youtube_url" in data:
            yt = (data["youtube_url"] or "").strip() if data["youtube_url"] else ""
            row.youtube_url = yt or None
        if "price_vnd" in data and data["price_vnd"] is not None:
            price = int(data["price_vnd"])
            if price < 0:
                raise BadRequestError("price_vnd phải ≥ 0")
            row.price_vnd = price
        if "stock_qty" in data and data["stock_qty"] is not None:
            stock = int(data["stock_qty"])
            if stock < 0:
                raise BadRequestError("stock_qty phải ≥ 0")
            row.stock_qty = stock
        if "image_url" in data:
            url = (data["image_url"] or "").strip() if data["image_url"] else ""
            row.image_url = url or None
        if "is_active" in data and data["is_active"] is not None:
            row.is_active = bool(data["is_active"])
        if "slug" in data and data["slug"]:
            row.slug = unique_slug(
                self.db,
                ShopProduct,
                str(data["slug"]),
                exclude_id=row.id,
                fallback="san-pham",
            )
        row.updated_at = _now()
        self.db.commit()
        self.db.refresh(row)
        return product_to_dict(row)

    def delete_product(self, product_id: int) -> None:
        row = self.db.get(ShopProduct, product_id)
        if not row:
            raise NotFoundError("ShopProduct", product_id)
        if row.slug in {"day-khang-luc", "ta-don", "xa-don-va-vong-treo"}:
            raise BadRequestError("Không xóa bộ dụng cụ chuẩn của cửa hàng.")
        self.db.delete(row)
        self.db.commit()

    def get_cart(self, user_id: str) -> dict:
        rows = (
            self.db.query(ShopCartItem, ShopProduct)
            .join(ShopProduct, ShopProduct.id == ShopCartItem.product_id)
            .filter(ShopCartItem.user_id == user_id)
            .all()
        )
        items = []
        total = 0
        for cart, product in rows:
            line = cart.quantity * product.price_vnd
            total += line
            items.append(
                {
                    "product_id": product.id,
                    "name_vi": product.name_vi,
                    "price_vnd": product.price_vnd,
                    "stock_qty": product.stock_qty,
                    "image_url": product.image_url,
                    "is_active": bool(product.is_active),
                    "quantity": cart.quantity,
                    "line_total_vnd": line,
                }
            )
        return {"items": items, "total_vnd": total}

    def add_to_cart(self, user_id: str, product_id: int, quantity: int) -> dict:
        if quantity < 1:
            raise BadRequestError("quantity phải ≥ 1")
        product = self.db.get(ShopProduct, product_id)
        if not product or not product.is_active:
            raise NotFoundError("ShopProduct", product_id)
        if product.stock_qty < 1:
            raise ConflictError("Sản phẩm đã hết hàng")
        row = (
            self.db.query(ShopCartItem)
            .filter(
                ShopCartItem.user_id == user_id,
                ShopCartItem.product_id == product_id,
            )
            .first()
        )
        next_qty = quantity if not row else row.quantity + quantity
        if next_qty > product.stock_qty:
            raise ConflictError(f"Chỉ còn {product.stock_qty} sản phẩm trong kho")
        if row:
            row.quantity = next_qty
        else:
            self.db.add(
                ShopCartItem(
                    user_id=user_id,
                    product_id=product_id,
                    quantity=quantity,
                )
            )
        self.db.commit()
        return self.get_cart(user_id)

    def set_cart_item(self, user_id: str, product_id: int, quantity: int) -> dict:
        product = self.db.get(ShopProduct, product_id)
        row = (
            self.db.query(ShopCartItem)
            .filter(
                ShopCartItem.user_id == user_id,
                ShopCartItem.product_id == product_id,
            )
            .first()
        )
        if quantity <= 0:
            if row:
                self.db.delete(row)
                self.db.commit()
            return self.get_cart(user_id)
        if not product or not product.is_active:
            raise NotFoundError("ShopProduct", product_id)
        if quantity > product.stock_qty:
            raise ConflictError(f"Chỉ còn {product.stock_qty} sản phẩm trong kho")
        if row:
            row.quantity = quantity
        else:
            self.db.add(
                ShopCartItem(
                    user_id=user_id,
                    product_id=product_id,
                    quantity=quantity,
                )
            )
        self.db.commit()
        return self.get_cart(user_id)

    def merge_cart(self, user_id: str, items: list[dict]) -> dict:
        """Merge guest localStorage lines into the authenticated cart."""
        for raw in items or []:
            try:
                product_id = int(raw.get("product_id"))
                quantity = int(raw.get("quantity") or 0)
            except (TypeError, ValueError):
                continue
            if quantity < 1:
                continue
            try:
                self.add_to_cart(user_id, product_id, quantity)
            except (NotFoundError, ConflictError, BadRequestError) as exc:
                logger.info("merge_cart skip product=%s: %s", product_id, exc)
        return self.get_cart(user_id)

    def _alloc_public_code(self) -> str:
        for _ in range(20):
            suffix = "".join(secrets.choice(PUBLIC_CODE_ALPHABET) for _ in range(5))
            code = f"TAPTOT-{suffix}"
            exists = (
                self.db.query(ShopOrder.id)
                .filter(ShopOrder.public_code == code)
                .first()
            )
            if not exists:
                return code
        raise ConflictError("Không tạo được mã đơn, thử lại")

    def _resolve_checkout_lines(
        self,
        *,
        user_id: str | None,
        raw_items: list[dict] | None,
        clear_user_cart: bool,
    ) -> tuple[list[tuple[int, int, ShopProduct]], list[ShopCartItem]]:
        """Return (product_id, qty, product) and cart rows to delete."""
        cart_rows: list[ShopCartItem] = []
        desired: list[tuple[int, int]] = []

        if raw_items:
            for raw in raw_items:
                try:
                    pid = int(raw["product_id"])
                    qty = int(raw.get("quantity") or 0)
                except (KeyError, TypeError, ValueError) as exc:
                    raise BadRequestError("Giỏ hàng không hợp lệ") from exc
                if qty < 1:
                    raise BadRequestError("quantity phải ≥ 1")
                desired.append((pid, qty))
            if user_id and clear_user_cart:
                selected_ids = sorted({pid for pid, _ in desired})
                cart_rows = (
                    self.db.query(ShopCartItem)
                    .filter(
                        ShopCartItem.user_id == user_id,
                        ShopCartItem.product_id.in_(selected_ids),
                    )
                    .all()
                )
        elif user_id:
            cart_rows = (
                self.db.query(ShopCartItem)
                .filter(ShopCartItem.user_id == user_id)
                .all()
            )
            if not cart_rows:
                raise BadRequestError("Giỏ hàng trống")
            desired = [(r.product_id, r.quantity) for r in cart_rows]
        else:
            raise BadRequestError("Giỏ hàng trống")

        product_ids = sorted({pid for pid, _ in desired})
        query = (
            self.db.query(ShopProduct)
            .filter(ShopProduct.id.in_(product_ids))
            .order_by(ShopProduct.id.asc())
        )
        if not _is_sqlite(self.db):
            query = query.with_for_update()
        products = {p.id: p for p in query.all()}

        aggregated: dict[int, int] = {}
        for pid, qty in desired:
            product = products.get(pid)
            if not product or not product.is_active:
                continue
            aggregated[pid] = aggregated.get(pid, 0) + qty

        shortages: list[str] = []
        lines: list[tuple[int, int, ShopProduct]] = []
        missing = [pid for pid in product_ids if pid not in products or not products[pid].is_active]
        if missing:
            shortages.append("Một sản phẩm không còn bán")
        for pid, total in aggregated.items():
            product = products[pid]
            if total > product.stock_qty:
                shortages.append(f"{product.name_vi}: chỉ còn {product.stock_qty}")
        if not shortages:
            for pid, qty in sorted(aggregated.items()):
                lines.append((pid, qty, products[pid]))
        if shortages:
            raise ConflictError("; ".join(shortages))
        if not lines:
            raise BadRequestError("Giỏ hàng không hợp lệ")

        if clear_user_cart and user_id and raw_items:
            wanted = set(aggregated)
            to_clear = [row for row in cart_rows if row.product_id in wanted]
        else:
            to_clear = cart_rows if (clear_user_cart and user_id) else []
        return lines, to_clear

    def _take_stock(self, product: ShopProduct, qty: int) -> None:
        """Subtract stock in one statement. A second buyer who already read the old quantity cannot drive it below zero."""
        result = self.db.execute(
            update(ShopProduct)
            .where(ShopProduct.id == product.id, ShopProduct.stock_qty >= qty)
            .values(stock_qty=ShopProduct.stock_qty - qty, updated_at=_now())
        )
        if result.rowcount != 1:
            current = (
                self.db.query(ShopProduct.stock_qty)
                .filter(ShopProduct.id == product.id)
                .scalar()
            )
            left = int(current or 0)
            raise ConflictError(f"{product.name_vi}: chỉ còn {left}")
        self.db.expire(product)

    @staticmethod
    def _checkout_fingerprint(
        *,
        actor_scope: str,
        note: str | None,
        recipient_name: str | None,
        phone: str | None,
        province_code: str | None,
        province_name: str | None,
        district_code: str | None,
        district_name: str | None,
        ward_code: str | None,
        ward_name: str | None,
        address_line: str | None,
        payment_method: str | None,
        items: list[dict] | None,
        pushup_ticket: str | None,
        promo_code: str | None = None,
    ) -> str:
        aggregated: dict[int, int] = {}
        for raw in items or []:
            try:
                pid = int(raw["product_id"])
                qty = int(raw.get("quantity") or 0)
            except (KeyError, TypeError, ValueError) as exc:
                raise BadRequestError("Giỏ hàng không hợp lệ") from exc
            aggregated[pid] = aggregated.get(pid, 0) + qty
        canonical = {
            "version": "shop-checkout-v2",
            "actor_scope": actor_scope,
            "note": (note or "").strip() or None,
            "recipient_name": (recipient_name or "").strip() or None,
            "phone": normalize_vn_phone(phone or "") or None,
            "province_code": (province_code or "").strip() or None,
            "province_name": (province_name or "").strip() or None,
            "district_code": (district_code or "").strip() or None,
            "district_name": (district_name or "").strip() or None,
            "ward_code": (ward_code or "").strip() or None,
            "ward_name": (ward_name or "").strip() or None,
            "address_line": (address_line or "").strip() or None,
            "payment_method": (payment_method or "").strip().lower() or None,
            "items": (
                [[pid, aggregated[pid]] for pid in sorted(aggregated)]
                if items is not None
                else "account_cart"
            ),
            "pushup_ticket_hash": (
                hashlib.sha256((pushup_ticket or "").strip().encode()).hexdigest()
                if (pushup_ticket or "").strip()
                else None
            ),
        }
        if promo_code:
            canonical["promo_code"] = promo_code
        encoded = json.dumps(
            canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(encoded.encode()).hexdigest()

    def _claim_checkout_request(
        self,
        *,
        actor_scope: str,
        idempotency_key: str,
        request_fingerprint: str,
    ) -> tuple[ShopCheckoutRequest | None, dict | None]:
        key_hash = hashlib.sha256(idempotency_key.encode()).hexdigest()

        def existing_result() -> dict | None:
            existing = self.db.get(
                ShopCheckoutRequest,
                {"actor_scope": actor_scope, "key_hash": key_hash},
            )
            if existing is None:
                return None
            if existing.request_fingerprint != request_fingerprint:
                raise ConflictError(
                    "Idempotency-Key đã được dùng cho nội dung checkout khác",
                    code="idempotency_conflict",
                )
            if existing.order_id is None:
                raise ConflictError(
                    "Checkout cùng Idempotency-Key đang được xử lý",
                    code="idempotency_in_progress",
                )
            order = self.db.get(ShopOrder, existing.order_id)
            if order is None:
                raise ConflictError(
                    "Đơn hàng của Idempotency-Key không còn tồn tại",
                    code="idempotency_order_missing",
                )
            replay = self._order_with_items(order, include_payment_details=True)
            replay["_idempotency_replayed"] = True
            return replay

        replay = existing_result()
        if replay is not None:
            return None, replay

        request_row = ShopCheckoutRequest(
            actor_scope=actor_scope,
            key_hash=key_hash,
            request_fingerprint=request_fingerprint,
            order_id=None,
            created_at=_now(),
        )
        self.db.add(request_row)
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            replay = existing_result()
            if replay is not None:
                return None, replay
            raise
        return request_row, None

    def checkout(
        self,
        user_id: str | None = None,
        note: str | None = None,
        *,
        recipient_name: str | None = None,
        phone: str | None = None,
        province_code: str | None = None,
        province_name: str | None = None,
        district_code: str | None = None,
        district_name: str | None = None,
        ward_code: str | None = None,
        ward_name: str | None = None,
        address_line: str | None = None,
        payment_method: str | None = None,
        items: list[dict] | None = None,
        pushup_ticket: str | None = None,
        promo_code: str | None = None,
        idempotency_key: str | None = None,
        guest_token: str | None = None,
    ) -> dict:
        from app.services.collaborator_promo_service import lookup_promo, merchandise_discounts

        # Backward-compatible: old callers checkout(user_id, note) with server cart only.
        promo_row = lookup_promo(self.db, promo_code)
        shipping_required = any(
            [
                recipient_name,
                phone,
                province_code,
                province_name,
                district_code,
                district_name,
                ward_code,
                ward_name,
                address_line,
                payment_method,
                items,
            ]
        )

        if shipping_required or not user_id:
            name = (recipient_name or "").strip()
            if len(name) < 2:
                raise BadRequestError("Họ và tên người nhận bắt buộc")
            phone_norm = validate_vn_phone(phone or "")
            for label, value in (
                ("Tỉnh/Thành phố", province_name),
                ("Phường/Xã", ward_name),
            ):
                if not (value or "").strip():
                    raise BadRequestError(f"{label} bắt buộc")
            addr = (address_line or "").strip()
            if len(addr) < 3:
                raise BadRequestError("Địa chỉ số nhà / đường bắt buộc")
            method = (payment_method or "").strip().lower()
            if method not in {PAYMENT_COD, PAYMENT_BANK}:
                raise BadRequestError("Chọn COD hoặc chuyển khoản")
            pay_status = PAY_STATUS_COD if method == PAYMENT_COD else PAY_STATUS_AWAITING
        else:
            # Legacy logged-in note-only checkout
            name = None
            phone_norm = None
            province_code = province_name = None
            district_code = district_name = None
            ward_code = ward_name = None
            addr = None
            method = PAYMENT_COD
            pay_status = PAY_STATUS_COD

        checkout_request: ShopCheckoutRequest | None = None
        if idempotency_key:
            key = validate_idempotency_key(idempotency_key)
            if user_id:
                actor_scope = f"user:{user_id}"
            else:
                token = (guest_token or "").strip()
                if not token:
                    raise ConflictError(
                        "Trình duyệt chưa có cookie. Gửi lại đơn.",
                        code="guest_cookie_required",
                    )
                actor_scope = f"guest:{token}"
            fingerprint = self._checkout_fingerprint(
                actor_scope=actor_scope,
                note=note,
                recipient_name=name,
                phone=phone_norm,
                province_code=province_code,
                province_name=province_name,
                district_code=district_code,
                district_name=district_name,
                ward_code=ward_code,
                ward_name=ward_name,
                address_line=addr,
                payment_method=method,
                items=items,
                pushup_ticket=pushup_ticket,
                promo_code=promo_row.code if promo_row else None,
            )
            checkout_request, replay = self._claim_checkout_request(
                actor_scope=actor_scope,
                idempotency_key=key,
                request_fingerprint=fingerprint,
            )
            if replay is not None:
                return replay

        lines, cart_to_clear = self._resolve_checkout_lines(
            user_id=user_id,
            raw_items=items,
            clear_user_cart=True,
        )

        discount_percent = 0
        ticket_session = None
        raw_ticket = (pushup_ticket or "").strip()
        if raw_ticket:
            from app.services.pushup_challenge import ticket_for_checkout

            discount_percent, ticket_session = ticket_for_checkout(self.db, raw_ticket)

        public_code = self._alloc_public_code()
        total = 0
        order = ShopOrder(
            user_id=user_id,
            order_status=ORDER_AWAITING,
            total_vnd=0,
            shipping_fee_vnd=0,
            discount_percent=0,
            discount_vnd=0,
            note=(note or "").strip() or None,
            created_at=_now(),
            public_code=public_code,
            recipient_name=name,
            phone=phone_norm,
            province_code=(province_code or "").strip() or None,
            province_name=(province_name or "").strip() or None,
            district_name=(district_name or "").strip() or None,
            ward_code=(ward_code or "").strip() or None,
            ward_name=(ward_name or "").strip() or None,
            address_line=addr,
            payment_method=method,
            payment_status=pay_status,
        )
        self.db.add(order)
        self.db.flush()
        if checkout_request is not None:
            checkout_request.order_id = order.id

        order_items: list[ShopOrderItem] = []
        for _pid, qty, product in lines:
            self._take_stock(product, qty)
            line_total = product.price_vnd * qty
            total += line_total
            item = ShopOrderItem(
                order_id=order.id,
                product_id=product.id,
                name_vi=product.name_vi,
                unit_price_vnd=product.price_vnd,
                quantity=qty,
            )
            self.db.add(item)
            order_items.append(item)

        for cart in cart_to_clear:
            self.db.delete(cart)

        promo_percent = int(promo_row.discount_percent) if promo_row else 0
        discount_vnd, promo_vnd = merchandise_discounts(total, discount_percent, promo_percent)
        total -= discount_vnd + promo_vnd
        if ticket_session is not None:
            ticket_session.entry_used_at = _now()
        order.discount_percent = discount_percent
        order.discount_vnd = discount_vnd
        order.promo_code = promo_row.code if promo_row else None
        order.promo_owner_user_id = promo_row.user_id if promo_row else None
        order.promo_percent = promo_percent
        order.promo_discount_vnd = promo_vnd
        order.total_vnd = 0 if method == PAYMENT_BANK else total
        self.db.flush()
        from app.services.redeem_code_service import RedeemCodeService

        RedeemCodeService(self.db).issue_for_order(order, order_items, created_by=user_id)
        self.db.commit()
        self.db.refresh(order)
        for item in order_items:
            self.db.refresh(item)

        result = order_to_dict(order, order_items, include_payment_details=True)
        if checkout_request is not None:
            result["_idempotency_replayed"] = False
        self._sync_order_sheet(order, order_items)
        return result

    def track_order(self, phone: str, public_code: str) -> dict:
        phone_norm = validate_vn_phone(phone)
        code = (public_code or "").strip().upper()
        if not code.startswith("TAPTOT-"):
            raise NotFoundError("ShopOrder", code)
        row = (
            self.db.query(ShopOrder)
            .filter(ShopOrder.phone == phone_norm, ShopOrder.public_code == code)
            .first()
        )
        if not row:
            raise NotFoundError("ShopOrder", code)
        return self._order_with_items(row, include_payment_details=True)

    def _filtered_admin_orders(
        self,
        *,
        order_status: str | None = None,
        payment_method: str | None = None,
        created_from: date | None = None,
        created_to: date | None = None,
        product_id: int | None = None,
        sort: str | None = None,
    ):
        query = self.db.query(ShopOrder)
        if order_status:
            query = query.filter(ShopOrder.order_status == order_status)
        if product_id is not None:
            if product_id < 1:
                raise BadRequestError("Sản phẩm không hợp lệ")
            query = query.filter(
                exists().where(
                    ShopOrderItem.order_id == ShopOrder.id,
                    ShopOrderItem.product_id == product_id,
                )
            )
        if payment_method:
            method = payment_method.strip().lower()
            if method not in {PAYMENT_COD, PAYMENT_BANK}:
                raise BadRequestError("Phương thức thanh toán không hợp lệ")
            query = query.filter(ShopOrder.payment_method == method)
        if created_from:
            query = query.filter(ShopOrder.created_at >= _vn_day_start(created_from))
        if created_to:
            query = query.filter(ShopOrder.created_at < _vn_day_start(created_to) + timedelta(days=1))
        newest_last = (sort or "").strip().lower() == "asc"
        created = ShopOrder.created_at.asc() if newest_last else ShopOrder.created_at.desc()
        order_id = ShopOrder.id.asc() if newest_last else ShopOrder.id.desc()
        return query.order_by(created, order_id)

    def list_admin_orders(
        self,
        pagination: PaginationParams,
        *,
        order_status: str | None = None,
        payment_method: str | None = None,
        created_from: date | None = None,
        created_to: date | None = None,
        product_id: int | None = None,
        sort: str | None = None,
    ) -> PaginatedResponse[dict]:
        query = self._filtered_admin_orders(
            order_status=order_status,
            payment_method=payment_method,
            created_from=created_from,
            created_to=created_to,
            product_id=product_id,
            sort=sort,
        )
        total = query.count()
        rows = query.offset(pagination.offset).limit(pagination.page_size).all()
        return PaginatedResponse.create(
            [self._order_with_items(r, include_gift_codes=True) for r in rows],
            total,
            pagination.page,
            pagination.page_size,
        )

    def export_admin_orders_xlsx(
        self,
        *,
        order_status: str | None = None,
        payment_method: str | None = None,
        created_from: date | None = None,
        created_to: date | None = None,
        product_id: int | None = None,
        sort: str | None = None,
    ) -> bytes:
        from io import BytesIO

        from openpyxl import Workbook
        from openpyxl.styles import Font
        from openpyxl.utils import get_column_letter

        from app.models.entities import ProductRedeemCode

        rows = self._filtered_admin_orders(
            order_status=order_status,
            payment_method=payment_method,
            created_from=created_from,
            created_to=created_to,
            product_id=product_id,
            sort=sort,
        ).all()
        order_ids = [int(row.id) for row in rows]
        items_by_order: dict[int, list[ShopOrderItem]] = {oid: [] for oid in order_ids}
        codes_by_order: dict[int, list[str]] = {oid: [] for oid in order_ids}
        if order_ids:
            for item in self.db.query(ShopOrderItem).filter(ShopOrderItem.order_id.in_(order_ids)).all():
                items_by_order.setdefault(int(item.order_id), []).append(item)
            for code in (
                self.db.query(ProductRedeemCode)
                .filter(ProductRedeemCode.order_id.in_(order_ids))
                .order_by(ProductRedeemCode.id.asc())
                .all()
            ):
                if code.order_id is None:
                    continue
                label = _GIFT_STATUS_VI.get(code.status or "", code.status or "")
                codes_by_order.setdefault(int(code.order_id), []).append(
                    f"{code.code} ({label})" if label else code.code
                )

        book = Workbook()
        sheet = book.active
        sheet.title = "Đơn hàng"
        headers = [
            "Mã đơn",
            "Thời gian",
            "Trạng thái",
            "Người nhận",
            "Số điện thoại",
            "Địa chỉ",
            "Sản phẩm",
            "Tổng tiền",
            "Phí giao",
            "Giảm thử thách",
            "Mã giảm giá",
            "Giảm mã",
            "Thanh toán",
            "Trạng thái thanh toán",
            "Ghi chú",
            "Mã kích hoạt",
        ]
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for row in rows:
            created = row.created_at
            if created is not None and created.tzinfo is None:
                created = created.replace(tzinfo=UTC)
            when = created.astimezone(VN_TZ).strftime("%Y-%m-%d %H:%M") if created else ""
            address = ", ".join(
                part
                for part in (row.address_line, row.ward_name, row.district_name, row.province_name)
                if part
            )
            products = "; ".join(
                f"{item.name_vi} × {int(item.quantity or 0)}"
                for item in items_by_order.get(int(row.id), [])
            )
            sheet.append(
                [
                    row.public_code or f"#{row.id}",
                    when,
                    _ORDER_STATUS_VI.get(row.order_status or "", row.order_status or ""),
                    row.recipient_name or "",
                    row.phone or "",
                    address,
                    products,
                    int(row.total_vnd or 0),
                    int(row.shipping_fee_vnd or 0),
                    int(row.discount_vnd or 0),
                    row.promo_code or "",
                    int(row.promo_discount_vnd or 0),
                    _PAY_VI.get(row.payment_method or "", row.payment_method or ""),
                    _PAY_VI.get(row.payment_status or "", row.payment_status or ""),
                    row.note or "",
                    "; ".join(codes_by_order.get(int(row.id), [])),
                ]
            )
        for index, header in enumerate(headers, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = min(36, max(14, len(header) + 4))
        out = BytesIO()
        book.save(out)
        return out.getvalue()

    def update_order_status(self, order_id: int, order_status: str, *, strict: bool = False) -> dict:
        status = (order_status or "").strip().lower()
        if strict:
            self._assert_nv_transition(order_id, status)
        if status == ORDER_CANCELLED:
            return self.cancel_order(order_id)
        if status == ORDER_RETURNED:
            return self.return_order(order_id)
        if status not in FULFILLMENT_FLOW:
            raise BadRequestError("Trạng thái đơn không hợp lệ")
        query = self.db.query(ShopOrder).filter(ShopOrder.id == order_id)
        if not _is_sqlite(self.db):
            query = query.with_for_update()
        row = query.first()
        if not row:
            raise NotFoundError("ShopOrder", order_id)
        if row.order_status in CLOSED_ORDERS:
            raise BadRequestError("Đơn đã đóng, không đổi trạng thái")
        row.order_status = status
        self.db.commit()
        self.db.refresh(row)
        self._sync_order_sheet(row)
        return self._order_with_items(row, include_gift_codes=True)

    def _assert_nv_transition(self, order_id: int, status: str) -> None:
        query = self.db.query(ShopOrder).filter(ShopOrder.id == order_id)
        if not _is_sqlite(self.db):
            query = query.with_for_update()
        row = query.first()
        if not row:
            raise NotFoundError("ShopOrder", order_id)
        allowed = NV_NEXT_STATUS.get(row.order_status or "", frozenset())
        if status not in allowed:
            raise BadRequestError("Không đổi được trạng thái này")

    def bulk_update_order_status(self, order_ids: list[int], order_status: str, *, strict: bool = False) -> dict:
        status = (order_status or "").strip().lower()
        if status not in FULFILLMENT_FLOW and status not in CLOSED_ORDERS:
            raise BadRequestError("Trạng thái đơn không hợp lệ")
        ids: list[int] = []
        seen: set[int] = set()
        for raw in order_ids:
            oid = int(raw)
            if oid in seen:
                continue
            seen.add(oid)
            ids.append(oid)
        updated: list[int] = []
        skipped: list[int] = []
        errors: list[dict[str, Any]] = []
        for oid in ids:
            row = self.db.get(ShopOrder, oid)
            if not row:
                errors.append({"id": oid, "message": f"ShopOrder '{oid}' not found"})
                continue
            if row.order_status == status:
                skipped.append(oid)
                continue
            try:
                self.update_order_status(oid, status, strict=strict)
                updated.append(oid)
            except AppException as exc:
                errors.append({"id": oid, "message": exc.message})
        return {
            "updated_count": len(updated),
            "skipped_count": len(skipped),
            "error_count": len(errors),
            "updated_ids": updated,
            "skipped_ids": skipped,
            "errors": errors,
        }

    def cancel_order(self, order_id: int) -> dict:
        query = self.db.query(ShopOrder).filter(ShopOrder.id == order_id)
        if not _is_sqlite(self.db):
            query = query.with_for_update()
        row = query.first()
        if not row:
            raise NotFoundError("ShopOrder", order_id)
        if row.order_status not in CANCELLABLE:
            raise BadRequestError("Chỉ hủy được đơn chưa hoàn thành")
        items = self._restore_stock_and_revoke(row)
        if row.payment_status == PAY_STATUS_PAID:
            row.payment_status = PAY_STATUS_REFUND_DUE
        row.order_status = ORDER_CANCELLED
        self.db.commit()
        self.db.refresh(row)
        self._sync_order_sheet(row, items)
        return self._order_with_items(row, include_gift_codes=True)

    def return_order(self, order_id: int) -> dict:
        query = self.db.query(ShopOrder).filter(ShopOrder.id == order_id)
        if not _is_sqlite(self.db):
            query = query.with_for_update()
        row = query.first()
        if not row:
            raise NotFoundError("ShopOrder", order_id)
        if row.order_status == ORDER_RETURNED:
            raise BadRequestError("Đơn đã trả hàng")
        if row.order_status not in RETURNABLE:
            raise BadRequestError("Chỉ nhận trả hàng khi đơn đang giao hoặc đã hoàn thành")
        items = self._restore_stock_and_revoke(row)
        if row.payment_status == PAY_STATUS_PAID:
            row.payment_status = PAY_STATUS_REFUND_DUE
        row.order_status = ORDER_RETURNED
        self.db.commit()
        self.db.refresh(row)
        self._sync_order_sheet(row, items)
        return self._order_with_items(row, include_gift_codes=True)

    def _restore_stock_and_revoke(self, row: ShopOrder) -> list[ShopOrderItem]:
        items = (
            self.db.query(ShopOrderItem)
            .filter(ShopOrderItem.order_id == row.id)
            .all()
        )
        product_ids = [i.product_id for i in items if i.product_id]
        products: dict[int, ShopProduct] = {}
        if product_ids:
            pquery = self.db.query(ShopProduct).filter(ShopProduct.id.in_(product_ids))
            if not _is_sqlite(self.db):
                pquery = pquery.with_for_update()
            products = {p.id: p for p in pquery.all()}
        for item in items:
            if item.product_id and item.product_id in products:
                product = products[item.product_id]
                product.stock_qty += item.quantity
                product.updated_at = _now()
        from app.services.redeem_code_service import RedeemCodeService

        RedeemCodeService(self.db).revoke_for_order(row.id)
        return items

    def _sync_order_sheet(self, order: ShopOrder, items: list[ShopOrderItem] | None = None) -> None:
        if items is None:
            items = self.db.query(ShopOrderItem).filter(ShopOrderItem.order_id == order.id).all()
        from app.services.order_sheets import schedule_order_sync

        schedule_order_sync(order, items)

    def apply_sepay_transfer(self, payload: dict) -> dict:
        """Match an incoming SePay credit to a bank-transfer order.

        Business mismatches return success so SePay does not retry forever.
        """
        txn_id = str(payload.get("id") or "").strip()
        transfer_type = str(payload.get("transferType") or "").strip().lower()
        if transfer_type != "in":
            logger.info("SePay ignored transferType=%s id=%s", transfer_type or "-", txn_id or "-")
            return {"success": True, "matched": False, "reason": "ignored_direction"}
        if not txn_id:
            logger.info("SePay missing transaction id")
            return {"success": True, "matched": False, "reason": "missing_id"}

        code = sepay_order_code(payload)
        if not code:
            logger.warning("SePay no order code id=%s", txn_id)
            return {"success": True, "matched": False, "reason": "no_code"}

        try:
            amount_vnd = int(payload.get("transferAmount"))
        except (TypeError, ValueError):
            logger.warning("SePay bad amount id=%s", txn_id)
            return {"success": True, "matched": False, "reason": "bad_amount"}

        existing = (
            self.db.query(ShopOrder).filter(ShopOrder.sepay_transaction_id == txn_id).first()
        )
        if existing is not None:
            return {"success": True, "matched": existing.public_code == code, "reason": "already_paid"}

        query = self.db.query(ShopOrder).filter(ShopOrder.public_code == code)
        if not _is_sqlite(self.db):
            query = query.with_for_update()
        row = query.first()
        if row is None or row.payment_method != PAYMENT_BANK:
            logger.warning("SePay order not found code=%s id=%s", code, txn_id)
            return {"success": True, "matched": False, "reason": "not_found"}
        if row.order_status in CLOSED_ORDERS:
            logger.warning("SePay order closed code=%s status=%s id=%s", code, row.order_status, txn_id)
            return {"success": True, "matched": False, "reason": "cancelled"}
        items = self.db.query(ShopOrderItem).filter(ShopOrderItem.order_id == row.id).all()
        expected = amount_due_vnd(row, items)
        if expected != amount_vnd:
            logger.warning(
                "SePay amount mismatch code=%s expected=%s got=%s id=%s",
                code,
                expected,
                amount_vnd,
                txn_id,
            )
            return {"success": True, "matched": False, "reason": "amount_mismatch"}
        if row.payment_status == PAY_STATUS_PAID:
            logger.info(
                "SePay order already paid code=%s existing=%s new=%s",
                code,
                row.sepay_transaction_id,
                txn_id,
            )
            return {"success": True, "matched": False, "reason": "already_paid"}

        row.payment_status = PAY_STATUS_PAID
        row.total_vnd = amount_vnd
        row.sepay_transaction_id = txn_id
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            logger.info("SePay transaction id already stored id=%s", txn_id)
            return {"success": True, "matched": False, "reason": "already_paid"}
        self.db.refresh(row)
        self._sync_order_sheet(row)
        return {"success": True, "matched": True, "reason": "paid"}

    def _order_with_items(
        self,
        row: ShopOrder,
        *,
        include_payment_details: bool = False,
        include_gift_codes: bool = False,
    ) -> dict:
        items = (
            self.db.query(ShopOrderItem)
            .filter(ShopOrderItem.order_id == row.id)
            .all()
        )
        gift_codes = None
        if include_gift_codes:
            from app.services.redeem_code_service import RedeemCodeService

            gift_codes = RedeemCodeService(self.db).list_for_order(row.id)
        return order_to_dict(
            row,
            items,
            include_payment_details=include_payment_details,
            gift_codes=gift_codes,
        )
