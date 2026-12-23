import unittest

from shop import mailer, refunds
from tests.helper import ShopTest


class Mails(ShopTest):
    def test_the_confirmation_says_what_was_bought_and_paid(self):
        self.buy("TD-G1", "TD-A1:2", ship="home")
        mail = mailer.order_confirmation(self.conn, 1)
        self.assertEqual(mail["to"], "aafke@post.example")
        for piece in ("Aafke Drosthof", "2 x Dice set, slate  €19.90", "Shipping  €4.95", "Total  €64.85", "€64.85"):
            self.assertIn(piece, mail["subject"] + mail["body"])

    def test_the_confirmation_still_shows_the_first_payment_after_a_refund(self):
        self.buy("TD-G1")
        refunds.refund(self.conn, 1, [("TD-G1", 1)], "sofie")
        self.assertIn("Paid by card: €40.00", mailer.order_confirmation(self.conn, 1)["body"])

    def test_the_refund_notice(self):
        self.buy("TD-G1")
        refunds.refund(self.conn, 1, [("TD-G1", 1)], "sofie")
        mail = mailer.refund_notice(self.conn, 1)
        self.assertIn("€40.00 goes back to the card", mail["body"])
        self.refused("no_such_refund", mailer.refund_notice, self.conn, 9)

    def test_no_name_is_left_open(self):
        self.buy("TD-G1")
        self.assertNotIn("$", mailer.order_confirmation(self.conn, 1)["body"])


if __name__ == "__main__":
    unittest.main()
