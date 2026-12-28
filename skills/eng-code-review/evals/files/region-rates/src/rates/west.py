"""Delivery to the west region. Prices are in cents."""

BASE = 460
PER_KG = 38


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
