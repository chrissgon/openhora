from datetime import date

from coop.terminal import read_terminal


def test_reads_an_export_line():
    [p] = read_terminal('{"at": "2025-06-05T10:12:00", "card_holder": "Tomas Reed", "total": "4.25"}\n')
    assert (p.day, p.member, p.cents, p.source) == (date(2025, 6, 5), "Tomas Reed", 425, "card")
