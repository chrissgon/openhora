import csv
import tempfile
import unittest
from pathlib import Path

from shop import catalog, money
from tests.helper import ShopTest

DATA = Path(__file__).parent.parent / "data" / "products.csv"


class Catalog(ShopTest):
    def test_search_finds_every_word_cheapest_first(self):
        self.assertEqual([r["sku"] for r in catalog.search(self.conn, ["r"], "game")], ["TD-G2", "TD-G1", "TD-G3"])
        self.assertEqual([r["sku"] for r in catalog.search(self.conn, ["pocket", "regatta"])], ["TD-G2"])
        self.assertEqual(catalog.search(self.conn, ["pocket", "raven"]), [])

    def test_retired_product_cannot_be_sold_but_can_come_back(self):
        order = self.buy("TD-G2:2")
        catalog.retire(self.conn, "TD-G2")
        self.refused("not_on_sale", self.buy, "TD-G2")
        catalog.put_back(self.conn, "TD-G2", 1)
        self.assertEqual(self.stock("TD-G2"), 4)
        self.assertEqual(order["total_cents"], 2000)

    def test_a_new_price_leaves_old_orders_alone(self):
        order = self.buy("TD-G1")
        catalog.set_price(self.conn, "TD-G1", 4500)
        self.assertEqual(order["lines"][0]["paid_cents"], 4000)
        self.assertEqual(self.buy("TD-G1")["total_cents"], 4500)
        self.refused("bad_amount", catalog.set_price, self.conn, "TD-G1", 0)

    def test_low_stock(self):
        self.assertEqual([r["sku"] for r in catalog.low_stock(self.conn)], ["TD-G3"])

    def test_unknown_sku(self):
        self.assertEqual(self.refused("no_such_product", catalog.get, self.conn, "TD-X").details, {"sku": "TD-X"})


class TheRealFile(ShopTest):
    def test_it_loads_once(self):
        with open(DATA, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(catalog.load(self.conn, DATA), len(rows))
        self.assertEqual(catalog.load(self.conn, DATA), 0)
        self.assertTrue(all(money.parse(r["price"]) > 0 for r in rows))

    def test_an_unknown_kind_stops_the_load(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "products.csv"
            path.write_text("sku,title,kind,price,weight_g,stock\nTD-Z,Teapot,teapot,5,1,1\n", encoding="utf-8")
            self.refused("bad_product", catalog.load, self.conn, path)


if __name__ == "__main__":
    unittest.main()
