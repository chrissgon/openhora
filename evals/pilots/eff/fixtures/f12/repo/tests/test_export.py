from datetime import date

from coop.export import monthly_export
from coop.ledger import merge
from coop.models import Payment


def test_export_lists_the_month_in_order():
    payments = [Payment(date(2026, 6, 3), "Tomas Reed", 1230, "card"),
                Payment(date(2026, 5, 30), "Ada Quill", 1000, "bank"),
                Payment(date(2026, 6, 1), "Ada Quill", 500, "bank")]
    assert monthly_export(merge(payments), 2026, 6) == ["2026-06-01;Ada Quill;5.00;bank",
                                                        "2026-06-03;Tomas Reed;12.30;card"]
