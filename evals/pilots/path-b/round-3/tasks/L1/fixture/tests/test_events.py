import unittest

from shop import clock, events, refunds
from tests.helper import ShopTest


class Tickets(ShopTest):
    def test_seats_are_counted_from_the_orders(self):
        self.buy("EV-HEX:3")
        self.assertEqual(events.seats_left(self.conn, "EV-HEX"), 29)
        refunds.refund(self.conn, 1, [("EV-HEX", 1)], "sofie")
        self.assertEqual(events.seats_left(self.conn, "EV-HEX"), 30)

    def test_a_full_event(self):
        self.buy("EV-JUNIOR:20")
        error = self.refused("not_enough_seats", self.buy, "EV-JUNIOR", customer="C0002")
        self.assertEqual(error.details["left"], 0)

    def test_no_ticket_after_the_start(self):
        clock.fix("2026-11-28T19:00")
        self.refused("event_has_begun", self.buy, "EV-DICE")

    def test_back_until_48_hours_before(self):
        self.buy("EV-DICE:2")
        clock.fix("2026-11-26T19:00")
        self.assertTrue(events.can_come_back(self.conn, "EV-DICE"))
        clock.fix("2026-11-26T19:01")
        self.refused("ticket_too_late", refunds.refund, self.conn, 1, [("EV-DICE", 1)], "sofie")

    def test_a_ticket_has_no_30_day_window(self):
        self.buy("EV-SPRING")
        clock.fix("2027-03-01")
        self.assertEqual(refunds.refund(self.conn, 1, [("EV-SPRING", 1)], "sofie")["amount_cents"], 1800)

    def test_upcoming(self):
        clock.fix("2026-12-01")
        self.assertEqual([e["code"] for e in events.upcoming(self.conn)], ["EV-HEX", "EV-JUNIOR", "EV-SPRING"])

    def test_what_we_owe_the_clubs(self):
        self.buy("EV-HEX:2", "TD-G1")
        self.buy("EV-DICE", customer="C0002")
        refunds.refund(self.conn, 1, [("EV-HEX", 1)], "sofie")
        self.assertEqual(events.owed_to_clubs(self.conn, "2026-11-10"),
                         {"Ropewalk Strategy Club": 1500, "Vossendam Dice League": 800})


if __name__ == "__main__":
    unittest.main()
