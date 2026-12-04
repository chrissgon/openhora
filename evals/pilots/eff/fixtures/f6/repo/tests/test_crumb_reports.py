from crumb.daily import daily_summary
from crumb.invoice import invoice_text
from crumb.receipt import receipt_lines


def test_invoice_text():
    assert invoice_text("Mara Vell", [("Rye loaf", 2, 450)]) == "Invoice for Mara Vell\nRye loaf x2  $9.00\nTotal  $9.00"


def test_receipt_lines():
    assert receipt_lines([("Rye loaf", 450)], 500) == [
        "Rye loaf     $4.50", "TOTAL        $4.50", "PAID         $5.00", "CHANGE       $0.50"]


def test_daily_summary():
    assert daily_summary("2026-06-03", [1000], [250]) == "2026-06-03  sales $10.00  refunds $2.50  net $7.50"
