"""Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extra charges, and COGS."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any, Dict, List


def get_settings_dict(conn: sqlite3.Connection) -> Dict[str, str]:
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {row["key"]: row["value"] for row in rows}


def generate_bill_number(conn: sqlite3.Connection) -> str:
    today_prefix = datetime.now().strftime("INV-%Y%m%d-")
    row = conn.execute(
        "SELECT bill_number FROM bills WHERE bill_number LIKE ? ORDER BY id DESC LIMIT 1",
        (f"{today_prefix}%",),
    ).fetchone()
    if not row:
        return f"{today_prefix}0001"
    try:
        seq = int(row["bill_number"].split("-")[-1]) + 1
    except ValueError:
        seq = 1
    return f"{today_prefix}{seq:04d}"


def resolve_item_tax_rate(item: sqlite3.Row | Dict[str, Any], settings: Dict[str, str]) -> float:
    if item["tax_rate"] is not None:
        return float(item["tax_rate"])
    if item["item_type"] == "LIQUOR":
        return float(settings.get("liquor_tax_rate", "0.0"))
    return float(settings.get("food_gst_rate", "5.0"))


def recalculate_bill(conn: sqlite3.Connection, bill_id: int) -> Dict[str, Any]:
    """Recalculate all line items, offer discounts, custom discounts, extra charges, GST/VAT, and COGS."""
    bill = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
    if not bill:
        raise ValueError(f"Bill {bill_id} not found")

    settings = get_settings_dict(conn)
    service_charge_rate = float(settings.get("service_charge_rate", "0.0"))
    items = conn.execute("SELECT * FROM bill_items WHERE bill_id = ?", (bill_id,)).fetchall()

    raw_subtotal = 0.0
    total_cost = 0.0
    eligible_offer_base = 0.0

    offer_row = None
    if bill["offer_id"]:
        offer_row = conn.execute("SELECT * FROM offers WHERE id = ?", (bill["offer_id"],)).fetchone()

    line_calcs: List[Dict[str, Any]] = []
    for it in items:
        qty = float(it["qty"])
        unit_price = float(it["unit_price"])
        cost_price = float(it["cost_price"])
        item_disc_pct = float(it["item_discount_pct"] or 0.0)
        line_gross = qty * unit_price
        line_after_item_disc = round(line_gross * (1.0 - item_disc_pct / 100.0), 2)

        raw_subtotal += line_after_item_disc
        total_cost += round(qty * cost_price, 2)

        applies = False
        if offer_row:
            target = (offer_row["applies_to"] or "ALL").upper()
            if target == "ALL":
                applies = True
            elif target in ("FOOD", "LIQUOR") and it["item_type"].upper() == target:
                applies = True
            elif it["category"].upper() == target:
                applies = True
        if applies:
            eligible_offer_base += line_after_item_disc

        line_calcs.append(
            {
                "id": it["id"],
                "item_type": it["item_type"],
                "tax_rate": float(it["tax_rate"]),
                "line_after_item_disc": line_after_item_disc,
            }
        )

    raw_subtotal = round(raw_subtotal, 2)
    total_cost = round(total_cost, 2)

    # 1. Offer discount
    offer_discount = 0.0
    offer_name = ""
    if offer_row and raw_subtotal > 0:
        offer_name = offer_row["name"]
        if offer_row["discount_type"] == "PERCENT":
            offer_discount = round(eligible_offer_base * (float(offer_row["discount_value"]) / 100.0), 2)
        else:
            offer_discount = min(round(float(offer_row["discount_value"]), 2), eligible_offer_base)

    # 2. Custom / Special bill discount (editable anytime before or after printing)
    after_offer = max(0.0, round(raw_subtotal - offer_discount, 2))
    disc_type = bill["discount_type"] or "PERCENT"
    disc_val = float(bill["discount_value"] or 0.0)
    if disc_type == "PERCENT":
        manual_discount = round(after_offer * (max(0.0, min(disc_val, 100.0)) / 100.0), 2)
    else:
        manual_discount = min(max(0.0, disc_val), after_offer)

    taxable_total = max(0.0, round(after_offer - manual_discount, 2))

    # 3. Distribute bill-level discounts proportionally across lines so Food GST vs Liquor Tax is exact
    discount_ratio = (taxable_total / raw_subtotal) if raw_subtotal > 0 else 1.0
    food_tax = 0.0
    liquor_tax = 0.0

    for lc in line_calcs:
        discounted_line = round(lc["line_after_item_disc"] * discount_ratio, 2)
        line_tax = round(discounted_line * (lc["tax_rate"] / 100.0), 2)
        line_total = round(discounted_line + line_tax, 2)

        if lc["item_type"] == "LIQUOR":
            liquor_tax += line_tax
        else:
            food_tax += line_tax

        conn.execute(
            "UPDATE bill_items SET line_subtotal = ?, line_tax = ?, line_total = ? WHERE id = ?",
            (lc["line_after_item_disc"], line_tax, line_total, lc["id"]),
        )

    food_tax = round(food_tax, 2)
    liquor_tax = round(liquor_tax, 2)
    service_charge = round(taxable_total * (service_charge_rate / 100.0), 2)
    extra_charge = round(max(0.0, float(bill["extra_charge_amount"] or 0.0)), 2)
    total_tax = round(food_tax + liquor_tax, 2)
    grand_total = round(taxable_total + total_tax + service_charge + extra_charge, 2)

    now_iso = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """
        UPDATE bills SET
            subtotal = ?,
            offer_name = ?,
            offer_discount = ?,
            discount_amount = ?,
            food_tax_amount = ?,
            liquor_tax_amount = ?,
            service_charge_amount = ?,
            total_tax = ?,
            grand_total = ?,
            total_cost = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (
            raw_subtotal,
            offer_name,
            offer_discount,
            manual_discount,
            food_tax,
            liquor_tax,
            service_charge,
            total_tax,
            grand_total,
            total_cost,
            now_iso,
            bill_id,
        ),
    )
    return get_bill_detail(conn, bill_id)


def get_bill_detail(conn: sqlite3.Connection, bill_id: int) -> Dict[str, Any]:
    bill = conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
    if not bill:
        raise ValueError(f"Bill {bill_id} not found")
    items = conn.execute(
        "SELECT * FROM bill_items WHERE bill_id = ? ORDER BY id ASC", (bill_id,)
    ).fetchall()
    data = dict(bill)
    data["items"] = [dict(r) for r in items]
    return data
