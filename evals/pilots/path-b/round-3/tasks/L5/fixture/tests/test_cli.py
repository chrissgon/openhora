import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import skepwise
from skepwise import dates
from skepwise.book import COLUMNS
from skepwise.cli import main

DEMO = Path(__file__).parent.parent / "samples" / "demo-book"


class Commands(unittest.TestCase):
    """The commands as the screens call them, with a folder on the disk."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(dates.set_today, None)
        self.folder = Path(folder.name) / "book"

    def do(self, *words, day="2026-10-20", code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--book", str(self.folder), "--today", day, *words]), code, out.getvalue())
        return json.loads(out.getvalue())

    def test_version(self):
        self.assertEqual(self.do("version"), {"version": skepwise.__version__})

    def test_a_first_evening(self):
        self.assertEqual(self.do("apiary", "list", code=2)["error"], "no_book")
        self.do("init", "Oda Lund")
        self.assertEqual(self.do("init", "Oda Lund", code=2)["error"], "book_exists")
        self.assertEqual(self.do("apiary", "add", "Orchard", "--place", "Dunmarrow")["id"], "A-001")
        self.do("hive", "add", "Red", "A-001", "--day", "2026-04-06")
        self.do("queen", "H-001", "2025", "--marked")
        self.do("inspect", "H-001", "--queen", "--brood", "6", "--food", "8")
        self.do("feed", "H-001", "fondant", "2.5")
        self.do("harvest", "H-001", "21.5", "--day", "2026-07-24")
        hive = self.do("hive", "show", "H-001")
        self.assertEqual((hive["queen"]["colour"], hive["last_inspection"]), ("blue", "2026-10-20"))
        self.assertIn("Dunmarrow", self.do("label", "V-001")["text"])
        self.assertEqual({p.name for p in self.folder.iterdir()}, {"book.json", *(f"{t}.csv" for t in COLUMNS)})

    def test_a_refusal_writes_nothing(self):
        shutil.copytree(DEMO, self.folder)
        before = {p.name: p.read_bytes() for p in self.folder.iterdir()}
        self.assertEqual(self.do("harvest", "H-004", "5", code=2)["error"], "hive_is_closed")
        self.assertEqual(self.do("weigh", "H-001", "12,5", code=2)["error"], "bad_number")
        for look in (("report", "2026"), ("reminders",), ("checkup",), ("hive", "show", "H-001"), ("harvests",)):
            self.do(*look)
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, before)

    def test_the_demo_book(self):
        shutil.copytree(DEMO, self.folder)
        self.assertEqual(len(self.do("hive", "list")["hives"]), 11)
        self.assertEqual(len(self.do("hive", "list", "--all")["hives"]), 14)
        report = self.do("report", "2026")
        self.assertEqual((report["honey"], report["hives_lost"]), (433.0, 1))

    def test_a_book_without_a_newer_file(self):
        shutil.copytree(DEMO, self.folder)
        (self.folder / "weights.csv").unlink()
        self.assertEqual(self.do("weigh", "H-001", "31.5")["kg"], 31.5)


if __name__ == "__main__":
    unittest.main()
