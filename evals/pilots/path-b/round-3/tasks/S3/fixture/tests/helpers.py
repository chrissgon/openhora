"""Shared by the tests: an office with an empty store, and commands as somebody at the counter types them."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from tarsk import cli


class OfficeTest(unittest.TestCase):
    """Every test has its own file with bookings. Nothing is patched: the tests use the commands."""

    MORNING = "TARSK-OUT-20270414-0900"  # a Wednesday in spring
    NEXT_DAY = "TARSK-OUT-20270415-0900"
    ORRIN = "ORRIN-OUT-20270414-1230"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "office.json")

    def text(self, now, *command, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = cli.main(["--store", self.path, "--now", now, *command])
        self.assertEqual(result, code, out.getvalue())
        return out.getvalue()

    def run_json(self, now, *command, code=0):
        return json.loads(self.text(now, *command, code=code))

    def book(self, now="2027-04-01T10:00", sailing=None, adults=2, children=0, *more):
        """Books and gives back the number of the booking."""
        booking = self.run_json(now, "book", "--sailing", sailing or self.MORNING, "--name", "Kit Lorrimer", "--email", "kit@post.example",
                                "--adults", str(adults), "--children", str(children), *more)
        return booking["reference"]
