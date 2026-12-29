"""FastAPI backend for the Offline Bar & Restaurant POS."""

from __future__ import annotations

import shutil
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.billing import (
    generate_bill_number,
    get_bill_detail,
    get_settings_dict,
    recalculate_bill,
    resolve_item_tax_rate,
)
from backend.database import get_connection, get_db_path, init_db
from backend.printer import (
    format_thermal_receipt,
    list_windows_printers,
    send_to_windows_printer,
)
from backend.search import search_menu_items

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CopperBar Offline POS", version="1.1.0", lifespan=lifespan)


@app.middleware("http")
async def ensure_db_initialized(request, call_next):
    if request.url.path.startswith("/api/") and not get_db_path().exists():
        init_db()
    return await call_next(request)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------
class MenuItemCreate(BaseModel):
    name: str
    short_code: str = ""
    aliases: str = ""
    category: str
    item_type: str = Field(..., pattern="^(FOOD|LIQUOR)$")
    unit: str = "plate"
    volume_ml: float = 0.0
    cost_price: float = 0.0
    selling_price: float
    cost_60ml: float = 0.0
    price_60ml: float = 0.0
    tax_rate: Optional[float] = None


class MenuItemUpdate(BaseModel):
    name: Optional[str] = None
    short_code: Optional[str] = None
    aliases: Optional[str] = None
    category: Optional[str] = None
    item_type: Optional[str] = None
    unit: Optional[str] = None
    volume_ml: Optional[float] = None
    cost_price: Optional[float] = None
    selling_price: Optional[float] = None
    cost_60ml: Optional[float] = None
    price_60ml: Optional[float] = None
    tax_rate: Optional[float] = None
    is_active: Optional[int] = None


class StockPurchaseCreate(BaseModel):
    menu_item_id: Optional[int] = None
    item_name: str
    qty_added: float
    cost_paid: float
    supplier: str = ""
    note: str = ""


class StaffCreate(BaseModel):
    name: str
    role: str
    phone: str = ""
    address: str = ""


class StaffUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    active: Optional[int] = None


class TableCreate(BaseModel):
    name: str
    zone: str = "Main Hall"
    capacity: int = 4
    assigned_staff_id: Optional[int] = None


class TableUpdate(BaseModel):
    name: Optional[str] = None
    zone: Optional[str] = None
    capacity: Optional[int] = None
    assigned_staff_id: Optional[int] = None
    status: Optional[str] = None


class OfferCreate(BaseModel):
    name: str
    day_of_week: str = "ALL"
    applies_to: str = "ALL"
    discount_type: str = Field("PERCENT", pattern="^(PERCENT|FLAT)$")
    discount_value: float
    is_active: int = 1


class OfferUpdate(BaseModel):
    name: Optional[str] = None
    day_of_week: Optional[str] = None
    applies_to: Optional[str] = None
    discount_type: Optional[str] = None
    discount_value: Optional[float] = None
    is_active: Optional[int] = None


class BillCreate(BaseModel):
    table_id: Optional[int] = None
    table_name: Optional[str] = None
    staff_id: Optional[int] = None


class BillItemAdd(BaseModel):
    menu_item_id: int
    qty: float = 1.0
    size_ml: Optional[int] = None  # 30 or 60 for LIQUOR


class BillItemUpdate(BaseModel):
    qty: Optional[float] = None
    unit_price: Optional[float] = None
    item_discount_pct: Optional[float] = None


class BillUpdate(BaseModel):
    staff_id: Optional[int] = None
    offer_id: Optional[int] = None
    clear_offer: bool = False
    discount_label: Optional[str] = None
    discount_type: Optional[str] = None
    discount_value: Optional[float] = None
    extra_charge_label: Optional[str] = None
    extra_charge_amount: Optional[float] = None
    payment_mode: Optional[str] = None
    note: Optional[str] = None


class BillSettle(BaseModel):
    payment_mode: str = "CASH"


class ExpenseCreate(BaseModel):
    title: str
    category: str = "Misc"
    amount: float
    expense_date: Optional[str] = None
    note: str = ""


# ---------------------------------------------------------------------------
# Root UI
# ---------------------------------------------------------------------------
@app.get("/")
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return {"status": "ok", "message": "CopperBar Offline POS API running"}
    return FileResponse(str(index_file))


