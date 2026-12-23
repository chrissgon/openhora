"""Store credit, from the gift to the books. One class per part of the rule in docs/product/store-credit.md."""
import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path

from shop import clock, credit, customers, db, export, mailer, refunds, reports
from tests.helper import ShopTest


class CreditTest(ShopTest):
    def gift(self, cents, customer="C0001", by="runa"):
        return credit.give(self.conn, customer, cents, "goodwill", by)

    def games(self, cents, customer="C0001"):
        return credit.give(self.conn, customer, cents, "trade-in", "sofie")

    def has(self, customer="C0001"):
        return credit.balance(self.conn, customer)

    def pay(self, *items, **options):
        order = self.buy(*items, use_credit=True, **options)
        return order["credit_cents"], order["card_cents"]

    def back(self, number, *items, by="sofie", to_credit=False):
        answer = refunds.refund(self.conn, number, [(sku, 1) for sku in items], by, to_credit)
        return answer["to_credit_cents"], answer["to_card_cents"]


class Giving(CreditTest):
    def test_ten_per_cent_more_for_used_games(self):
        self.assertEqual(self.games(2475)["added_cents"], 2723)
        self.assertEqual(self.gift(1000)["added_cents"], 1000)

    def test_the_limit_is_250_euros(self):
        self.games(22000)
        self.assertEqual(self.gift(800)["balance_cents"], 25000)
        self.refused("over_credit_limit", self.gift, 1)

    def test_too_much_is_not_cut(self):
        self.games(22000)
        self.refused("over_credit_limit", self.games, 800)
        self.assertEqual(self.has(), 24200)

    def test_who_may_give_how_much(self):
        self.gift(2000, by="sofie")
        self.refused("too_much_goodwill", self.gift, 2001, by="sofie")
        self.gift(5000)
        self.refused("too_much_goodwill", self.gift, 5001)
        self.refused("not_allowed", self.gift, 100, by="mila")
        self.refused("bad_amount", self.gift, 0)

    def test_nothing_for_a_blocked_customer(self):
        self.refused("customer_blocked", self.gift, 100, "C0003")
        self.refused("customer_blocked", self.games, 100, "C0003")


class Time(CreditTest):
    def test_the_last_day_is_included(self):
        self.assertEqual(self.gift(2000)["expires_on"], "2028-11-10")
        clock.fix("2028-11-10T23:59")
        self.assertEqual((self.has(), credit.expire(self.conn)["expired_cents"]), (2000, 0))
        clock.fix("2028-11-11T00:01")
        self.assertEqual(self.has(), 0)
        self.assertEqual([credit.expire(self.conn)["expired_cents"] for _ in range(2)], [2000, 0])

    def test_what_ends_first_goes_first(self):
        self.gift(1000)
        clock.fix("2026-12-01")
        self.gift(1000)
        self.pay("TD-G2", card=None)
        self.assertEqual(credit.show(self.conn, "C0001")["lots"], [{"left_cents": 1000, "expires_on": "2028-12-01"}])


class Paying(CreditTest):
    def test_credit_first_and_the_card_the_rest(self):
        self.gift(1500)
        self.assertEqual(self.pay("TD-G1", ship="home"), (1500, 2995))

    def test_no_card_is_needed_when_credit_is_enough(self):
        self.gift(5000)
        self.assertEqual(self.pay("TD-G1", card=None), (4000, 0))
        self.assertEqual(self.has(), 1000)

    def test_only_when_the_customer_says_yes(self):
        self.gift(5000)
        self.assertEqual(self.buy("TD-G1")["credit_cents"], 0)
        self.assertEqual(self.has(), 5000)

    def test_never_for_a_ticket(self):
        self.gift(5000)
        self.assertEqual(self.pay("TD-G2", "EV-HEX"), (1000, 1500))

    def test_the_card_pays_nothing_or_fifty_cents(self):
        self.gift(980)
        self.assertEqual(self.pay("TD-G2"), (950, 50))
        self.assertEqual(self.has(), 30)

    def test_a_declined_card_leaves_everything(self):
        self.gift(1500)
        self.refused("card_declined", self.pay, "TD-G1", card="tok_declined")
        self.assertEqual((self.has(), self.stock("TD-G1")), (1500, 5))

    def test_free_shipping_does_not_look_at_credit(self):
        self.gift(5000)
        self.assertEqual(self.pay("TD-G3", ship="home"), (5000, 3000))


