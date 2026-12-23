import unittest

from shop import clock, customers, refunds
from tests.helper import ShopTest


class Customers(ShopTest):
    def test_new_customer_gets_the_next_number(self):
        self.assertEqual(customers.add(self.conn, "Hanne Overwater", "hanne@post.example"), "C0005")

    def test_an_address_is_used_once(self):
        self.refused("email_taken", customers.add, self.conn, "Aafke again", "aafke@post.example")
        self.refused("bad_email", customers.add, self.conn, "Nobody", "nobody at home")
        self.refused("bad_name", customers.add, self.conn, "  ", "x@post.example")

    def test_only_active_customers_order(self):
        self.refused("customer_blocked", self.buy, "TD-G1", customer="C0003")
        self.refused("customer_closed", self.buy, "TD-G1", customer="C0004")
        self.refused("no_such_customer", self.buy, "TD-G1", customer="C0999")
        self.assertEqual(self.stock("TD-G1"), 5)

    def test_block_and_unblock(self):
        customers.block(self.conn, "C0001")
        self.refused("customer_blocked", self.buy, "TD-G1")
        customers.unblock(self.conn, "C0001")
        self.assertEqual(self.buy("TD-G1")["order"], 1)
        self.refused("customer_closed", customers.unblock, self.conn, "C0004")

    def test_closing_forgets_the_person_and_keeps_the_orders(self):
        self.buy("TD-G1")
        customers.close(self.conn, "C0001")
        row = customers.get(self.conn, "C0001")
        self.assertEqual((row["name"], row["email"], row["status"]), ("closed account", "c0001@closed.example", "closed"))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM orders WHERE customer = 'C0001'").fetchone()[0], 1)

    def test_a_ticket_for_a_coming_event_keeps_the_account_open(self):
        self.buy("EV-HEX")
        error = self.refused("account_has_open_matters", customers.close, self.conn, "C0001")
        self.assertEqual(error.details["open"], ["ticket_for_a_coming_event"])
        refunds.refund(self.conn, 1, [("EV-HEX", 1)], "sofie")
        customers.close(self.conn, "C0001")

    def test_after_the_event_it_can_close(self):
        self.buy("EV-HEX")
        clock.fix("2026-12-13")
        customers.close(self.conn, "C0001")


if __name__ == "__main__":
    unittest.main()
