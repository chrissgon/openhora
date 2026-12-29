"""Delivery to the coast region. Prices are in cents."""

BASE = 520
PER_KG = 41


def cost(kg: int) -> int:
    """The price of one parcel of kg kilograms."""
    return BASE + PER_KG * kg
