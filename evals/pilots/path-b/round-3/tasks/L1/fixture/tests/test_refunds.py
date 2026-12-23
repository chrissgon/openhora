import unittest

from shop import audit, clock, refunds
from tests.helper import ShopTest


class Refunds(ShopTest):
    def back(self, number, *items, by="sofie"):
        return refunds.refund(self.conn, number, list(items), by)

    def test_a_line_brings_back_what_it_cost_after_the_discount(self):
        self.buy("TD-G1", "TD-A1", promo="HARVEST10")
        self.assertEqual(self.back(1, ("TD-G1", 1))["amount_cents"], 3600)
        self.assertEqual(self.stock("TD-G1"), 5)

    def test_piece_by_piece_adds_up(self):
        self.buy("TD-A1:3", promo="CLUBNIGHT5")
        paid = self.conn.execute("SELECT paid_cents FROM order_lines").fetchone()[0]
        parts = [self.back(1, ("TD-A1", 1))["amount_cents"] for _ in range(3)]
        self.assertEqual(sum(parts), paid)

    def test_shipping_comes_back_with_the_whole_order_in_14_days(self):
        self.buy("TD-G1", "TD-G2", ship="home")
        clock.fix("2026-11-24")
        self.assertEqual(self.back(1, ("TD-G1", 1))["shipping_cents"], 0)
        answer = self.back(1, ("TD-G2", 1))
        self.assertEqual((answer["refund"], answer["amount_cents"], answer["shipping_cents"]), (2, 1495, 495))
        self.assertEqual(answer["to_card_cents"], 1495)

    def test_no_shipping_after_14_days(self):
        self.buy("TD-G1", ship="home")
        clock.fix("2026-11-25")
        self.assertEqual(self.back(1, ("TD-G1", 1))["amount_cents"], 4000)

    def test_the_window_is_30_days(self):
        self.buy("TD-G1:2")
        clock.fix("2026-12-10")
        self.back(1, ("TD-G1", 1))
        clock.fix("2026-12-11")
        self.refused("return_window_closed", self.back, 1, ("TD-G1", 1))

    def test_not_more_than_was_bought(self):
        self.buy("TD-G1:2")
        self.back(1, ("TD-G1", 1))
        self.refused("more_than_ordered", self.back, 1, ("TD-G1", 2))
        self.refused("not_in_order", self.back, 1, ("TD-G2", 1))

    def test_who_may_do_it(self):
        self.buy("TD-G1")
        self.refused("not_allowed", self.back, 1, ("TD-G1", 1), by="mila")
        self.refused("no_such_staff", self.back, 1, ("TD-G1", 1), by="lotte")
        self.back(1, ("TD-G1", 1), by="runa")
        self.assertEqual([(r["staff"], r["subject"]) for r in audit.read(self.conn)], [("runa", "order 1")])

    def test_a_blocked_customer_still_gets_money_back(self):
        self.buy("TD-G1")
        self.conn.execute("UPDATE customers SET status = 'blocked' WHERE number = 'C0001'")
        self.assertEqual(self.back(1, ("TD-G1", 1))["to_card_cents"], 4000)


if __name__ == "__main__":
    unittest.main()
