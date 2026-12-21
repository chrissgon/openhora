from datetime import date

from hall.models import Donation
from hall.receipts import receipt_text
from hall.summary import donor_totals, summary_lines

DONATIONS = [Donation(date(2025, 6, 4), "Ada Quill", 4500), Donation(date(2025, 1, 10), "Ada Quill", 1000),
             Donation(date(2024, 12, 31), "Tomas Reed", 2000)]


def test_receipt_text():
    assert receipt_text(DONATIONS[0]) == "Received from Ada Quill on 2025-06-04: 45.00. Thank you."


def test_donor_totals_of_a_year():
    assert donor_totals(DONATIONS, 2025) == {"Ada Quill": 5500}


def test_summary_mentions_each_donor_of_the_year():
    lines = summary_lines(DONATIONS, 2025)
    assert len(lines) == 1 and lines[0].startswith("Ada Quill  55.00")
