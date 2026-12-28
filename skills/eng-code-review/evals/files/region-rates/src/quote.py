"""The price of a delivery, by region."""
from importlib import import_module


def quote(region: str, kg: int) -> int:
    return import_module(f"rates.{region}").cost(kg)
