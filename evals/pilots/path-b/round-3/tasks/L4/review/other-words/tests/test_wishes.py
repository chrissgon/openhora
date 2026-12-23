"""Wishes and the shelf, as the desk uses them."""

import json

from tests.helpers import DeskTest


class Wishes(DeskTest):
    def wish(self, family, day="2026-02-03", kind="trousers", size=104, more="", child=1):
        return self.call(f"wish add --family {family} --child {child} --kind {kind} --size {size} {more} --date {day}")["wish"]

    def bring(self, day, kind="trousers", size=104, more="--condition B", room="millgate"):
        return self.call(f"item bring --room {room} --kind {kind} --size {size} {more} --date {day}")

    def states(self, family):
        return [w["state"] for w in self.call(f"wish list --family {family}")["wishes"]]

    def test_from_the_wish_to_the_child(self):
        family = self.family()
        self.assertEqual(self.wish(family, more="--season winter"), "w1")
        brought = self.bring("2026-02-05")
        self.assertEqual((brought["state"], brought["set_aside_for"]), ("set aside", family))
        self.assertEqual(self.call("item list --room millgate")["items"], [])
        lying = self.call("wish shelf --room millgate --date 2026-02-05")["shelf"]
        self.assertEqual(lying, [{"item": "i1", "kind": "trousers", "size": 104, "worth": 3, "family": family, "until": "2026-02-12"}])
        taken = self.call(f"item take --item i1 --family {family} --date 2026-02-12")
        self.assertEqual((taken["paid"], taken["buttons"]), (3, 2))
        self.assertEqual(self.states(family), ["fulfilled"])
        self.assertEqual(self.call("file check")["findings"], [])

    def test_what_is_refused(self):
        family, other = self.family(), self.family("Moss")
        add = f"wish add --family {family} --child 1 --kind %s --size %s --date 2026-02-03"
        self.assertEqual(self.refused(add % ("shoes", 27)), "not-for-wishes")
        self.assertEqual(self.refused(add % ("costume", 104)), "not-for-wishes")
        self.assertEqual(self.refused(add % ("hat", 98)), "size-too-far")
        self.assertEqual(self.refused(add % ("hat", 122)), "size-too-far")
        for size in (104, 110, 116, 104, 110):
            self.call(add % ("hat", size))
        self.assertEqual(self.refused(add % ("hat", 104)), "too-many-wishes")
        self.bring("2026-02-05", kind="hat")
        self.assertEqual(self.refused(f"item take --item i1 --family {other} --date 2026-02-05"), "set-aside")
        self.call("wish withdraw --wish w2 --date 2026-02-05")
        self.assertEqual(self.refused("wish withdraw --wish w2 --date 2026-02-05"), "wish-is-done")
        self.assertEqual(self.refused("wish withdraw --wish w77 --date 2026-02-05"), "not-there")

    def test_who_comes_first(self):
        early, late = self.family(), self.family("Moss")
        self.wish(early, "2026-02-01", kind="hat")
        self.wish(early, "2026-02-01")
        self.wish(late, "2026-02-04")
        self.bring("2026-02-05", kind="hat")
        self.assertEqual(self.bring("2026-02-19")["set_aside_for"], late)
        self.assertEqual(self.bring("2026-02-20")["set_aside_for"], early)

    def test_the_fifteenth_day(self):
        early, late = self.family(), self.family("Moss")
        self.wish(early, "2026-02-01", kind="hat")
        self.wish(early, "2026-02-01")
        self.wish(late, "2026-02-04")
        self.bring("2026-02-05", kind="hat")
        self.assertEqual(self.bring("2026-02-20")["set_aside_for"], early)

    def test_nobody_comes(self):
        family, other = self.family(), self.family("Moss")
        self.wish(family, "2026-03-03")
        self.wish(other, "2026-03-05")
        self.bring("2026-03-07")
        tidy = "wish tidy --date "
        self.assertEqual(self.call(tidy + "2026-03-21"), {"lapsed": [], "set_aside": []})
        self.assertEqual(self.call(tidy + "2026-03-22"), {"lapsed": ["i1"], "set_aside": ["i1"]})
        self.assertEqual((self.states(family), self.states(other)), (["open"], ["set aside"]))
        self.bring("2026-03-24")
        self.call(tidy + "2026-05-30")
        self.assertEqual(self.states(family), ["closed"])

    def test_withdrawing_and_leaving_pass_the_piece_on(self):
        names = [self.family(name) for name in ("Teller", "Moss", "Lark")]
        for name in names:
            self.wish(name)
        self.bring("2026-02-05")
        self.call("wish withdraw --wish w1 --date 2026-02-05")
        self.assertEqual(self.states(names[1]), ["set aside"])
        self.call(f"family leave --family {names[1]} --date 2026-02-07")
        self.assertEqual(self.states(names[2]), ["set aside"])
        self.assertNotIn(names[1], json.dumps(json.loads(self.file.read_text())["wishes"]))

    def test_broken_and_back(self):
        family, other = self.family(), self.family("Moss")
        self.wish(family, "2026-02-03")
        self.wish(other, "2026-02-04")
        self.bring("2026-02-05")
        self.call("item remove --item i1 --why broken --date 2026-02-05")
        self.assertEqual(self.bring("2026-02-07")["set_aside_for"], family)
        self.call(f"item take --item i2 --family {family} --date 2026-02-07")
        self.assertEqual(self.call("item back --item i2 --date 2026-02-10")["set_aside_for"], other)

    def test_too_few_buttons(self):
        family = self.family()
        self.wish(family, kind="snowsuit")
        self.bring("2026-02-05", kind="snowsuit")
        self.assertEqual(self.refused(f"item take --item i1 --family {family} --date 2026-02-07"), "not-enough-buttons")
        self.assertEqual(self.states(family), ["set aside"])

    def test_a_file_from_before(self):
        family = self.family()
        data = json.loads(self.file.read_text())
        del data["wishes"], data["next"]["wish"]
        data["version"] = 3
        self.file.write_text(json.dumps(data))
        self.assertEqual(self.wish(family), "w1")

    def test_the_paper_list_goes_to_the_shelf_too(self):
        family = self.family()
        self.wish(family)
        path = self.file.parent / "list.txt"
        path.write_text(f"10:35  gift trousers 104 B winter\n11:00  {family} took i1\n")
        self.assertEqual(self.call(f"room paper --room millgate --file {path} --date 2026-02-05")["not_done"], [])
        self.assertEqual(self.states(family), ["fulfilled"])
