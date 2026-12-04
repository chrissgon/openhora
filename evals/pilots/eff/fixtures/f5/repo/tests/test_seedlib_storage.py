import json
from datetime import date

from seedlib.models import Loan
from seedlib.storage import load_loans, save_loans

LOANS = [Loan("Ada Quill", "Scarlet runner bean", date(2026, 6, 3), date(2026, 6, 17))]


def test_round_trip(tmp_path):
    path = tmp_path / "loans.json"
    save_loans(str(path), LOANS)
    assert load_loans(str(path)) == LOANS


def test_file_holds_version_and_dates(tmp_path):
    path = tmp_path / "loans.json"
    save_loans(str(path), LOANS)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert data["loans"][0]["lent_on"] == "03/06/2026"
