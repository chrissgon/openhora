"""The data file: one JSON file for all three rooms.

See `docs/architecture/store.md`. In short: the file carries a version. A program reads
every older version, and brings it up to date when it reads it. It refuses a newer one.
"""

import json
import os
import tempfile
from pathlib import Path

from .errors import BrokenFile

VERSION = 4

#: The lists of an empty file.
LISTS = ("families", "items", "ledger", "events", "wishes")


def empty():
    return {"version": VERSION, **{name: [] for name in LISTS}, "next": {"family": 1, "item": 1, "wish": 1}}


def _from_1_to_2(data):
    """2024: the events were added. Nothing is known about the time before."""
    data["events"] = []
    return data


def _from_2_to_3(data):
    """2025: each family has a home room. Until then there was only Millgate."""
    for family in data["families"]:
        family.setdefault("room", "millgate")
    return data


def _from_3_to_4(data):
    """2026: wishes. Before that they hung on slips behind the desk, so there are none."""
    data["wishes"] = []
    data["next"]["wish"] = 1
    return data


#: version -> the step that leads to the next one
UPGRADES = {1: _from_1_to_2, 2: _from_2_to_3, 3: _from_3_to_4}


def upgrade(data):
    version = data.get("version")
    if not isinstance(version, int) or version < 1:
        raise BrokenFile("This is not a data file of Smallcoat.")
    if version > VERSION:
        raise BrokenFile("This data file was written by a newer program. Please update this one first.")
    while data["version"] < VERSION:
        step = data["version"]
        data = UPGRADES[step](data)
        data["version"] = step + 1
    return data


def load(path):
    """Read the file. A file that does not exist yet is an empty one."""
    path = Path(path)
    if not path.exists():
        return empty()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise BrokenFile(f"The data file cannot be read: {error}") from None
    if not isinstance(data, dict):
        raise BrokenFile("This is not a data file of Smallcoat.")
    return upgrade(data)


def save(path, data):
    """Write to a second file first, and then put it in the place of the old one. A power cut loses nothing."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".part")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=1, sort_keys=True)
        os.replace(name, path)
    except BaseException:
        if os.path.exists(name):
            os.remove(name)
        raise


def new_number(data, what):
    """The next number for a family, an item or a wish. A number is never given twice, not even after a deletion."""
    number = data["next"].get(what, 1)
    data["next"][what] = number + 1
    return number
