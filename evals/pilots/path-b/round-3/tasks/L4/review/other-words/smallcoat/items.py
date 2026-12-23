"""Clothes: a piece comes in, hangs on the rail, and is taken.

States of a piece:

    free      it hangs on the rail, and any family can take it
    set aside it lies on the shelf for a wish. Only `shelf.py` sets this state
    taken     a family has it
    removed   the team has taken it off the rail (broken, lost, or to the charity shop)
"""

from . import events, families, kinds, ledger, rooms, sizes
from .errors import NotThere, Refused
from .store import new_number

FREE, SET_ASIDE, TAKEN, REMOVED = "free", "set aside", "taken", "removed"

WHY_REMOVED = ("broken", "lost", "too long on the rail", "recalled")


def get(data, item_id):
    for item in data["items"]:
        if item["id"] == item_id:
            return item
    raise NotThere("piece", item_id)


def bring(data, room, kind, size, season, condition, day, family_id=None):
    """A piece comes in. The family gets its buttons at once. Without a family it is a gift to the room."""
    kinds.check_kind(kind)
    if kind == "shoes":
        sizes.check_shoe(size)
    else:
        sizes.check(size)
    if family_id is not None:
        families.get(data, family_id)
    item = {
        "id": f"i{new_number(data, 'item')}",
        "room": rooms.check_room(room),
        "kind": kind,
        "size": size,
        "season": kinds.check_season(season),
        "condition": kinds.check_condition(condition),
        "worth": kinds.worth(kind, condition),
        "brought_by": family_id,
        "came": day.isoformat(),
        "state": FREE,
    }
    data["items"].append(item)
    if family_id is not None:
        ledger.add(data, family_id, item["worth"], "brought", day, item["id"])
    events.note(data, "item-came", day, item=item["id"], room=room, family=family_id)
    return item


def take(data, item_id, family_id, day):
    """A family takes a piece and pays for it."""
    item = get(data, item_id)
    families.get(data, family_id)
    if item["state"] != FREE:
        raise Refused("not-free", f"{item_id} is not on the rail any more.")
    ledger.pay(data, family_id, item["worth"], day, item_id)
    item["state"] = TAKEN
    item["taken_by"], item["taken_on"] = family_id, day.isoformat()
    events.note(data, "item-taken", day, item=item_id, room=item["room"], family=family_id)
    return item


def bring_back(data, item_id, day, within_days=14):
    """It did not fit. Within 14 days the family gets its buttons back, and the piece hangs on the rail again."""
    item = get(data, item_id)
    if item["state"] != TAKEN:
        raise Refused("not-taken", f"{item_id} is not with a family.")
    from datetime import date

    if (day - date.fromisoformat(item["taken_on"])).days > within_days:
        raise Refused("too-late", f"After {within_days} days a piece comes in as a new one.")
    family_id = item.pop("taken_by")
    item.pop("taken_on")
    ledger.add(data, family_id, item["worth"], "taken back", day, item_id)
    item["state"] = FREE
    events.note(data, "item-came", day, item=item_id, room=item["room"], family=family_id)
    return item


def remove(data, item_id, why, day):
    """The team takes a piece off the rail."""
    if why not in WHY_REMOVED:
        raise Refused("unknown-reason", f"The reason is one of: {', '.join(WHY_REMOVED)}.")
    item = get(data, item_id)
    if item["state"] == TAKEN:
        raise Refused("not-free", f"{item_id} is with a family.")
    item["state"], item["why"] = REMOVED, why
    events.note(data, "item-removed", day, item=item_id, room=item["room"], why=why)
    return item


def on_the_rail(data, room, kind=None, size=None, season=None):
    """What hangs there and is free, in the order in which somebody looks for it: kind, size, best condition first."""
    rooms.check_room(room)
    found = [
        item for item in data["items"]
        if item["room"] == room and item["state"] == FREE
        and kind in (None, item["kind"]) and size in (None, item["size"])
        and (season is None or item["season"] in (season, "all-year"))
    ]
    return sorted(found, key=lambda item: (item["kind"], item["size"], item["condition"], _number(item)))


def _number(item):
    return int(item["id"][1:])
