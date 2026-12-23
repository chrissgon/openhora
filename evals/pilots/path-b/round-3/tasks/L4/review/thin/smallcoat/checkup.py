"""Looks through the data file and says what does not fit together.

Paavo runs it on Sundays, and after every step from one version to the next. It repairs
nothing. Each finding is a sentence that begins with the number of the thing.
"""

from collections import Counter
from datetime import date

from . import events, items, kinds, ledger, rooms, sizes, wishes
from .errors import NotThere

#: Every state that a piece can have. Whoever adds one adds it here too.
STATES = (items.FREE, items.SET_ASIDE, items.TAKEN, items.REMOVED)


def look(data):
    """All findings, in the order of the lists in the file."""
    found = []
    for check in (_families, _items, _wishes, _ledger, _events, _numbers):
        found += check(data)
    return found


def _day(text):
    try:
        date.fromisoformat(text)
        return True
    except (TypeError, ValueError):
        return False


def _twice(entries, what):
    count = Counter(entry["id"] for entry in entries)
    return [f"{key}: this {what} is there {number} times." for key, number in count.items() if number > 1]


def _families(data):
    found = _twice(data["families"], "family")
    for family in data["families"]:
        key = family["id"]
        if family.get("room") not in rooms.ROOMS:
            found.append(f"{key}: has no room that we know.")
        numbers = [child["number"] for child in family["children"]]
        if len(numbers) != len(set(numbers)):
            found.append(f"{key}: two children have the same number.")
        for child in family["children"]:
            if child["size"] not in sizes.SIZES:
                found.append(f"{key}: child {child['number']} has the size {child['size']}, which does not exist.")
    return found


def _items(data):
    found = _twice(data["items"], "piece")
    known = {family["id"] for family in data["families"]}
    left = {event["family"] for event in data["events"] if event["kind"] == "family-left"}
    for item in data["items"]:
        key = item["id"]
        if item["state"] not in STATES:
            found.append(f"{key}: has the state '{item['state']}', which does not exist.")
        if item["kind"] not in kinds.WORTH:
            found.append(f"{key}: is a '{item['kind']}', which we do not take.")
        if (item["state"] == items.TAKEN) != ("taken_by" in item):
            found.append(f"{key}: it is not clear whether somebody has it.")
        for field in ("brought_by", "taken_by"):
            family = item.get(field)
            if family is not None and family not in known | left:
                found.append(f"{key}: names the family {family}, which never existed.")
        if not _day(item.get("came")):
            found.append(f"{key}: does not say when it came.")
    return found


def _wishes(data):
    """What the pieces say about the shelf and what the wishes say has to be the same."""
    found = _twice(data["wishes"], "wish")
    known = {family["id"] for family in data["families"]}
    lying = {item["id"] for item in data["items"] if item["state"] == items.SET_ASIDE}
    wanted = [wish.get("item") for wish in data["wishes"] if wish["state"] == wishes.SET_ASIDE]
    for wish in data["wishes"]:
        if wish["state"] not in wishes.STATES:
            found.append(f"{wish['id']}: has the state '{wish['state']}', which does not exist.")
        if wish["family"] not in known:
            found.append(f"{wish['id']}: its family {wish['family']} is not there.")
    found += [f"{key}: lies on the shelf for nobody." for key in sorted(lying - set(wanted))]
    found += [f"{key}: a wish waits for it to be fetched, and it is not on the shelf." for key in wanted if key not in lying]
    return found


def _ledger(data):
    found, balance = [], Counter()
    for line in data["ledger"]:
        balance[line["family"]] += line["buttons"]
        if line["reason"] not in ledger.REASONS:
            found.append(f"{line['family']}: a line of the ledger has the reason '{line['reason']}'.")
        if balance[line["family"]] < 0:
            found.append(f"{line['family']}: was below zero on {line['day']}.")
    return found


def _events(data):
    found, last = [], ""
    for event in data["events"]:
        if event["kind"] not in events.KINDS:
            found.append(f"event of {event['day']}: the kind '{event['kind']}' does not exist.")
        for key, value in event.items():
            if isinstance(value, str) and " " in value and key != "why":
                found.append(f"event of {event['day']}: '{key}' looks like a sentence. Only numbers and codes belong there.")
        last = max(last, event["day"])
    return found


def _numbers(data):
    """The next number has to be larger than every number that was ever given."""
    found = []
    for what, letter, entries in (("family", "F", data["families"]), ("item", "i", data["items"]), ("wish", "w", data["wishes"])):
        highest = max((int(entry["id"][len(letter):]) for entry in entries), default=0)
        if data["next"].get(what, 1) <= highest:
            found.append(f"next {what}: the number {data['next'].get(what, 1)} has been given already.")
    return found


def room_of(data, item_id):
    """For the paper list: in which room should this piece hang?"""
    try:
        return items.get(data, item_id)["room"]
    except NotThere:
        return None
