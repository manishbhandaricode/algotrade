"""SQLite database setup, schema, and initial seed data for the offline Bar & Restaurant POS."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "bar_pos.db"


def get_db_path() -> Path:
    env_path = os.environ.get("BAR_POS_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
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
    discount_type TEXT NOT NULL DEFAULT 'PERCENT' CHECK(discount_type IN ('PERCENT', 'FLAT')),
    discount_value REAL NOT NULL DEFAULT 0,
    discount_amount REAL NOT NULL DEFAULT 0,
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


def init_db(db_path: Optional[Path] = None, seed: bool = True) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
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
        ("Rahul Sharma", "Waiter", "9810011223"),
        ("Amit Verma", "Bartender", "9810022334"),
        ("Vikram Singh", "Waiter", "9810033445"),
        ("Priya Nair", "Cashier / Manager", "9810044556"),
    ]
    conn.executemany(
        "INSERT INTO staff (name, role, phone) VALUES (?, ?, ?)", staff_rows
    )

    # Tables
    tables_rows = [
        ("T1", "Main Hall", 4, 1),
        ("T2", "Main Hall", 4, 1),
        ("T3", "Main Hall", 6, 3),
        ("T4", "Main Hall", 4, 3),
        ("T5", "AC Lounge", 6, 1),
        ("T6", "AC Lounge", 8, 3),
        ("B1", "Bar Counter", 2, 2),
        ("B2", "Bar Counter", 2, 2),
        ("B3", "Bar Counter", 2, 2),
        ("VIP-1", "VIP Cabin", 10, 4),
    ]
    conn.executemany(
        "INSERT INTO tables (name, zone, capacity, assigned_staff_id) VALUES (?, ?, ?, ?)",
        tables_rows,
    )

    # Menu items: includes many "Cheese ..." items to demonstrate smart instant search!
    menu_rows = [
        # Food - Starters (note multiple Cheese items with distinct short_codes & popularity)
        ("Cheese Balls", "CB", "crispy cheese balls,cheesy balls,starter", "Starters", "FOOD", "plate", 0, 75, 220, None, 45, 8, 120),
        ("Chilli Cheese Toast", "CCT", "cheese toast,garlic cheese", "Starters", "FOOD", "plate", 0, 55, 180, None, 40, 8, 85),
        ("Cheese Garlic Bread", "CGB", "garlic bread,cheese bread", "Starters", "FOOD", "plate", 0, 60, 190, None, 35, 8, 70),
        ("CheeseLoaded Nachos", "CN", "nachos,cheese nachos", "Starters", "FOOD", "plate", 0, 80, 240, None, 30, 5, 55),
        ("Cheese Paneer Tikka", "CPT", "paneer tikka,cheesy paneer", "Tandoor", "FOOD", "plate", 0, 110, 290, None, 28, 5, 42),
        ("Crispy Corn", "CC", "corn,masala corn", "Starters", "FOOD", "plate", 0, 60, 190, None, 40, 8, 95),
        ("Peanut Masala", "PM", "chakna,bar snack", "Starters", "FOOD", "plate", 0, 35, 130, None, 60, 10, 140),
        ("Chicken Lollipop", "CL", "chicken,drums of heaven", "Starters", "FOOD", "plate", 0, 120, 310, None, 32, 6, 110),
        ("Tandoori Chicken Half", "TCH", "tandoori,chicken", "Tandoor", "FOOD", "plate", 0, 160, 380, None, 20, 4, 65),
        ("Butter Chicken", "BC", "chicken curry,mains", "Mains", "FOOD", "plate", 0, 175, 420, None, 25, 5, 88),
        ("Dal Makhani", "DM", "dal,black dal,mains", "Mains", "FOOD", "plate", 0, 90, 280, None, 30, 5, 76),
        ("Butter Naan", "BN", "roti,naan,bread", "Mains", "FOOD", "piece", 0, 15, 60, None, 100, 20, 180),
        ("Veg Hakka Noodles", "VHN", "noodles,chinese", "Chinese", "FOOD", "plate", 0, 75, 230, None, 35, 5, 64),
        # Liquor
        ("Kingfisher Ultra Pint", "KFU", "beer,kf ultra,pint", "Beer", "LIQUOR", "bottle", 330, 95, 220, None, 72, 12, 190),
        ("Budweiser Magnum 650ml", "BUD", "beer,bud,strong", "Beer", "LIQUOR", "bottle", 650, 140, 320, None, 48, 10, 135),
        ("Corona Extra Pint", "COR", "beer,corona,imported", "Beer", "LIQUOR", "bottle", 330, 160, 360, None, 36, 8, 82),
        ("Jameson Irish Whiskey 30ml", "JAM30", "whisky,whiskey,jameson,peg", "Whisky", "LIQUOR", "peg", 30, 110, 280, None, 120, 15, 115),
        ("Jameson Irish Whiskey 60ml", "JAM60", "whisky,whiskey,jameson,large", "Whisky", "LIQUOR", "peg", 60, 220, 520, None, 60, 10, 92),
        ("Black Label 30ml", "BL30", "jw,johnnie walker,scotch,whisky", "Whisky", "LIQUOR", "peg", 30, 165, 390, None, 90, 12, 78),
        ("Black Label 60ml", "BL60", "jw,johnnie walker,scotch,large", "Whisky", "LIQUOR", "peg", 60, 330, 740, None, 45, 8, 54),
        ("Absolut Vodka 30ml", "ABS30", "vodka,absolut,peg", "Vodka", "LIQUOR", "peg", 30, 95, 250, None, 80, 12, 68),
        ("Old Monk Rum 60ml", "OM60", "rum,old monk,dark rum", "Rum", "LIQUOR", "peg", 60, 65, 180, None, 110, 15, 150),
        ("Long Island Iced Tea", "LIIT", "cocktail,liit", "Cocktails", "LIQUOR", "glass", 250, 145, 480, None, 50, 8, 96),
        ("Mojito Classic", "MOJ", "cocktail,mint,rum", "Cocktails", "LIQUOR", "glass", 250, 90, 340, None, 50, 8, 74),
        ("Fresh Lime Soda", "FLS", "soda,mixer,soft drink", "Beverages", "FOOD", "glass", 0, 20, 90, None, 80, 15, 130),
    ]
    conn.executemany(
        """
        INSERT INTO menu_items (
            name, short_code, aliases, category, item_type, unit, volume_ml,
            cost_price, selling_price, tax_rate, stock_qty, low_stock_threshold, order_count
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        menu_rows,
    )

    # Weekly Offers
    offers_rows = [
        ("Happy Hour (20% Off Liquor)", "ALL", "LIQUOR", "PERCENT", 20.0, 0),
        ("Wednesday Beer Bash (15% Off Beer)", "Wed", "Beer", "PERCENT", 15.0, 1),
        ("Weekend Cocktail Night (15% Off)", "Sat", "Cocktails", "PERCENT", 15.0, 1),
        ("VIP Flat ₹200 Off", "ALL", "ALL", "FLAT", 200.0, 0),
    ]
    conn.executemany(
        """
        INSERT INTO offers (name, day_of_week, applies_to, discount_type, discount_value, is_active)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        offers_rows,
    )

    # Initial stock purchase entry so Monthly P&L has realistic starting context
    now_iso = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """
        INSERT INTO stock_purchases (menu_item_id, item_name, qty_added, cost_paid, supplier, note, created_at)
        VALUES (NULL, 'Opening Bar & Kitchen Stock', 1, 18500.0, 'Metro Wholesale', 'Initial inventory load', ?)
        """,
        (now_iso,),
    )
