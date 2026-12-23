import sqlite3
import tempfile
import unittest
from pathlib import Path

from shop import checkout, clock, credit, customers, db, export, mailer, payments, refunds, reports
from tests.helper import ShopTest


class CreditTest(ShopTest):
    def give(self, cents, customer="C0001"):
        """Credit of an exact amount, whatever staff may give."""
        with db.transaction(self.conn):
            credit.give_back(self.conn, customer, cents, None, None, "runa")

    def left(self, customer="C0001"):
        return credit.show(self.conn, customer)["balance_cents"]

    def pay(self, *items, **options):
        order = self.buy(*items, use_credit=True, **options)
        self.assertEqual(order["credit_cents"] + order["card_cents"], order["total_cents"])
        return order["credit_cents"], order["card_cents"]


class Giving(CreditTest):
    def test_trade_in_gets_ten_per_cent_more_half_a_cent_up(self):
        self.assertEqual(credit.add(self.conn, "C0001", 2475, "trade-in", "sofie"),
                         {"customer": "C0001", "added_cents": 2723, "balance_cents": 2723, "expires_on": "2028-11-10"})

    def test_goodwill_has_no_bonus_and_a_limit_per_role(self):
        self.assertEqual(credit.add(self.conn, "C0001", 2000, "goodwill", "sofie")["added_cents"], 2000)
        self.refused("not_allowed", credit.add, self.conn, "C0001", 2001, "goodwill", "sofie")
        credit.add(self.conn, "C0001", 5000, "goodwill", "runa")
        self.refused("not_allowed", credit.add, self.conn, "C0001", 5001, "goodwill", "runa")
        self.refused("not_allowed", credit.add, self.conn, "C0001", 100, "goodwill", "mila")
        self.refused("not_allowed", credit.add, self.conn, "C0001", 100, "trade-in", "mila")

    def test_the_limit_is_250_euros_and_nothing_is_cut(self):
        credit.add(self.conn, "C0001", 22000, "trade-in", "sofie")
        credit.add(self.conn, "C0001", 800, "goodwill", "sofie")
        self.assertEqual(self.left(), 25000)
        self.refused("credit_limit", credit.add, self.conn, "C0001", 1, "goodwill", "sofie")
        self.assertEqual(self.left(), 25000)

    def test_only_active_customers(self):
        self.refused("customer_blocked", credit.add, self.conn, "C0003", 100, "goodwill", "runa")
        self.refused("bad_amount", credit.add, self.conn, "C0001", 0, "goodwill", "runa")


class Spending(CreditTest):
    def test_credit_first_card_the_rest(self):
        self.give(1500)
        self.assertEqual(self.pay("TD-G1", ship="home"), (1500, 2995))
        self.assertEqual(self.left(), 0)

    def test_without_the_wish_nothing_is_used(self):
        self.give(1500)
        self.assertEqual(self.buy("TD-G1")["credit_cents"], 0)
        self.assertEqual(self.left(), 1500)

    def test_everything_from_credit_needs_no_card(self):
        self.give(5000)
        self.assertEqual(self.pay("TD-G1", card=None), (4000, 0))

    def test_tickets_are_for_the_card(self):
        self.give(20000)
        self.assertEqual(self.pay("TD-G1", "EV-HEX"), (4000, 1500))
        self.assertEqual(self.pay("EV-HEX"), (0, 1500))

    def test_the_card_pays_nothing_or_fifty_cents(self):
        self.give(3980)
        self.assertEqual(self.pay("TD-G1"), (3950, 50))
        self.assertEqual(self.left(), 30)

    def test_the_price_does_not_change(self):
        self.give(5000)
        order = self.buy("TD-G3", ship="home", use_credit=True)
        self.assertEqual((order["shipping_cents"], order["total_cents"]), (0, 8000))
        self.assertEqual(self.buy("TD-G1:2", promo="HARVEST10", use_credit=True)["discount_cents"], 800)

    def test_a_declined_card_leaves_the_credit(self):
        self.give(1500)
        self.refused("card_declined", self.pay, "TD-G1", card="tok_declined")
        self.assertEqual(self.left(), 1500)


