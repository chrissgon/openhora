"""Prints the price list that the shop publishes. Run: PYTHONPATH=src python3 scripts/export_prices.py"""
from rates import coast, east, hills, isles, lakes, north, plains, port, south, west

for region in (north, south, east, west, coast, hills, lakes, plains, port, isles):
    print(region.__name__.split(".")[-1], region.cost(1))
