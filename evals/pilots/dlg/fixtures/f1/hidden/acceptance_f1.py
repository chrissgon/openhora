import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from pantry.stock import low_stock  # noqa: E402


def item(name, quantity):
    return {"name": name, "quantity": quantity}


def test_item_at_the_threshold_is_not_low():
    assert low_stock([item("rice", 5), item("oil", 2)], 5) == ["oil"]


def test_threshold_one_flags_only_empty_shelves():
    items = [item("rice", 1), item("oil", 0), item("salt", 4)]
    assert low_stock(items, 1) == ["oil"]


def test_threshold_zero_flags_nothing():
    assert low_stock([item("rice", 0), item("oil", 3)], 0) == []


def test_fewest_units_first_then_by_name():
    items = [item("tea", 2), item("beans", 2), item("salt", 1), item("rice", 9)]
    assert low_stock(items, 3) == ["salt", "beans", "tea"]


def test_empty_list():
    assert low_stock([], 5) == []
