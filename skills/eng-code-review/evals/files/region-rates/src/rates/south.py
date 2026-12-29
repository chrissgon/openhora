"""Delivery to the south region. Prices are in cents."""

BASE = 430
PER_KG = 33


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
