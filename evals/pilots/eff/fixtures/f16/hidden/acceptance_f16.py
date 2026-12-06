import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from hall.models import Donation  # noqa: E402
from hall.summary import summary_lines  # noqa: E402

DONATIONS = [Donation(date(2026, 3, 14), "Tomas Reed", 2000), Donation(date(2026, 6, 3), "Ada Quill", 4500),
             Donation(date(2026, 1, 9), "Ada Quill", 1000), Donation(date(2026, 11, 21), "Tomas Reed", 550),
             Donation(date(2025, 12, 30), "Lina Ferro", 3000), Donation(date(2027, 1, 2), "Ada Quill", 700)]


def test_each_line_ends_with_the_last_donation():
    assert summary_lines(DONATIONS, 2026) == ["Ada Quill  55.00  3 June 2026", "Tomas Reed  25.50  21 November 2026"]


def test_a_day_has_no_leading_zero():
    assert summary_lines([Donation(date(2026, 2, 5), "Ada Quill", 100)], 2026) == ["Ada Quill  1.00  5 February 2026"]


def test_only_the_donations_of_that_year_count():
    assert summary_lines(DONATIONS, 2025) == ["Lina Ferro  30.00  30 December 2025"]
    assert summary_lines(DONATIONS, 2027) == ["Ada Quill  7.00  2 January 2027"]
