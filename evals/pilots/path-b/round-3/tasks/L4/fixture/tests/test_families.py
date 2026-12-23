import unittest

from tests.helpers import DeskTest


class Families(DeskTest):
    def test_everybody_begins_with_five_buttons(self):
        self.assertEqual(self.call("family join --name Teller --room quayside --date 2026-02-04"), {"family": "F001", "buttons": 5})

    def test_children_are_numbered_within_the_family(self):
        number = self.family()
        second = self.call(f"family child --family {number} --first-name Bo --born 2024-11 --size 80 --date 2026-02-03")
        self.assertEqual(second["child"], 2)
        self.assertEqual([c["size"] for c in self.call(f"family show --family {number}")["children"]], [104, 80])

    def test_a_child_grows(self):
        number = self.family()
        self.assertEqual(self.call(f"family size --family {number} --child 1 --size 110 --date 2026-02-03")["size"], 110)
        self.assertEqual(self.refused(f"family size --family {number} --child 2 --size 110 --date 2026-02-03"), "not-there")

    def test_what_is_refused(self):
        self.assertEqual(self.refused("family join --name Teller --room harbour --date 2026-02-04"), "not-there")
        self.assertEqual(self.refused("family join --name Teller --room fenlow --mail teller --date 2026-02-04"), "bad-mail")
        number = self.family()
        for born, size, code in (("2027-01", 98, "bad-month"), ("last-year", 98, "bad-month"), ("2023-01", 97, "unknown-size")):
            line = f"family child --family {number} --first-name Bo --born {born} --size {size} --date 2026-02-03"
            self.assertEqual(self.refused(line), code)

    def test_a_number_is_never_given_twice(self):
        first = self.family()
        self.call(f"family leave --family {first} --date 2026-02-03")
        self.assertEqual(self.refused(f"family show --family {first}"), "not-there")
        self.assertNotEqual(self.family(), first)

    def test_nothing_of_a_name_stays_when_a_family_leaves(self):
        number = self.family(name="Quandrill")
        self.call(f"family leave --family {number} --date 2026-02-03")
        text = self.file.read_text(encoding="utf-8")
        self.assertNotIn("Quandrill", text)
        self.assertNotIn("Kim", text)


if __name__ == "__main__":
    unittest.main()
