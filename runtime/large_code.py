#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The model chosen for large code work (package SONNET-1). Pure: it calls no model, asks for no key and opens no store.

The proof of a skill is measured on small cases, so it says nothing of a large job. The record RECORD holds what the
maintainer chose for that size: a choice, never a proof, and nothing here releases a run or a review. Nothing calls this
module yet.

  load(path=None)                      the choices of the record, in its order, checked; RecordError for a file that cannot
                                       be read or has any other form
  pick(word, chosen, listed, key_found)  the id of the first choice this machine can run, or None

The order of the file is the order of preference. Standard library only. Runs on Python 3.9:
python3 runtime/large_code.py --help
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys

RECORD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "large_code.json")
AUTO = "auto"
KEYS = {"model", "adapter", "by", "date", "why"}
WHO = "maintainer"            # the one who may choose; a closed word, never a name
WHY_MAX = 200
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
BAD_RECORD = "the record of the models chosen for large code work cannot be read"


class RecordError(Exception):
    """The record cannot be read or has another form. The message never quotes the file."""


def _once(pairs: list) -> dict:
    """An object that names a key twice is refused: the last one would win in silence."""
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("a key twice")
    return dict(pairs)


def _entry_ok(entry) -> bool:
    if not isinstance(entry, dict) or set(entry) != KEYS or not all(isinstance(v, str) and v.strip() for v in entry.values()):
        return False
    if entry["by"] != WHO or not DATE.fullmatch(entry["date"]) or len(entry["why"]) > WHY_MAX or not entry["why"].isprintable():
        return False
    try:
        datetime.date.fromisoformat(entry["date"])
    except ValueError:
        return False
    return True


def load(path=None) -> list:
    """[{"model", "adapter", "by", "date", "why"}] of the record, in the order of the file; [] when nothing is chosen."""
    try:
        with open(path or RECORD, encoding="utf-8") as f:
            record = json.load(f, object_pairs_hook=_once)
    except (OSError, ValueError, RecursionError):
        raise RecordError(BAD_RECORD) from None
    if not isinstance(record, dict) or set(record) != {"version", "chosen"} or type(record["version"]) is not int \
            or record["version"] != 1 or not isinstance(record["chosen"], list) \
            or not all(_entry_ok(entry) for entry in record["chosen"]) \
            or len({entry["model"] for entry in record["chosen"]}) != len(record["chosen"]):
        raise RecordError(BAD_RECORD)
    return record["chosen"]


def pick(word, chosen: list, listed: dict, key_found) -> str | None:
    """The model of a large job, or None when the choice is not this module's to make.

    word is what the person chose (a model, "auto" or nothing): a model they named stays theirs, so None. listed is
    {model id: adapter} of the gate file: a choice it does not list, or lists with another adapter, is not the pair that
    was chosen and is passed over. key_found(model id) says whether its key is there; it is asked only until one is."""
    if word not in (None, "", AUTO):
        return None
    for entry in chosen:
        if listed.get(entry["model"]) == entry["adapter"] and key_found(entry["model"]):
            return entry["model"]
    return None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
