"""SQLite database setup, schema, and 5+5 demo seed data for the offline Bar & Restaurant POS."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "bar_pos.db"


def get_db_path() -> Path:
    env_path = os.environ.get("BAR_POS_DB_PATH")
    if env_path:
        return Path(env_path)
    if os.environ.get("VERCEL"):
        return Path("/tmp/bar_pos.db")
    return DEFAULT_DB_PATH


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    phone TEXT DEFAULT '',
    address TEXT DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS tables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    zone TEXT NOT NULL DEFAULT 'Main Hall',
    capacity INTEGER NOT NULL DEFAULT 4,
    assigned_staff_id INTEGER REFERENCES staff(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'FREE'
);

CREATE TABLE IF NOT EXISTS menu_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    short_code TEXT DEFAULT '',
    aliases TEXT DEFAULT '',
    category TEXT NOT NULL,
    item_type TEXT NOT NULL CHECK(item_type IN ('FOOD', 'LIQUOR')),
    unit TEXT NOT NULL DEFAULT 'plate',
    volume_ml REAL NOT NULL DEFAULT 0,
    cost_price REAL NOT NULL DEFAULT 0,
    selling_price REAL NOT NULL,
    cost_60ml REAL NOT NULL DEFAULT 0,
    price_60ml REAL NOT NULL DEFAULT 0,
    tax_rate REAL,
    stock_qty REAL NOT NULL DEFAULT 0,
    low_stock_threshold REAL NOT NULL DEFAULT 5,
    order_count INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS stock_purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_item_id INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
    item_name TEXT NOT NULL,
    qty_added REAL NOT NULL,
    cost_paid REAL NOT NULL,
    supplier TEXT DEFAULT '',
    note TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    day_of_week TEXT NOT NULL DEFAULT 'ALL',
    applies_to TEXT NOT NULL DEFAULT 'ALL',
    discount_type TEXT NOT NULL DEFAULT 'PERCENT' CHECK(discount_type IN ('PERCENT', 'FLAT')),
    discount_value REAL NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Misc',
    amount REAL NOT NULL,
    expense_date TEXT NOT NULL,
    note TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_number TEXT NOT NULL UNIQUE,
    table_id INTEGER REFERENCES tables(id) ON DELETE SET NULL,
    table_name TEXT DEFAULT 'Walk-in',
    staff_id INTEGER REFERENCES staff(id) ON DELETE SET NULL,
    staff_name TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN', 'PRINTED', 'PAID', 'CANCELLED')),
    subtotal REAL NOT NULL DEFAULT 0,
    offer_id INTEGER REFERENCES offers(id) ON DELETE SET NULL,
    offer_name TEXT DEFAULT '',
    offer_discount REAL NOT NULL DEFAULT 0,
    discount_label TEXT DEFAULT '',
    discount_type TEXT NOT NULL DEFAULT 'PERCENT' CHECK(discount_type IN ('PERCENT', 'FLAT')),
    discount_value REAL NOT NULL DEFAULT 0,
    discount_amount REAL NOT NULL DEFAULT 0,
    extra_charge_label TEXT DEFAULT '',
    extra_charge_amount REAL NOT NULL DEFAULT 0,
    food_tax_amount REAL NOT NULL DEFAULT 0,
    liquor_tax_amount REAL NOT NULL DEFAULT 0,
    service_charge_amount REAL NOT NULL DEFAULT 0,
    total_tax REAL NOT NULL DEFAULT 0,
    grand_total REAL NOT NULL DEFAULT 0,
    total_cost REAL NOT NULL DEFAULT 0,
    payment_mode TEXT NOT NULL DEFAULT 'CASH',
    note TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    closed_at TEXT
);

CREATE TABLE IF NOT EXISTS bill_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id INTEGER NOT NULL REFERENCES bills(id) ON DELETE CASCADE,
    menu_item_id INTEGER NOT NULL REFERENCES menu_items(id),
    item_name TEXT NOT NULL,
    size_label TEXT DEFAULT '',
    item_type TEXT NOT NULL,
    category TEXT NOT NULL,
    qty REAL NOT NULL,
    cost_price REAL NOT NULL,
    unit_price REAL NOT NULL,
    tax_rate REAL NOT NULL,
    item_discount_pct REAL NOT NULL DEFAULT 0,
    line_subtotal REAL NOT NULL,
    line_tax REAL NOT NULL,
    line_total REAL NOT NULL
);
"""


DEFAULT_SETTINGS = {
    "restaurant_name": "The Copper Barrel & Kitchen",
    "address": "Main Market Road, City Center",
    "phone": "+91 98765 43210",
    "gstin": "27AABCU9603R1ZM",
    "food_gst_rate": "5.0",
    "liquor_tax_rate": "0.0",
    "service_charge_rate": "0.0",
    "printer_name": "auto",
    "paper_width": "80mm",
    "auto_print": "true",
    "currency": "₹",
}


