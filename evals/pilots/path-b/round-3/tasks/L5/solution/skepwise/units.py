"""Kilograms and pounds. The book is always in kilograms; pounds are only for showing (docs/product/units.md)."""
from skepwise.errors import refuse

UNITS = ("kg", "lb")
KG_PER_LB = 0.45359237


def check(unit):
    if unit not in UNITS:
        refuse("bad_unit", "a weight is shown in kg or lb")
    return unit


def total(weights, unit="kg"):
    """The sum of many weights in kg, as people read it: added up first, then converted, then rounded once."""
    kg = sum(weights)
    return round(kg / KG_PER_LB if unit == "lb" else kg, 1)