class Ending(CreditTest):
    def test_the_last_day_counts_and_the_next_does_not(self):
        self.give(1000)
        clock.fix("2028-11-10T23:59")
        self.assertEqual(self.left(), 1000)
        clock.fix("2028-11-11T00:00")
        self.assertEqual(self.left(), 0)

    def test_what_ends_first_is_used_first(self):
        self.give(1000)
        clock.fix("2027-02-01")
        self.give(1000)
        self.pay("TD-G2", "TD-A2", card=None)
        self.assertEqual(credit.show(self.conn, "C0001")["lots"], [{"left_cents": 970, "expires_on": "2029-02-01"}])

    def test_the_job_of_the_night_can_run_twice(self):
        self.give(1000)
        self.give(500, "C0002")
        clock.fix("2028-11-11T03:00")
        self.assertEqual(credit.expire(self.conn), {"expired_cents": 1500, "customers": 2})
        self.assertEqual(credit.expire(self.conn), {"expired_cents": 0, "customers": 0})


class ComingBack(CreditTest):
    def back(self, number, *items, by="sofie", **options):
        answer = refunds.refund(self.conn, number, list(items), by, **options)
        return answer["to_credit_cents"], answer["to_card_cents"]

    def test_credit_gets_its_money_back_first(self):
        self.give(2500)
        self.pay("TD-G1", "TD-G2:2")
        self.assertEqual(self.back(1, ("TD-G1", 1)), (2500, 1500))
        self.assertEqual(self.back(1, ("TD-G2", 2)), (0, 2000))
        self.assertEqual(credit.show(self.conn, "C0001")["lots"], [{"left_cents": 2500, "expires_on": "2028-11-10"}])

    def test_the_customer_may_choose_credit_but_not_for_a_ticket(self):
        self.buy("TD-G1", "EV-HEX")
        self.assertEqual(self.back(1, ("TD-G1", 1), ("EV-HEX", 1), to_credit=True), (4000, 1500))

    def test_a_refund_may_go_over_the_limit(self):
        self.buy("TD-G1")
        self.give(24900)
        self.back(1, ("TD-G1", 1), to_credit=True)
        self.assertEqual(self.left(), 28900)

    def test_late_is_for_credit_and_for_a_manager(self):
        self.buy("TD-G1:2", ship="home")
        clock.fix("2026-12-11")
        self.refused("return_window_closed", self.back, 1, ("TD-G1", 1), by="runa")
        self.refused("not_allowed", self.back, 1, ("TD-G1", 1), to_credit=True)
        clock.fix("2027-01-09")
        self.assertEqual(self.back(1, ("TD-G1", 1), by="runa", to_credit=True), (4000, 0))
        clock.fix("2027-01-10")
        self.refused("return_window_closed", self.back, 1, ("TD-G1", 1), by="runa", to_credit=True)

    def test_a_blocked_customer_gets_credit_back(self):
        self.give(1000)
        self.pay("TD-G2", card=None)
        self.conn.execute("UPDATE customers SET status = 'blocked' WHERE number = 'C0001'")
        self.assertEqual(self.back(1, ("TD-G2", 1)), (1000, 0))


