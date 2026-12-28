"""Delivery to the hills region. Prices are in cents."""

BASE = 610
PER_KG = 47


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
