# Graph Report - algotrade  (2026-12-29)

## Corpus Check
- 8 files · ~10,624 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 134 nodes · 272 edges · 12 communities detected
- Extraction: 81% EXTRACTED · 19% INFERRED · 0% AMBIGUOUS · INFERRED: 52 edges (avg confidence: 0.8)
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

## God Nodes (most connected - your core abstractions)
1. `get_connection()` - 34 edges
2. `$()` - 25 edges
3. `api()` - 13 edges
4. `initApp()` - 13 edges
5. `loadMenu()` - 9 edges
6. `recalculate_bill()` - 8 edges
7. `print_bill()` - 7 edges
8. `loadTables()` - 7 edges
9. `get_settings_dict()` - 6 edges
10. `get_bill_detail()` - 6 edges

## Surprising Connections (you probably didn't know these)
- `add_bill_item()` --calls--> `resolve_item_tax_rate()`  [INFERRED]
  backend\main.py → backend\billing.py
- `update_bill_item()` --calls--> `recalculate_bill()`  [INFERRED]
  backend\main.py → backend\billing.py
- `list_menu()` --calls--> `get_connection()`  [INFERRED]
  backend\main.py → backend\database.py
- `create_menu_item()` --calls--> `get_connection()`  [INFERRED]
  backend\main.py → backend\database.py
- `update_menu_item()` --calls--> `get_connection()`  [INFERRED]
  backend\main.py → backend\database.py

## Communities

### Community 0 - "Community 0"
Cohesion: 0.15
Nodes (22): get_connection(), cancel_bill(), create_expense(), create_menu_item(), create_offer(), create_staff(), create_table(), daily_report() (+14 more)

### Community 1 - "Community 1"
Cohesion: 0.14
Nodes (19): generate_bill_number(), get_bill_detail(), get_settings_dict(), Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr, Recalculate all line items, offer discounts, custom discounts, extra charges, GS, recalculate_bill(), resolve_item_tax_rate(), add_bill_item() (+11 more)

### Community 2 - "Community 2"
Cohesion: 0.12
Nodes (10): _ensure_migrations(), get_db_path(), init_db(), SQLite database setup, schema, and 5+5 demo seed data for the offline Bar & Rest, Safely add new columns if upgrading an existing local DB., _seed_initial_data(), create_local_backup(), lifespan() (+2 more)

### Community 3 - "Community 3"
Cohesion: 0.13
Nodes (15): BillCreate, BillItemAdd, BillSettle, BillUpdate, ExpenseCreate, MenuItemCreate, MenuItemUpdate, OfferCreate (+7 more)

### Community 4 - "Community 4"
Cohesion: 0.28
Nodes (12): loadMenu(), loadOffers(), populateBillOfferSelect(), populateInventoryItemSelect(), renderCategoryPills(), renderMenuTable(), renderOffersTable(), renderPosMenuGrid() (+4 more)

### Community 5 - "Community 5"
Cohesion: 0.36
Nodes (10): $(), initApp(), loadPurchases(), loadSettings(), loadStaff(), populateBillStaffSelect(), renderStaffTable(), setupManagementEvents() (+2 more)

### Community 6 - "Community 6"
Cohesion: 0.22
Nodes (8): get_printers(), list_windows_printers(), Thermal receipt formatter (80mm / 58mm) and Windows local printer bridge., Send formatted receipt directly to the configured Windows billing printer., Send formatted receipt directly to the configured Windows billing printer., Return locally installed Windows printers (safe fallback if none/sandboxed)., Return locally installed Windows printers (safe fallback if none/sandboxed)., send_to_windows_printer()

### Community 7 - "Community 7"
Cohesion: 0.36
Nodes (7): list_menu(), _initials(), _is_subsequence(), Smart fuzzy + acronym + popularity-ranked search for rapid POS billing.  Solves, Return a relevance score >= 0 (0 means no match)., score_menu_item(), search_menu_items()

### Community 8 - "Community 8"
Cohesion: 0.4
Nodes (6): addItemToActiveBill(), loadTables(), openTableBill(), renderActiveBill(), renderTablesManage(), renderTablesStrip()

### Community 9 - "Community 9"
Cohesion: 0.5
Nodes (5): api(), loadDailyReport(), loadMonthlyReport(), money(), openRecentBillsModal()

### Community 10 - "Community 10"
Cohesion: 0.67
Nodes (3): BillItemUpdate, remove_bill_item(), update_bill_item()

### Community 11 - "Community 11"
Cohesion: 1.0
Nodes (2): dismiss_staff(), Dismiss a staff member and unassign them from any tables.

## Knowledge Gaps
- **17 isolated node(s):** `Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr`, `Recalculate all line items, offer discounts, custom discounts, extra charges, GS`, `SQLite database setup, schema, and 5+5 demo seed data for the offline Bar & Rest`, `Safely add new columns if upgrading an existing local DB.`, `FastAPI backend for the Offline Bar & Restaurant POS.` (+12 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Community 11`** (2 nodes): `dismiss_staff()`, `Dismiss a staff member and unassign them from any tables.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_connection()` connect `Community 0` to `Community 1`, `Community 2`, `Community 7`, `Community 10`, `Community 11`?**
  _High betweenness centrality (0.182) - this node is a cross-community bridge._
- **Why does `init_db()` connect `Community 2` to `Community 0`?**
  _High betweenness centrality (0.110) - this node is a cross-community bridge._
- **Are the 31 inferred relationships involving `get_connection()` (e.g. with `list_menu()` and `create_menu_item()`) actually correct?**
  _`get_connection()` has 31 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr`, `Recalculate all line items, offer discounts, custom discounts, extra charges, GS`, `SQLite database setup, schema, and 5+5 demo seed data for the offline Bar & Rest` to the rest of the system?**
  _17 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.14 - nodes in this community are weakly interconnected._
- **Should `Community 2` be split into smaller, more focused modules?**
  _Cohesion score 0.12 - nodes in this community are weakly interconnected._
- **Should `Community 3` be split into smaller, more focused modules?**
  _Cohesion score 0.13 - nodes in this community are weakly interconnected._