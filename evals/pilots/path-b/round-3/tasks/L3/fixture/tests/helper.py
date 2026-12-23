"""A small library in memory: six tools, four members, and a day that a test can move."""
import unittest

from toollib import dates, loans
from toollib.errors import Refused
from toollib.store import Store

TOOLS = {
    "T-1": ("Cordless drill", "drilling", "own", 14000),
    "T-2": ("Ladder, 3 m", "climbing", "own", 9000),
    "T-3": ("Hand saw", "sawing", "own", 2200),
    "T-4": ("Cement mixer", "building", "own", 29000),
    "T-8": ("Wood chipper", "large", "vale", 340000),
    "T-9": ("Turf cutter", "large", "vale", 150000),
}
MEMBERS = {
    "M-1": ("Aldo Coster", "aldo@home.example", "personal", "2028-12-31"),
    "M-2": ("Pim Jansma", "pim@home.example", "reduced", "2028-12-31"),
    "M-3": ("Primary school De Wilg", "wilg@groups.example", "group", "2028-12-31"),
    "M-4": ("Zita Terpstra", "zita@home.example", "personal", "2026-10-31"),
}


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.store = Store.new()
        for number, (name, category, owner, value) in TOOLS.items():
            self.store.tools[number] = {"name": name, "category": category, "owner": owner, "value_cents": value, "state": "ready"}
        for number, (name, email, kind, until) in MEMBERS.items():
            self.store.members[number] = {"name": name, "email": email, "kind": kind, "joined": "2020-01-01", "paid_until": until}
        self.addCleanup(dates.set_today, None)
        self.day("2026-11-03")

    def day(self, text):
        dates.set_today(text)

    def lend(self, member="M-1", tool="T-1", on=None):
        if on:
            self.day(on)
        return loans.borrow(self.store, member, tool)["loan"]

    def back(self, loan, on, **found):
        self.day(on)
        return loans.bring_back(self.store, loan, **found)

    def refused(self, code, call, *args, **kwargs):
        with self.assertRaises(Refused) as caught:
            call(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception.details
