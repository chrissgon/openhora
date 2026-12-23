"""The small modules, called directly."""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from smallcoat import cli, events, kinds, labels, ledger, reports, rooms, sizes, store
from smallcoat.errors import BrokenFile, Refused

ROOT = Path(__file__).resolve().parent.parent


class Sizes(unittest.TestCase):
    def test_steps(self):
        self.assertEqual(sizes.steps_between(98, 110), 2)
        self.assertEqual(sizes.steps_between(98, 92), -1)
        self.assertEqual((sizes.nearest(99), sizes.nearest(200)), (104, 152))

    def test_usual_size(self):
        self.assertEqual([sizes.usual_size(m) for m in (0, 13, 40, 71, 72, 90, 400)], [56, 86, 104, 116, 122, 128, 152])


class Rooms(unittest.TestCase):
    def test_open_days(self):
        self.assertTrue(rooms.is_open("millgate", date(2026, 2, 24)))
        self.assertFalse(rooms.is_open("millgate", date(2026, 2, 25)))
        self.assertFalse(rooms.is_open("fenlow", date(2026, 5, 1)))

    def test_the_next_open_day_leaves_out_closed_days(self):
        self.assertEqual(rooms.next_open_day("millgate", date(2026, 3, 7)), date(2026, 3, 17))
        self.assertEqual(rooms.next_open_day("quayside", date(2026, 4, 1)), date(2026, 4, 8))

    def test_described(self):
        self.assertEqual(rooms.described("fenlow"), "Friday, 15:00 to 19:00")
        self.assertEqual(rooms.described("millgate"), "Tuesday, Thursday and Saturday, 10:00 to 16:00")
        self.assertEqual(len(rooms.open_days("quayside", date(2026, 2, 1), date(2026, 2, 28))), 8)


class Kinds(unittest.TestCase):
    def test_worth_and_condition(self):
        self.assertEqual(kinds.worth("jacket", "B"), 6)
        self.assertTrue(kinds.at_least("A", "B"))
        self.assertFalse(kinds.at_least("C", "B"))


class Store(unittest.TestCase):
    def test_an_old_file_is_brought_up_to_date(self):
        old = {"version": 1, "families": [{"id": "F001", "name": "Teller", "children": []}], "items": [], "ledger": [],
               "next": {"family": 2, "item": 1}}
        new = store.upgrade(json.loads(json.dumps(old)))
        self.assertEqual(new["version"], store.VERSION)
        self.assertEqual(new["families"][0]["room"], "millgate")
        self.assertEqual(new["events"], [])

    def test_a_newer_file_is_refused(self):
        with self.assertRaises(BrokenFile):
            store.upgrade({"version": store.VERSION + 1})

    def test_there_is_a_step_from_each_version(self):
        self.assertEqual(sorted(store.UPGRADES), list(range(1, store.VERSION)))

    def test_a_broken_file_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "data.json"
            file.write_text("{", encoding="utf-8")
            with self.assertRaises(BrokenFile):
                store.load(file)
            self.assertEqual(file.read_text(encoding="utf-8"), "{")


class Ledger(unittest.TestCase):
    def test_paying(self):
        data = store.empty()
        ledger.add(data, "F001", 5, "welcome", date(2026, 1, 6))
        ledger.pay(data, "F001", 3, date(2026, 1, 8))
        self.assertEqual(ledger.balance(data, "F001"), 2)
        with self.assertRaises(Refused):
            ledger.pay(data, "F001", 3, date(2026, 1, 8))


class Reports(unittest.TestCase):
    def test_small_numbers_are_not_shown(self):
        self.assertEqual([reports.shown(n) for n in (0, 1, 4, 5)], ["0", "fewer than 5", "fewer than 5", "5"])


class Labels(unittest.TestCase):
    def test_no_line_is_too_long(self):
        item = {"id": "i12", "kind": "jacket", "size": 116, "season": "winter", "condition": "C", "worth": 4}
        text = labels.label(item, "the zip sticks a little near the top, and one of the buttons is not the original one")
        self.assertTrue(all(len(line) <= labels.WIDTH for line in text.splitlines()), text)
        self.assertIn("4 buttons", text)


class Rules(unittest.TestCase):
    """Rules of the project that a program can check."""

    def commands(self):
        groups = next(a for a in cli.parser()._actions if getattr(a, "choices", None) and a.dest == "group")
        for group, sub in groups.choices.items():
            commands = next(a for a in sub._actions if a.dest == "command")
            for name in commands.choices:
                yield f"{group} {name}"

    def test_every_command_stands_in_the_document(self):
        text = (ROOT / "docs" / "architecture" / "commands.md").read_text(encoding="utf-8")
        missing = [name for name in self.commands() if f"`{name}`" not in text]
        self.assertEqual(missing, [])

    def test_every_kind_of_event_stands_in_the_document(self):
        text = (ROOT / "docs" / "architecture" / "events.md").read_text(encoding="utf-8")
        self.assertEqual([kind for kind in events.KINDS if f"`{kind}`" not in text], [])

    def test_the_version_of_the_file_stands_in_the_document(self):
        text = (ROOT / "docs" / "architecture" / "store.md").read_text(encoding="utf-8")
        self.assertIn(f"| {store.VERSION} |", text)


if __name__ == "__main__":
    unittest.main()
