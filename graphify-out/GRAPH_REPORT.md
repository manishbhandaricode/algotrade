# Graph Report - algotrade  (2026-12-29)

## Corpus Check
- 8 files · ~10,527 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 122 nodes · 254 edges · 12 communities detected
- Extraction: 80% EXTRACTED · 20% INFERRED · 0% AMBIGUOUS · INFERRED: 51 edges (avg confidence: 0.8)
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
1. `get_connection()` - 33 edges
2. `$()` - 24 edges
3. `api()` - 13 edges
4. `initApp()` - 13 edges
5. `recalculate_bill()` - 8 edges
6. `loadMenu()` - 8 edges
7. `print_bill()` - 7 edges
8. `loadTables()` - 7 edges
9. `get_settings_dict()` - 6 edges
10. `get_bill_detail()` - 6 edges

## Surprising Connections (you probably didn't know these)
- `get_settings()` --calls--> `get_settings_dict()`  [INFERRED]
  backend\main.py → backend\billing.py
- `update_settings()` --calls--> `get_settings_dict()`  [INFERRED]
  backend\main.py → backend\billing.py
- `add_bill_item()` --calls--> `resolve_item_tax_rate()`  [INFERRED]
  backend\main.py → backend\billing.py
- `update_bill_item()` --calls--> `recalculate_bill()`  [INFERRED]
  backend\main.py → backend\billing.py
- `get_bill()` --calls--> `get_bill_detail()`  [INFERRED]
  backend\main.py → backend\billing.py

## Communities

### Community 0 - "Community 0"
Cohesion: 0.13
Nodes (27): get_connection(), cancel_bill(), create_expense(), create_menu_item(), create_offer(), create_staff(), create_table(), daily_report() (+19 more)

### Community 1 - "Community 1"
Cohesion: 0.13
Nodes (20): generate_bill_number(), get_bill_detail(), get_settings_dict(), Billing calculation engine: GST/VAT split, weekly offers, manual discounts, and, Recalculate all line items, offer discounts, manual discounts, GST/VAT, and COGS, recalculate_bill(), resolve_item_tax_rate(), add_bill_item() (+12 more)

### Community 2 - "Community 2"
Cohesion: 0.13
Nodes (15): BillCreate, BillItemAdd, BillSettle, BillUpdate, ExpenseCreate, MenuItemCreate, MenuItemUpdate, OfferCreate (+7 more)

### Community 3 - "Community 3"
Cohesion: 0.17
Nodes (8): get_db_path(), init_db(), SQLite database setup, schema, and initial seed data for the offline Bar & Resta, _seed_initial_data(), create_local_backup(), lifespan(), client(), Automated tests for CopperBar Offline POS.

### Community 4 - "Community 4"
Cohesion: 0.43
Nodes (7): loadMenu(), populateInventoryItemSelect(), renderCategoryPills(), renderMenuTable(), renderPosMenuGrid(), runPosSearch(), toast()

### Community 5 - "Community 5"
Cohesion: 0.43
Nodes (6): _initials(), _is_subsequence(), Smart fuzzy + acronym + popularity-ranked search for rapid POS billing.  Solves, Return a relevance score >= 0 (0 means no match)., score_menu_item(), search_menu_items()

### Community 6 - "Community 6"
Cohesion: 0.52
Nodes (7): $(), initApp(), loadPurchases(), loadSettings(), setupManagementEvents(), setupNavigation(), setupPosEvents()

### Community 7 - "Community 7"
Cohesion: 0.4
Nodes (6): addItemToActiveBill(), loadTables(), openTableBill(), renderActiveBill(), renderTablesManage(), renderTablesStrip()

### Community 8 - "Community 8"
Cohesion: 0.5
Nodes (5): api(), loadDailyReport(), loadMonthlyReport(), money(), openRecentBillsModal()

### Community 9 - "Community 9"
Cohesion: 0.67
Nodes (3): BillItemUpdate, remove_bill_item(), update_bill_item()

### Community 10 - "Community 10"
Cohesion: 0.67
Nodes (3): loadOffers(), populateBillOfferSelect(), renderOffersTable()

### Community 11 - "Community 11"
Cohesion: 0.67
Nodes (3): loadStaff(), populateBillStaffSelect(), renderStaffTable()

## Knowledge Gaps
- **12 isolated node(s):** `Billing calculation engine: GST/VAT split, weekly offers, manual discounts, and`, `Recalculate all line items, offer discounts, manual discounts, GST/VAT, and COGS`, `SQLite database setup, schema, and initial seed data for the offline Bar & Resta`, `FastAPI backend for the Offline Bar & Restaurant POS.`, `Update discount (% or ₹), weekly offer, staff, or payment mode on any non-cancel` (+7 more)
  These have ≤1 connection - possible missing edges or undocumented components.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_connection()` connect `Community 0` to `Community 1`, `Community 3`, `Community 9`?**
  _High betweenness centrality (0.162) - this node is a cross-community bridge._
- **Why does `list_menu()` connect `Community 0` to `Community 5`?**
  _High betweenness centrality (0.078) - this node is a cross-community bridge._
- **Why does `print_bill()` connect `Community 1` to `Community 0`?**
  _High betweenness centrality (0.075) - this node is a cross-community bridge._
- **Are the 30 inferred relationships involving `get_connection()` (e.g. with `list_menu()` and `create_menu_item()`) actually correct?**
  _`get_connection()` has 30 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Billing calculation engine: GST/VAT split, weekly offers, manual discounts, and`, `Recalculate all line items, offer discounts, manual discounts, GST/VAT, and COGS`, `SQLite database setup, schema, and initial seed data for the offline Bar & Resta` to the rest of the system?**
  _12 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.13 - nodes in this community are weakly interconnected._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.13 - nodes in this community are weakly interconnected._