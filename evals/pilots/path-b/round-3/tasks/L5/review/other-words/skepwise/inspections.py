"""Inspections: what was seen when the hive was open. Rules: docs/product/inspections.md."""
from skepwise import dates, hives
from skepwise.errors import refuse

TEMPERS = ("calm", "restless", "stinging")


def add(book, hive, day=None, queen_seen=False, brood_frames=0, food_kg=0.0, temper="calm", note=""):
    hives.get_open(book, hive)
    day = dates.given(day)
    if not 0 <= brood_frames <= 30:
        refuse("bad_frames", "between 0 and 30 frames with brood")
    if not 0 <= food_kg <= 60:
        refuse("bad_food", "between 0 and 60 kg of food")
    if temper not in TEMPERS:
        refuse("bad_temper", f"bees are {', '.join(TEMPERS)}")
    row = book.add("inspections", hive=hive, day=day.isoformat(), queen_seen="yes" if queen_seen else "no",
                   brood_frames=brood_frames, food_kg=food_kg, temper=temper, note=note.strip())
    return describe(row)


def last(book, hive):
    """The inspection with the latest day, or None; of two on the same day the one that was entered later."""
    found = None
    for row in book.of_hive("inspections", hive):
        if found is None or row["day"] >= found["day"]:
            found = row
    return found


def describe(row):
    return {"inspection": row["id"], "hive": row["hive"], "day": row["day"], "queen_seen": row["queen_seen"] == "yes",
            "brood_frames": int(row["brood_frames"]), "food_kg": float(row["food_kg"]), "temper": row["temper"], "note": row["note"]}


def listed(book, hive):
    """All inspections of a hive, the latest first."""
    hives.get(book, hive)
    return [describe(r) for r in sorted(book.of_hive("inspections", hive), key=lambda r: (r["day"], r["id"]), reverse=True)]
