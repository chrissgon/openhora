from allot.invoices import invoice_line, yearly_fee_cents
from allot.models import Plot


def test_fee_by_size():
    assert yearly_fee_cents(Plot("B", 7, "Ada Quill", 120)) == 5400


def test_invoice_line_shows_holder_and_fee():
    line = invoice_line(Plot("B", 7, "Ada Quill", 120))
    assert "Ada Quill" in line and line.endswith("54.00")
