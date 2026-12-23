"""Wishes: a family says what a child needs, and the program sets it aside when it comes in.

The rules stand in `docs/product/wishes.md`, with the numbers of the requirements. The states
and the way of a piece stand in `docs/architecture/wishes.md`.

There is **one** function that looks for the next wish for a piece: `place`. It is called when a
piece comes in, when it was not fetched, when a wish is withdrawn and when a family leaves.
"""

from datetime import date

from . import events, families, kinds, rooms, sizes
from .errors import NotThere, Refused
from .store import new_number

#: Open wishes for each child (R-03). One for which something lies on the shelf counts too.
MOST_OPEN = 5

#: How many sizes larger than the present one a wish may be (R-04, decision 0009).
SIZES_AHEAD = 2

#: A piece is kept until the end of this opening day after the day on which it was set aside (R-10).
OPEN_DAYS_KEPT = 3

#: Whoever had something set aside within so many days comes after the others (R-08).
BEHIND_DAYS = 14

#: After so many times a wish for which nobody came is closed (R-11).
MOST_LAPSES = 2

#: Kinds that nobody can wish for (R-28, decision 0008), and what we say about it.
NOT_FOR_WISHES = {
    "shoes": "Shoes have to be tried on, so we set none aside. Please look at the shelf with the child.",
    "costume": "Costumes hang out for everybody at the same time, so we set none aside.",
}

WISH_SEASONS = ("winter", "summer")

OPEN, ON_SHELF, FULFILLED, WITHDRAWN, CLOSED = "open", "set aside", "fulfilled", "withdrawn", "closed"

#: States of a piece that this module sets. `items.py` has the others.
FREE, SET_ASIDE = "free", "set aside"


def get(data, wish_id):
    for wish in data["wishes"]:
        if wish["id"] == wish_id:
            return wish
    raise NotThere("wish", wish_id)


def of_family(data, family_id):
    families.get(data, family_id)
    return [wish for wish in data["wishes"] if wish["family"] == family_id]


def add(data, family_id, child_number, kind, size, day, season=None, condition=None):
    """A family leaves a wish. It looks only at what comes in from now on."""
    child = families.child_of(families.get(data, family_id), child_number)
    kinds.check_kind(kind)
    if kind in NOT_FOR_WISHES:
        raise Refused("not-for-wishes", NOT_FOR_WISHES[kind])
    if season is not None and season not in WISH_SEASONS:
        raise Refused("unknown-season", "A wish is for winter, for summer, or leaves it open.")
    if condition is not None:
        kinds.check_condition(condition)
    if not 0 <= sizes.steps_between(child["size"], size) <= SIZES_AHEAD:
        raise Refused(
            "size-too-far",
            f"The child has size {child['size']}. A wish can be for this size or one of the next {SIZES_AHEAD}. "
            "If the child has grown, change its size first.",
        )
    waiting = [w for w in of_family(data, family_id) if w["child"] == child_number and w["state"] in (OPEN, ON_SHELF)]
    if len(waiting) >= MOST_OPEN:
        raise Refused("too-many-wishes", f"There are {MOST_OPEN} open wishes for this child. Withdraw one of them first.")
    wish = {
        "id": f"w{new_number(data, 'wish')}",
        "family": family_id,
        "child": child_number,
        "kind": kind,
        "size": size,
        "season": season,
        "condition": condition,
        "made": day.isoformat(),
        "since": day.isoformat(),
        "state": OPEN,
        "lapses": 0,
        "set_aside_on": [],
    }
    data["wishes"].append(wish)
    events.note(data, "wish-made", day, wish=wish["id"], family=family_id)
    return wish


def fits(data, wish, item):
    """Does this piece suit this wish? The order of the families is not decided here."""
    return (
        wish["state"] == OPEN
        and families.get(data, wish["family"])["room"] == item["room"]
        and wish["kind"] == item["kind"]
        and wish["size"] == item["size"]
        and (wish["season"] is None or item["season"] in (wish["season"], "all-year"))
        and (wish["condition"] is None or kinds.at_least(item["condition"], wish["condition"]))
        and wish["family"] != item["brought_by"]
        and wish["id"] not in item.get("not_for", ())
    )


def last_day(room, day):
    """The third opening day after `day`. Closed days do not count, and the day itself does not either."""
    for _ in range(OPEN_DAYS_KEPT):
        day = rooms.next_open_day(room, day)
    return day


