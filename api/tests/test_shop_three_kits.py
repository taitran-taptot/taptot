"""Shop catalog is three wizard kits at 500_000 VND."""

from datetime import UTC, datetime

from sqlalchemy import create_engine, text

from app.core.migrations.ensures import (
    ensure_home_equipment_catalog_v2,
    ensure_shop_three_kits,
)


def _engine():
    engine = create_engine("sqlite:///:memory:")
    now = datetime.now(UTC).isoformat()
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE equipment (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT NOT NULL UNIQUE,
                    name_vi TEXT NOT NULL,
                    name_en TEXT,
                    category TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    image_url TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE shop_products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT UNIQUE NOT NULL,
                    name_vi TEXT NOT NULL,
                    description_vi TEXT,
                    price_vnd INTEGER NOT NULL,
                    stock_qty INTEGER NOT NULL DEFAULT 0,
                    image_url TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO shop_products
                    (slug, name_vi, description_vi, price_vnd, stock_qty, image_url,
                     is_active, created_at, updated_at)
                VALUES
                    ('gymnastic-rings', 'Vòng treo', NULL, 0, 0, NULL, 1, :now, :now),
                    ('pull-up-bar', 'Xà đơn', NULL, 200000, 5, NULL, 1, :now, :now),
                    ('resistance-band-2', 'Tube', NULL, 100000, 5, NULL, 1, :now, :now)
                """
            ),
            {"now": now},
        )
    return engine


def test_shop_three_kits_replaces_catalog():
    engine = _engine()
    ensure_home_equipment_catalog_v2(engine)
    ensure_shop_three_kits(engine)
    with engine.begin() as conn:
        rows = conn.execute(
            text("SELECT slug, name_vi, price_vnd, is_active FROM shop_products ORDER BY slug")
        ).fetchall()
    slugs = [r[0] for r in rows]
    assert slugs == ["day-khang-luc", "ta-don", "xa-don-va-vong-treo"]
    assert all(r[2] == 500000 for r in rows)
    assert all(r[3] == 1 for r in rows)
    names = {r[0]: r[1] for r in rows}
    assert names["day-khang-luc"] == "Dây kháng lực ngũ sắc"
    assert names["ta-don"] == "Tạ đơn"
    assert names["xa-don-va-vong-treo"] == "Xà đơn treo tường và Vòng treo"


def test_existing_kit_keeps_price_name_and_active_flag():
    engine = _engine()
    now = datetime.now(UTC).isoformat()
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO shop_products
                    (slug, name_vi, description_vi, price_vnd, stock_qty, image_url,
                     is_active, created_at, updated_at)
                VALUES
                    ('day-khang-luc', 'Ten cu', 'Mo ta cu', 450000, 4, 'cover.png',
                     0, :now, :now)
                """
            ),
            {"now": now},
        )
    ensure_shop_three_kits(engine)
    with engine.begin() as conn:
        row = conn.execute(
            text(
                """
                SELECT name_vi, price_vnd, is_active, description_vi
                FROM shop_products WHERE slug = 'day-khang-luc'
                """
            )
        ).one()
        inserted = conn.execute(
            text("SELECT price_vnd, is_active FROM shop_products WHERE slug = 'ta-don'")
        ).one()
    assert row == ("Ten cu", 450000, 0, "Mo ta cu")
    assert inserted == (500000, 1)


def test_seed_keeps_product_that_has_an_order_or_redeem_batch():
    engine = _engine()
    now = datetime.now(UTC).isoformat()
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE shop_order_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL,
                    product_id INTEGER,
                    name_vi TEXT NOT NULL,
                    unit_price_vnd INTEGER NOT NULL,
                    quantity INTEGER NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE product_redeem_batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER,
                    qty INTEGER NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO shop_products
                    (slug, name_vi, description_vi, price_vnd, stock_qty, image_url,
                     is_active, created_at, updated_at)
                VALUES
                    ('ao-thun', 'Ao', NULL, 100000, 2, NULL, 1, :now, :now),
                    ('mu', 'Mu', NULL, 50000, 2, NULL, 1, :now, :now),
                    ('resistance-band', 'Day cu', NULL, 100000, 2, NULL, 1, :now, :now),
                    ('day-khang-luc', 'Day', NULL, 500000, 2, NULL, 1, :now, :now),
                    ('lo-tem', 'Lo', NULL, 100000, 1, NULL, 1, :now, :now)
                """
            ),
            {"now": now},
        )
        ordered_id = conn.execute(
            text("SELECT id FROM shop_products WHERE slug = 'ao-thun'")
        ).scalar()
        renamed_id = conn.execute(
            text("SELECT id FROM shop_products WHERE slug = 'resistance-band'")
        ).scalar()
        batch_id = conn.execute(
            text("SELECT id FROM shop_products WHERE slug = 'lo-tem'")
        ).scalar()
        conn.execute(
            text(
                """
                INSERT INTO shop_order_items
                    (order_id, product_id, name_vi, unit_price_vnd, quantity)
                VALUES
                    (1, :ordered, 'Ao', 100000, 1),
                    (2, :renamed, 'Day cu', 100000, 1)
                """
            ),
            {"ordered": ordered_id, "renamed": renamed_id},
        )
        conn.execute(
            text("INSERT INTO product_redeem_batches (product_id, qty) VALUES (:pid, 5)"),
            {"pid": batch_id},
        )
    ensure_shop_three_kits(engine)
    with engine.begin() as conn:
        slugs = [
            row[0]
            for row in conn.execute(text("SELECT slug FROM shop_products ORDER BY slug")).fetchall()
        ]
        still_linked = conn.execute(
            text("SELECT product_id FROM shop_order_items ORDER BY order_id")
        ).fetchall()
    assert "ao-thun" in slugs
    assert "resistance-band" in slugs
    assert "lo-tem" in slugs
    assert "mu" not in slugs
    assert "day-khang-luc" in slugs
    assert "ta-don" in slugs
    assert "xa-don-va-vong-treo" in slugs
    assert [row[0] for row in still_linked] == [ordered_id, renamed_id]


def test_home_catalog_no_longer_inserts_rings_shop_sku():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE equipment (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT NOT NULL UNIQUE,
                    name_vi TEXT NOT NULL,
                    name_en TEXT,
                    category TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    image_url TEXT
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE shop_products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT UNIQUE NOT NULL,
                    name_vi TEXT NOT NULL,
                    description_vi TEXT,
                    price_vnd INTEGER NOT NULL,
                    stock_qty INTEGER NOT NULL DEFAULT 0,
                    image_url TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
                """
            )
        )
    ensure_home_equipment_catalog_v2(engine)
    with engine.begin() as conn:
        shop = conn.execute(text("SELECT COUNT(*) FROM shop_products")).scalar()
        rings = conn.execute(
            text("SELECT COUNT(*) FROM equipment WHERE slug = 'gymnastic-rings'")
        ).scalar()
    assert shop == 0
    assert rings == 1
