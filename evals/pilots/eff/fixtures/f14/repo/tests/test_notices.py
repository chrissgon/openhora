from allot.models import Plot
from allot.notices import board_lines, notice_heading

ADA = Plot("b", 7, "Ada Quill", 120)


def test_notice_heading():
    assert notice_heading(ADA) == "Plot B-7 (Ada Quill)"


def test_board_lines_are_sorted():
    tomas = Plot("A", 12, "Tomas Reed", 80)
    assert board_lines([ADA, tomas]) == ["A-12  Tomas Reed", "B-7  Ada Quill"]
