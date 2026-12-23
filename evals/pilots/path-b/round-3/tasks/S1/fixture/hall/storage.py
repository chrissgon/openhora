"""The store: one JSON file with everything that changes.

The desk has one tablet, so one file is enough. A write goes to a second file first and then takes the place of
the old one, so a power cut leaves either the old state or the new one. An action that raises an error writes
nothing at all: the command line saves only after the action has ended well.

Records written by an older version stay as they are. There is no step that rewrites the store when a new version
arrives (see docs/operations/releasing.md), so code that reads a field added later has to cope with its absence.
"""

import json
import os

EMPTY = {
    "members": {},
    "rentals": {},
    "course_bookings": {},
    "waiting": [],
    "waivers": {},
    "vouchers": {},
    "ledger": [],
    "counters": {},
}


class Store:
    """The records in memory, and where they come from."""

    def __init__(self, path=None):
        self.path = path
        self.data = json.loads(json.dumps(EMPTY))
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                loaded = json.load(f)
            for name, value in loaded.items():
                self.data[name] = value

    def __getitem__(self, table):
        return self.data[table]

    def next_id(self, prefix):
        """M0001, R0001 and so on. Numbers are never used twice, not even after a cancellation."""
        counters = self.data["counters"]
        counters[prefix] = counters.get(prefix, 0) + 1
        return f"{prefix}{counters[prefix]:04d}"

    def save(self):
        if not self.path:
            return
        folder = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(folder, exist_ok=True)
        fresh = self.path + ".new"
        with open(fresh, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
        os.replace(fresh, self.path)
