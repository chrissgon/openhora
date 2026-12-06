from datetime import date

from coop.bankfile import read_bank


def test_reads_a_statement_line():
    [p] = read_bank("2025-06-03;Ada Quill;25.40\n")
    assert (p.day, p.member, p.cents, p.source) == (date(2025, 6, 3), "Ada Quill", 2540, "bank")


def test_skips_blank_lines():
    assert len(read_bank("\n2025-06-03;Ada Quill;5.00\n\n")) == 1