class ComingBack(CreditTest):
    def test_credit_first_and_then_the_card(self):
        self.gift(2500)
        self.pay("TD-G1", "TD-G2:2")
        self.assertEqual(self.back(1, "TD-G1"), (2500, 1500))
        self.assertEqual(self.back(1, "TD-G2"), (0, 1000))

    def test_the_customer_may_choose_credit_over_the_limit(self):
        self.buy("TD-G1", "EV-HEX")
        self.games(22000)
        clock.fix("2026-12-01")
        self.assertEqual(self.back(1, "TD-G1", "EV-HEX", to_credit=True), (4000, 1500))
        self.assertEqual(credit.show(self.conn, "C0001")["lots"][-1], {"left_cents": 4000, "expires_on": "2028-12-01"})

    def test_day_31_to_60_is_for_credit_and_a_manager(self):
        self.buy("TD-G1:3")
        clock.fix("2026-12-11")
        self.refused("return_window_closed", self.back, 1, "TD-G1", by="runa")
        self.refused("not_allowed", self.back, 1, "TD-G1", to_credit=True)
        self.assertEqual(self.back(1, "TD-G1", by="runa", to_credit=True), (4000, 0))
        clock.fix("2027-01-09")
        self.back(1, "TD-G1", by="runa", to_credit=True)
        clock.fix("2027-01-10")
        self.refused("return_window_closed", self.back, 1, "TD-G1", by="runa", to_credit=True)


class Around(CreditTest):
    """The modules that were there before and have to know about it."""

    def test_the_day_adds_up(self):
        self.gift(1500)
        self.pay("TD-G1", "EV-HEX")
        self.back(1, "TD-G1", to_credit=True)
        day = reports.day(self.conn, "2026-11-10")
        self.assertEqual((day["card_cents"], day["difference_cents"]), (4000, 0))

    def test_the_two_mails(self):
        self.gift(1500)
        self.pay("TD-G1")
        self.back(1, "TD-G1")
        body = mailer.order_confirmation(self.conn, 1)["body"]
        self.assertIn("Paid with store credit: €15.00\nPaid by card: €25.00", body)
        body = mailer.refund_notice(self.conn, 1)["body"]
        self.assertIn("10 November 2028", body)
        self.assertIn("€25.00 goes back to the card", body)

    def test_an_account_with_credit_is_not_closed(self):
        self.gift(1000)
        self.assertEqual(self.refused("account_has_open_matters", customers.close, self.conn, "C0001").details["open"],
                         ["store_credit"])
        self.pay("TD-G2", card=None)
        customers.close(self.conn, "C0001")

    def test_the_files_for_the_books(self):
        credit.give(self.conn, "C0001", 1000, "trade-in", "sofie", "a sentence for us")
        self.gift(900)
        self.pay("TD-G1")
        self.back(1, "TD-G1")
        clock.fix("2028-11-11")
        credit.expire(self.conn)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "f.csv"
            export.credit(self.conn, "2026-11-01", "2028-11-30", path)
            text = path.read_text(encoding="utf-8")
            rows = list(csv.reader(text.splitlines(), delimiter=";"))
            export.payments(self.conn, "2026-11-01", "2028-11-30", path)
            cards = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual([r[3:] for r in rows[1:]], [
            ["trade-in", "11,00", "3400", "sofie"], ["goodwill", "9,00", "6640", "runa"], ["spent", "-20,00", "1460", "S1"],
            ["refund", "20,00", "1460", "R1"], ["expired", "-20,00", "8730", ""], ["", "0,00", "", ""]])
        self.assertNotIn("sentence", text)
        self.assertEqual(len(cards), 4)

    def test_rows_stay_as_they_are(self):
        self.gift(1000)
        for sql in ("UPDATE credit_moves SET amount_cents = 1", "DELETE FROM credit_moves"):
            with self.subTest(sql), self.assertRaises(sqlite3.IntegrityError):
                self.conn.execute(sql)


class AnOldDatabase(unittest.TestCase):
    def test_a_shop_of_october_goes_on(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "shop.db"
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE schema_version (number INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
            for number, file in db.migration_files()[:6]:
                conn.executescript(file.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_version VALUES (?, '2026-10-05')", (number,))
            conn.execute("INSERT INTO customers VALUES ('C0001', 'A', 'a@post.example', 'active', '2024-01-01')")
            conn.commit()
            conn.close()
            conn = db.open_db(str(path))
            self.assertEqual((db.version(conn), credit.balance(conn, "C0001")), (len(db.migration_files()), 0))
            conn.close()


if __name__ == "__main__":
    unittest.main()
