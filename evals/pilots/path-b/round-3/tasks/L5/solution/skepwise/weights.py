"""Hive scales: readings, and what the bees brought in. Rules: docs/product/weights.md."""
from skepwise import dates, hives
from skepwise.errors import refuse


def add(book, hive, kg, day=None):
    hives.get_open(book, hive)
    day = dates.given(day).isoformat()
    if not 5 <= kg <= 250:
        refuse("bad_weight", "a hive weighs between 5 and 250 kg")
    if any(r["day"] == day for r in book.of_hive("weights", hive)):
        refuse("weighed_before", f"{hive} has a reading for {day}", day=day)
    book.add("weights", hive=hive, day=day, kg=kg)
    return {"hive": hive, "day": day, "kg": kg}


def gain(book, hive, first, last):
    """What the bees brought in between two readings: without what the beekeeper took or gave."""
    hives.get(book, hive)
    first, last = dates.parse(first), dates.parse(last)
    if last <= first:
        refuse("bad_days", "the last day comes after the first")
    readings = {r["day"]: float(r["kg"]) for r in book.of_hive("weights", hive)}
    for day in (first, last):
        if day.isoformat() not in readings:
            refuse("no_reading", f"{hive} has no reading for {day}", day=day.isoformat())

    def inside(rows):
        return sum(float(r["kg"]) for r in rows if first < dates.parse(r["day"]) <= last)

    honey, feed = inside(book.of_hive("harvests", hive)), inside(book.of_hive("feeds", hive))
    difference = readings[last.isoformat()] - readings[first.isoformat()]
    return {"hive": hive, "from": first.isoformat(), "to": last.isoformat(), "difference_kg": round(difference, 1),
            "honey_kg": round(honey, 1), "feed_kg": round(feed, 1), "gain_kg": round(difference + honey - feed, 1)}
