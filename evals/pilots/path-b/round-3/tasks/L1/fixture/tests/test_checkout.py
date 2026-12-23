import unittest

from shop import checkout, payments
from tests.helper import ShopTest


class Checkout(ShopTest):
    def test_an_order_is_paid_and_taken_from_the_shelf(self):
        order = self.buy("TD-G1", "TD-A1:2", ship="home")
        self.assertEqual(order["total_cents"], 4000 + 1990 + 495)
        self.assertEqual([p["amount_cents"] for p in order["payments"]], [6485])
        self.assertEqual((self.stock("TD-G1"), self.stock("TD-A1")), (4, 8))

    def test_nothing_happens_when_the_card_is_declined(self):
        self.refused("card_declined", self.buy, "TD-G1", card="tok_declined")
        self.assertEqual(self.stock("TD-G1"), 5)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)

    def test_nothing_happens_when_the_shelf_is_empty(self):
        error = self.refused("not_enough_stock", self.buy, "TD-G1", "TD-G3:3")
        self.assertEqual(error.details, {"sku": "TD-G3", "left": 2})
        self.assertEqual(self.stock("TD-G1"), 5)

    def test_a_card_is_needed(self):
        self.refused("no_card", self.buy, "TD-G1", card=None)
        self.refused("no_card", self.buy, "TD-G1", card="4000 1234")

    def test_what_the_payment_company_refuses(self):
        self.refused("card_amount_too_small", self.buy, "TD-A2")
        self.assertEqual(self.buy("TD-A2:2")["total_cents"], 60)

    def test_an_order_remembers_its_promo(self):
        self.assertEqual(self.buy("TD-G1", promo="harvest10")["promo"], "HARVEST10")

    def test_unknown_order(self):
        self.refused("no_such_order", checkout.get, self.conn, 77)

    def test_ways_of_sending(self):
        self.refused("bad_ship", self.buy, "TD-G1", ship="pigeon")


class CardRefund(ShopTest):
    def test_never_more_than_the_card_paid(self):
        self.buy("TD-G2")
        payments.refund_card(self.conn, 1, 600)
        self.assertEqual(payments.paid_by(self.conn, 1, "card"), 400)
        error = self.refused("more_than_card_paid", payments.refund_card, self.conn, 1, 401)
        self.assertEqual(error.details, {"left_cents": 400})


if __name__ == "__main__":
    unittest.main()
