"""Crate weights for shipping."""

from orchard.units import to_kg


def crate_weight_kg(item_grams, crate_kg=2.5):
    """Weight in kg of a crate holding items weighed in grams, empty crate included."""
    items = sum(to_kg(grams, "g") for grams in item_grams)
    return round(items + to_kg(crate_kg, "kg"), 3)
