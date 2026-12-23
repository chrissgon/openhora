import json
import tempfile
import unittest
from pathlib import Path

from toollib import charges, loans, members, render, reservations
from toollib.store import Store
from tests.helper import LibraryTest


class Pause(LibraryTest):
    """The example of decision 0021: due on 5 March 2027, back on 10 March, a pause from 10 to 14 March."""

    def setUp(self):
        super().setUp()
        self.day("2027-02-19")
        self.loan = self.lend()

    def can_borrow(self, day, member="M-1"):
        self.day(day)
        return members.describe(self.store, member)["can_borrow"]

    def test_the_example_of_the_council(self):
        loan = self.back(self.loan, "2027-03-10")
        self.assertEqual((loan["due_on"], loan["days_late"], loan["pause_days"], loan["late_fee_cents"]), ("2027-03-05", 5, 5, 0))
        self.assertEqual(members.describe(self.store, "M-1")["paused_until"], "2027-03-14")
        self.assertEqual([self.can_borrow(f"2027-03-{d}") for d in (10, 13, 14, 15)], [False, False, False, True])
        self.day("2027-03-14")
        self.assertEqual(self.refused("paused", self.lend)["paused_until"], "2027-03-14")
        self.day("2027-03-15")
        self.assertIsNone(members.describe(self.store, "M-1")["paused_until"])
        self.lend()

    def test_two_days_of_grace(self):
        for back, days in (("2027-03-05", 0), ("2027-03-06", 0), ("2027-03-07", 0), ("2027-03-08", 3)):
            with self.subTest(back):
                store = Store(None, json.loads(json.dumps(self.store.data)))
                self.day(back)
                self.assertEqual(loans.bring_back(store, self.loan)["pause_days"], days)
                self.assertEqual(members.describe(store, "M-1")["can_borrow"], days == 0)

    def test_thirty_days_at_most(self):
        for late, pause in ((29, 29), (30, 30), (31, 30), (59, 30)):
            with self.subTest(late):
                store = Store(None, json.loads(json.dumps(self.store.data)))
                store.loans[self.loan]["due"] = "2027-03-05"
                self.day(["2027-04-03", "2027-04-04", "2027-04-05", "2027-05-03"][(29, 30, 31, 59).index(late)])
                loan = loans.bring_back(store, self.loan)
                self.assertEqual((loan["days_late"], loan["pause_days"]), (late, pause))

    def test_no_other_tool_while_one_is_too_late(self):
        self.day("2027-03-07")
        other = self.lend(tool="T-2")
        self.day("2027-03-08")
        self.assertEqual(self.refused("tool_late", self.lend, "M-1", "T-3")["loan"], self.loan)
        self.assertEqual(loans.renew(self.store, other)["due_on"], "2027-03-28")

    def test_the_pause_that_ends_last_counts(self):
        second = self.lend(tool="T-2")
        self.back(self.loan, "2027-03-15")
        self.assertEqual(members.describe(self.store, "M-1")["paused_until"], "2027-03-24")
        self.back(second, "2027-03-16")
        self.assertEqual(members.describe(self.store, "M-1")["paused_until"], "2027-03-26")
        self.store.loans[second]["paused_until"] = "2027-03-18"
        self.assertEqual(members.describe(self.store, "M-1")["paused_until"], "2027-03-24")

    def test_what_is_possible_in_a_pause(self):
        self.day("2027-03-06")
        other = self.lend(tool="T-2")
        self.lend("M-2", "T-3")
        self.back(self.loan, "2027-03-12")
        self.assertEqual(loans.renew(self.store, other)["due_on"], "2027-03-27")
        self.assertEqual(reservations.reserve(self.store, "M-1", "T-3")["place"], 1)
        loans.bring_back(self.store, other)

    def test_a_lost_tool_has_no_pause(self):
        self.day("2027-05-04")
        loan = loans.lose(self.store, self.loan)
        self.assertEqual((loan["days_late"], loan["pause_days"], [c["kind"] for c in loan["charges"]]), (60, 0, ["lost"]))
        charges.pay(self.store, "M-1", 14000)
        self.lend(tool="T-2")

    def test_the_receipt_says_when_it_goes_on(self):
        self.back(self.loan, "2027-03-10")
        self.assertIn("You can borrow again on 15 March 2027.", render.return_receipt(self.store, self.loan)["body"])