# ---------------------------------------------------------------------------
# Menu & Smart Search
# ---------------------------------------------------------------------------
@app.get("/api/menu")
def list_menu(
    q: str = "",
    category: str = "ALL",
    item_type: str = "ALL",
    include_inactive: bool = False,
):
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM menu_items ORDER BY order_count DESC, name ASC").fetchall()
        items = [dict(r) for r in rows]
        if not include_inactive:
            items = [i for i in items if i["is_active"] == 1]
        if q or category != "ALL" or item_type != "ALL":
            if include_inactive:
                return [
                    i
                    for i in items
                    if (category == "ALL" or i["category"] == category)
                    and (item_type == "ALL" or i["item_type"] == item_type)
                    and (not q or q.lower() in i["name"].lower() or q.lower() in (i["short_code"] or "").lower())
                ]
            return search_menu_items(items, q, category=category, item_type=item_type, limit=60)
        return items
    finally:
        conn.close()


@app.post("/api/menu")
def create_menu_item(payload: MenuItemCreate):
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO menu_items (
                name, short_code, aliases, category, item_type, unit, volume_ml,
                cost_price, selling_price, cost_60ml, price_60ml, tax_rate
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name.strip(),
                payload.short_code.strip().upper(),
                payload.aliases.strip(),
                payload.category.strip(),
                payload.item_type,
                payload.unit.strip(),
                payload.volume_ml,
                payload.cost_price,
                payload.selling_price,
                payload.cost_60ml,
                payload.price_60ml,
                payload.tax_rate,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM menu_items WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@app.put("/api/menu/{item_id}")
def update_menu_item(item_id: int, payload: MenuItemUpdate):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Menu item not found")
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return dict(existing)
        if "short_code" in updates and updates["short_code"] is not None:
            updates["short_code"] = updates["short_code"].strip().upper()
        cols = ", ".join(f"{k} = ?" for k in updates.keys())
        vals = list(updates.values()) + [item_id]
        conn.execute(f"UPDATE menu_items SET {cols} WHERE id = ?", vals)
        conn.commit()
        row = conn.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@app.delete("/api/menu/{item_id}")
def delete_menu_item(item_id: int):
    conn = get_connection()
    try:
        conn.execute("UPDATE menu_items SET is_active = 0 WHERE id = ?", (item_id,))
        conn.commit()
        return {"status": "deleted", "id": item_id}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Inventory & Stock Purchases (retained for optional backend use)
# ---------------------------------------------------------------------------
@app.get("/api/inventory/purchases")
def list_stock_purchases(limit: int = 100):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM stock_purchases ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/inventory/purchase")
def record_stock_purchase(payload: StockPurchaseCreate):
    conn = get_connection()
    try:
        now_iso = datetime.now().isoformat(timespec="seconds")
        item_name = payload.item_name.strip()
        if payload.menu_item_id:
            item = conn.execute("SELECT * FROM menu_items WHERE id = ?", (payload.menu_item_id,)).fetchone()
            if not item:
                raise HTTPException(status_code=404, detail="Menu item not found")
            item_name = item["name"]
            conn.execute(
                "UPDATE menu_items SET stock_qty = stock_qty + ? WHERE id = ?",
                (payload.qty_added, payload.menu_item_id),
            )
        cur = conn.execute(
            """
            INSERT INTO stock_purchases (menu_item_id, item_name, qty_added, cost_paid, supplier, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.menu_item_id,
                item_name,
                payload.qty_added,
                payload.cost_paid,
                payload.supplier.strip(),
                payload.note.strip(),
                now_iso,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM stock_purchases WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Staff & Tables (Add & Dismiss Staff)
# ---------------------------------------------------------------------------
@app.get("/api/staff")
def list_staff(include_inactive: bool = False):
    conn = get_connection()
    try:
        where = "" if include_inactive else "WHERE s.active = 1"
        rows = conn.execute(
            f"""
            SELECT s.*,
                   GROUP_CONCAT(DISTINCT t.name) AS assigned_tables,
                   GROUP_CONCAT(DISTINCT CASE WHEN b.status IN ('OPEN', 'PRINTED') THEN b.table_name END) AS occupied_tables
            FROM staff s
            LEFT JOIN tables t ON t.assigned_staff_id = s.id
            LEFT JOIN bills b ON b.staff_id = s.id AND b.status IN ('OPEN', 'PRINTED')
            {where}
            GROUP BY s.id
            ORDER BY s.active DESC, s.name ASC
            """
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["is_occupied"] = bool(d.get("occupied_tables"))
            result.append(d)
        return result
    finally:
        conn.close()


@app.post("/api/staff")
def create_staff(payload: StaffCreate):
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO staff (name, role, phone, address, active) VALUES (?, ?, ?, ?, 1)",
            (payload.name.strip(), payload.role.strip(), payload.phone.strip(), payload.address.strip()),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM staff WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@app.put("/api/staff/{staff_id}")
def update_staff(staff_id: int, payload: StaffUpdate):
    conn = get_connection()
    try:
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            cols = ", ".join(f"{k} = ?" for k in updates.keys())
            conn.execute(f"UPDATE staff SET {cols} WHERE id = ?", list(updates.values()) + [staff_id])
            if updates.get("active") == 0:
                conn.execute("UPDATE tables SET assigned_staff_id = NULL WHERE assigned_staff_id = ?", (staff_id,))
            conn.commit()
        row = conn.execute("SELECT * FROM staff WHERE id = ?", (staff_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Staff not found")
        return dict(row)
    finally:
        conn.close()


@app.delete("/api/staff/{staff_id}")
def dismiss_staff(staff_id: int):
    """Dismiss a staff member and unassign them from any tables."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM staff WHERE id = ?", (staff_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Staff not found")
        conn.execute("UPDATE staff SET active = 0 WHERE id = ?", (staff_id,))
        conn.execute("UPDATE tables SET assigned_staff_id = NULL WHERE assigned_staff_id = ?", (staff_id,))
        conn.commit()
        return {"status": "dismissed", "id": staff_id}
    finally:
        conn.close()


@app.get("/api/tables")
def list_tables():
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT t.*,
                   COALESCE(NULLIF(b.staff_name, ''), s.name) AS staff_name,
                   COALESCE(b.staff_id, t.assigned_staff_id) AS effective_staff_id,
                   b.id AS active_bill_id, b.bill_number AS active_bill_number,
                   b.grand_total AS active_bill_total, b.status AS active_bill_status
            FROM tables t
            LEFT JOIN staff s ON s.id = t.assigned_staff_id AND s.active = 1
            LEFT JOIN bills b ON b.id = (
                SELECT id FROM bills
                WHERE table_id = t.id AND status IN ('OPEN', 'PRINTED')
                ORDER BY id DESC LIMIT 1
            )
            ORDER BY t.id ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/tables")
def create_table(payload: TableCreate):
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO tables (name, zone, capacity, assigned_staff_id) VALUES (?, ?, ?, ?)",
            (payload.name.strip(), payload.zone.strip(), payload.capacity, payload.assigned_staff_id),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM tables WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@app.put("/api/tables/{table_id}")
def update_table(table_id: int, payload: TableUpdate):
    conn = get_connection()
    try:
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            cols = ", ".join(f"{k} = ?" for k in updates.keys())
            conn.execute(f"UPDATE tables SET {cols} WHERE id = ?", list(updates.values()) + [table_id])
            conn.commit()
        row = conn.execute("SELECT * FROM tables WHERE id = ?", (table_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Table not found")
        return dict(row)
    finally:
        conn.close()


@app.delete("/api/tables/{table_id}")
def delete_table(table_id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM tables WHERE id = ?", (table_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Table not found")
        conn.execute("UPDATE bills SET table_id = NULL WHERE table_id = ?", (table_id,))
        conn.execute("DELETE FROM tables WHERE id = ?", (table_id,))
        conn.commit()
        return {"status": "deleted", "id": table_id}
    finally:
        conn.close()


@app.delete("/api/tables")
def clear_all_tables():
    conn = get_connection()
    try:
        conn.execute("UPDATE bills SET table_id = NULL")
        conn.execute("DELETE FROM tables")
        conn.commit()
        return {"status": "cleared"}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Weekly Offers
# ---------------------------------------------------------------------------
@app.get("/api/offers")
def list_offers():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM offers ORDER BY is_active DESC, id DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/offers")
def create_offer(payload: OfferCreate):
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO offers (name, day_of_week, applies_to, discount_type, discount_value, is_active)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name.strip(),
                payload.day_of_week,
                payload.applies_to,
                payload.discount_type,
                payload.discount_value,
                payload.is_active,
            ),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM offers WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@app.put("/api/offers/{offer_id}")
def update_offer(offer_id: int, payload: OfferUpdate):
    conn = get_connection()
    try:
        updates = payload.model_dump(exclude_unset=True)
        if updates:
            cols = ", ".join(f"{k} = ?" for k in updates.keys())
            conn.execute(f"UPDATE offers SET {cols} WHERE id = ?", list(updates.values()) + [offer_id])
            conn.commit()
        row = conn.execute("SELECT * FROM offers WHERE id = ?", (offer_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Offer not found")
        return dict(row)
    finally:
        conn.close()


@app.delete("/api/offers/{offer_id}")
def delete_offer(offer_id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM offers WHERE id = ?", (offer_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Offer not found")
        conn.execute("UPDATE bills SET offer_id = NULL, offer_name = '' WHERE offer_id = ?", (offer_id,))
        conn.execute("DELETE FROM offers WHERE id = ?", (offer_id,))
        conn.commit()
        return {"status": "deleted", "id": offer_id}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Bills & Orders
# ---------------------------------------------------------------------------
@app.get("/api/bills")
def list_bills(status: Optional[str] = None, limit: int = 50):
    conn = get_connection()
    try:
        if status:
            rows = conn.execute(
                "SELECT * FROM bills WHERE status = ? ORDER BY id DESC LIMIT ?", (status, limit)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM bills ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/bills")
def create_or_get_bill(payload: BillCreate):
    conn = get_connection()
    try:
        if payload.table_id:
            existing = conn.execute(
                "SELECT id FROM bills WHERE table_id = ? AND status IN ('OPEN', 'PRINTED') ORDER BY id DESC LIMIT 1",
                (payload.table_id,),
            ).fetchone()
            if existing:
                return get_bill_detail(conn, existing["id"])

        table_name = payload.table_name or "Walk-in"
        staff_id = payload.staff_id
        staff_name = ""

        if payload.table_id:
            tbl = conn.execute("SELECT * FROM tables WHERE id = ?", (payload.table_id,)).fetchone()
            if not tbl:
                raise HTTPException(status_code=404, detail="Table not found")
            table_name = tbl["name"]
            if not staff_id:
                staff_id = tbl["assigned_staff_id"]
            conn.execute("UPDATE tables SET status = 'OCCUPIED' WHERE id = ?", (payload.table_id,))

        if staff_id:
            stf = conn.execute("SELECT name FROM staff WHERE id = ? AND active = 1", (staff_id,)).fetchone()
            if stf:
                staff_name = stf["name"]

        bill_no = generate_bill_number(conn)
        now_iso = datetime.now().isoformat(timespec="seconds")
        cur = conn.execute(
            """
            INSERT INTO bills (bill_number, table_id, table_name, staff_id, staff_name, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'OPEN', ?, ?)
            """,
            (bill_no, payload.table_id, table_name, staff_id, staff_name, now_iso, now_iso),
        )
        conn.commit()
        return get_bill_detail(conn, cur.lastrowid)
    finally:
        conn.close()


@app.get("/api/bills/{bill_id}")
def get_bill(bill_id: int):
    conn = get_connection()
    try:
        return get_bill_detail(conn, bill_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/bills/{bill_id}/items")
def add_bill_item(bill_id: int, payload: BillItemAdd):
    conn = get_connection()
    try:
        bill = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
        if not bill:
            raise HTTPException(status_code=404, detail="Bill not found")
        if bill["status"] == "CANCELLED":
            raise HTTPException(status_code=400, detail="Cannot edit cancelled bill")

        item = conn.execute("SELECT * FROM menu_items WHERE id = ?", (payload.menu_item_id,)).fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Menu item not found")

        settings = get_settings_dict(conn)
        tax_rate = resolve_item_tax_rate(item, settings)

        # Determine size variant (30ml or 60ml for LIQUOR)
        size_label = ""
        display_name = item["name"]
        unit_price = float(item["selling_price"])
        cost_price = float(item["cost_price"])
        if item["item_type"] == "LIQUOR":
            chosen_ml = payload.size_ml or 30
            if chosen_ml == 60 and float(item["price_60ml"] or 0) > 0:
                size_label = "60ml"
                unit_price = float(item["price_60ml"])
                cost_price = float(item["cost_60ml"] or cost_price * 2)
            else:
                size_label = "30ml"
            display_name = f"{item['name']} ({size_label})"

        existing_line = conn.execute(
            "SELECT * FROM bill_items WHERE bill_id = ? AND menu_item_id = ? AND size_label = ?",
            (bill_id, payload.menu_item_id, size_label),
        ).fetchone()

        if existing_line:
            new_qty = float(existing_line["qty"]) + payload.qty
            conn.execute("UPDATE bill_items SET qty = ? WHERE id = ?", (new_qty, existing_line["id"]))
        else:
            conn.execute(
                """
                INSERT INTO bill_items (
                    bill_id, menu_item_id, item_name, size_label, item_type, category,
                    qty, cost_price, unit_price, tax_rate, line_subtotal, line_tax, line_total
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0)
                """,
                (
                    bill_id,
                    item["id"],
                    display_name,
                    size_label,
                    item["item_type"],
                    item["category"],
                    payload.qty,
                    cost_price,
                    unit_price,
                    tax_rate,
                ),
            )

        conn.execute(
            "UPDATE menu_items SET order_count = order_count + 1 WHERE id = ?",
            (item["id"],),
        )
        updated = recalculate_bill(conn, bill_id)
        conn.commit()
        return updated
    finally:
        conn.close()


@app.put("/api/bills/{bill_id}/items/{line_id}")
def update_bill_item(bill_id: int, line_id: int, payload: BillItemUpdate):
    conn = get_connection()
    try:
        line = conn.execute(
            "SELECT * FROM bill_items WHERE id = ? AND bill_id = ?", (line_id, bill_id)
        ).fetchone()
        if not line:
            raise HTTPException(status_code=404, detail="Bill item not found")

        if payload.qty is not None:
            if payload.qty <= 0:
                conn.execute("DELETE FROM bill_items WHERE id = ?", (line_id,))
            else:
                conn.execute("UPDATE bill_items SET qty = ? WHERE id = ?", (payload.qty, line_id))

        if payload.unit_price is not None and (payload.qty is None or payload.qty > 0):
            conn.execute(
                "UPDATE bill_items SET unit_price = ? WHERE id = ?",
                (max(0.0, payload.unit_price), line_id),
            )

        if payload.item_discount_pct is not None and (payload.qty is None or payload.qty > 0):
            conn.execute(
                "UPDATE bill_items SET item_discount_pct = ? WHERE id = ?",
                (max(0.0, min(payload.item_discount_pct, 100.0)), line_id),
            )

        updated = recalculate_bill(conn, bill_id)
        conn.commit()
        return updated
    finally:
        conn.close()


@app.delete("/api/bills/{bill_id}/items/{line_id}")
def remove_bill_item(bill_id: int, line_id: int):
    return update_bill_item(bill_id, line_id, BillItemUpdate(qty=0))


@app.put("/api/bills/{bill_id}")
def update_bill_details(bill_id: int, payload: BillUpdate):
    """Update special discount label/%/₹, weekly offer, extra charges, staff, or payment mode on any non-cancelled bill."""
    conn = get_connection()
    try:
        bill = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
        if not bill:
            raise HTTPException(status_code=404, detail="Bill not found")

        if payload.staff_id is not None:
            stf = conn.execute("SELECT name FROM staff WHERE id = ?", (payload.staff_id,)).fetchone()
            stf_name = stf["name"] if stf else ""
            conn.execute(
                "UPDATE bills SET staff_id = ?, staff_name = ? WHERE id = ?",
                (payload.staff_id, stf_name, bill_id),
            )
            if bill["table_id"]:
                conn.execute(
                    "UPDATE tables SET assigned_staff_id = ? WHERE id = ?",
                    (payload.staff_id, bill["table_id"]),
                )
        if payload.clear_offer:
            conn.execute("UPDATE bills SET offer_id = NULL, offer_name = '' WHERE id = ?", (bill_id,))
        elif payload.offer_id is not None:
            conn.execute("UPDATE bills SET offer_id = ? WHERE id = ?", (payload.offer_id, bill_id))

        if payload.discount_label is not None:
            conn.execute("UPDATE bills SET discount_label = ? WHERE id = ?", (payload.discount_label.strip(), bill_id))
        if payload.discount_type is not None:
            conn.execute("UPDATE bills SET discount_type = ? WHERE id = ?", (payload.discount_type, bill_id))
        if payload.discount_value is not None:
            conn.execute("UPDATE bills SET discount_value = ? WHERE id = ?", (payload.discount_value, bill_id))
        if payload.extra_charge_label is not None:
            conn.execute("UPDATE bills SET extra_charge_label = ? WHERE id = ?", (payload.extra_charge_label.strip(), bill_id))
        if payload.extra_charge_amount is not None:
            conn.execute("UPDATE bills SET extra_charge_amount = ? WHERE id = ?", (max(0.0, payload.extra_charge_amount), bill_id))
        if payload.payment_mode is not None:
            conn.execute("UPDATE bills SET payment_mode = ? WHERE id = ?", (payload.payment_mode, bill_id))
        if payload.note is not None:
            conn.execute("UPDATE bills SET note = ? WHERE id = ?", (payload.note, bill_id))

        updated = recalculate_bill(conn, bill_id)
        conn.commit()
        return updated
    finally:
        conn.close()


@app.post("/api/bills/{bill_id}/print")
def print_bill(bill_id: int):
    conn = get_connection()
    try:
        bill = recalculate_bill(conn, bill_id)
        settings = get_settings_dict(conn)
        receipt_text = format_thermal_receipt(bill, settings)
        printer_res = {"dispatched": False, "mode": "preview_only", "message": "Auto-print disabled"}
        if settings.get("auto_print", "true").lower() == "true":
            printer_res = send_to_windows_printer(receipt_text, settings.get("printer_name", "auto"))

        if bill["status"] == "OPEN":
            conn.execute("UPDATE bills SET status = 'PRINTED' WHERE id = ?", (bill_id,))
            if bill["table_id"]:
                conn.execute("UPDATE tables SET status = 'BILLED' WHERE id = ?", (bill["table_id"],))
        conn.commit()
        return {
            "bill": get_bill_detail(conn, bill_id),
            "receipt_text": receipt_text,
            "printer": printer_res,
        }
    finally:
        conn.close()


@app.post("/api/bills/{bill_id}/settle")
def settle_bill(bill_id: int, payload: BillSettle):
    conn = get_connection()
    try:
        bill = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
        if not bill:
            raise HTTPException(status_code=404, detail="Bill not found")
        now_iso = datetime.now().isoformat(timespec="seconds")
        conn.execute(
            "UPDATE bills SET status = 'PAID', payment_mode = ?, closed_at = ?, updated_at = ? WHERE id = ?",
            (payload.payment_mode, now_iso, now_iso, bill_id),
        )
        if bill["table_id"]:
            conn.execute("UPDATE tables SET status = 'FREE' WHERE id = ?", (bill["table_id"],))
        conn.commit()
        return get_bill_detail(conn, bill_id)
    finally:
        conn.close()


@app.post("/api/bills/{bill_id}/cancel")
def cancel_bill(bill_id: int):
    conn = get_connection()
    try:
        bill = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
        if not bill:
            raise HTTPException(status_code=404, detail="Bill not found")
        conn.execute("UPDATE bills SET status = 'CANCELLED' WHERE id = ?", (bill_id,))
        if bill["table_id"]:
            conn.execute("UPDATE tables SET status = 'FREE' WHERE id = ?", (bill["table_id"],))
        conn.commit()
        return {"status": "cancelled", "id": bill_id}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Expenses & Reports (Daily + Monthly P&L)
# ---------------------------------------------------------------------------
@app.get("/api/expenses")
def list_expenses(month: Optional[str] = None):
    conn = get_connection()
    try:
        if month:
            rows = conn.execute(
                "SELECT * FROM expenses WHERE expense_date LIKE ? ORDER BY expense_date DESC, id DESC",
                (f"{month}%",),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM expenses ORDER BY expense_date DESC, id DESC LIMIT 100").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/expenses")
def create_expense(payload: ExpenseCreate):
    conn = get_connection()
    try:
        exp_date = payload.expense_date or datetime.now().strftime("%Y-%m-%d")
        cur = conn.execute(
            "INSERT INTO expenses (title, category, amount, expense_date, note) VALUES (?, ?, ?, ?, ?)",
            (payload.title.strip(), payload.category.strip(), payload.amount, exp_date, payload.note.strip()),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM expenses WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@app.get("/api/reports/daily")
def daily_report(date: Optional[str] = Query(default=None)):
    target_date = date or datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        date_expr = "substr(COALESCE(closed_at, created_at), 1, 10)"
        summary = conn.execute(
            f"""
            SELECT
                COUNT(*) AS bill_count,
                COALESCE(SUM(subtotal), 0) AS gross_sales,
                COALESCE(SUM(offer_discount + discount_amount), 0) AS total_discounts,
                COALESCE(SUM(food_tax_amount), 0) AS food_gst,
                COALESCE(SUM(liquor_tax_amount), 0) AS liquor_tax,
                COALESCE(SUM(total_tax), 0) AS total_tax,
                COALESCE(SUM(grand_total), 0) AS net_revenue,
                COALESCE(SUM(total_cost), 0) AS total_cogs
            FROM bills
            WHERE status != 'CANCELLED' AND {date_expr} = ?
            """,
            (target_date,),
        ).fetchone()

        pay_rows = conn.execute(
            f"""
            SELECT payment_mode, COUNT(*) AS count, COALESCE(SUM(grand_total), 0) AS total
            FROM bills
            WHERE status != 'CANCELLED' AND {date_expr} = ?
            GROUP BY payment_mode
            """,
            (target_date,),
        ).fetchall()

        top_items = conn.execute(
            f"""
            SELECT bi.item_name, bi.item_type, SUM(bi.qty) AS qty_sold, SUM(bi.line_total) AS revenue
            FROM bill_items bi
            JOIN bills b ON b.id = bi.bill_id
            WHERE b.status != 'CANCELLED' AND substr(COALESCE(b.closed_at, b.created_at), 1, 10) = ?
            GROUP BY bi.menu_item_id, bi.item_name, bi.item_type, bi.size_label
            ORDER BY qty_sold DESC
            LIMIT 10
            """,
            (target_date,),
        ).fetchall()

        staff_rows = conn.execute(
            f"""
            SELECT COALESCE(NULLIF(b.staff_name, ''), s.name, 'Unassigned') AS staff_name,
                   COUNT(*) AS bills_handled,
                   COALESCE(SUM(b.grand_total), 0) AS total_sales,
                   COALESCE(SUM(CASE WHEN b.status = 'PAID' THEN b.grand_total ELSE 0 END), 0) AS paid_sales,
                   COALESCE(SUM(CASE WHEN b.status IN ('OPEN', 'PRINTED') THEN b.grand_total ELSE 0 END), 0) AS open_sales
            FROM bills b
            LEFT JOIN staff s ON s.id = b.staff_id
            WHERE b.status != 'CANCELLED' AND substr(COALESCE(b.closed_at, b.created_at), 1, 10) = ?
            GROUP BY COALESCE(b.staff_id, 0), COALESCE(NULLIF(b.staff_name, ''), s.name, 'Unassigned')
            ORDER BY total_sales DESC
            """,
            (target_date,),
        ).fetchall()

        s = dict(summary)
        sales_ex_tax = round(s["net_revenue"] - s["total_tax"], 2)
        s["estimated_profit"] = round(sales_ex_tax - s["total_cogs"], 2)

        return {
            "date": target_date,
            "summary": s,
            "payment_modes": [dict(r) for r in pay_rows],
            "top_items": [dict(r) for r in top_items],
            "staff_performance": [dict(r) for r in staff_rows],
        }
    finally:
        conn.close()


@app.get("/api/reports/monthly")
def monthly_report(
    month: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
):
    target_month = month or datetime.now().strftime("%Y-%m")
    conn = get_connection()
    try:
        if start_date and end_date:
            bill_where = "status != 'CANCELLED' AND substr(COALESCE(closed_at, created_at), 1, 10) BETWEEN ? AND ?"
            bill_params = (start_date, end_date)
            inv_where = "substr(created_at, 1, 10) BETWEEN ? AND ?"
            exp_where = "expense_date BETWEEN ? AND ?"
            period_label = f"{start_date} to {end_date}"
        else:
            bill_where = "status != 'CANCELLED' AND substr(COALESCE(closed_at, created_at), 1, 7) = ?"
            bill_params = (target_month,)
            inv_where = "substr(created_at, 1, 7) = ?"
            exp_where = "substr(expense_date, 1, 7) = ?"
            period_label = target_month

        sales = conn.execute(
            f"""
            SELECT
                COUNT(*) AS bill_count,
                COALESCE(SUM(subtotal), 0) AS gross_sales,
                COALESCE(SUM(offer_discount + discount_amount), 0) AS total_discounts,
                COALESCE(SUM(total_tax), 0) AS total_tax,
                COALESCE(SUM(grand_total), 0) AS total_collected,
                COALESCE(SUM(total_cost), 0) AS total_cogs
            FROM bills
            WHERE {bill_where}
            """,
            bill_params,
        ).fetchone()

        inv_spend = conn.execute(
            f"SELECT COALESCE(SUM(cost_paid), 0) AS inventory_paid FROM stock_purchases WHERE {inv_where}",
            bill_params,
        ).fetchone()["inventory_paid"]

        exp_total = conn.execute(
            f"SELECT COALESCE(SUM(amount), 0) AS total_expenses FROM expenses WHERE {exp_where}",
            bill_params,
        ).fetchone()["total_expenses"]

        daily_trend = conn.execute(
            f"""
            SELECT substr(COALESCE(closed_at, created_at), 1, 10) AS day,
                   COUNT(*) AS bills,
                   COALESCE(SUM(offer_discount + discount_amount), 0) AS discounts,
                   COALESCE(SUM(total_tax), 0) AS tax,
                   COALESCE(SUM(grand_total), 0) AS revenue,
                   COALESCE(SUM(total_cost), 0) AS cogs
            FROM bills
            WHERE {bill_where}
            GROUP BY day
            ORDER BY day ASC
            """,
            bill_params,
        ).fetchall()

        s = dict(sales)
        net_sales_ex_tax = round(s["total_collected"] - s["total_tax"], 2)
        gross_profit = round(net_sales_ex_tax - s["total_cogs"], 2)
        net_profit_loss = round(gross_profit - exp_total, 2)

        return {
            "month": target_month,
            "period": period_label,
            "summary": {
                **s,
                "net_sales_ex_tax": net_sales_ex_tax,
                "gross_profit": gross_profit,
                "inventory_cost_paid": round(inv_spend, 2),
                "operating_expenses": round(exp_total, 2),
                "net_profit_loss": net_profit_loss,
            },
            "daily_trend": [dict(r) for r in daily_trend],
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Settings, Printers & Offline Backup
# ---------------------------------------------------------------------------
@app.get("/api/settings")
def get_settings():
    conn = get_connection()
    try:
        return get_settings_dict(conn)
    finally:
        conn.close()


@app.put("/api/settings")
def update_settings(payload: Dict[str, Any]):
    conn = get_connection()
    try:
        for k, v in payload.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (str(k), str(v)),
            )
        # Auto-recalculate GST/tax on all OPEN bills when tax or service charge rates change
        if any(k in payload for k in ("food_gst_rate", "liquor_tax_rate", "service_charge_rate")):
            settings = get_settings_dict(conn)
            open_bills = conn.execute("SELECT id FROM bills WHERE status = 'OPEN'").fetchall()
            for ob in open_bills:
                bill_items = conn.execute(
                    """
                    SELECT bi.id, bi.menu_item_id, bi.item_type, m.tax_rate
                    FROM bill_items bi
                    JOIN menu_items m ON m.id = bi.menu_item_id
                    WHERE bi.bill_id = ?
                    """,
                    (ob["id"],),
                ).fetchall()
                for bi in bill_items:
                    new_rate = resolve_item_tax_rate(bi, settings)
                    conn.execute("UPDATE bill_items SET tax_rate = ? WHERE id = ?", (new_rate, bi["id"]))
                recalculate_bill(conn, ob["id"])
        conn.commit()
        return get_settings_dict(conn)
    finally:
        conn.close()


@app.get("/api/printers")
def get_printers():
    return {"printers": list_windows_printers()}


@app.post("/api/backup")
def create_local_backup():
    db_path = get_db_path()
    backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"bar_pos_backup_{ts}.db"
    shutil.copy2(db_path, dest)
    return {"status": "ok", "backup_path": str(dest)}
