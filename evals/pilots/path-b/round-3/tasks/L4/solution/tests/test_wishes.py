"""The rules of the wishes, as the desk sees them. The numbers R-.. are those of docs/product/wishes.md."""

import json
import unittest

from smallcoat import store
from tests.helpers import DeskTest


class WishTest(DeskTest):
    def wish(self, family, day="2026-02-03", more="", kind="trousers", size=104, child=1):
        line = f"wish add --family {family} --child {child} --kind {kind} --size {size} --date {day} {more}"
        return self.call(line)["wish"]

    def bring(self, day="2026-02-05", kind="trousers", size=104, season="winter", condition="B", room="millgate", family=None):
        line = f"item bring --room {room} --kind {kind} --size {size} --season {season} --condition {condition} --date {day}"
        return self.call(line + (f" --family {family}" if family else ""))

    def states(self, family):
        return [entry["state"] for entry in self.call(f"wish list --family {family}")["wishes"]]


class Leaving(WishTest):
    def test_a_wish_is_on_the_list(self):
        family = self.family()
        self.assertEqual(self.wish(family, more="--season winter --condition B"), "w1")
        self.assertEqual(self.call(f"wish list --family {family}")["wishes"], [
            {"wish": "w1", "child": 1, "kind": "trousers", "size": 104, "season": "winter", "condition": "B", "state": "open"}])

    def test_five_for_each_child(self):  # R-03
        family = self.family()
        self.call(f"family child --family {family} --first-name Bo --born 2023-01 --size 92 --date 2026-02-03")
        for _ in range(5):
            self.wish(family)
        line = f"wish add --family {family} --child 1 --kind hat --size 104 --date 2026-02-03"
        self.assertEqual(self.refused(line), "too-many-wishes")
        self.wish(family, child=2, size=92)
        self.call("wish withdraw --wish w1 --date 2026-02-03")
        self.call(line)

    def test_two_sizes_ahead(self):  # R-04
        family = self.family(size=86)
        for size, allowed in ((80, False), (86, True), (92, True), (98, True), (104, False)):
            line = f"wish add --family {family} --child 1 --kind shirt --size {size} --date 2026-02-03"
            if allowed:
                self.call(line)
            else:
                self.assertEqual(self.refused(line), "size-too-far")

    def test_what_nobody_can_wish_for(self):  # R-28
        family = self.family()
        for kind in ("shoes", "costume"):
            line = f"wish add --family {family} --child 1 --kind {kind} --size 104 --date 2026-02-03"
            self.assertEqual(self.refused(line), "not-for-wishes")

    def test_other_mistakes(self):
        family = self.family()
        for more, code in (("--child 2 --kind hat --size 104", "not-there"), ("--child 1 --kind sock --size 104", "unknown-kind"),
                           ("--child 1 --kind hat --size 105", "unknown-size"), ("--child 1 --kind hat --size 104 --condition D", "unknown-condition"),
                           ("--child 1 --kind hat --size 104 --season all-year", "unknown-season")):
            self.assertEqual(self.refused(f"wish add --family {family} {more} --date 2026-02-03"), code)


class ComingIn(WishTest):
    def test_the_answer_says_rail_or_shelf(self):  # R-07
        family = self.family()
        self.wish(family)
        self.assertEqual(self.bring(), {"item": "i1", "worth": 3, "state": "set aside", "set_aside_for": family})
        self.assertEqual(self.bring(), {"item": "i2", "worth": 3, "state": "free"})
        self.assertEqual([i["id"] for i in self.call("item list --room millgate")["items"]], ["i2"])

    def test_what_fits(self):  # R-02, R-07
        family = self.family()
        self.wish(family, more="--season winter --condition B")
        for other in ({"size": 110}, {"kind": "jumper"}, {"season": "summer"}, {"condition": "C"}, {"room": "quayside", "day": "2026-02-04"}):
            self.assertEqual(self.bring(**other)["state"], "free", other)
        self.assertEqual(self.bring(season="all-year", condition="A")["state"], "set aside")

    def test_what_hangs_there_already_and_ones_own_things(self):
        family = self.family()
        self.bring()
        self.wish(family)
        self.assertEqual(self.states(family), ["open"])
        self.assertEqual(self.bring(family=family)["state"], "free")

    def test_the_one_that_has_waited_longest(self):
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(second, day="2026-02-03")
        self.wish(first, day="2026-02-04")
        self.assertEqual(self.bring()["set_aside_for"], second)

    def test_whoever_just_had_something_comes_after_the_others(self):  # R-08
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(first, kind="jumper")
        self.wish(first)
        self.wish(first)
        self.wish(second, day="2026-02-12")
        self.bring(kind="jumper", day="2026-02-05")
        self.assertEqual(self.bring(day="2026-02-14")["set_aside_for"], second)
        # Nobody else is waiting: behind the others does not mean out of it.
        self.assertEqual(self.bring(day="2026-02-14")["set_aside_for"], first)

    def test_after_fourteen_days_the_day_of_the_wish_counts_again(self):
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(first, kind="jumper")
        self.wish(first)
        self.wish(second, day="2026-02-12")
        self.bring(kind="jumper", day="2026-02-05")
        self.call(f"item take --item i1 --family {first} --date 2026-02-07")
        self.assertEqual(self.bring(day="2026-02-21")["set_aside_for"], first)


