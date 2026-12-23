import unittest

from toollib import loans, reservations
from tests.helper import LibraryTest


class Waiting(LibraryTest):
    def test_the_first_who_waits_gets_it(self):
        loan = self.lend()
        self.assertEqual(reservations.reserve(self.store, "M-2", "T-1")["place"], 1)
        self.assertEqual(reservations.reserve(self.store, "M-3", "T-1")["place"], 2)
        self.back(loan, "2026-11-10")
        self.refused("tool_is_reserved", self.lend, "M-3", "T-1")
        self.lend("M-2", "T-1")
        self.assertEqual(reservations.place(self.store, "M-3", "T-1"), 1)

    def test_a_tool_is_kept_for_three_days(self):
        loan = self.lend()
        reservations.reserve(self.store, "M-2", "T-1")
        self.back(loan, "2026-11-10")
        self.day("2026-11-13")
        self.refused("tool_is_reserved", self.lend, "M-3", "T-1")
        self.day("2026-11-14")
        self.lend("M-3", "T-1")

    def test_no_renewal_when_somebody_waits(self):
        loan = self.lend()
        reservations.reserve(self.store, "M-2", "T-1")
        self.refused("tool_is_reserved", loans.renew, self.store, loan)
        reservations.cancel(self.store, "M-2", "T-1")
        loans.renew(self.store, loan)

    def test_what_makes_no_sense(self):
        self.refused("tool_is_here", reservations.reserve, self.store, "M-2", "T-1")
        self.lend()
        reservations.reserve(self.store, "M-2", "T-1")
        self.refused("reserved_before", reservations.reserve, self.store, "M-2", "T-1")
        self.refused("not_reserved", reservations.cancel, self.store, "M-3", "T-1")


if __name__ == "__main__":
    unittest.main()
