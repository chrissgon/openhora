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

    def test_r204_a_comma_is_a_decimal_sign(self):
        path = self.file("hive;day;kg\nH-001;2026-09-20;24,8\nH-001;2026-09-21;24.9\n")
        self.assertEqual(importing.weights_file(self.book, path), {"imported": 2, "refused": []})
        self.assertEqual([float(r["kg"]) for r in self.book.weights], [24.8, 24.9])

    def test_two_signs_are_not_guessed(self):
        rows = [f"H-001;2026-09-{n};{text}" for n, text in enumerate(("1.250,5", "1,250.5", "1.250.000", "24.8 kg", "24,8,1"), start=10)]
        found = importing.weights_file(self.book, self.file("hive;day;kg\n" + "\n".join(rows) + "\n"))
        self.assertEqual([r["error"] for r in found["refused"]], ["bad_number"] * 5)
        self.assertEqual(self.book.weights, [])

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

    def test_r209_food_with_a_comma(self):
        path = self.file("hive;day;food_kg\nH-001;2026-06-01;4,5\nH-001;2026-06-02;7,5\n")
        self.assertEqual(importing.inspections_file(self.book, path)["refused"], [])
        self.assertEqual([i["food_kg"] for i in inspections.listed(self.book, self.red)], [7.5, 4.5])

    def test_a_file_that_is_no_file(self):
        self.assertEqual(self.refused("bad_file", importing.weights_file, self.book, self.file("hive,day\nH-001,2026-06-01\n")), {"missing": ["kg"]})
        self.refused("bad_file", importing.weights_file, self.book, "/nowhere/file.csv")


if __name__ == "__main__":
    unittest.main()
