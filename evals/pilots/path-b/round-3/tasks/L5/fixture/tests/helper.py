"""A small book in memory: two apiaries, three hives, and a day that a test can move."""
import unittest

from skepwise import dates, hives
from skepwise.book import Book
from skepwise.errors import Refused


class BookTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(dates.set_today, None)
        self.day("2026-10-20")
        self.book = Book.new("Oda Lund")
        self.orchard = hives.add_apiary(self.book, "Orchard", "Dunmarrow")["id"]
        self.heath = hives.add_apiary(self.book, "Heath", "Garrach Heath")["id"]
        self.red, self.blue, self.green = (hives.add(self.book, name, self.orchard, "2025-04-01")["hive"] for name in ("Red", "Blue", "Green"))

    def day(self, text):
        dates.set_today(text)

    def refused(self, code, call, *args, **kwargs):
        with self.assertRaises(Refused) as caught:
            call(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception.details
