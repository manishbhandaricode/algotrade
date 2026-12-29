"""Automated tests for CopperBar Offline POS."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_pos.db"
    os.environ["BAR_POS_DB_PATH"] = str(db_file)
    init_db(db_file, seed=True)
    with TestClient(app) as c:
        yield c
    os.environ.pop("BAR_POS_DB_PATH", None)


def test_demo_seed_has_5_food_and_5_drinks_and_smart_search(client: TestClient):
    all_items = client.get("/api/menu").json()
    foods = [i for i in all_items if i["item_type"] == "FOOD"]
    drinks = [i for i in all_items if i["item_type"] == "LIQUOR"]
    assert len(foods) == 5
    assert len(drinks) == 5

    # Typing "chee" or "cb" ranks Cheese Balls #1
    assert client.get("/api/menu", params={"q": "chee"}).json()[0]["name"] == "Cheese Balls"
    assert client.get("/api/menu", params={"q": "cb"}).json()[0]["name"] == "Cheese Balls"


def test_30ml_60ml_custom_discount_extra_charge_reprint_and_settle(client: TestClient):
    bill = client.post("/api/bills", json={"table_id": 1}).json()
    assert bill["table_name"] == "T1"
    assert bill["staff_name"] == "Rahul Sharma"

    cb = client.get("/api/menu", params={"q": "cb"}).json()[0]
    jam = client.get("/api/menu", params={"q": "jam"}).json()[0]

    # Add 2x Cheese Balls (220 each = 440), 1x Jameson 30ml (280), 1x Jameson 60ml (520)
    client.post(f"/api/bills/{bill['id']}/items", json={"menu_item_id": cb["id"], "qty": 2})
    client.post(f"/api/bills/{bill['id']}/items", json={"menu_item_id": jam["id"], "qty": 1, "size_ml": 30})
    after_items = client.post(
        f"/api/bills/{bill['id']}/items", json={"menu_item_id": jam["id"], "qty": 1, "size_ml": 60}
    ).json()

    assert after_items["subtotal"] == 1240.0  # 440 + 280 + 520
    assert after_items["food_tax_amount"] == 22.0  # 5% of 440
    assert after_items["grand_total"] == 1262.0

    # Print bill
    client.put("/api/settings", json={"auto_print": "false"})
    printed = client.post(f"/api/bills/{bill['id']}/print").json()
    assert printed["bill"]["status"] == "PRINTED"
    assert "Jameson Irish Whiskey (60ml)" in printed["receipt_text"]

    # Guest asks for special discount + custom extra charge AFTER printing -> edit & reprint
    updated = client.put(
        f"/api/bills/{bill['id']}",
        json={
            "discount_label": "Owner Special",
            "discount_type": "FLAT",
            "discount_value": 100.0,
            "extra_charge_label": "Corkage",
            "extra_charge_amount": 50.0,
        },
    ).json()
    assert updated["discount_amount"] == 100.0
    assert updated["extra_charge_amount"] == 50.0

    reprinted = client.post(f"/api/bills/{bill['id']}/print").json()
    assert "Owner Special" in reprinted["receipt_text"]
    assert "Corkage" in reprinted["receipt_text"]

    # Settle frees table T1
    settled = client.post(f"/api/bills/{bill['id']}/settle", json={"payment_mode": "UPI"}).json()
    assert settled["status"] == "PAID"


def test_reassign_bill_staff_updates_table_and_occupied_status(client: TestClient):
    bill = client.post("/api/bills", json={"table_id": 2}).json()
    # Reassign T2 bill from Rahul (1) to Priya (4)
    client.put(f"/api/bills/{bill['id']}", json={"staff_id": 4})

    tables = client.get("/api/tables").json()
    t2 = next(t for t in tables if t["id"] == 2)
    assert t2["staff_name"] == "Priya Nair"

    staff = client.get("/api/staff").json()
    priya = next(s for s in staff if s["id"] == 4)
    rahul = next(s for s in staff if s["id"] == 1)
    assert priya["is_occupied"] is True
    assert "T2" in priya["occupied_tables"]
    assert rahul["is_occupied"] is False


def test_staff_add_and_dismiss(client: TestClient):
    new_s = client.post(
        "/api/staff",
        json={"name": "Karan", "role": "Waiter", "phone": "9991112223", "address": "12 MG Road"},
    ).json()
    assert new_s["address"] == "12 MG Road"
    staff_list = client.get("/api/staff").json()
    assert any(s["id"] == new_s["id"] and s["address"] == "12 MG Road" for s in staff_list)

    # Dismiss staff
    res = client.delete(f"/api/staff/{new_s['id']}")
    assert res.status_code == 200
    staff_after = client.get("/api/staff").json()
    assert not any(s["id"] == new_s["id"] for s in staff_after)


def test_delete_tables_delete_offer_and_auto_gst_recalc(client: TestClient):
    # Auto-GST recalculation on OPEN bill
    bill = client.post("/api/bills", json={"table_name": "Walk-in"}).json()
    cb = client.get("/api/menu", params={"q": "cb"}).json()[0]
    b1 = client.post(f"/api/bills/{bill['id']}/items", json={"menu_item_id": cb["id"], "qty": 1}).json()
    assert b1["food_tax_amount"] == 11.0  # 5% of 220

    client.put("/api/settings", json={"food_gst_rate": "12.0"})
    b2 = client.get(f"/api/bills/{bill['id']}").json()
    assert b2["food_tax_amount"] == 26.4  # 12% of 220 automatically recalculated!

    # Delete offer
    offers = client.get("/api/offers").json()
    assert client.delete(f"/api/offers/{offers[0]['id']}").status_code == 200
    assert len(client.get("/api/offers").json()) == len(offers) - 1

    # Delete one table, then clear all tables and add custom table
    tables = client.get("/api/tables").json()
    assert client.delete(f"/api/tables/{tables[0]['id']}").status_code == 200
    assert len(client.get("/api/tables").json()) == len(tables) - 1

    assert client.delete("/api/tables").status_code == 200
    assert client.get("/api/tables").json() == []
    custom = client.post("/api/tables", json={"name": "VIP-Booth", "zone": "Rooftop", "capacity": 8}).json()
    assert custom["name"] == "VIP-Booth"


def test_same_staff_multiple_tables_preserved_and_daily_staff_sales(client: TestClient):
    cb = client.get("/api/menu", params={"q": "cb"}).json()[0]
    cc = client.get("/api/menu", params={"q": "cc"}).json()[0]

    # T1 and T2 are both handled by Rahul Sharma (staff_id=1)
    b1 = client.post("/api/bills", json={"table_id": 1}).json()
    client.post(f"/api/bills/{b1['id']}/items", json={"menu_item_id": cb["id"], "qty": 1})

    # Switch to T2 and add item
    b2 = client.post("/api/bills", json={"table_id": 2}).json()
    client.post(f"/api/bills/{b2['id']}/items", json={"menu_item_id": cc["id"], "qty": 1})

    # Switch back to T1 -> T1's open bill & items must still be intact!
    b1_again = client.post("/api/bills", json={"table_id": 1}).json()
    assert b1_again["id"] == b1["id"]
    assert len(b1_again["items"]) == 1
    assert b1_again["items"][0]["item_name"] == "Cheese Balls"

    # Daily staff-wise sales report for Rahul Sharma
    daily = client.get("/api/reports/daily").json()
    rahul = next(s for s in daily["staff_performance"] if s["staff_name"] == "Rahul Sharma")
    assert rahul["bills_handled"] == 2
    assert rahul["total_sales"] == b1_again["grand_total"] + (cc["selling_price"] * 1.05)

    # Settle b1 and confirm it still shows in today's daily report + custom-range monthly report
    client.post(f"/api/bills/{b1['id']}/settle", json={"payment_mode": "CASH"})
    daily_after = client.get("/api/reports/daily").json()
    assert daily_after["summary"]["bill_count"] == 2

    today_str = daily_after["date"]
    custom_monthly = client.get(
        "/api/reports/monthly",
        params={"start_date": today_str, "end_date": today_str},
    ).json()
    assert custom_monthly["period"] == f"{today_str} to {today_str}"
    assert custom_monthly["summary"]["bill_count"] == 2
    assert len(custom_monthly["daily_trend"]) == 1
