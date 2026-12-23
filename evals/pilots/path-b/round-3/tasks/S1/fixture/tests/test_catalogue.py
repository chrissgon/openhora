import unittest

from hall import catalogue
from hall.errors import BadInput, NotFound


class Catalogue(unittest.TestCase):
    def test_every_item_can_be_read(self):
        items = catalogue.all_items()
        self.assertIn("shoes", items)
        for item in items.values():
            with self.subTest(item=item.code):
                self.assertGreater(item.day_fee_cents, 0)
                self.assertGreater(item.pieces, 0)
                self.assertIn(item.gear_class, catalogue.CLASSES)

    def test_only_harness_and_helmet_for_children_are_child_safety(self):
        found = [i.code for i in catalogue.all_items().values() if i.gear_class == "child-safety"]
        self.assertEqual(found, ["kids-harness", "kids-helmet"])

    def test_items_come_in_the_order_of_the_catalogue(self):
        codes = [i.code for i in catalogue.parse_items("rope, shoes ,harness")]
        self.assertEqual(codes, ["shoes", "harness", "rope"])

    def test_an_item_appears_once(self):
        with self.assertRaises(BadInput):
            catalogue.parse_items("shoes,shoes")

    def test_nothing_or_unknown(self):
        with self.assertRaises(BadInput):
            catalogue.parse_items(" , ")
        with self.assertRaises(NotFound):
            catalogue.parse_items("shoes,skates")
        with self.assertRaises(NotFound):
            catalogue.item("skates")
