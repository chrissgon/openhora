"""What several tests need: an empty store, a clock at a chosen moment, a few members."""

import unittest

from hall import members, waivers
from hall.clock import Clock
from hall.storage import Store


def at(text):
    return Clock.from_text(text)


class HallCase(unittest.TestCase):
    """Starts each test with a store in memory and three members who have signed their waiver.

    The day is a Tuesday in the summer season, so a rental can begin on the same day.
    """

    NOW = "2026-07-14T17:00"

    def setUp(self):
        self.store = Store()
        self.now = at(self.NOW)
        self.guest = self.member("Nadja Holm", "1991-03-08", "guest")
        self.month = self.member("Ruben Pell", "1987-11-30", "month")
        self.annual = self.member("Tamsin Orr", "1979-06-02", "annual")

    def member(self, name, born, kind):
        number = members.add(self.store, self.now, name, born, kind)["id"]
        waivers.sign(self.store, self.now, number)
        return number

    def kinds(self, reference):
        """(kind, amount) of every ledger line for one booking."""
        return [(e["kind"], e["amount_cents"]) for e in self.store["ledger"] if e["reference"] == reference]
