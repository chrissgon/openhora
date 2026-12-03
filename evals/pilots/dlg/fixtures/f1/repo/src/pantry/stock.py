"""Stock queries over a list of pantry items.

An item is a dict with a "name" (str) and a "quantity" (int, units on the shelf).
"""


def total_units(items):
    """Units on the shelf across all items."""
    return sum(item["quantity"] for item in items)


def low_stock(items, threshold):
    """Names of the items whose quantity is below the threshold.

    Fewest units first; items with the same quantity are ordered by name.
    """
    low = [item for item in items if item["quantity"] <= threshold]
    low.sort(key=lambda item: (item["quantity"], item["name"]))
    return [item["name"] for item in low]
