"""Feed: what a hive got, and how to mix syrup. Rules: docs/product/feeding.md."""
from skepwise import dates, hives
from skepwise.errors import refuse

KINDS = ("syrup", "fondant", "honey")
RATIOS = {"1:1": 1.0, "3:2": 1.5}
LITRES_PER_KG_SUGAR = 0.62


def add(book, hive, kind, kg, day=None):
    hives.get_open(book, hive)
    if kind not in KINDS:
        refuse("bad_kind", f"feed is {', '.join(KINDS)}")
    if not 0 < kg <= 40:
        refuse("bad_weight", "feed is more than 0 and at most 40 kg")
    row = book.add("feeds", hive=hive, day=dates.given(day).isoformat(), kind=kind, kg=kg)
    return {"feed": row["id"], "hive": hive, "day": row["day"], "kind": kind, "kg": kg}


def syrup(water_litres, ratio="1:1"):
    """How much sugar for so much water, and how much syrup it becomes. The ratio is sugar to water, by weight."""
    if ratio not in RATIOS:
        refuse("bad_ratio", f"syrup is mixed {' or '.join(RATIOS)}, sugar to water")
    if not 0 < water_litres <= 200:
        refuse("bad_amount", "between 0 and 200 litres of water")
    sugar = water_litres * RATIOS[ratio]
    return {"ratio": ratio, "water_litres": round(water_litres, 1), "sugar_kg": round(sugar, 1),
            "syrup_litres": round(water_litres + sugar * LITRES_PER_KG_SUGAR, 1), "syrup_kg": round(water_litres + sugar, 1)}
