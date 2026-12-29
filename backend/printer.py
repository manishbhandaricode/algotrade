"""Thermal receipt formatter (80mm / 58mm) and Windows local printer bridge."""

from __future__ import annotations

import os
import subprocess
import tempfile
from typing import Any, Dict, List


def format_thermal_receipt(bill: Dict[str, Any], settings: Dict[str, str]) -> str:
    """Format a clean 42-column (80mm) or 32-column (58mm) thermal bill."""
    paper = settings.get("paper_width", "80mm")
    width = 32 if paper == "58mm" else 42
    currency = settings.get("currency", "Rs.")
    currency_txt = "Rs." if currency == "₹" else currency

    def center(text: str) -> str:
        return text[:width].center(width)

    def lr(left: str, right: str) -> str:
        space = max(1, width - len(left) - len(right))
        return f"{left[:width - len(right) - 1]}{' ' * space}{right}"

    sep = "-" * width
    dsep = "=" * width

    lines: List[str] = [
        center(settings.get("restaurant_name", "BAR & RESTAURANT").upper()),
        center(settings.get("address", "")),
        center(f"Ph: {settings.get('phone', '')}"),
    ]
    gstin = settings.get("gstin", "").strip()
    if gstin:
        lines.append(center(f"GSTIN: {gstin}"))

    lines.append(dsep)
    lines.append(lr(f"Bill: {bill['bill_number']}", f"Tbl: {bill.get('table_name') or 'Walk-in'}"))
    lines.append(lr(f"Date: {bill['created_at'][:16].replace('T', ' ')}", f"Stf: {(bill.get('staff_name') or '-')[:10]}"))
    lines.append(sep)
    lines.append(lr("ITEM             QTY   RATE", "AMOUNT"))
    lines.append(sep)

    for it in bill.get("items", []):
        name = it["item_name"]
        qty = it["qty"]
        qty_str = f"{int(qty)}" if qty == int(qty) else f"{qty:.1f}"
        rate_str = f"{it['unit_price']:.0f}"
        amt_str = f"{it['line_subtotal']:.2f}"
        if len(name) <= width - 20:
            left_part = f"{name:<{width - 19}} {qty_str:>3} x {rate_str:>4}"
            lines.append(lr(left_part, amt_str))
        else:
            lines.append(name[:width])
            lines.append(lr(f"  {qty_str} x {rate_str}", amt_str))

    lines.append(sep)
    lines.append(lr("Subtotal:", f"{currency_txt} {bill['subtotal']:.2f}"))

    if float(bill.get("offer_discount", 0)) > 0:
        lines.append(lr(f"Offer ({bill.get('offer_name', 'Promo')[:16]}):", f"-{bill['offer_discount']:.2f}"))

    if float(bill.get("discount_amount", 0)) > 0:
        disc_lbl = (bill.get("discount_label") or "Special Discount").strip()[:18]
        lines.append(lr(f"{disc_lbl}:", f"-{bill['discount_amount']:.2f}"))

    if float(bill.get("food_tax_amount", 0)) > 0:
        half_gst = bill["food_tax_amount"] / 2.0
        lines.append(lr("CGST (Food):", f"{half_gst:.2f}"))
        lines.append(lr("SGST (Food):", f"{half_gst:.2f}"))

    if float(bill.get("liquor_tax_amount", 0)) > 0:
        lines.append(lr("Liquor VAT/Tax:", f"{bill['liquor_tax_amount']:.2f}"))

    if float(bill.get("service_charge_amount", 0)) > 0:
        lines.append(lr("Service Charge:", f"{bill['service_charge_amount']:.2f}"))

    if float(bill.get("extra_charge_amount", 0)) > 0:
        ex_lbl = (bill.get("extra_charge_label") or "Extra Charge").strip()[:18]
        lines.append(lr(f"{ex_lbl}:", f"{bill['extra_charge_amount']:.2f}"))

    lines.append(dsep)
    lines.append(lr("GRAND TOTAL:", f"{currency_txt} {bill['grand_total']:.2f}"))
    lines.append(lr("Payment Mode:", bill.get("payment_mode", "CASH")))
    lines.append(dsep)
    lines.append(center("Thank You! Visit Again"))
    lines.append("")
    lines.append("")
    return "\n".join(lines)


def list_windows_printers() -> List[str]:
    """Return locally installed Windows printers (safe fallback if none/sandboxed)."""
    if os.name != "nt":
        return []
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Printer | Select-Object -ExpandProperty Name"],
            capture_output=True,
            text=True,
            timeout=4,
        )
        if res.returncode == 0:
            return [line.strip() for line in res.stdout.splitlines() if line.strip()]
    except Exception:
        pass
    return []


def send_to_windows_printer(receipt_text: str, printer_name: str = "auto") -> Dict[str, Any]:
    """Send formatted receipt directly to the configured Windows billing printer."""
    if os.name != "nt":
        return {"dispatched": False, "mode": "preview_only", "message": "Non-Windows OS: browser print fallback ready."}

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
            tf.write(receipt_text)
            tmp_path = tf.name

        if printer_name and printer_name.lower() != "auto":
            cmd = f'Get-Content -Raw "{tmp_path}" | Out-Printer -Name "{printer_name}"'
        else:
            cmd = f'Get-Content -Raw "{tmp_path}" | Out-Printer'

        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True,
            text=True,
            timeout=6,
        )
        if res.returncode == 0:
            return {"dispatched": True, "mode": "windows_spooler", "message": f"Sent to printer ({printer_name})."}
        return {
            "dispatched": False,
            "mode": "browser_fallback",
            "message": res.stderr.strip() or "No default thermal printer active; opening browser print.",
        }
    except Exception as exc:
        return {"dispatched": False, "mode": "browser_fallback", "message": str(exc)}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
