import unittest

from toollib import charges, late, members
from tests.helper import LibraryTest


class Fee(LibraryTest):
    def test_fifty_cents_a_day_from_the_first_day(self):
        self.assertEqual([late.fee(self.store.tools["T-1"], d) for d in (0, 1, 2, 3, 7)], [0, 50, 100, 150, 350])

    def test_ten_euros_at_most(self):
        self.assertEqual([late.fee(self.store.tools["T-1"], d) for d in (19, 20, 21, 59)], [950, 1000, 1000, 1000])
        self.assertEqual(late.days_until_maximum(), 20)

    def test_a_partner_asks_two_euros_without_a_maximum(self):
        self.assertEqual([late.fee(self.store.tools["T-8"], d) for d in (0, 1, 10, 40)], [0, 200, 2000, 8000])

    def test_the_fee_is_charged_when_the_tool_comes_back(self):
        loan = self.back(self.lend(), "2026-11-20")
        self.assertEqual((loan["days_late"], loan["late_fee_cents"]), (3, 150))
        self.assertEqual(charges.due(self.store, "M-1", "late"), 150)

    def test_the_fee_of_a_partner_has_its_own_kind(self):
        loan = self.back(self.lend(tool="T-8"), "2026-11-20")
        self.assertEqual([(c["kind"], c["cents"]) for c in loan["charges"]], [("partner", 600)])


class Stop(LibraryTest):
    def test_more_than_five_euros_stops_borrowing(self):
        self.back(self.lend(), "2026-11-27")
        self.assertTrue(members.describe(self.store, "M-1")["can_borrow"])
        self.back(self.lend(on="2026-12-01"), "2026-12-16")
        self.assertEqual(self.refused("fees_due", self.lend)["fees_due_cents"], 550)

    def test_paying_opens_the_door_again(self):
        self.back(self.lend(), "2026-12-07")
        self.assertEqual(charges.pay(self.store, "M-1", 500), 500)
        self.lend()

    def test_a_group_pays_too(self):
        self.back(self.lend("M-3"), "2026-12-07")
        self.refused("fees_due", self.lend, "M-3")


if __name__ == "__main__":
    unittest.main()