def _ensure_migrations(conn: sqlite3.Connection) -> None:
    """Safely add new columns if upgrading an existing local DB."""
    migrations = [
        ("menu_items", "cost_60ml", "REAL NOT NULL DEFAULT 0"),
        ("menu_items", "price_60ml", "REAL NOT NULL DEFAULT 0"),
        ("bills", "discount_label", "TEXT DEFAULT ''"),
        ("bills", "extra_charge_label", "TEXT DEFAULT ''"),
        ("bills", "extra_charge_amount", "REAL NOT NULL DEFAULT 0"),
        ("bill_items", "size_label", "TEXT DEFAULT ''"),
        ("staff", "address", "TEXT DEFAULT ''"),
    ]
    for table, col, col_def in migrations:
        cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
        if col not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")


def init_db(db_path: Optional[Path] = None, seed: bool = True) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        _ensure_migrations(conn)
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )
        if seed:
            _seed_initial_data(conn)
        conn.commit()
    finally:
        conn.close()


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0]
    if count > 0:
        return

    # Staff
    staff_rows = [
        ("Rahul Sharma", "Waiter", "9810011223", "House 14, Shastri Nagar, Near Central Park"),
        ("Amit Verma", "Bartender", "9810022334", "Flat 202, Sai Krupa Apts, Station Road"),
        ("Vikram Singh", "Waiter", "9810033445", "Plot 9, Laxmi Colony, Sector 4"),
        ("Priya Nair", "Cashier / Manager", "9810044556", "B-12, Green Park Enclave, Main Road"),
    ]
    conn.executemany(
        "INSERT INTO staff (name, role, phone, address) VALUES (?, ?, ?, ?)", staff_rows
    )

    # Tables
    tables_rows = [
        ("T1", "Main Hall", 4, 1),
        ("T2", "Main Hall", 4, 1),
        ("T3", "Main Hall", 6, 3),
        ("T4", "AC Lounge", 6, 3),
        ("B1", "Bar Counter", 2, 2),
        ("B2", "Bar Counter", 2, 2),
    ]
    conn.executemany(
        "INSERT INTO tables (name, zone, capacity, assigned_staff_id) VALUES (?, ?, ?, ?)",
        tables_rows,
    )

    # Clean 5 Food + 5 Drinks Demo Menu
    # Drinks support 30ml (selling_price / cost_price) and 60ml (price_60ml / cost_60ml)
    menu_rows = [
        # 5 Food Items
        ("Cheese Balls", "CB", "crispy cheese balls,cheesy balls,starter", "Starters", "FOOD", "plate", 0, 75, 220, 0, 0, None, 0, 0, 120),
        ("Chilli Cheese Toast", "CCT", "cheese toast,garlic cheese", "Starters", "FOOD", "plate", 0, 55, 180, 0, 0, None, 0, 0, 85),
        ("Crispy Corn", "CC", "corn,masala corn,starter", "Starters", "FOOD", "plate", 0, 60, 190, 0, 0, None, 0, 0, 95),
        ("Chicken Lollipop", "CL", "chicken,drums of heaven", "Starters", "FOOD", "plate", 0, 120, 310, 0, 0, None, 0, 0, 110),
        ("Butter Chicken", "BC", "chicken curry,mains", "Mains", "FOOD", "plate", 0, 175, 420, 0, 0, None, 0, 0, 88),
        # 5 Drink Items (with 30ml and 60ml prices)
        ("Jameson Irish Whiskey", "JAM", "whisky,whiskey,jameson,peg", "Whisky", "LIQUOR", "peg", 30, 110, 280, 220, 520, None, 0, 0, 115),
        ("Black Label Scotch", "BL", "jw,johnnie walker,scotch,whisky", "Whisky", "LIQUOR", "peg", 30, 165, 390, 330, 740, None, 0, 0, 78),
        ("Old Monk Rum", "OM", "rum,old monk,dark rum", "Rum", "LIQUOR", "peg", 30, 35, 100, 65, 180, None, 0, 0, 150),
        ("Absolut Vodka", "ABS", "vodka,absolut,peg", "Vodka", "LIQUOR", "peg", 30, 95, 250, 190, 470, None, 0, 0, 68),
        ("Kingfisher Ultra", "KFU", "beer,kf ultra,pint", "Beer", "LIQUOR", "peg", 30, 95, 220, 180, 390, None, 0, 0, 190),
    ]
    conn.executemany(
        """
        INSERT INTO menu_items (
            name, short_code, aliases, category, item_type, unit, volume_ml,
            cost_price, selling_price, cost_60ml, price_60ml, tax_rate,
            stock_qty, low_stock_threshold, order_count
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        menu_rows,
    )

    # Weekly Offers
    offers_rows = [
        ("Happy Hour (20% Off Drinks)", "ALL", "LIQUOR", "PERCENT", 20.0, 1),
        ("Wednesday Beer Bash (15% Off Beer)", "Wed", "Beer", "PERCENT", 15.0, 1),
        ("Regular Guest Special (₹150 Off)", "ALL", "ALL", "FLAT", 150.0, 1),
    ]
    conn.executemany(
        """
        INSERT INTO offers (name, day_of_week, applies_to, discount_type, discount_value, is_active)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        offers_rows,
    )
