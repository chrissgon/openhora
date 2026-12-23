"""Call a command as the desk does, on a data file of its own."""

import io
import json
import tempfile
import unittest
from pathlib import Path

from smallcoat import cli


class DeskTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "data.json"

    def call(self, line, code=0):
        """`line` is what somebody types. Words in quotes are not needed in these tests."""
        out = io.StringIO()
        result = cli.main(["--data", str(self.file), *line.split()], out)
        answer = json.loads(out.getvalue())
        self.assertEqual(result, code, answer)
        return answer

    def refused(self, line):
        """Call a command that has to fail, and return the code of the error."""
        return self.call(line, code=1)["error"]

    def family(self, name="Teller", room="millgate", day="2026-01-06", size=104):
        number = self.call(f"family join --name {name} --room {room} --date {day}")["family"]
        self.call(f"family child --family {number} --first-name Kim --born 2021-05 --size {size} --date {day}")
        return number
