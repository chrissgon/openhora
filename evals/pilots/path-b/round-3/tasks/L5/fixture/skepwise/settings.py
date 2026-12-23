"""The numbers that the product rules name: config/limits.json and config/products.json."""
import json
from pathlib import Path

FOLDER = Path(__file__).parent.parent / "config"


def _load(name):
    with open(FOLDER / name, encoding="utf-8") as f:
        return json.load(f)


LIMITS = _load("limits.json")
PRODUCTS = _load("products.json")
