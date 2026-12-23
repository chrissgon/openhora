"""Families and their children.

A family has a number, F001 and so on. The number stands on its card and on labels.
A child has a first name, a year and month of birth and a size, and is numbered within
the family: 1, 2, 3.
"""

from datetime import date

from . import events, ledger, rooms, sizes
from .errors import NotThere, Refused
from .store import new_number

MAX_CHILDREN = 12


def get(data, family_id):
    for family in data["families"]:
        if family["id"] == family_id:
            return family
    raise NotThere("family", family_id)


def child_of(family, number):
    for child in family["children"]:
        if child["number"] == number:
            return child
    raise NotThere("child", f"{number} in family {family['id']}")


def join(data, name, room, day, mail=None):
    """A new family. The mail address is optional: some have none, some do not want to say."""
    if not name.strip():
        raise Refused("no-name", "A family needs a name.")
    if mail is not None and "@" not in mail:
        raise Refused("bad-mail", "This is not a mail address.")
    family = {
        "id": f"F{new_number(data, 'family'):03d}",
        "name": name.strip(),
        "room": rooms.check_room(room),
        "mail": mail,
        "joined": day.isoformat(),
        "children": [],
    }
    data["families"].append(family)
    ledger.add(data, family["id"], ledger.WELCOME, "welcome", day)
    events.note(data, "family-joined", day, family=family["id"], room=room)
    return family


def add_child(data, family_id, first_name, born, size, day):
    """`born` is 'YYYY-MM'. We do not ask for the day."""
    family = get(data, family_id)
    if len(family["children"]) >= MAX_CHILDREN:
        raise Refused("too-many-children", "Please ring Paavo. We did not think of this.")
    _check_born(born, day)
    number = max((child["number"] for child in family["children"]), default=0) + 1
    child = {"number": number, "first_name": first_name.strip(), "born": born, "size": sizes.check(size)}
    family["children"].append(child)
    events.note(data, "family-changed", day, family=family_id, child=number)
    return child


def set_size(data, family_id, number, size, day):
    child = child_of(get(data, family_id), number)
    child["size"] = sizes.check(size)
    events.note(data, "family-changed", day, family=family_id, child=number)
    return child


def months_old(child, day):
    year, month = map(int, child["born"].split("-"))
    return (day.year - year) * 12 + day.month - month


def leave(data, family_id, day):
    """Delete a family: its name, its address, its children. The lines of the ledger and the events keep the number."""
    family = get(data, family_id)
    data["families"].remove(family)
    events.note(data, "family-left", day, family=family_id, room=family["room"])
    return family_id


def _check_born(born, day):
    try:
        year, month = map(int, born.split("-"))
        first = date(year, month, 1)
    except ValueError:
        raise Refused("bad-month", "Please enter year and month of birth like this: 2021-04.") from None
    if first > day:
        raise Refused("bad-month", "This month is in the future.")
