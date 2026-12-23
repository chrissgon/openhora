"""The command line as the tablet uses it: one process for each action, JSON on the way out."""

import io
import json
import os
import tempfile
import unittest

from hall import cli


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = os.path.join(self.folder.name, "store.json")

    def call(self, *words, now="2026-07-14T17:00"):
        out = io.StringIO()
        code = cli.main(["--store", self.store, "--now", now, *words], out)
        return code, out.getvalue()

    def json(self, *words, **more):
        code, text = self.call(*words, **more)
        self.assertEqual(code, 0, text)
        return json.loads(text)

    def test_from_booking_to_return(self):
        member = self.json("member-add", "--name", "Nadja Holm", "--born", "1991-03-08")["id"]
        self.json("waiver-sign", "--member", member)
        rental = self.json("rent", "--member", member, "--items", "shoes,harness", "--start", "2026-07-14")
        self.assertEqual(rental["fee_cents"], 1000)
        self.assertEqual(self.json("handover", "--rental", rental["id"])["status"], "out")
        back = self.json("return", "--rental", rental["id"], now="2026-07-15T10:00")
        self.assertEqual((back["status"], back["late_fee_cents"]), ("returned", 1000))
        self.assertEqual(self.json("rental-show", "--rental", rental["id"]), back)
        self.assertEqual(len(self.json("ledger", "--reference", rental["id"])["lines"]), 2)

    def test_a_refused_action_changes_nothing(self):
        member = self.json("member-add", "--name", "Nadja Holm", "--born", "1991-03-08")["id"]
        with open(self.store, encoding="utf-8") as f:
            before = f.read()
        code, text = self.call("rent", "--member", member, "--items", "skates", "--start", "2026-07-14")
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(text)["error"], "not_found")
        with open(self.store, encoding="utf-8") as f:
            self.assertEqual(f.read(), before)

    def test_texts_are_not_json(self):
        member = self.json("member-add", "--name", "Nadja Holm", "--born", "1991-03-08")["id"]
        self.json("rent", "--member", member, "--items", "shoes", "--start", "2026-07-14")
        self.assertIn("TOTAL", self.call("receipt", "--reference", "R0001")[1])
        self.assertTrue(self.call("message", "--reference", "R0001")[1].startswith("Subject:"))
        self.assertTrue(self.call("export-rentals", "--month", "2026-07")[1].startswith("date;"))

    def test_lists(self):
        self.assertEqual(len(self.json("gear-list")["items"]), 12)
        self.assertEqual(self.json("gear-free", "--item", "rope", "--start", "2026-07-14")["free"], 12)
        self.assertEqual(self.json("course-list", "--level", "third")["courses"][0]["places_left"], 10)

    def test_version_has_three_numbers(self):
        self.assertRegex(self.json("version")["version"], r"^\d+\.\d+\.\d+$")
