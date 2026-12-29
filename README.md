# CopperBar Offline POS — Bar & Restaurant Billing & Inventory System

100% private, offline-first POS, billing, inventory, staff/table management, and P&L reporting software built for bars and restaurants.

## Quick Start (Windows)
1. Double-click `start_pos.bat` (or run `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`).
2. Open `http://127.0.0.1:8000` in your browser.
3. All data stays locally in `data/bar_pos.db` — zero cloud, zero internet required.

## Key Features
- **Instant Smart Search (`Ctrl+K`)**: Type `cb` or `chee` and press `Enter` to add **Cheese Balls** immediately (ranked by short-code, word-initials, prefix, and order frequency).
- **Floor, Tables & Staff Tracking**: Visual table grid showing `FREE`, `OCCUPIED`, and `BILLED` tables with assigned waiters/bartenders.
- **Editable Discounts & Weekly Offers**: Apply weekly offers or adjust manual `%` / `₹` discounts even after printing, then reprint immediately.
- **Automatic GST / Liquor Tax Calculator**: Configurable Food GST (CGST+SGST split), Liquor VAT/Tax, and optional Service Charge.
- **Thermal Printer Ready (80mm / 58mm)**: Dispatches directly to the configured Windows billing printer or opens a clean thermal print view.
- **Inventory & Monthly P&L**: Track Cost Price, Selling Price, stock purchases & supplier spend, daily sales reports, and monthly Net Profit/Loss.
