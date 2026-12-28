"""Delivery to the isles region. Prices are in cents."""

BASE = 880
PER_KG = 64


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