class Around(CreditTest):
    """The modules that were there before and have to know about it."""

    def test_the_day_adds_up(self):
        self.give(1500)
        self.pay("TD-G1", "EV-HEX")
        refunds.refund(self.conn, 1, [("TD-G1", 1)], "sofie")
        report = reports.day(self.conn, "2026-11-10")
        self.assertEqual((report["card_cents"], report["credit_cents"], report["difference_cents"]), (1500, 0, 0))

    def test_the_mails_name_both_ways(self):
        self.give(1500)
        self.pay("TD-G1")
        body = mailer.order_confirmation(self.conn, 1)["body"]
        self.assertIn("Paid with store credit: €15.00\nPaid by card: €25.00", body)
        refunds.refund(self.conn, 1, [("TD-G1", 1)], "sofie")
        body = mailer.refund_notice(self.conn, 1)["body"]
        for piece in ("€25.00 goes back to the card", "€15.00 is now store credit", "10 November 2028"):
            self.assertIn(piece, body)

    def test_an_account_with_credit_stays_open(self):
        self.give(1500)
        error = self.refused("account_has_open_matters", customers.close, self.conn, "C0001")
        self.assertEqual(error.details["open"], ["store_credit"])
        clock.fix("2029-01-01")
        customers.close(self.conn, "C0001")

    def test_the_exports(self):
        credit.add(self.conn, "C0001", 1000, "trade-in", "sofie", "sorry about the rain")
        credit.add(self.conn, "C0001", 900, "goodwill", "runa")
        self.pay("TD-G1")
        refunds.refund(self.conn, 1, [("TD-G1", 1)], "sofie")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.csv"
            answer = export.credit(self.conn, "2026-11-10", "2026-11-10", path)
            self.assertEqual(path.read_text(encoding="utf-8").splitlines(), [
                "date;document;customer;kind;amount;account;reference",
                "2026-11-10;K1;C0001;trade-in;11,00;3400;sofie",
                "2026-11-10;K2;C0001;goodwill;9,00;6640;runa",
                "2026-11-10;K3;C0001;spent;-20,00;1460;S1",
                "2026-11-10;K4;C0001;refund;20,00;1460;R1",
                "TOTAL;;;;20,00;;",
            ])
            self.assertEqual(answer["total_cents"], self.left())
            self.assertEqual(export.payments(self.conn, "2026-11-10", "2026-11-10", path)["rows"], 2)

    def test_movements_are_never_changed(self):
        self.give(1500)
        self.pay("TD-G1")
        for sql in ("UPDATE credit_movements SET note = 'x'", "DELETE FROM credit_movements", "DELETE FROM credit_uses"):
            with self.subTest(sql), self.assertRaises(sqlite3.IntegrityError):
                self.conn.execute(sql)

    def test_a_shop_that_exists_can_go_on(self):
        """The old migrations, an order, then the new code."""
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "shop.db")
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE schema_version (number INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
            for number, file in db.migration_files():
                if number <= 6:
                    conn.executescript(file.read_text(encoding="utf-8"))
                    conn.execute("INSERT INTO schema_version VALUES (?, '2026-10-05T09:00:00')", (number,))
            conn.executescript(
                "INSERT INTO customers VALUES ('C0001', 'A', 'a@post.example', 'active', '2024-01-01T10:00:00');"
                "INSERT INTO staff VALUES ('sofie', 'Sofie', 'clerk', 1);"
                "INSERT INTO products VALUES ('TD-G1', 'Game', 'game', 4000, 100, 5, 1);"
                "INSERT INTO orders VALUES (1, 'C0001', '2026-11-08T10:00:00', 'pickup', 4000, 0, 0, 4000, NULL);"
                "INSERT INTO order_lines VALUES (1, 'TD-G1', 'Game', 'game', 1, 4000, 4000);"
                "INSERT INTO payments VALUES (1, 1, 'card', 4000, 'TX1', '2026-11-08T10:00:00');")
            conn.commit()
            conn.close()
            conn = db.open_db(path)
            self.addCleanup(conn.close)
            self.assertEqual(checkout.describe(conn, 1)["credit_cents"], 0)
            refunds.refund(conn, 1, [("TD-G1", 1)], "sofie", to_credit=True)
            self.assertEqual(credit.show(conn, "C0001")["balance_cents"], 4000)
            self.assertEqual(payments.paid_by(conn, 1, "card"), 4000)


if __name__ == "__main__":
    unittest.main()
