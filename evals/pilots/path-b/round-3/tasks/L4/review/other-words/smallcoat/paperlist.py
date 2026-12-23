"""Typing in the paper list after the page has not worked.

The list is a text with one line for each thing, in the form in which people write it:

    10:35  F012 brought trousers 104 B winter
    10:50  F007 took i345
    11:05  gift jumper 98 A

Each line is done as if somebody had typed it in at the desk, in the order of the times.
What does not work is not forced. It comes back with its reason, for the book.
"""

import re

from . import kinds, shelf
from .errors import Refused

TIME = r"(?P<time>\d{1,2}[:.]\d{2})"
FAMILY = r"(?P<family>F\d{3,})"
PIECE = r"(?P<kind>[a-z]+)\s+(?P<size>\d+)\s+(?P<condition>[ABC])(?:\s+(?P<season>winter|summer|all-year))?"

BROUGHT = re.compile(rf"^{TIME}\s+{FAMILY}\s+brought\s+{PIECE}$")
GIFT = re.compile(rf"^{TIME}\s+gift\s+{PIECE}$")
TOOK = re.compile(rf"^{TIME}\s+{FAMILY}\s+took\s+(?P<item>i\d+)$")


def _minutes(text):
    hours, minutes = re.split(r"[:.]", text)
    return int(hours) * 60 + int(minutes)


def read(text):
    """Lines in the order of their times. Lines that nobody can read come first, with what='?'."""
    lines, puzzles = [], []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = " ".join(raw.split())
        if not line or line.startswith("#"):
            continue
        for what, pattern in (("brought", BROUGHT), ("gift", GIFT), ("took", TOOK)):
            found = pattern.match(line)
            if found:
                lines.append({"line": number, "what": what, **found.groupdict()})
                break
        else:
            puzzles.append({"line": number, "what": "?", "text": line})
    # sorted() keeps the order of lines with the same time.
    return puzzles + sorted(lines, key=lambda entry: _minutes(entry["time"]))


def enter(data, room, text, day):
    """Do what the list says. Returns what was done and what was not, each with its line."""
    done, not_done = [], []
    for entry in read(text):
        try:
            if entry["what"] == "?":
                raise Refused("cannot-read", "Nobody can read this line.")
            if entry["what"] == "took":
                item = shelf.take(data, entry["item"], entry["family"], day)
            else:
                item, _ = shelf.bring(
                    data, room, entry["kind"], int(entry["size"]), entry["season"] or "all-year",
                    entry["condition"], day, entry.get("family"),
                )
            done.append({"line": entry["line"], "item": item["id"]})
        except Refused as problem:
            not_done.append({"line": entry["line"], "error": problem.code, "message": problem.message})
    return done, sorted(not_done, key=lambda entry: entry["line"])


def blank(room_name, lines=30):
    """An empty list to print."""
    head = f"Paper list, {room_name}    Day: ______________    Page: ____"
    example = "10:35  F012 brought trousers 104 B winter"
    rule = "_" * 72
    kinds_line = "Kinds: " + ", ".join(sorted(kinds.WORTH))
    return "\n".join([head, "", f"Like this: {example}", kinds_line, ""] + [f"{n:>2}  {rule}" for n in range(1, lines + 1)]) + "\n"
