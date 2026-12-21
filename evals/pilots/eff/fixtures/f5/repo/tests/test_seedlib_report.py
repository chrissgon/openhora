from datetime import date

from seedlib.models import Loan
from seedlib.report import desk_report
from seedlib.storage import save_loans


def test_desk_report_lists_overdue_loans(tmp_path):
    path = tmp_path / "loans.json"
    save_loans(str(path), [Loan("Ada Quill", "Kale", date(2026, 6, 1), date(2026, 6, 10)),
                           Loan("Tomas Reed", "Leek", date(2026, 6, 1), date(2026, 6, 30))])
    assert desk_report(str(path), date(2026, 6, 20)) == ["Ada Quill: Kale, due 2026-06-10"]
