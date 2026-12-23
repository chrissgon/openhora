"""What has happened, one line for each change. Nothing is ever changed in this list.

An event names numbers: of the family, of the item, of the wish. It never holds a name, a mail address
or a word that somebody has typed (decision 0005). When a family leaves, its number stays
in the events, and nobody can tell any more who it was.
"""

#: Everything that can happen. A new kind of event is added here first.
KINDS = (
    "family-joined",
    "family-changed",
    "family-left",
    "item-came",
    "item-taken",
    "item-removed",
    "item-set-aside",
    "item-not-fetched",
    "item-passed-on",
    "wish-made",
    "wish-ended",
)


def note(data, kind, day, **numbers):
    """Add a line. Only numbers, days, rooms and codes are allowed as values."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind of event: {kind}")
    event = {"kind": kind, "day": day.isoformat(), **{key: value for key, value in numbers.items() if value is not None}}
    data["events"].append(event)
    return event


def of_item(data, item_id):
    return [event for event in data["events"] if event.get("item") == item_id]


def between(data, first, last):
    """Events from `first` to `last`, both included, in the order in which they were written."""
    return [event for event in data["events"] if first.isoformat() <= event["day"] <= last.isoformat()]
