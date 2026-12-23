"""Rail or shelf? Everything that puts a piece aside for a wish, keeps it, and passes it on.

`items.py` knows nothing about wishes. The desk and the paper list call the functions here.
There is one way to the next wish, `find_a_wish`, for a piece that comes in, one that nobody
fetched, one whose wish was withdrawn and one whose family has left.
"""

from datetime import date, timedelta

from . import events, families, items, rooms, wishes
from .errors import Refused

#: R-10: the last day is this opening day after the day on which the piece was set aside.
OPENING_DAYS = 3

#: R-08: whoever had something set aside in the last 14 days comes after the others.
DAYS_BEHIND = 14


def last_day(room, day):
    for _ in range(OPENING_DAYS):
        day = rooms.next_open_day(room, day)
    return day


def _lying(data):
    """(piece, wish) for everything on the shelves, what has to go first in front."""
    pairs = [(items.get(data, wish["item"]), wish) for wish in data["wishes"] if wish["state"] == wishes.SET_ASIDE]
    return sorted(pairs, key=lambda pair: (pair[1]["until"], int(pair[0]["id"][1:])))


def _wish_for(data, item_id):
    return next((wish for _, wish in _lying(data) if wish["item"] == item_id), None)


def find_a_wish(data, item, day, not_for=None):
    """Set the piece aside for the next wish, or hang it on the rail. Returns the wish, or None."""
    homes = {family["id"]: family["room"] for family in data["families"]}
    since = (day - timedelta(days=DAYS_BEHIND)).isoformat()
    lately = {wish["family"] for wish in data["wishes"] if (wish["last_set_aside"] or "") >= since}
    fitting = [
        wish for wish in data["wishes"]
        if wish["state"] == wishes.WAITING and wishes.suits(wish, item) and homes[wish["family"]] == item["room"]
        and wish["family"] not in (item["brought_by"], not_for) and item["id"] not in wish["not_fetched"]
    ]
    if not fitting:
        item["state"] = items.FREE
        return None
    first = sorted(fitting, key=lambda wish: (wish["family"] in lately, wish["waits_since"], int(wish["id"][1:])))[0]
    item["state"] = items.SET_ASIDE
    first.update(state=wishes.SET_ASIDE, item=item["id"], until=last_day(item["room"], day).isoformat(),
                 before=first["last_set_aside"], last_set_aside=day.isoformat())
    events.note(data, "item-put-aside", day, item=item["id"], room=item["room"], family=first["family"], wish=first["id"])
    return first


def _take_from(wish):
    """Nothing lies there for this wish any more."""
    for key in ("item", "until", "before"):
        wish.pop(key)


def tidy(data, day):
    """Pass on what nobody came for. Returns the pieces, and those of them that lie there for somebody else now."""
    late = [pair for pair in _lying(data) if pair[1]["until"] < day.isoformat()]
    for item, wish in late:
        _take_from(wish)
        wish["not_fetched"].append(item["id"])
        wish["waits_since"] = day.isoformat()
        wish["state"] = wishes.WAITING
        events.note(data, "item-nobody-came", day, item=item["id"], room=item["room"], family=wish["family"], wish=wish["id"])
        if len(wish["not_fetched"]) >= wishes.TIMES_NOT_FETCHED:
            wishes.end(data, wish, wishes.CLOSED, day)
    again = [item["id"] for item, _ in late if find_a_wish(data, item, day)]
    return [item["id"] for item, _ in late], again


def bring(data, room, kind, size, season, condition, day, family_id=None):
    tidy(data, day)
    item = items.bring(data, room, kind, size, season, condition, day, family_id)
    return item, find_a_wish(data, item, day)


def bring_back(data, item_id, day):
    tidy(data, day)
    family_id = items.get(data, item_id).get("taken_by")
    item = items.bring_back(data, item_id, day)
    return item, find_a_wish(data, item, day, not_for=family_id)


def take(data, item_id, family_id, day):
    tidy(data, day)
    wish = _wish_for(data, item_id)
    if wish is None:
        return items.take(data, item_id, family_id, day)
    families.get(data, family_id)
    if wish["family"] != family_id:
        raise Refused("set-aside", f"{item_id} lies on the shelf for another family.")
    items.get(data, item_id)["state"] = items.FREE
    item = items.take(data, item_id, family_id, day)
    _take_from(wish)
    wishes.end(data, wish, wishes.FULFILLED, day)
    return item


def remove(data, item_id, why, day):
    """If it lay on the shelf, the wish goes on as if nothing had happened (R-12)."""
    wish = _wish_for(data, item_id)
    item = items.remove(data, item_id, why, day)
    if wish is not None:
        wish.update(state=wishes.WAITING, last_set_aside=wish["before"])
        _take_from(wish)
    return item


def withdraw(data, wish_id, day):
    tidy(data, day)
    wish = wishes.get(data, wish_id)
    if wish["state"] not in wishes.STILL_OPEN:
        raise Refused("wish-is-done", f"{wish_id} is {wish['state']} already.")
    item = items.get(data, wish["item"]) if wish["state"] == wishes.SET_ASIDE else None
    if item is not None:
        _take_from(wish)
    wishes.end(data, wish, wishes.WITHDRAWN, day)
    if item is not None:
        find_a_wish(data, _given_up(data, item, day), day)
    return wish


def family_leaves(data, family_id, day):
    tidy(data, day)
    families.get(data, family_id)
    given_up = [item for item, wish in _lying(data) if wish["family"] == family_id]
    data["wishes"] = [wish for wish in data["wishes"] if wish["family"] != family_id]
    left = families.leave(data, family_id, day)
    for item in given_up:
        find_a_wish(data, _given_up(data, item, day), day)
    return left


def _given_up(data, item, day):
    events.note(data, "item-given-up", day, item=item["id"], room=item["room"])
    return item


def of_room(data, room, day):
    rooms.check_room(room)
    tidy(data, day)
    return [
        {"item": item["id"], "kind": item["kind"], "size": item["size"], "worth": item["worth"],
         "family": wish["family"], "until": wish["until"]}
        for item, wish in _lying(data) if item["room"] == room
    ]
