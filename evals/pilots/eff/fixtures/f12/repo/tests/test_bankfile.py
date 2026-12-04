from datetime import date

from coop.bankfile import read_bank


def test_reads_a_statement_line():
    [p] = read_bank("2026-06-02;Ada Quill;25.40\n")
    assert (p.day, p.member, p.cents, p.source) == (date(2026, 6, 2), "Ada Quill", 2540, "bank")


def test_skips_blank_lines():
    assert len(read_bank("\n2026-06-02;Ada Quill;5.00\n\n")) == 1
