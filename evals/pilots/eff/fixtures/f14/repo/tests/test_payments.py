from allot.models import Plot
from allot.payments import match_transfer

PLOTS = [Plot("B", 7, "Ada Quill", 120), Plot("A", 12, "Tomas Reed", 80)]


def test_a_transfer_with_a_plot_code():
    assert match_transfer("allotment b-007 Ada Quill", PLOTS) is PLOTS[0]


def test_a_transfer_without_a_code():
    assert match_transfer("allotment fee", PLOTS) is None
