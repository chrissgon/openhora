"""The gear the hall rents out, from ``data/gear-catalogue.csv``.

An item is a kind of gear, not a single piece: ``pieces`` says how many the hall owns. The class (small, medium,
large, child-safety) comes from the safety officer's list and decides how an item is stored and checked when it
comes back; ``docs/operations/gear-check.md`` explains the classes.
"""

from hall.errors import BadInput, NotFound
from hall.tables import keyed

CLASSES = ("small", "medium", "large", "child-safety")


class Item:
    """One line of the catalogue."""

    def __init__(self, row):
        self.code = row["code"]
        self.name = row["name"]
        self.gear_class = row["class"]
        self.day_fee_cents = int(row["day_fee_cents"])
        self.pieces = int(row["pieces"])
        self.life_years = int(row["life_years"])
        if self.gear_class not in CLASSES:
            raise ValueError(f"data/gear-catalogue.csv: unknown class '{self.gear_class}' for {self.code}")

    def as_dict(self):
        return {
            "code": self.code,
            "name": self.name,
            "class": self.gear_class,
            "day_fee_cents": self.day_fee_cents,
            "pieces": self.pieces,
        }


def all_items():
    return {code: Item(row) for code, row in keyed("gear-catalogue.csv", "code").items()}


def item(code):
    found = all_items().get(code)
    if found is None:
        raise NotFound(f"There is no gear with the code '{code}'")
    return found


def parse_items(text):
    """'shoes,harness' -> a list of items in the order of the catalogue.

    A rental is for one climber, so each item can appear only once.
    """
    codes = [part.strip() for part in text.split(",") if part.strip()]
    if not codes:
        raise BadInput("Name at least one item")
    if len(set(codes)) != len(codes):
        raise BadInput("A rental is for one climber: each item can appear only once")
    known = all_items()
    for code in codes:
        if code not in known:
            raise NotFound(f"There is no gear with the code '{code}'")
    return [known[code] for code in known if code in codes]
