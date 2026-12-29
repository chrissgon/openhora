import unittest

from report import total


class TotalTests(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(total([1000, 250]), 1250)

    def test_nothing(self):
        self.assertEqual(total([]), 0)
