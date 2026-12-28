"""Delivery to the east region. Prices are in cents."""

BASE = 470
PER_KG = 36


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
