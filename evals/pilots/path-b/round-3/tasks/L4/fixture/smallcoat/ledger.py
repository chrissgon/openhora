"""Buttons: who got how many, for what. The balance is the sum of the lines and stands nowhere else."""

from .errors import Refused

#: Every family begins with this many, so that the first visit is not an embarrassment.
WELCOME = 5

#: Buttons that nobody uses for this long are not taken away. People have pauses between children.
REASONS = ("welcome", "brought", "took", "taken back", "gift to the room")


def add(data, family_id, buttons, reason, day, item=None):
    if reason not in REASONS:
        raise ValueError(f"unknown reason: {reason}")
    line = {"family": family_id, "buttons": buttons, "reason": reason, "day": day.isoformat()}
    if item is not None:
        line["item"] = item
    data["ledger"].append(line)
    return line


def balance(data, family_id):
    return sum(line["buttons"] for line in data["ledger"] if line["family"] == family_id)


def pay(data, family_id, buttons, day, item=None):
    """Take buttons from a family. The balance never goes below zero."""
    have = balance(data, family_id)
    if have < buttons:
        raise Refused(
            "not-enough-buttons",
            f"This costs {buttons} buttons, and {family_id} has {have}. "
            "Something that the family brings today counts at once.",
        )
    return add(data, family_id, -buttons, "took", day, item)


def lines_of(data, family_id):
    return [line for line in data["ledger"] if line["family"] == family_id]
