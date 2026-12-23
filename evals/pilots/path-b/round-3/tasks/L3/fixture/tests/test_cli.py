import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import toollib
from toollib import dates
from toollib.cli import main


class Desk(unittest.TestCase):
    """The commands as the desk screen calls them."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(dates.set_today, None)
        self.file = str(Path(folder.name) / "state.json")
        self.assertEqual(self.do("init"), {"tools": 214, "members": 140})

    def do(self, *words, day="2026-11-03", code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--store", self.file, "--today", day, *words]), code, out.getvalue())
        return json.loads(out.getvalue())

    def test_version(self):
        self.assertEqual(self.do("version"), {"version": toollib.__version__})

    def test_a_visit(self):
        self.assertEqual(self.do("borrow", "M-003", "T-001")["loan"], "L-0001")
        self.assertEqual(self.do("member", "show", "M-003")["loans"], ["L-0001"])
        self.assertIn("LOAN L-0001", self.do("print", "loan", "L-0001")["body"])
        self.assertEqual(self.do("return", "L-0001", "--dirty", day="2026-11-12")["charges"][0]["cents"], 500)
        self.assertEqual(self.do("pay", "M-003", "500", day="2026-11-12")["still_open_cents"], 0)

    def test_a_refusal_changes_nothing(self):
        before = Path(self.file).read_text(encoding="utf-8")
        self.assertEqual(self.do("borrow", "M-023", "T-001", code=2)["error"], "membership_ended")
        self.assertEqual(self.do("init", code=2)["error"], "library_exists")
        self.assertEqual(Path(self.file).read_text(encoding="utf-8"), before)

    def test_a_new_member(self):
        self.assertEqual(self.do("member", "join", "Hedda Coster", "hedda@home.example")["member"], "M-141")
        self.assertIn("Hello Hedda Coster", self.do("print", "welcome", "M-141")["body"])

    def test_the_interface_through_the_door_of_the_desk(self):
        answer = self.do("request", "POST", "/v1/loans", '{"member": "M-003", "tool": "T-002"}')
        self.assertEqual((answer["status"], answer["body"]["due_on"]), (201, "2026-11-17"))
        self.assertEqual(self.do("loan", "L-0001")["tool"], "T-002")

    def test_the_morning(self):
        self.do("borrow", "M-003", "T-001")
        self.assertEqual(len(self.do("notices", day="2026-11-15")["messages"]), 1)
        self.assertEqual(self.do("overdue", day="2026-11-19")["overdue"][0]["days_late"], 2)
        self.assertEqual(self.do("report", "late", "--year", "2026")["returned"], 0)


if __name__ == "__main__":
    unittest.main()
