from datetime import date

from coop.terminal import read_terminal


def test_reads_an_export_line():
    [p] = read_terminal('{"at": "2026-06-04T10:12:00", "card_holder": "Tomas Reed", "total": "4.25"}\n')
    assert (p.day, p.member, p.cents, p.source) == (date(2026, 6, 4), "Tomas Reed", 425, "card")
