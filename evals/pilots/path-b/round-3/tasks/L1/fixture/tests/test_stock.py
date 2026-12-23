import unittest

from shop import audit, stock
from tests.helper import ShopTest


class Deliveries(ShopTest):
    def test_a_delivery_fills_the_shelf(self):
        answer = stock.deliver(self.conn, "Northgate Games", "NG-4471", [("TD-G1", 6), ("TD-A1", 10)], "sofie")
        self.assertEqual((answer["items"], answer["pieces"]), (2, 16))
        self.assertEqual((self.stock("TD-G1"), self.stock("TD-A1")), (11, 20))

    def test_the_same_note_is_booked_once(self):
        stock.deliver(self.conn, "Northgate Games", "NG-4471", [("TD-G1", 6)], "sofie")
        self.refused("delivery_known", stock.deliver, self.conn, "Northgate Games", " NG-4471", [("TD-G1", 6)], "sofie")
        stock.deliver(self.conn, "Pell & Daughters", "NG-4471", [("TD-G1", 1)], "sofie")
        self.assertEqual(self.stock("TD-G1"), 12)

    def test_an_unknown_product_stops_the_whole_delivery(self):
        self.refused("no_such_product", stock.deliver, self.conn, "Northgate Games", "NG-1", [("TD-G1", 6), ("TD-X", 1)], "sofie")
        self.assertEqual(self.stock("TD-G1"), 5)
        stock.deliver(self.conn, "Northgate Games", "NG-1", [("TD-G1", 6)], "sofie")

    def test_volunteers_do_not_book_deliveries(self):
        self.refused("not_allowed", stock.deliver, self.conn, "Northgate Games", "NG-1", [("TD-G1", 1)], "mila")


class Damage(ShopTest):
    def test_a_damaged_copy_leaves_the_shelf(self):
        self.assertEqual(stock.damaged(self.conn, "TD-G1", 2, "sofie"), {"sku": "TD-G1", "stock": 3})
        self.assertEqual(audit.read(self.conn, "TD-G1")[0]["action"], "damaged")
        self.refused("not_enough_stock", stock.damaged, self.conn, "TD-G1", 4, "sofie")
        self.refused("bad_quantity", stock.damaged, self.conn, "TD-G1", 0, "sofie")


class Count(ShopTest):
    def test_a_small_difference_is_the_clerks_business(self):
        self.assertEqual(stock.count(self.conn, "TD-G1", 4, "sofie")["difference"], -1)
        self.assertEqual(self.stock("TD-G1"), 4)

    def test_a_large_one_needs_a_manager(self):
        self.refused("not_allowed", stock.count, self.conn, "TD-A1", 2, "sofie")
        self.assertEqual(stock.count(self.conn, "TD-A1", 2, "runa")["stock"], 2)

    def test_no_difference_leaves_no_line(self):
        stock.count(self.conn, "TD-G1", 5, "sofie")
        self.assertEqual(stock.history(self.conn, "TD-G1"), [])

    def test_history_tells_why(self):
        stock.deliver(self.conn, "Northgate Games", "NG-7", [("TD-G1", 3)], "sofie")
        stock.damaged(self.conn, "TD-G1", 1, "runa")
        rows = stock.history(self.conn, "TD-G1")
        self.assertEqual([(r["quantity"], r["reason"], r["note"]) for r in rows],
                         [(-1, "damaged", None), (3, "delivery", "Northgate Games NG-7")])


if __name__ == "__main__":
    unittest.main()
