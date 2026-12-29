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


def test_smart_search_cheese_balls_ranks_first(client: TestClient):
    # Typing "chee" should rank the most popular "Cheese ..." item (Cheese Balls) #1
    res = client.get("/api/menu", params={"q": "chee"})
    assert res.status_code == 200
    items = res.json()
    assert len(items) >= 3
    assert items[0]["name"] == "Cheese Balls"

    # Typing initials/short_code "cb" should also rank Cheese Balls #1
    res_code = client.get("/api/menu", params={"q": "cb"})
    assert res_code.status_code == 200
    assert res_code.json()[0]["name"] == "Cheese Balls"


def test_billing_discount_reprint_and_settle(client: TestClient):
    # 1. Open bill for table 1
    bill_res = client.post("/api/bills", json={"table_id": 1})
    assert bill_res.status_code == 200
    bill = bill_res.json()
    assert bill["table_name"] == "T1"
    assert bill["staff_name"] == "Rahul Sharma"

    # 2. Find Cheese Balls (FOOD) and Kingfisher Ultra Pint (LIQUOR)
    cb = client.get("/api/menu", params={"q": "cb"}).json()[0]
    kf = client.get("/api/menu", params={"q": "kfu"}).json()[0]

    client.post(f"/api/bills/{bill['id']}/items", json={"menu_item_id": cb["id"], "qty": 2})
    after_items = client.post(
        f"/api/bills/{bill['id']}/items", json={"menu_item_id": kf["id"], "qty": 1}
    ).json()

    # Subtotal = 2*220 + 220 = 660; Food GST 5% on 440 = 22.00; Liquor 0% -> Total = 682.00
    assert after_items["subtotal"] == 660.0
    assert after_items["food_tax_amount"] == 22.0
    assert after_items["liquor_tax_amount"] == 0.0
    assert after_items["grand_total"] == 682.0

    # 3. Print bill (disable auto_print first so test doesn't hit Windows spooler)
    client.put("/api/settings", json={"auto_print": "false"})
    printed = client.post(f"/api/bills/{bill['id']}/print").json()
    assert printed["bill"]["status"] == "PRINTED"
    assert "Cheese Balls" in printed["receipt_text"]
    assert "682.00" in printed["receipt_text"]

    # 4. Guest asks for 10% discount AFTER bill was printed -> edit & reprint!
    updated = client.put(
        f"/api/bills/{bill['id']}",
        json={"discount_type": "PERCENT", "discount_value": 10.0},
    ).json()
    assert updated["discount_amount"] == 66.0
    # Taxable = 594.0; Food GST 5% on (440 * 0.9 = 396) = 19.80; Grand Total = 613.80
    assert updated["food_tax_amount"] == 19.8
    assert updated["grand_total"] == 613.8

    reprinted = client.post(f"/api/bills/{bill['id']}/print").json()
    assert "613.80" in reprinted["receipt_text"]

    # 5. Settle & Paid frees table T1
    settled = client.post(f"/api/bills/{bill['id']}/settle", json={"payment_mode": "UPI"}).json()
    assert settled["status"] == "PAID"
    tables = client.get("/api/tables").json()
    t1 = next(t for t in tables if t["id"] == 1)
    assert t1["status"] == "FREE"


def test_gst_rate_change_and_monthly_pnl(client: TestClient):
    # Change Food GST to 12%
    client.put("/api/settings", json={"food_gst_rate": "12.0", "auto_print": "false"})

    bill = client.post("/api/bills", json={"table_name": "Walk-in"}).json()
    cb = client.get("/api/menu", params={"q": "cb"}).json()[0]
    # Cost = 75, Selling = 220
    b = client.post(f"/api/bills/{bill['id']}/items", json={"menu_item_id": cb["id"], "qty": 1}).json()
    assert b["food_tax_amount"] == 26.4  # 12% of 220
    assert b["grand_total"] == 246.4

    # Record stock purchase & expense
    client.post(
        "/api/inventory/purchase",
        json={"menu_item_id": cb["id"], "item_name": cb["name"], "qty_added": 10, "cost_paid": 750},
    )
    client.post("/api/expenses", json={"title": "Electricity", "category": "Electricity", "amount": 50})

    daily = client.get("/api/reports/daily").json()
    assert daily["summary"]["bill_count"] == 1
    assert daily["summary"]["estimated_profit"] == 145.0  # 220 - 75

    monthly = client.get("/api/reports/monthly").json()
    assert monthly["summary"]["gross_profit"] == 145.0
    assert monthly["summary"]["operating_expenses"] == 50.0
    assert monthly["summary"]["net_profit_loss"] == 95.0
