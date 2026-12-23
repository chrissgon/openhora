"""The sums for the yearly meeting: one table for each room and one for all.

No families in it. Small numbers are written as "fewer than 5" (see `reports.shown`).
"""

from collections import Counter

from . import kinds, reports, rooms


def figures(data, year, room=None):
    """Everything that happened in a year, for one room or for all of them."""
    lines = [
        event for event in data["events"]
        if event["day"].startswith(f"{year:04d}-") and room in (None, event.get("room"))
    ]
    count = Counter(event["kind"] for event in lines)
    pieces = {item["id"]: item for item in data["items"]}
    taken = Counter(
        pieces[event["item"]]["kind"] for event in lines
        if event["kind"] == "item-taken" and event["item"] in pieces
    )
    why = Counter(event.get("why") for event in lines if event["kind"] == "item-removed")
    return {
        "came": count["item-came"],
        "taken": count["item-taken"],
        "removed": dict(sorted(why.items())),
        "families_joined": count["family-joined"],
        "families_left": count["family-left"],
        "taken_by_kind": dict(sorted(taken.items())),
    }


def share_taken(numbers):
    """Out of 100 pieces that came, how many were taken? None if nothing came."""
    if numbers["came"] == 0:
        return None
    return round(100 * numbers["taken"] / numbers["came"])


def table(data, year):
    """A table in Markdown, one column for each room."""
    columns = {key: figures(data, year, key) for key in rooms.ROOMS}
    names = [rooms.ROOMS[key]["name"] for key in columns]
    lines = [f"| {year} | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]

    def row(title, value):
        lines.append(f"| {title} | " + " | ".join(value(numbers) for numbers in columns.values()) + " |")

    row("Families joined", lambda n: reports.shown(n["families_joined"]))
    row("Families left", lambda n: reports.shown(n["families_left"]))
    row("Pieces that came", lambda n: reports.shown(n["came"]))
    row("Pieces that were taken", lambda n: reports.shown(n["taken"]))
    row("Taken out of 100", lambda n: "" if share_taken(n) is None else str(share_taken(n)))
    for kind in kinds.WORTH:
        row(f"... {kind}", lambda n, kind=kind: reports.shown(n["taken_by_kind"].get(kind, 0)))
    return "\n".join(lines) + "\n"
