"""Delivery to the port region. Prices are in cents."""

BASE = 390
PER_KG = 30


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
