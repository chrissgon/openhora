import unittest

from shop import clock, pricing, promos
from tests.helper import ShopTest


class Items(ShopTest):
    def test_reading_what_was_typed(self):
        self.assertEqual(pricing.read_items(["td-g1:2", "EV-HEX", "TD-G1"]), [("TD-G1", 3), ("EV-HEX", 1)])
        self.refused("empty_order", pricing.read_items, [])
        for text in ("TD-G1:0", "TD-G1:21", "TD-G1:x", "TD-G1:-1"):
            with self.subTest(text):
                self.refused("bad_quantity", pricing.read_items, [text])


class Quote(ShopTest):
    def quote(self, *items, **options):
        return pricing.quote(self.conn, pricing.read_items(items), **options)

    def test_plain_goods(self):
        price = self.quote("TD-G1", "TD-A1:2")
        self.assertEqual((price["goods_cents"], price["shipping_cents"], price["total_cents"]), (5990, 0, 5990))

    def test_shipping_by_weight(self):
        self.assertEqual(self.quote("TD-G1", ship="home")["shipping_cents"], 495)
        self.assertEqual(self.quote("TD-P1:2", ship="home")["shipping_cents"], 895)

    def test_free_shipping_looks_at_the_goods_after_the_discount(self):
        self.assertEqual(self.quote("TD-G3", ship="home")["shipping_cents"], 0)
        self.assertEqual(self.quote("TD-G3", ship="home", promo="HARVEST10")["shipping_cents"], 495)

    def test_a_ticket_alone_is_not_sent(self):
        self.assertEqual(self.quote("EV-HEX", ship="home")["shipping_cents"], 0)

    def test_promo_is_not_for_tickets(self):
        price = self.quote("TD-G1", "EV-HEX", promo="harvest10")
        self.assertEqual((price["discount_cents"], price["total_cents"]), (400, 5100))
        self.assertEqual([l["paid_cents"] for l in price["lines"]], [3600, 1500])

    def test_discount_is_spread_to_the_cent(self):
        price = self.quote("TD-A1", "TD-A2", "TD-P1", promo="CLUBNIGHT5")
        self.assertEqual(price["discount_cents"], 116)
        self.assertEqual(sum(l["list_cents"] - l["paid_cents"] for l in price["lines"]), 116)

    def test_promo_dates_and_minimum(self):
        self.refused("promo_not_valid_today", self.quote, "TD-G1", promo="WINTER15")
        clock.fix("2026-12-01T00:01")
        self.refused("promo_minimum", self.quote, "TD-G1", promo="WINTER15")
        self.assertEqual(self.quote("TD-G1:2", promo="WINTER15")["discount_cents"], 1200)
        self.refused("no_such_promo", self.quote, "TD-G1", promo="SUMMER99")


class Promos(ShopTest):
    def test_adding_one(self):
        self.assertEqual(promos.add(self.conn, " spring8 ", 8, "2026-11-01", "2026-11-30"), "SPRING8")
        self.assertEqual(promos.discount(self.conn, "spring8", 1000), 80)
        self.refused("promo_exists", promos.add, self.conn, "SPRING8", 5, "2026-11-01", "2026-11-30")
        self.refused("bad_percent", promos.add, self.conn, "HALF", 51, "2026-11-01", "2026-11-30")
        self.refused("bad_date", promos.add, self.conn, "BACK", 5, "2026-11-30", "2026-11-01")


if __name__ == "__main__":
    unittest.main()
