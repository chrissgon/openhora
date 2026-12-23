"""The numbers of the office, from the files in config/. They are read once for each run of the program."""

import json
import os
from functools import lru_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(ROOT, "config")


@lru_cache(maxsize=None)
def load(name):
    with open(os.path.join(FOLDER, name + ".json"), encoding="utf-8") as f:
        return json.load(f)


def rules():
    """config/rules.json: limits in hours and days, shares in per cent."""
    return load("rules")


def fares():
    return load("fares")


def timetable():
    return load("timetable")


def partners():
    """config/partners.json: what was agreed in signed contracts. Only a new signature changes it (decision 0011)."""
    return load("partners")


def partner(code):
    return partners().get(code)
