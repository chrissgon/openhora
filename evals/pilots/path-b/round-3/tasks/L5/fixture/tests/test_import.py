import tempfile
import unittest
from pathlib import Path

from skepwise import importing, inspections
from tests.helper import BookTest


class Import(BookTest):
    def file(self, text, encoding="utf-8"):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "file.csv"
        path.write_text(text, encoding=encoding)
        return path

    def test_weights(self):
        path = self.file("hive,day,kg\nH-001,2026-06-01,31.4\nH-001,2026-06-02, 32.0 \n")
        self.assertEqual(importing.weights_file(self.book, path), {"imported": 2, "refused": []})
        self.assertEqual([float(r["kg"]) for r in self.book.weights], [31.4, 32.0])

    def test_semicolons_other_columns_any_order(self):
        path = self.file("battery;kg;Hive;DAY\n98%;31;H-001;2026-06-01\n", "utf-8-sig")
        self.assertEqual(importing.weights_file(self.book, path)["imported"], 1)

    def test_a_row_that_is_refused_does_not_stop_the_others(self):
        path = self.file("hive,day,kg\nH-009,2026-06-01,31\nH-001,2026-06-31,31\nH-001,2026-06-01,heavy\nH-001,2026-06-01,300\nH-001,2026-06-01,31\n"
                         "H-001,2026-06-01,31\n")
        found = importing.weights_file(self.book, path)
        self.assertEqual(found["imported"], 1)
        self.assertEqual([(r["line"], r["error"]) for r in found["refused"]],
                         [(2, "no_such_hive"), (3, "bad_date"), (4, "bad_number"), (5, "bad_weight"), (7, "weighed_before")])

    def test_inspections(self):
        path = self.file("hive;day;queen_seen;brood_frames;food_kg;note\nH-001;2026-06-01;yes;6;8.5;saw eggs\nH-002;2026-06-01;;;;\n")
        self.assertEqual(importing.inspections_file(self.book, path)["imported"], 2)
        self.assertEqual(inspections.listed(self.book, self.red)[0]["food_kg"], 8.5)
        self.assertEqual(inspections.listed(self.book, self.blue)[0]["brood_frames"], 0)

    def test_a_file_that_is_no_file(self):
        self.assertEqual(self.refused("bad_file", importing.weights_file, self.book, self.file("hive,day\nH-001,2026-06-01\n")), {"missing": ["kg"]})
        self.refused("bad_file", importing.weights_file, self.book, "/nowhere/file.csv")


if __name__ == "__main__":
    unittest.main()
