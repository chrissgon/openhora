"""Kilograms and pounds. The book is always in kilograms; pounds are only for showing (docs/product/units.md)."""
from skepwise.errors import refuse

UNITS = ("kg", "lb")
LB_PER_KG = 2.2


def check(unit):
    if unit not in UNITS:
        refuse("bad_unit", "a weight is shown in kg or lb")
    return unit


def shown(kg, unit="kg"):
    """A weight as people read it: one decimal."""
    return round(kg * LB_PER_KG if unit == "lb" else kg, 1)


def total(weights, unit="kg"):
    """The sum of many weights."""
    return round(sum(shown(kg, unit) for kg in weights), 1)
