from pantry.stock import low_stock, total_units


def test_total_units():
    items = [{"name": "rice", "quantity": 3}, {"name": "oil", "quantity": 2}]
    assert total_units(items) == 5


def test_items_below_the_threshold_are_low():
    items = [{"name": "rice", "quantity": 1}, {"name": "oil", "quantity": 9}]
    assert low_stock(items, 5) == ["rice"]


def test_item_at_the_threshold_is_not_low():
    items = [{"name": "rice", "quantity": 5}, {"name": "oil", "quantity": 2}]
    assert low_stock(items, 5) == ["oil"]
