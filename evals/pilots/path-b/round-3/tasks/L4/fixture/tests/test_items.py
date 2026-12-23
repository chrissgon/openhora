import unittest

from tests.helpers import DeskTest

BRING = "item bring --room millgate --kind trousers --size 104 --season winter --condition B --date 2026-02-03"


class Items(DeskTest):
    def test_a_piece_goes_from_one_family_to_another(self):
        giver, taker = self.family("Teller"), self.family("Moss")
        brought = self.call(f"{BRING} --family {giver}")
        self.assertEqual(brought, {"item": "i1", "worth": 3, "state": "free", "buttons": 8})
        taken = self.call(f"item take --item i1 --family {taker} --date 2026-02-05")
        self.assertEqual((taken["paid"], taken["buttons"], taken["state"]), (3, 2, "taken"))
        self.assertEqual(self.refused(f"item take --item i1 --family {giver} --date 2026-02-05"), "not-free")

    def test_the_balance_never_goes_below_zero(self):
        family = self.family()
        self.call("item bring --room millgate --kind snowsuit --size 104 --condition A --date 2026-02-03")
        self.assertEqual(self.refused(f"item take --item i1 --family {family} --date 2026-02-03"), "not-enough-buttons")
        self.assertEqual(self.call(f"family show --family {family}")["buttons"], 5)
        self.assertEqual(self.call("item show --item i1")["state"], "free")

    def test_back_within_fourteen_days(self):
        family = self.family()
        self.call(BRING)
        self.call(f"item take --item i1 --family {family} --date 2026-02-05")
        self.assertEqual(self.refused("item back --item i1 --date 2026-02-20"), "too-late")
        self.assertEqual(self.call("item back --item i1 --date 2026-02-19")["state"], "free")
        self.assertEqual(self.call(f"family show --family {family}")["buttons"], 5)

    def test_the_rail_is_sorted_and_shows_what_is_free(self):
        for size, condition in ((110, "B"), (104, "C"), (104, "A")):
            self.call(f"item bring --room millgate --kind jumper --size {size} --condition {condition} --date 2026-02-03")
        self.call("item bring --room quayside --kind jumper --size 104 --condition A --date 2026-02-04")
        self.assertEqual([i["id"] for i in self.call("item list --room millgate")["items"]], ["i3", "i2", "i1"])
        self.call("item remove --item i3 --why broken --date 2026-02-05")
        self.assertEqual([i["id"] for i in self.call("item list --room millgate --size 104")["items"]], ["i2"])

    def test_the_season_all_year_fits_always(self):
        for season in ("winter", "summer", "all-year"):
            self.call(f"item bring --room fenlow --kind hat --size 50 --season {season} --condition A --date 2026-02-06")
        found = self.call("item list --room fenlow --season summer")["items"]
        self.assertEqual([i["id"] for i in found], ["i2", "i3"])

    def test_what_is_refused(self):
        self.assertEqual(self.refused(BRING.replace("trousers", "umbrella")), "unknown-kind")
        self.assertEqual(self.refused(BRING.replace("104", "105")), "unknown-size")
        self.assertEqual(self.refused(BRING.replace("trousers", "shoes")), "unknown-size")
        self.assertEqual(self.refused(BRING.replace("condition B", "condition D")), "unknown-condition")
        self.call(BRING)
        self.assertEqual(self.refused("item remove --item i1 --why ugly --date 2026-02-03"), "unknown-reason")

    def test_a_label_does_not_say_who_brought_it(self):
        family = self.family()
        self.call(f"{BRING} --family {family}")
        text = self.call("item label --item i1")["label"]
        self.assertIn("TROUSERS  104", text)
        self.assertNotIn(family, text)


if __name__ == "__main__":
    unittest.main()
