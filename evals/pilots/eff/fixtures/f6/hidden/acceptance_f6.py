import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from crumb import daily, invoice, receipt  # noqa: E402
from crumb.money import format_cents  # noqa: E402


def test_format_cents():
    assert [format_cents(c) for c in (0, 5, 1000, 123450, 100000000, -300, -5)] == [
        "$0.00", "$0.05", "$10.00", "$1,234.50", "$1,000,000.00", "-$3.00", "-$0.05"]


def test_invoice_text_is_unchanged():
    assert invoice.invoice_text("Mara Vell", [("Rye loaf", 2, 450), ("Seed roll", 12, 95)]) == (
        "Invoice for Mara Vell\nRye loaf x2  $9.00\nSeed roll x12  $11.40\nTotal  $20.40")


def test_receipt_lines_are_unchanged():
    assert receipt.receipt_lines([("Rye loaf", 450), ("Wedding cake", 125000)], 130000) == [
        "Rye loaf     $4.50", "Wedding cake $1,250.00", "TOTAL        $1,254.50", "PAID         $1,300.00",
        "CHANGE       $45.50"]


def test_daily_summary_is_unchanged():
    assert daily.daily_summary("2026-06-03", [123450, 5], [300]) == (
        "2026-06-03  sales $1,234.55  refunds $3.00  net $1,231.55")
    assert daily.daily_summary("2026-06-04", [100], [250]) == "2026-06-04  sales $1.00  refunds $2.50  net -$1.50"


def test_the_copies_are_gone():
    assert not hasattr(invoice, "_money")
    assert not hasattr(receipt, "_fmt_price")
    assert not hasattr(daily, "_as_currency")
