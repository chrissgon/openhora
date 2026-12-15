from datetime import date

from club.models import Visit
from club.receipts import pass_text
from club.report import report_lines, visit_counts

VISITS = [Visit(date(2038, 6, 3), "Ada"), Visit(date(2038, 6, 9), "Ada"), Visit(date(2038, 6, 4), "Bo")]


def test_pass_text():
    assert pass_text(VISITS[0]) == "Visit of Ada on 2038-06-03."


def test_visit_counts():
    assert visit_counts(VISITS, (2038, 6)) == {"Ada": 2, "Bo": 1}


def test_report_lines():
    assert report_lines(VISITS, (2038, 6)) == ["Ada  2", "Bo  1"]
