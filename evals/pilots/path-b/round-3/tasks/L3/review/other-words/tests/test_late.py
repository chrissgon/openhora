import json
import tempfile
import unittest
from pathlib import Path

from toollib import charges, late, loans, members, reports, reservations
from toollib.store import Store
from tests.helper import LibraryTest

# the example of decision 0021: due on 5 March
OUT, DUE = "2027-02-19", "2027-03-05"


class Late(LibraryTest):
    def setUp(self):
        super().setUp()
        self.day(OUT)

    def can(self, member="M-1", on=None):
        if on:
            self.day(on)
        shown = members.describe(self.store, member)
        return shown["can_borrow"], shown["reason"], shown["paused_until"]


class Pause(Late):
    def test_how_long(self):
        person, drill = self.store.members["M-1"], self.store.tools["T-1"]
        self.assertEqual([late.pause(person, drill, d) for d in (0, 1, 2, 3, 4, 29, 30, 31, 59)], [0, 0, 0, 3, 4, 29, 30, 30, 30])

    def test_the_example_of_the_council(self):
        loan = self.back(self.lend(), "2027-03-10")
        self.assertEqual((loan["days_late"], loan["pause_days"], loan["late_fee_cents"], loan["charges"]), (5, 5, 0, []))
        self.assertEqual(self.can(), (False, "paused", "2027-03-14"))
        self.day("2027-03-14")
        self.assertEqual(self.refused("paused", self.lend), {"member": "M-1", "paused_until": "2027-03-14"})
        self.assertEqual(self.can(on="2027-03-15"), (True, None, None))
        self.lend()

    def test_two_days_late_is_nothing(self):
        self.assertEqual(self.back(self.lend(), "2027-03-07")["pause_days"], 0)
        self.assertEqual(self.can(), (True, None, None))

    def test_the_pause_that_ends_last_counts(self):
        first, second = self.lend(), self.lend(tool="T-2")
        self.back(first, "2027-03-09")
        self.back(second, "2027-03-10")
        self.assertEqual(self.can(), (False, "paused", "2027-03-14"))

    def test_a_short_pause_does_not_shorten_a_long_one(self):
        first, second = self.lend(), self.lend(tool="T-2", on="2027-02-25")
        self.back(first, "2027-03-15")
        self.back(second, "2027-03-15")
        self.assertEqual(self.can(), (False, "paused", "2027-03-24"))

    def test_what_goes_on_in_a_pause(self):
        first, other = self.lend(), self.lend(tool="T-2", on="2027-03-01")
        self.lend("M-2", "T-3")
        self.back(first, "2027-03-12")
        self.assertEqual(loans.renew(self.store, other)["due_on"], "2027-03-22")
        reservations.reserve(self.store, "M-1", "T-3")
        self.assertEqual(self.back(other, "2027-03-13")["pause_days"], 0)

    def test_a_lost_tool_gives_no_pause(self):
        loan = self.lend()
        self.day("2027-05-04")
        self.assertEqual(loans.lose(self.store, loan)["pause_days"], 0)
        charges.pay(self.store, "M-1", 14000)
        self.assertEqual(self.can(), (True, None, None))


class StillOut(Late):
    def test_a_late_tool_has_to_come_back_first(self):
        loan = self.lend()
        self.assertEqual(self.can(on="2027-03-07"), (True, None, None))
        self.assertEqual(self.can(on="2027-03-08"), (False, "tool_late", None))
        self.assertEqual(self.refused("tool_late", self.lend, "M-1", "T-2")["loan"], loan)


class NotForAll(Late):
    def test_a_group_goes_on(self):
        loan = self.lend("M-3")
        self.assertEqual(self.can("M-3", on="2027-03-25"), (True, None, None))
        self.assertEqual(self.back(loan, "2027-03-25")["pause_days"], 0)
        self.assertEqual(self.can("M-3"), (True, None, None))

    def test_a_partner_asks_two_euros_without_a_maximum(self):
        self.assertEqual([late.partner_fee(self.store.tools["T-8"], d) for d in (0, 1, 10, 40)], [0, 200, 2000, 8000])
        self.assertEqual(late.partner_fee(self.store.tools["T-1"], 10), 0)

    def test_a_partner_machine_gives_no_pause(self):
        loan = self.lend(tool="T-8")
        self.assertEqual(self.can(on="2027-03-15"), (True, None, None))
        answer = self.back(loan, "2027-03-15")
        self.assertEqual((answer["pause_days"], [(c["kind"], c["cents"]) for c in answer["charges"]]), (0, [("partner", 2000)]))
        self.assertEqual(self.can(), (True, None, None))


# written by version 4.3: a closed loan with a fee, an open one, a payment
OLD = {
    "version": 3,
    "tools": {t: {"name": n, "category": "sawing", "owner": "own", "value_cents": 5000, "state": "ready"}
              for t, n in (("T-001", "Drill"), ("T-002", "Saw"), ("T-003", "Plane"))},
    "members": {"M-001": {"name": "Lotte Vink", "email": "l@home.example", "kind": "personal", "joined": "2020-03-01", "paid_until": "2028-03-01"}},
    "loans": {
        "L-0001": {"member": "M-001", "tool": "T-001", "borrowed": "2027-01-20", "due": "2027-02-03", "renewed": 0, "returned": "2027-02-27", "days_late": 24},
        "L-0002": {"member": "M-001", "tool": "T-002", "borrowed": "2027-02-11", "due": "2027-02-25", "renewed": 0, "returned": None, "days_late": 0}},
    "charges": [{"member": "M-001", "loan": "L-0001", "kind": "late", "cents": 1000, "day": "2027-02-27", "note": ""}],
    "payments": [{"member": "M-001", "cents": 200, "day": "2027-02-27", "towards": "late"}],
    "reservations": [], "bench": {},
}


class OldFile(Late):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "state.json"
        self.file.write_text(json.dumps(OLD), encoding="utf-8")
        self.day("2027-02-28")
        self.store = Store.open(str(self.file))

    def test_an_old_fee_stays_and_stops_nobody(self):
        shown = members.describe(self.store, "M-001")
        self.assertEqual((shown["fees_due_cents"], shown["reason"], shown["paused_until"]), (800, "tool_late", None))
        self.back("L-0002", "2027-02-27")
        self.lend("M-001", "T-003", on="2027-03-01")
        self.assertEqual(charges.pay(self.store, "M-001", 800), 0)

    def test_due_in_february_and_back_in_march(self):
        self.assertEqual(self.back("L-0002", "2027-03-02")["pause_days"], 5)
        self.assertEqual(members.paused_until(self.store, "M-001"), "2027-03-06")

    def test_the_past_stays_in_the_report(self):
        old = loans.describe(self.store, "L-0001")
        self.assertEqual((old["pause_days"], old["late_fee_cents"]), (0, 1000))
        self.back("L-0002", "2027-03-02")
        report = reports.late_year(self.store, 2027)
        self.assertEqual([report[k] for k in ("late", "days_late", "pauses", "pause_days", "late_fees_cents")], [2, 29, 1, 5, 1000])


if __name__ == "__main__":
    unittest.main()
