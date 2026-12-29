"""Delivery to the plains region. Prices are in cents."""

BASE = 410
PER_KG = 31


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
