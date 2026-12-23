"""The state of the library: one JSON file, read at the start of a command and written at its end.

The file is written beside the old one and then takes its place, so a power cut leaves either the old state or the new one.
A command that is refused writes nothing.

    tools         {id: {name, category, owner, value_cents, state}}
    members       {id: {name, email, kind, joined, paid_until}}
    loans         {id: {member, tool, borrowed, due, renewed, returned, days_late, pause_days?, paused_until?}}
                  the last two only when the return began a pause; loans from before March 2027 never have them
    charges       [{member, loan, kind, cents, day, note}]       kind: partner, cleaning, part, lost, bench; late until February 2027
    payments      [{member, cents, day, towards}]                towards: late, damage
    reservations  [{member, tool, day}]
    bench         {number: {member, day, start, hours}}
"""
import json
import os
from pathlib import Path

from toollib.errors import refuse

EMPTY = {"version": 3, "tools": {}, "members": {}, "loans": {}, "charges": [], "payments": [], "reservations": [], "bench": {}}


class Store:
    def __init__(self, path, data):
        self.path = Path(path) if path else None
        self.data = data

    @classmethod
    def new(cls, path=None):
        return cls(path, json.loads(json.dumps(EMPTY)))

    @classmethod
    def open(cls, path):
        if not Path(path).exists():
            refuse("no_library", f"no library at {path}; run init first")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for name, empty in EMPTY.items():
            data.setdefault(name, json.loads(json.dumps(empty)))
        return cls(path, data)

    def save(self):
        if self.path is None:
            return
        beside = self.path.with_suffix(".new")
        with open(beside, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(beside, self.path)

    def __getattr__(self, name):
        if name in EMPTY:
            return self.data[name]
        raise AttributeError(name)

    def next_loan(self):
        return f"L-{len(self.loans) + 1:04d}"