class OnTheShelf(WishTest):
    def shelf(self, day, room="millgate"):
        return self.call(f"wish shelf --room {room} --date {day}")["shelf"]

    def test_until_the_third_opening_day(self):  # R-10
        family = self.family()
        self.wish(family)
        self.bring(day="2026-02-26")
        self.assertEqual(self.shelf("2026-02-26"), [
            {"item": "i1", "kind": "trousers", "size": 104, "worth": 3, "family": family, "until": "2026-03-05"}])

    def test_closed_days_do_not_count(self):
        self.wish(self.family())
        self.bring(day="2026-03-07")
        self.assertEqual(self.shelf("2026-03-07")[0]["until"], "2026-03-21")
        self.wish(self.family(room="fenlow"))
        self.bring(day="2026-04-24", room="fenlow")
        self.assertEqual(self.shelf("2026-04-24", "fenlow")[0]["until"], "2026-05-22")

    def test_paying_when_it_is_fetched(self):  # R-13
        family, other = self.family("Teller"), self.family("Moss")
        self.wish(family, kind="snowsuit")
        self.bring(kind="snowsuit", condition="A")
        self.assertEqual(self.call(f"family show --family {family}")["buttons"], 5)
        self.assertEqual(self.refused(f"item take --item i1 --family {other} --date 2026-02-07"), "set-aside")
        self.assertEqual(self.refused(f"item take --item i1 --family {family} --date 2026-02-07"), "not-enough-buttons")
        self.assertEqual(self.states(family), ["set aside"])
        self.bring(kind="jacket", condition="A", family=family, day="2026-02-07")
        taken = self.call(f"item take --item i1 --family {family} --date 2026-02-07")
        self.assertEqual((taken["paid"], taken["buttons"]), (10, 3))
        self.assertEqual(self.states(family), ["fulfilled"])

    def test_nobody_came(self):  # R-11
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(first, day="2026-02-03")
        self.wish(second, day="2026-02-04")
        self.bring(day="2026-02-05")  # until 12 February
        self.assertEqual(self.call("wish tidy --date 2026-02-12"), {"lapsed": [], "set_aside": []})
        self.assertEqual(self.call("wish tidy --date 2026-02-13"), {"lapsed": ["i1"], "set_aside": ["i1"]})
        self.assertEqual((self.states(first), self.states(second)), (["open"], ["set aside"]))
        # The second one lets it lie as well. The first one does not get the same piece again.
        self.assertEqual(self.call("wish tidy --date 2026-03-03"), {"lapsed": ["i1"], "set_aside": []})
        self.assertEqual(self.call("item show --item i1")["state"], "free")

    def test_the_second_time_it_is_closed(self):
        family = self.family()
        self.wish(family)
        self.bring(day="2026-02-05")
        self.bring(day="2026-02-17")
        self.assertEqual(self.states(family), ["set aside"])
        self.call("wish tidy --date 2026-02-28")
        self.assertEqual(self.states(family), ["closed"])

    def test_it_does_not_matter_if_somebody_forgets_to_tidy(self):
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(first)
        self.bring(day="2026-02-05")
        self.call(f"item take --item i1 --family {second} --date 2026-02-14")
        self.assertEqual(self.states(first), ["open"])

    def test_withdrawing(self):  # R-06
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(first)
        self.wish(second, day="2026-02-04")
        self.bring()
        self.assertEqual(self.call("wish withdraw --wish w1 --date 2026-02-07"), {"wish": "w1", "state": "withdrawn"})
        self.assertEqual(self.states(second), ["set aside"])
        self.assertEqual(self.refused("wish withdraw --wish w1 --date 2026-02-07"), "wish-is-done")

    def test_a_broken_piece_costs_nobody_a_place(self):  # R-12
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(first)
        self.wish(second, day="2026-02-04")
        self.bring()
        self.call("item remove --item i1 --why broken --date 2026-02-07")
        self.assertEqual(self.bring(day="2026-02-07")["set_aside_for"], first)

    def test_a_piece_that_comes_back_is_a_piece_that_comes_in(self):
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(first)
        self.wish(first)
        self.bring()
        self.call(f"item take --item i1 --family {first} --date 2026-02-07")
        self.wish(second, day="2026-02-07")
        self.assertEqual(self.call("item back --item i1 --date 2026-02-10"), {"item": "i1", "state": "set aside", "set_aside_for": second})

    def test_a_family_leaves(self):  # R-29
        first, second = self.family("Teller"), self.family("Moss")
        self.wish(first)
        self.wish(second, day="2026-02-04")
        self.bring()
        self.call(f"family leave --family {first} --date 2026-02-07")
        self.assertEqual(self.states(second), ["set aside"])
        data = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual([wish["family"] for wish in data["wishes"]], [second])


class WhatOthersSee(WishTest):
    def test_no_names_and_no_places(self):  # R-19, decisions 0005 and 0006
        family = self.family("Quandrill")
        self.wish(family)
        self.bring()
        shelf = json.dumps(self.call("wish shelf --room millgate --date 2026-02-05"))
        events = json.dumps(json.loads(self.file.read_text(encoding="utf-8"))["events"])
        for text in (shelf, events):
            self.assertNotIn("Quandrill", text)
            self.assertNotIn("Kim", text)

    def test_the_check_knows_the_shelf(self):
        self.wish(self.family())
        self.bring()
        self.assertEqual(self.call("file check"), {"version": store.VERSION, "findings": []})


class OldFiles(WishTest):
    def test_a_file_of_version_three(self):
        self.family()
        data = json.loads(self.file.read_text(encoding="utf-8"))
        data["version"] = 3
        del data["wishes"], data["next"]["wish"]
        self.file.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.call("wish list --family F001"), {"family": "F001", "wishes": []})
        self.assertEqual(self.wish("F001"), "w1")


if __name__ == "__main__":
    unittest.main()
