"""The paper list, the check of the file, and the sums of the year."""

import json
import unittest
from datetime import date

from smallcoat import checkup, paperlist, store, yearly
from tests.helpers import DeskTest

PAPER = """
# Millgate, 3 February. The server was gone from 10:20 to 12:00
10:50  F001 took i1
10:35  F002 brought trousers 104 B winter
11.05  gift jumper 98 A
11:10  F002 brought umbrella 98 A
the lady with the red hat took something
"""


class PaperList(DeskTest):
    def enter(self, text):
        path = self.file.parent / "list.txt"
        path.write_text(text, encoding="utf-8")
        return self.call(f"room paper --room millgate --file {path} --date 2026-02-03")

    def test_the_times_decide_and_not_the_lines(self):
        self.family("Teller"), self.family("Moss")
        answer = self.enter(PAPER)
        # i1 was brought at 10:35 and taken at 10:50, although it stands the other way round.
        self.assertEqual([entry["line"] for entry in answer["done"]], [4, 3, 5])
        self.assertEqual(self.call("item show --item i1")["state"], "taken")

    def test_what_does_not_work_comes_back(self):
        self.family("Teller"), self.family("Moss")
        problems = self.enter(PAPER)["not_done"]
        self.assertEqual([(p["line"], p["error"]) for p in problems], [(6, "unknown-kind"), (7, "cannot-read")])

    def test_an_empty_list_to_print(self):
        self.assertEqual(len(paperlist.blank("Fenlow", lines=10).splitlines()), 15)


class CheckUp(DeskTest):
    def test_a_usual_day_leaves_nothing_to_find(self):
        family = self.family()
        for _ in range(3):
            self.call(f"item bring --room millgate --kind hat --size 104 --condition A --family {family} --date 2026-02-03")
        self.call(f"item take --item i1 --family {family} --date 2026-02-03")
        self.call("item remove --item i2 --why lost --date 2026-02-05")
        self.assertEqual(self.call("file check"), {"version": store.VERSION, "findings": []})
        self.call(f"family leave --family {family} --date 2026-02-05")
        self.assertEqual(self.call("file check")["findings"], [])

    def test_it_finds_what_somebody_has_changed_by_hand(self):
        self.family()
        self.call("item bring --room millgate --kind hat --size 104 --condition A --date 2026-02-03")
        data = json.loads(self.file.read_text(encoding="utf-8"))
        data["items"][0]["state"] = "somewhere"
        data["families"][0]["children"][0]["size"] = 105
        data["ledger"].append({"family": "F001", "buttons": -9, "reason": "took", "day": "2026-02-04"})
        data["next"]["item"] = 1
        self.assertEqual([text.split(":")[0] for text in checkup.look(data)], ["F001", "i1", "F001", "next item"])

    def test_a_sentence_in_an_event(self):
        data = store.empty()
        data["events"].append({"kind": "item-came", "day": "2026-02-04", "family": "Mrs. Teller"})
        self.assertEqual(len(checkup.look(data)), 1)


class Yearly(DeskTest):
    def test_the_table(self):
        family = self.family()
        for _ in range(6):
            self.call("item bring --room millgate --kind hat --size 104 --condition A --date 2026-02-03")
        for number in range(1, 6):
            self.call(f"item take --item i{number} --family {family} --date 2026-02-05")
        table = self.call("file year --year 2026")["table"]
        self.assertIn("| Pieces that came | 6 | 0 | 0 |", table)
        self.assertIn("| Taken out of 100 | 83 |", table)
        self.assertIn("| Families joined | fewer than 5 | 0 | 0 |", table)

    def test_a_year_without_anything(self):
        numbers = yearly.figures(store.empty(), 2024)
        self.assertIsNone(yearly.share_taken(numbers))
        self.assertEqual(numbers["came"], 0)


if __name__ == "__main__":
    unittest.main()
