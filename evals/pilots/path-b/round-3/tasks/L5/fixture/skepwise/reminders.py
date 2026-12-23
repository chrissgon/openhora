"""What is due today. Rules: docs/product/reminders.md."""
from skepwise import dates, hives, inspections, mites, treatments
from skepwise.settings import LIMITS

WINTER = (11, 12, 1, 2)


def inspection(book, hive):
    """An inspection is due so many days after the last one, or after the hive began. Nothing in winter."""
    today = dates.today()
    if today.month in WINTER:
        return None
    last = inspections.last(book, hive["id"])
    since = dates.parse(last["day"] if last else hive["since"])
    due = dates.plus(since, LIMITS["inspection_days"][str(today.month)])
    if today < due:
        return None
    return {"hive": hive["id"], "kind": "inspection", "due": due.isoformat(), "last": last["day"] if last else None}


def treatment_ends(book, hive):
    """The plates or strips have to come out on the last day of a treatment."""
    today = dates.today().isoformat()
    return [{"hive": hive["id"], "kind": "take_out", "due": r["last_day"], "product": r["product"]}
            for r in book.of_hive("treatments", hive["id"]) if r["last_day"] == today and r["first_day"] != today]


def honey_again(book, hive):
    """On the first day on which honey may be taken after a treatment."""
    today = dates.today()
    rows = [r for r in book.of_hive("treatments", hive["id"]) if treatments.honey_from(r) == today]
    if rows and not treatments.blocked_until(book, hive["id"]):
        return [{"hive": hive["id"], "kind": "honey_again", "due": today.isoformat(), "product": rows[-1]["product"]}]
    return []


def count_again(book, hive):
    """A week after a count that said watch."""
    rows = book.of_hive("mites", hive["id"])
    if not rows:
        return []
    latest = max(rows, key=lambda r: (r["last_day"], r["id"]))
    due = dates.plus(dates.parse(latest["last_day"]), 7)
    if mites.describe(latest)["advice"] == "watch" and dates.today() >= due:
        return [{"hive": hive["id"], "kind": "count_again", "due": due.isoformat()}]
    return []


def today(book):
    found = []
    for hive in hives.active(book):
        row = inspection(book, hive)
        found += ([row] if row else []) + treatment_ends(book, hive) + honey_again(book, hive) + count_again(book, hive)
    return found
