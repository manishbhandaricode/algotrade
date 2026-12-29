# Graph Report - algotrade  (2026-12-29)

## Corpus Check
- 9 files · ~12,696 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 158 nodes · 314 edges · 15 communities detected
- Extraction: 81% EXTRACTED · 19% INFERRED · 0% AMBIGUOUS · INFERRED: 59 edges (avg confidence: 0.8)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]
- [[_COMMUNITY_Community 12|Community 12]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]

## God Nodes (most connected - your core abstractions)
1. `get_connection()` - 37 edges
2. `$()` - 28 edges
3. `api()` - 13 edges
4. `initApp()` - 13 edges
5. `recalculate_bill()` - 9 edges
6. `loadMenu()` - 9 edges
7. `update_bill_details()` - 8 edges
8. `addItemToActiveBill()` - 8 edges
9. `init_db()` - 7 edges
10. `print_bill()` - 7 edges

## Surprising Connections (you probably didn't know these)
- `get_settings()` --calls--> `get_settings_dict()`  [INFERRED]
  backend\main.py → backend\billing.py
- `update_bill_item()` --calls--> `recalculate_bill()`  [INFERRED]
  backend\main.py → backend\billing.py
- `update_bill_details()` --calls--> `recalculate_bill()`  [INFERRED]
  backend\main.py → backend\billing.py
- `get_bill()` --calls--> `get_bill_detail()`  [INFERRED]
  backend\main.py → backend\billing.py
- `settle_bill()` --calls--> `get_bill_detail()`  [INFERRED]
  backend\main.py → backend\billing.py

## Communities

### Community 0 - "Community 0"
Cohesion: 0.12
Nodes (29): get_connection(), cancel_bill(), clear_all_tables(), create_expense(), create_menu_item(), create_offer(), create_staff(), create_table() (+21 more)

### Community 1 - "Community 1"
Cohesion: 0.13
Nodes (21): generate_bill_number(), get_bill_detail(), get_settings_dict(), Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr, Recalculate all line items, offer discounts, custom discounts, extra charges, GS, recalculate_bill(), resolve_item_tax_rate(), add_bill_item() (+13 more)

### Community 2 - "Community 2"
Cohesion: 0.13
Nodes (15): BillCreate, BillItemAdd, BillSettle, BillUpdate, ExpenseCreate, MenuItemCreate, MenuItemUpdate, OfferCreate (+7 more)

### Community 3 - "Community 3"
Cohesion: 0.18
Nodes (13): _ensure_migrations(), get_db_path(), init_db(), SQLite database setup, schema, and 5+5 demo seed data for the offline Bar & Rest, Safely add new columns if upgrading an existing local DB., Safely add new columns if upgrading an existing local DB., Safely add new columns if upgrading an existing local DB., Safely add new columns if upgrading an existing local DB. (+5 more)

### Community 4 - "Community 4"
Cohesion: 0.29
Nodes (11): $(), loadMenu(), openStaffDetailsModal(), populateInventoryItemSelect(), renderCategoryPills(), renderMenuTable(), renderPosMenuGrid(), runPosSearch() (+3 more)

### Community 5 - "Community 5"
Cohesion: 0.18
Nodes (1): Automated tests for CopperBar Offline POS.

### Community 6 - "Community 6"
Cohesion: 0.38
Nodes (9): initApp(), loadOffers(), loadSettings(), populateBillOfferSelect(), renderOffersTable(), setupManagementEvents(), setupNavigation(), setupPosEvents() (+1 more)

### Community 7 - "Community 7"
Cohesion: 0.27
Nodes (10): addItemToActiveBill(), enqueueBillSync(), loadTables(), openTableBill(), recalculateBillLocally(), renderActiveBill(), renderStaffStatusBar(), renderTablesManage() (+2 more)

### Community 8 - "Community 8"
Cohesion: 0.43
Nodes (6): _initials(), _is_subsequence(), Smart fuzzy + acronym + popularity-ranked search for rapid POS billing.  Solves, Return a relevance score >= 0 (0 means no match)., score_menu_item(), search_menu_items()

### Community 9 - "Community 9"
Cohesion: 0.33
Nodes (6): Update discount (% or ₹), weekly offer, staff, or payment mode on any non-cancel, Update special discount label/%/₹, weekly offer, extra charges, staff, or paymen, Update special discount label/%/₹, weekly offer, extra charges, staff, or paymen, Update special discount label/%/₹, weekly offer, extra charges, staff, or paymen, Update special discount label/%/₹, weekly offer, extra charges, staff, or paymen, update_bill_details()

### Community 10 - "Community 10"
Cohesion: 0.4
Nodes (6): api(), loadDailyReport(), loadMonthlyReport(), loadPurchases(), money(), openRecentBillsModal()

### Community 11 - "Community 11"
Cohesion: 0.4
Nodes (5): dismiss_staff(), Dismiss a staff member and unassign them from any tables., Dismiss a staff member and unassign them from any tables., Dismiss a staff member and unassign them from any tables., Dismiss a staff member and unassign them from any tables.

### Community 12 - "Community 12"
Cohesion: 0.67
Nodes (3): BillItemUpdate, remove_bill_item(), update_bill_item()

### Community 13 - "Community 13"
Cohesion: 0.67
Nodes (3): loadStaff(), populateBillStaffSelect(), renderStaffTable()

### Community 14 - "Community 14"
Cohesion: 1.0
Nodes (1): Vercel serverless entrypoint for CopperBar POS FastAPI app.

## Knowledge Gaps
- **27 isolated node(s):** `Vercel serverless entrypoint for CopperBar POS FastAPI app.`, `Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr`, `Recalculate all line items, offer discounts, custom discounts, extra charges, GS`, `SQLite database setup, schema, and 5+5 demo seed data for the offline Bar & Rest`, `Safely add new columns if upgrading an existing local DB.` (+22 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Community 5`** (11 nodes): `test_pos_core.py`, `Automated tests for CopperBar Offline POS.`, `test_30ml_60ml_custom_discount_extra_charge_reprint_and_settle()`, `test_billing_discount_reprint_and_settle()`, `test_delete_tables_delete_offer_and_auto_gst_recalc()`, `test_demo_seed_has_5_food_and_5_drinks_and_smart_search()`, `test_gst_rate_change_and_monthly_pnl()`, `test_reassign_bill_staff_updates_table_and_occupied_status()`, `test_same_staff_multiple_tables_preserved_and_daily_staff_sales()`, `test_smart_search_cheese_balls_ranks_first()`, `test_staff_add_and_dismiss()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 14`** (2 nodes): `index.py`, `Vercel serverless entrypoint for CopperBar POS FastAPI app.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_connection()` connect `Community 0` to `Community 1`, `Community 3`, `Community 9`, `Community 11`, `Community 12`?**
  _High betweenness centrality (0.193) - this node is a cross-community bridge._
- **Why does `init_db()` connect `Community 3` to `Community 0`?**
  _High betweenness centrality (0.130) - this node is a cross-community bridge._
- **Why does `client()` connect `Community 3` to `Community 5`?**
  _High betweenness centrality (0.093) - this node is a cross-community bridge._
- **Are the 34 inferred relationships involving `get_connection()` (e.g. with `list_menu()` and `create_menu_item()`) actually correct?**
  _`get_connection()` has 34 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Vercel serverless entrypoint for CopperBar POS FastAPI app.`, `Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr`, `Recalculate all line items, offer discounts, custom discounts, extra charges, GS` to the rest of the system?**
  _27 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.12 - nodes in this community are weakly interconnected._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.13 - nodes in this community are weakly interconnected._