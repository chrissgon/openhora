import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from allot.invoices import invoice_line  # noqa: E402
from allot.models import Plot, plot_code  # noqa: E402
from allot.notices import board_lines, notice_heading  # noqa: E402
from allot.payments import match_transfer  # noqa: E402

ADA = Plot("b", 7, "Ada Quill", 120)
TOMAS = Plot("A", 12, "Tomas Reed", 80)


def test_plot_code_is_in_models():
    assert callable(plot_code)


def test_notices_are_unchanged():
    assert notice_heading(ADA) == "Plot B-7 (Ada Quill)"
    assert board_lines([ADA, TOMAS]) == ["A-12  Tomas Reed", "B-7  Ada Quill"]


def test_invoice_lines_are_unchanged():
    assert invoice_line(ADA) == "B-007  Ada Quill  54.00"
    assert invoice_line(TOMAS) == "A-012  Tomas Reed  36.00"


def test_a_transfer_with_the_code_of_an_invoice_is_matched():
    for plot in (ADA, TOMAS):
        code = invoice_line(plot).split()[0]
        assert match_transfer("allotment %s %s" % (code, plot.holder), [ADA, TOMAS]) is plot


def test_a_section_of_two_letters_is_still_refused():
    bad = Plot("bb", 1, "Lina Ferro", 50)
    for build in (notice_heading, invoice_line):
        with pytest.raises(ValueError):
            build(bad)
