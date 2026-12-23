"""Records that deserve a second look. Rules: docs/product/checkup.md. It only shows; it never changes anything."""
from skepwise import dates, hives

JUMP_KG = 10.0
OLD_QUEEN = 4
LIGHT_KG = 12.0


def jumps(book, hive):
    """Two readings of a scale on following days that are far apart."""
    rows = sorted(book.of_hive("weights", hive["id"]), key=lambda r: r["day"])
    found = []
    for before, after in zip(rows, rows[1:]):
        days = dates.between(dates.parse(before["day"]), dates.parse(after["day"]))
        difference = float(after["kg"]) - float(before["kg"])
        if days == 1 and abs(difference) > JUMP_KG and not taken_or_given(book, hive["id"], after["day"]):
            found.append({"hive": hive["id"], "kind": "jump", "day": after["day"], "kg": round(difference, 1)})
    return found


def taken_or_given(book, hive, day):
    return any(r["day"] == day for table in ("harvests", "feeds") for r in book.of_hive(table, hive))


def old_queen(book, hive):
    queens = sorted(book.of_hive("queens", hive["id"]), key=lambda q: q["day"])
    if queens and dates.today().year - int(queens[-1]["born"]) >= OLD_QUEEN:
        return [{"hive": hive["id"], "kind": "old_queen", "born": int(queens[-1]["born"])}]
    return []


def light(book, hive):
    """In October and November: the food at the latest day with an inspection since September."""
    today = dates.today()
    if today.month not in (10, 11):
        return []
    rows = [r for r in book.of_hive("inspections", hive["id"]) if f"{today.year}-09-01" <= r["day"] <= today.isoformat()]
    if not rows:
        return [{"hive": hive["id"], "kind": "not_seen_since_summer"}]
    row = max(rows, key=lambda r: (r["day"], r["id"]))
    if float(row["food_kg"]) < LIGHT_KG:
        return [{"hive": hive["id"], "kind": "light", "day": row["day"], "food_kg": float(row["food_kg"])}]
    return []


def look(book):
    found = []
    for hive in hives.active(book):
        found += jumps(book, hive) + old_queen(book, hive) + light(book, hive)
    return found
