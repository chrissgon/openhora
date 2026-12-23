"""Kilograms and pounds. The book is always in kilograms; pounds are only for showing (docs/product/units.md)."""
from skepwise.errors import refuse

UNITS = ("kg", "lb")
KG_PER_LB = 0.45359237


def check(unit):
    if unit not in UNITS:
        refuse("bad_unit", "a weight is shown in kg or lb")
    return unit


def shown(kg, unit="kg"):
    """A weight as people read it: one decimal."""
    return round(kg / KG_PER_LB if unit == "lb" else kg, 1)


def total(weights, unit="kg"):
    """The sum of many weights: added in kilograms, and rounded once, at the end."""
    return shown(sum(weights), unit)
