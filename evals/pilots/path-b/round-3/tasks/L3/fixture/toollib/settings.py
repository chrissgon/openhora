"""The numbers of our rules. They stand in config/library.json and nowhere else in the code.

The council changes a number; somebody changes it in the file; the application, the messages, the signs and the interface
follow. A name that is missing in the file is a mistake and stops the program at once.
"""
import json
from pathlib import Path

FILE = Path(__file__).parent.parent / "config" / "library.json"


class Section:
    """settings.loans.days instead of settings["loans"]["days"], and a clear message for a name that is not there."""

    def __init__(self, name, values):
        self._name = name
        self._values = values

    def __getattr__(self, key):
        if key.startswith("_"):
            raise AttributeError(key)
        try:
            value = self._values[key]
        except KeyError:
            raise AttributeError(f"config/library.json has no {self._name}.{key}") from None
        return Section(f"{self._name}.{key}", value) if isinstance(value, dict) else value

    def names(self):
        return list(self._values)


def load(path=FILE):
    with open(path, encoding="utf-8") as f:
        return Section("library", json.load(f))


settings = load()
