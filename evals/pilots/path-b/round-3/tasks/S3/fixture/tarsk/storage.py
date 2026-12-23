"""One JSON file holds what the office knows. It is written completely or not at all."""

import json
import os
import tempfile

EMPTY = {"next": 1, "bookings": {}, "standby": [], "sent": [], "stopped_sailings": {}, "goods": []}


class Store:
    def __init__(self, path):
        self.path = path
        self.data = json.loads(json.dumps(EMPTY))
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.data.update(json.load(f))

    def reference(self):
        """The next booking number: TL and five digits. Never used twice, also not after a cancellation."""
        number = self.data["next"]
        self.data["next"] = number + 1
        return f"TL{number:05d}"

    def bookings(self):
        return self.data["bookings"]

    def save(self):
        if not self.path:
            return
        folder = os.path.dirname(os.path.abspath(self.path))
        handle, name = tempfile.mkstemp(dir=folder, suffix=".part")
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1, sort_keys=True, ensure_ascii=False)
        os.replace(name, self.path)
