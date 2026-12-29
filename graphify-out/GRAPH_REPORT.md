# Graph Report - algotrade  (2026-12-29)

## Corpus Check
- 9 files · ~10,671 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 140 nodes · 279 edges · 10 communities detected
- Extraction: 81% EXTRACTED · 19% INFERRED · 0% AMBIGUOUS · INFERRED: 54 edges (avg confidence: 0.8)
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

## God Nodes (most connected - your core abstractions)
1. `get_connection()` - 34 edges
2. `$()` - 25 edges
3. `api()` - 13 edges
4. `initApp()` - 13 edges
5. `loadMenu()` - 9 edges
6. `recalculate_bill()` - 8 edges
7. `init_db()` - 7 edges
8. `print_bill()` - 7 edges
9. `loadTables()` - 7 edges
10. `get_settings_dict()` - 6 edges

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
Cohesion: 0.18
Nodes (33): $(), addItemToActiveBill(), api(), initApp(), loadDailyReport(), loadMenu(), loadMonthlyReport(), loadOffers() (+25 more)

### Community 1 - "Community 1"
Cohesion: 0.13
Nodes (27): get_connection(), cancel_bill(), create_expense(), create_menu_item(), create_offer(), create_staff(), create_table(), daily_report() (+19 more)

### Community 2 - "Community 2"
Cohesion: 0.12
Nodes (12): _ensure_migrations(), get_db_path(), init_db(), SQLite database setup, schema, and 5+5 demo seed data for the offline Bar & Rest, Safely add new columns if upgrading an existing local DB., Safely add new columns if upgrading an existing local DB., _seed_initial_data(), create_local_backup() (+4 more)

### Community 3 - "Community 3"
Cohesion: 0.2
Nodes (14): generate_bill_number(), get_bill_detail(), get_settings_dict(), Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr, Recalculate all line items, offer discounts, custom discounts, extra charges, GS, recalculate_bill(), resolve_item_tax_rate(), add_bill_item() (+6 more)

### Community 4 - "Community 4"
Cohesion: 0.13
Nodes (15): BillCreate, BillItemAdd, BillSettle, BillUpdate, ExpenseCreate, MenuItemCreate, MenuItemUpdate, OfferCreate (+7 more)

### Community 5 - "Community 5"
Cohesion: 0.18
Nodes (10): get_printers(), format_thermal_receipt(), list_windows_printers(), Thermal receipt formatter (80mm / 58mm) and Windows local printer bridge., Send formatted receipt directly to the configured Windows billing printer., Send formatted receipt directly to the configured Windows billing printer., Format a clean 42-column (80mm) or 32-column (58mm) thermal bill., Return locally installed Windows printers (safe fallback if none/sandboxed). (+2 more)

### Community 6 - "Community 6"
Cohesion: 0.43
Nodes (6): _initials(), _is_subsequence(), Smart fuzzy + acronym + popularity-ranked search for rapid POS billing.  Solves, Return a relevance score >= 0 (0 means no match)., score_menu_item(), search_menu_items()

### Community 7 - "Community 7"
Cohesion: 0.67
Nodes (3): BillItemUpdate, remove_bill_item(), update_bill_item()

### Community 8 - "Community 8"
Cohesion: 0.67
Nodes (3): dismiss_staff(), Dismiss a staff member and unassign them from any tables., Dismiss a staff member and unassign them from any tables.

### Community 9 - "Community 9"
Cohesion: 1.0
Nodes (1): Vercel serverless entrypoint for CopperBar POS FastAPI app.

## Knowledge Gaps
- **21 isolated node(s):** `Vercel serverless entrypoint for CopperBar POS FastAPI app.`, `Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr`, `Recalculate all line items, offer discounts, custom discounts, extra charges, GS`, `SQLite database setup, schema, and 5+5 demo seed data for the offline Bar & Rest`, `Safely add new columns if upgrading an existing local DB.` (+16 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Community 9`** (2 nodes): `index.py`, `Vercel serverless entrypoint for CopperBar POS FastAPI app.`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_connection()` connect `Community 1` to `Community 8`, `Community 2`, `Community 3`, `Community 7`?**
  _High betweenness centrality (0.180) - this node is a cross-community bridge._
- **Why does `init_db()` connect `Community 2` to `Community 1`?**
  _High betweenness centrality (0.111) - this node is a cross-community bridge._
- **Are the 31 inferred relationships involving `get_connection()` (e.g. with `list_menu()` and `create_menu_item()`) actually correct?**
  _`get_connection()` has 31 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Vercel serverless entrypoint for CopperBar POS FastAPI app.`, `Billing calculation engine: GST/VAT split, weekly offers, custom discounts, extr`, `Recalculate all line items, offer discounts, custom discounts, extra charges, GS` to the rest of the system?**
  _21 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.13 - nodes in this community are weakly interconnected._
- **Should `Community 2` be split into smaller, more focused modules?**
  _Cohesion score 0.12 - nodes in this community are weakly interconnected._
- **Should `Community 4` be split into smaller, more focused modules?**
  _Cohesion score 0.13 - nodes in this community are weakly interconnected._