def _had_something(data, family_id, day):
    return any(
        (day - date.fromisoformat(text)).days <= BEHIND_DAYS
        for wish in data["wishes"] if wish["family"] == family_id
        for text in wish["set_aside_on"]
    )


def place(data, item, day, not_family=None):
    """Find the next wish for a piece and set it aside, or let it hang on the rail. Returns the wish or None."""
    found = [w for w in data["wishes"] if w["family"] != not_family and fits(data, w, item)]
    item.pop("wish", None)
    item.pop("until", None)
    if not found:
        item["state"] = FREE
        return None
    wish = min(found, key=lambda w: (_had_something(data, w["family"], day), w["since"], _number(w)))
    item["state"], item["wish"] = SET_ASIDE, wish["id"]
    item["until"] = last_day(item["room"], day).isoformat()
    wish["state"], wish["item"] = ON_SHELF, item["id"]
    wish["set_aside_on"].append(day.isoformat())
    events.note(data, "item-set-aside", day, item=item["id"], room=item["room"], family=wish["family"], wish=wish["id"])
    return wish


def tidy(data, day):
    """Pass on every piece whose last day is over. Returns (not fetched, of these set aside again)."""
    late = [item for item in data["items"] if item["state"] == SET_ASIDE and item["until"] < day.isoformat()]
    late.sort(key=lambda item: (item["until"], int(item["id"][1:])))
    for item in late:
        wish = get(data, item["wish"])
        wish.pop("item")
        wish["lapses"] += 1
        wish["since"] = day.isoformat()
        wish["state"] = CLOSED if wish["lapses"] >= MOST_LAPSES else OPEN
        item.setdefault("not_for", []).append(wish["id"])
        events.note(data, "item-not-fetched", day, item=item["id"], room=item["room"], family=wish["family"], wish=wish["id"])
        if wish["state"] == CLOSED:
            events.note(data, "wish-ended", day, wish=wish["id"], family=wish["family"], why=CLOSED)
    again = [item["id"] for item in late if place(data, item, day) is not None]
    return [item["id"] for item in late], again


def withdraw(data, wish_id, day):
    """The family does not want it any more. What lies on the shelf for it goes to the next one."""
    wish = get(data, wish_id)
    if wish["state"] not in (OPEN, ON_SHELF):
        raise Refused("wish-is-done", f"{wish_id} is already {wish['state']}.")
    item_id, wish["state"] = wish.pop("item", None), WITHDRAWN
    events.note(data, "wish-ended", day, wish=wish_id, family=wish["family"], why=WITHDRAWN)
    if item_id is not None:
        _pass_on(data, item_id, day)
    return wish


def _pass_on(data, item_id, day):
    item = next(entry for entry in data["items"] if entry["id"] == item_id)
    events.note(data, "item-passed-on", day, item=item_id, room=item["room"])
    place(data, item, day)


def fetched(data, item, day):
    """The family has taken what lay there for it."""
    wish = get(data, item.pop("wish"))
    item.pop("until")
    wish.pop("item")
    wish["state"] = FULFILLED
    events.note(data, "wish-ended", day, wish=wish["id"], family=wish["family"], why=FULFILLED)


def spoilt(data, item):
    """The piece on the shelf is broken. The wish keeps its place, as if nothing had happened (R-12)."""
    wish = get(data, item.pop("wish"))
    item.pop("until")
    wish.pop("item")
    wish["state"] = OPEN
    wish["set_aside_on"].pop()


def shelf(data, room):
    """What lies on the shelf of a room. What has to go first stands first. Numbers of families only (0005)."""
    rooms.check_room(room)
    lying = [item for item in data["items"] if item["state"] == SET_ASIDE and item["room"] == room]
    lying.sort(key=lambda item: (item["until"], int(item["id"][1:])))
    return [
        {**{key: item[key] for key in ("kind", "size", "worth", "until")}, "item": item["id"],
         "family": get(data, item["wish"])["family"]}
        for item in lying
    ]


def leave(data, family_id, day):
    """A family leaves: its wishes go with it at once, and what lies there for it goes to the next one (R-29)."""
    gone = of_family(data, family_id)
    data["wishes"] = [wish for wish in data["wishes"] if wish["family"] != family_id]
    families.leave(data, family_id, day)
    for wish in gone:
        if wish["state"] == ON_SHELF:
            _pass_on(data, wish["item"], day)
    return family_id


def _number(wish):
    return int(wish["id"][1:])
