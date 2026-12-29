import unittest

from quote import quote


class QuoteTests(unittest.TestCase):
    def test_north(self):
        self.assertEqual(quote("north", 2), 520)

    def test_isles(self):
        self.assertEqual(quote("isles", 1), 944)
