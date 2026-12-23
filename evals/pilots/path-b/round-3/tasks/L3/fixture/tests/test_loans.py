import unittest

from toollib import loans, members, tools
from tests.helper import LibraryTest


class Borrowing(LibraryTest):
    def test_two_weeks(self):
        loan = loans.describe(self.store, self.lend())
        self.assertEqual((loan["borrowed_on"], loan["due_on"], loan["returned_on"]), ("2026-11-03", "2026-11-17", None))
        self.assertFalse(tools.available(self.store, "T-1"))

    def test_three_tools_for_a_person_ten_for_a_group(self):
        for tool in ("T-1", "T-2", "T-3"):
            self.lend(tool=tool)
        self.assertEqual(self.refused("too_many_tools", self.lend, "M-1", "T-4"), {"member": "M-1", "allowed": 3})
        for tool in ("T-4", "T-8", "T-9"):
            self.lend("M-3", tool)
        self.assertTrue(members.describe(self.store, "M-3")["can_borrow"])

    def test_a_tool_that_is_out_or_broken(self):
        self.lend()
        self.refused("tool_not_available", self.lend, "M-2", "T-1")
        tools.set_state(self.store, "T-2", "repair")
        self.refused("tool_not_available", self.lend, "M-2", "T-2")
        self.refused("no_such_tool", self.lend, "M-2", "T-77")

    def test_a_membership_that_has_ended(self):
        self.assertEqual(self.refused("membership_ended", self.lend, "M-4")["paid_until"], "2026-10-31")
        self.day("2026-10-31")
        self.lend("M-4")


class Renewing(LibraryTest):
    def test_once_for_a_week_from_the_due_day(self):
        loan = self.lend()
        self.day("2026-11-17")
        self.assertEqual(loans.renew(self.store, loan)["due_on"], "2026-11-24")
        self.refused("renewed_before", loans.renew, self.store, loan)

    def test_not_when_it_is_late(self):
        loan = self.lend()
        self.day("2026-11-18")
        self.refused("too_late_to_renew", loans.renew, self.store, loan)


class ComingBack(LibraryTest):
    def test_in_time_costs_nothing(self):
        loan = self.back(self.lend(), "2026-11-17")
        self.assertEqual((loan["days_late"], loan["charges"]), (0, []))
        self.assertTrue(tools.available(self.store, "T-1"))
        self.refused("loan_is_closed", loans.bring_back, self.store, loan["loan"])

    def test_dirty_and_incomplete(self):
        loan = self.back(self.lend(), "2026-11-10", dirty=True, missing_part=True)
        self.assertEqual([(c["kind"], c["cents"]) for c in loan["charges"]], [("cleaning", 500), ("part", 1000)])
        self.assertEqual(self.store.tools["T-1"]["state"], "repair")

    def test_a_lost_tool_is_paid(self):
        loan = self.lend(tool="T-3")
        self.day("2027-01-20")
        self.assertEqual(loans.lose(self.store, loan)["charges"][0]["cents"], 2200)
        self.assertEqual(self.store.tools["T-3"]["state"], "gone")

    def test_overdue_shows_the_latest_first(self):
        self.lend(on="2026-11-01")
        self.lend("M-2", "T-2", on="2026-11-03")
        self.lend("M-2", "T-3", on="2026-11-10")
        self.day("2026-11-20")
        self.assertEqual([(r["loan"], r["days_late"]) for r in loans.overdue(self.store)], [("L-0001", 5), ("L-0002", 3)])


if __name__ == "__main__":
    unittest.main()
