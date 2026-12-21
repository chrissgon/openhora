from datetime import date

from coop.export import monthly_export
from coop.ledger import merge
from coop.models import Payment


def test_export_lists_the_month_in_order():
    payments = [Payment(date(2025, 6, 4), "Tomas Reed", 1230, "card"),
                Payment(date(2025, 5, 31), "Ada Quill", 1000, "bank"),
                Payment(date(2025, 6, 2), "Ada Quill", 500, "bank")]
    assert monthly_export(merge(payments), 2025, 6) == ["2025-06-02;Ada Quill;5.00;bank",
                                                        "2025-06-04;Tomas Reed;12.30;card"]
