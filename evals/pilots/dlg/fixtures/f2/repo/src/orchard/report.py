"""The harvest summary."""

from orchard.units import to_kg


def harvest_total_kg(entries):
    """Total weight in kg of entries given as (amount, unit) pairs."""
    return round(sum(to_kg(amount, unit) for amount, unit in entries), 2)


def summary_line(entries):
    return "Harvest total: %.2f kg" % harvest_total_kg(entries)