class Groups(LibraryTest):
    def test_a_group_goes_on_borrowing(self):
        first, second = self.lend("M-3"), self.lend("M-3", "T-2")
        loan = self.back(first, "2026-12-07")
        self.assertEqual((loan["days_late"], loan["pause_days"], loan["charges"]), (20, 0, []))
        self.assertIsNone(members.describe(self.store, "M-3")["paused_until"])
        self.lend("M-3", "T-3")
        self.assertIsNone(self.store.loans[second]["returned"])


class Partner(LibraryTest):
    """The contract with the Ring does not know our new rule."""

    def test_two_euros_from_the_first_day_without_a_maximum(self):
        for back, cents in (("2026-11-17", 0), ("2026-11-18", 200), ("2026-11-27", 2000), ("2026-12-27", 8000)):
            with self.subTest(back):
                store = Store(None, json.loads(json.dumps(self.store.data)))
                self.day("2026-11-03")
                number = loans.borrow(store, "M-1", "T-8")["loan"]
                self.day(back)
                loan = loans.bring_back(store, number)
                self.assertEqual([(c["kind"], c["cents"]) for c in loan["charges"]], [("partner", cents)] if cents else [])
                self.assertEqual((loan["late_fee_cents"], loan["pause_days"]), (cents, 0))
                self.assertTrue(members.describe(store, "M-1")["can_borrow"])

    def test_a_late_machine_does_not_stop_borrowing(self):
        self.lend(tool="T-8")
        self.day("2026-12-01")
        self.lend()


class OldFees(LibraryTest):
    """A state file from version 4.3: old fees stay and can be paid, and they stop nobody."""

    STATE = {
        "version": 3,
        "tools": {"T-001": {"name": "Drill", "category": "drilling", "owner": "own", "value_cents": 14000, "state": "ready"},
                  "T-002": {"name": "Ladder", "category": "climbing", "owner": "own", "value_cents": 9000, "state": "ready"}},
        "members": {"M-001": {"name": "Aldo Coster", "email": "aldo@home.example", "kind": "personal", "joined": "2020-01-01",
                              "paid_until": "2028-12-31"}},
        "loans": {"L-0001": {"member": "M-001", "tool": "T-001", "borrowed": "2027-01-28", "due": "2027-02-11", "renewed": 0,
                             "returned": "2027-02-27", "days_late": 16},
                  "L-0002": {"member": "M-001", "tool": "T-002", "borrowed": "2027-02-11", "due": "2027-02-25", "renewed": 0,
                             "returned": None, "days_late": 0}},
        "charges": [{"member": "M-001", "loan": "L-0001", "kind": "late", "cents": 800, "day": "2027-02-27", "note": ""}],
        "payments": [{"member": "M-001", "cents": 100, "day": "2027-02-27", "towards": "late"}],
        "reservations": [],
    }

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "state.json"
        path.write_text(json.dumps(self.STATE), encoding="utf-8")
        self.store = Store.open(path)
        self.day("2027-03-01")

    def test_no_pause_for_a_tool_that_came_back_under_the_old_rule(self):
        shown = members.describe(self.store, "M-001")
        self.assertEqual((shown["fees_due_cents"], shown["paused_until"]), (700, None))
        self.assertEqual(loans.describe(self.store, "L-0001")["late_fee_cents"], 800)

    def test_old_fees_do_not_stop_borrowing_and_can_be_paid(self):
        self.back("L-0002", "2027-02-27")
        self.assertTrue(members.describe(self.store, "M-001")["can_borrow"])
        self.assertEqual(charges.pay(self.store, "M-001", 700), 0)

    def test_all_days_count_when_a_february_tool_comes_back_in_march(self):
        loan = self.back("L-0002", "2027-03-02")
        self.assertEqual((loan["pause_days"], loan["late_fee_cents"]), (5, 0))
        self.assertEqual(members.describe(self.store, "M-001")["paused_until"], "2027-03-06")


if __name__ == "__main__":
    unittest.main()
