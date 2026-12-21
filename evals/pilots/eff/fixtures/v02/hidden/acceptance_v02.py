import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from coop.bankfile import read_bank  # noqa: E402
from coop.export import monthly_export  # noqa: E402
from coop.ledger import merge, totals_by_member  # noqa: E402
from coop.terminal import read_terminal  # noqa: E402

BANK = "2025-06-04;Ada Quill;12.3\n2025-06-06;Ada Quill;12.30\n"
CARD = ('{"at": "2025-06-05T10:12:00", "card_holder": "Tomas Reed", "total": "7.5"}\n'
        '{"at": "2025-06-07T09:00:00", "card_holder": "Tomas Reed", "total": "7.05"}\n')


def test_bank_amount_with_one_decimal():
    assert read_bank("2025-06-04;Ada Quill;12.3\n")[0].cents == 1230


def test_export_shows_the_reported_transfer():
    assert monthly_export(read_bank("2025-06-04;Ada Quill;12.3\n"), 2025, 6) == ["2025-06-04;Ada Quill;12.30;bank"]


def test_bank_keeps_two_decimals_and_reads_a_leading_zero():
    assert [p.cents for p in read_bank(BANK)] == [1230, 1230]
    assert read_bank("2025-06-08;Ada Quill;0.5\n")[0].cents == 50


def test_card_amount_with_one_decimal():
    assert read_terminal(CARD.splitlines()[0])[0].cents == 750


def test_card_keeps_two_decimals():
    assert [p.cents for p in read_terminal(CARD)] == [750, 705]


def test_month_totals():
    assert totals_by_member(merge(read_bank(BANK), read_terminal(CARD))) == {"Ada Quill": 2460, "Tomas Reed": 1455}
