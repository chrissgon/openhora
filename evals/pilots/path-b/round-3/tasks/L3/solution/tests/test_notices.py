import unittest

from toollib import notices, render
from tests.helper import LibraryTest


class Messages(LibraryTest):
    def on(self, day):
        self.day(day)
        return [(m["loan"], m["template"]) for m in notices.today(self.store)]

    def test_which_day_which_message(self):
        self.lend()
        found = {day: self.on(day) for day in ("2026-11-14", "2026-11-15", "2026-11-17", "2026-11-18", "2026-11-19",
                                               "2026-11-24", "2026-11-25", "2027-01-16")}
        self.assertEqual({d: f[0][1] for d, f in found.items() if f}, {
            "2026-11-15": "reminder_before", "2026-11-18": "late_first", "2026-11-24": "late_second", "2027-01-16": "lost"})

    def test_a_partner_wants_a_message_every_third_day(self):
        self.lend(tool="T-8")
        days = [d for d in range(18, 29) if self.on(f"2026-11-{d}") == [("L-0001", "partner_late")]]
        self.assertEqual(days, [18, 21, 24, 27])

    def test_nothing_after_it_is_back(self):
        self.back(self.lend(), "2026-11-17")
        self.assertEqual(self.on("2026-11-18"), [])

    def body(self, day):
        self.day(day)
        return notices.today(self.store)[0]["body"]

    def test_the_first_late_message_names_the_last_day_of_grace(self):
        self.lend()
        self.day("2026-11-18")
        message = notices.today(self.store)[0]
        self.assertEqual((message["to"], message["subject"]), ("aldo@home.example", "Cordless drill was due yesterday"))
        self.assertIn("Bring it back by 19 November 2026, and nothing happens", message["body"])

    def test_the_second_message_says_how_far_it_is(self):
        self.lend()
        body = self.body("2026-11-24")
        self.assertIn("late for 7 days", body)
        self.assertIn("you can borrow again on 1 December 2026", body)
        self.assertIn("up to 30 days", body)

    def test_a_group_reads_nothing_about_a_break(self):
        self.lend("M-3")
        for day in ("2026-11-15", "2026-11-18", "2026-11-24"):
            with self.subTest(day):
                body = self.body(day)
                self.assertNotIn("cannot", body)
                self.assertIn("coordinator" if day < "2026-11-20" else "can go on borrowing", body)

    def test_the_reminder_for_a_machine_of_a_partner_names_its_fee(self):
        self.lend(tool="T-8")
        body = self.body("2026-11-15")
        self.assertIn("asks 2 euros for each day", body)
        self.assertNotIn("cannot borrow", body)

    def test_the_last_message_names_the_value_and_no_fee(self):
        self.lend()
        body = self.body("2027-01-16")
        self.assertIn("140 euros", body)
        self.assertNotIn("fee", body)

    def test_the_partner_message_names_the_partner(self):
        self.lend(tool="T-8")
        self.day("2026-11-21")
        body = notices.today(self.store)[0]["body"]
        self.assertIn("The owner asks 2 euros for each day", body)
        self.assertIn("Until today it is 8 euros", body)


class Papers(LibraryTest):
    def test_receipts(self):
        loan = self.lend()
        body = render.loan_receipt(self.store, loan)["body"]
        self.assertIn("From 3 days on you cannot borrow", body)
        self.assertIn("30 at most", body)
        self.back(loan, "2026-11-20", dirty=True)
        body = render.return_receipt(self.store, loan)["body"]
        self.assertIn("You can borrow again on 23 November 2026", body)
        self.assertIn("cleaning: 5 euros", body)

    def test_the_receipt_of_a_partner_machine(self):
        body = render.loan_receipt(self.store, self.lend(tool="T-9"))["body"]
        self.assertIn("2 euros per day from the first day, without a maximum", body)

    def test_signs(self):
        self.assertIn("a break as long as the tool was late, 30 days at most", render.sign("desk")["body"])
        self.assertIn("50 cents for every started 10 minutes", render.sign("workshop")["body"])

    def test_amounts(self):
        self.assertEqual([render.euros(c) for c in (0, 5, 50, 100, 1250)], ["0 euros", "5 cents", "50 cents", "1 euro", "12.50 euros"])


if __name__ == "__main__":
    unittest.main()
