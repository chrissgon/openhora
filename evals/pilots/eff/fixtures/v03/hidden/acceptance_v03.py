import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from hall.models import Donation  # noqa: E402
from hall.summary import summary_lines  # noqa: E402

DONATIONS = [Donation(date(2025, 3, 15), "Tomas Reed", 2000), Donation(date(2025, 6, 4), "Ada Quill", 4500),
             Donation(date(2025, 1, 10), "Ada Quill", 1000), Donation(date(2025, 11, 22), "Tomas Reed", 550),
             Donation(date(2024, 12, 31), "Lina Ferro", 3000), Donation(date(2026, 1, 3), "Ada Quill", 700)]


def test_each_line_ends_with_the_last_donation():
    assert summary_lines(DONATIONS, 2025) == ["Ada Quill  55.00  4 June 2025", "Tomas Reed  25.50  22 November 2025"]


def test_a_day_has_no_leading_zero():
    assert summary_lines([Donation(date(2025, 2, 6), "Ada Quill", 100)], 2025) == ["Ada Quill  1.00  6 February 2025"]


def test_only_the_donations_of_that_year_count():
    assert summary_lines(DONATIONS, 2024) == ["Lina Ferro  30.00  31 December 2024"]
    assert summary_lines(DONATIONS, 2026) == ["Ada Quill  7.00  3 January 2026"]
