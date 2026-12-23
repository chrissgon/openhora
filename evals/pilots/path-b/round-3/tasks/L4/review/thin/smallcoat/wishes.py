"""What a family wishes for: one entry for one piece for one child.

Here stand the entries, their states and the rules for leaving one. What happens with the
pieces stands in `shelf.py`. The rules in words: `docs/product/wishes.md`.
"""

from . import events, families, kinds, sizes
from .errors import NotThere, Refused
from .store import new_number

WAITING = "open"
SET_ASIDE = "set aside"
FULFILLED = "fulfilled"
WITHDRAWN = "withdrawn"
CLOSED = "closed"
STATES = (WAITING, SET_ASIDE, FULFILLED, WITHDRAWN, CLOSED)

#: Both of these count as open (R-03).
STILL_OPEN = (WAITING, SET_ASIDE)
OPEN_FOR_EACH_CHILD = 5

#: The present size, and so many after it (R-04, decision 0009).
SIZES_AFTER = 2

#: Not fetched so many times, and the wish is closed (R-11).
TIMES_NOT_FETCHED = 2

#: R-28, decision 0008.
NEVER = ("shoes", "costume")


def get(data, wish_id):
    found = [wish for wish in data["wishes"] if wish["id"] == wish_id]
    if not found:
        raise NotThere("wish", wish_id)
    return found[0]


def of(data, family_id):
    """All wishes of a family, the ones that are done as well."""
    families.get(data, family_id)
    return [wish for wish in data["wishes"] if wish["family"] == family_id]


def leave_one(data, family_id, child_number, kind, size, season, condition, day):
    child = families.child_of(families.get(data, family_id), child_number)
    if kinds.check_kind(kind) in NEVER:
        raise Refused(
            "not-for-wishes",
            "Shoes have to be tried on in the room, and costumes hang out for everybody on the same morning. "
            "Both are on the rail, please have a look there.",
        )
    if season is not None:
        kinds.check_season(season)
    if condition is not None:
        kinds.check_condition(condition)
    if sizes.steps_between(child["size"], size) not in range(SIZES_AFTER + 1):
        raise Refused("size-too-far", f"The child wears {child['size']}. That size or one of the next two is possible.")
    count = sum(wish["child"] == child_number and wish["state"] in STILL_OPEN for wish in of(data, family_id))
    if count >= OPEN_FOR_EACH_CHILD:
        raise Refused("too-many-wishes", f"This child has {count} open wishes, and that is the most. One can be withdrawn.")
    wish = {
        "id": f"w{new_number(data, 'wish')}", "family": family_id, "child": child_number, "kind": kind, "size": size,
        "season": season, "condition": condition, "state": WAITING, "waits_since": day.isoformat(),
        "not_fetched": [], "last_set_aside": None,
    }
    data["wishes"].append(wish)
    events.note(data, "wish-left", day, wish=wish["id"], family=family_id)
    return wish


def end(data, wish, state, day):
    wish["state"] = state
    events.note(data, "wish-done", day, wish=wish["id"], family=wish["family"], how=state.replace(" ", "-"))


def suits(wish, item):
    """Kind, size, season and condition. The room and the family are looked at in `shelf.py`."""
    return (
        (wish["kind"], wish["size"]) == (item["kind"], item["size"])
        and (wish["season"] is None or item["season"] == "all-year" or wish["season"] == item["season"])
        and (wish["condition"] is None or kinds.at_least(item["condition"], wish["condition"]))
    )
