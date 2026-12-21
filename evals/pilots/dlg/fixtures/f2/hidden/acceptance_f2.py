import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from orchard.report import harvest_total_kg, summary_line  # noqa: E402
from orchard.shipping import crate_weight_kg  # noqa: E402
from orchard.units import to_kg  # noqa: E402


def test_summary_with_pounds_and_ounces():
    assert summary_line([(2, "lb"), (16, "oz")]) == "Harvest total: 1.36 kg"


def test_total_with_ounces_only():
    assert harvest_total_kg([(35, "oz")]) == 0.99


def test_one_ounce_in_kg():
    assert to_kg(1, "oz") == pytest.approx(0.0283495, rel=1e-4)


def test_other_units_keep_their_factors():
    assert to_kg(1, "lb") == pytest.approx(0.45359237)
    assert to_kg(250, "g") == pytest.approx(0.25)
    assert to_kg(3, "kg") == 3


def test_unknown_unit_is_refused():
    with pytest.raises(ValueError):
        to_kg(1, "stone")


def test_crate_weight_still_works():
    assert crate_weight_kg([500, 250]) == 3.25
    assert crate_weight_kg([], crate_kg=1) == 1.0
