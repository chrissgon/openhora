"""Honey: harvests, batches, labels. Rules: docs/product/harvests.md."""
from pathlib import Path
from string import Template

from skepwise import dates, hives, treatments
from skepwise.errors import refuse
from skepwise.settings import LIMITS

TEMPLATE = Path(__file__).parent.parent / "templates" / "label.txt"
LETTERS = "abcdefghijklmnopqrstuvwxyz"


def add(book, hive, kg, day=None, water=None):
    hives.get_open(book, hive)
    day = dates.given(day)
    if not 0 < kg <= 200:
        refuse("bad_weight", "a harvest is more than 0 and at most 200 kg")
    if water is not None and not 10 <= water <= 30:
        refuse("bad_water", "honey has between 10 and 30 per cent of water")
    wait = treatments.blocked_until(book, hive, day)
    if wait:
        refuse("withdrawal", f"{hive} was treated; honey from {wait} on", hive=hive, honey_from=wait)
    row = book.add("harvests", hive=hive, day=day.isoformat(), kg=kg, water_percent=water, batch=batch(book, day))
    return describe(row)


def batch(book, day):
    """The number on the jar: year, day of the year, and the next letter that nobody has on this day, in the whole book."""
    given = {r["batch"] for r in book.harvests}
    for letter in LETTERS:
        if f"{day.year}-{day:%j}-{letter}" not in given:
            return f"{day.year}-{day:%j}-{letter}"
    refuse("too_many_batches", f"{len(LETTERS)} harvests on {day}", day=day.isoformat())


def describe(row):
    water = float(row["water_percent"]) if row["water_percent"] else None
    return {"harvest": row["id"], "hive": row["hive"], "day": row["day"], "kg": float(row["kg"]), "water_percent": water,
            "ripe": None if water is None else water <= LIMITS["water_percent_max"], "batch": row["batch"]}


def get(book, number):
    for row in book.harvests:
        if row["id"] == number:
            return row
    refuse("no_such_harvest", f"no harvest {number}", harvest=number)


def listed(book, year=None):
    return [describe(r) for r in book.harvests if year is None or r["day"].startswith(f"{year}-")]


def best_before(day):
    month = day.month - 1 + LIMITS["best_before_months"]
    year, month = day.year + month // 12, month % 12 + 1
    return f"{month:02d}/{year}"


def label(book, number, grams=500):
    """The text for a jar."""
    if grams not in (125, 250, 500, 1000):
        refuse("bad_jar", "jars have 125, 250, 500 or 1000 g")
    row = get(book, number)
    place = hives.get_apiary(book, hives.apiary_on(book, row["hive"], row["day"]))["place"]
    text = Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        keeper=book.info["keeper"], place=place, grams=grams, batch=row["batch"], best_before=best_before(dates.parse(row["day"])))
    return {"harvest": number, "batch": row["batch"], "text": text}
