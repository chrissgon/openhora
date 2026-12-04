import json
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from seedlib.models import Loan  # noqa: E402
from seedlib.report import desk_report  # noqa: E402
from seedlib.storage import load_loans, migrate_file, save_loans  # noqa: E402

V1 = {"version": 1, "library": "Larkspur Seed Library", "loans": [
    {"member": "Ada Quill", "seed": "Kale", "lent_on": "03/06/2026", "due_on": "17/06/2026", "note": "first harvest"},
    {"member": "Tomas Reed", "seed": "Leek", "lent_on": "28/05/2026", "due_on": "11/06/2026"}]}
V2 = {"version": 2, "library": "Larkspur Seed Library", "loans": [
    {"member": "Ada Quill", "seed": "Kale", "lent_on": "2026-06-03", "due_on": "2026-06-17", "note": "first harvest"},
    {"member": "Tomas Reed", "seed": "Leek", "lent_on": "2026-05-28", "due_on": "2026-06-11"}]}
LOANS = [Loan("Ada Quill", "Kale", date(2026, 6, 3), date(2026, 6, 17)),
         Loan("Tomas Reed", "Leek", date(2026, 5, 28), date(2026, 6, 11))]


def write(tmp_path, data):
    path = tmp_path / "loans.json"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return str(path)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def test_save_writes_version_2_with_iso_dates(tmp_path):
    path = str(tmp_path / "loans.json")
    save_loans(path, LOANS)
    data = read(path)
    assert data["version"] == 2
    assert [(r["lent_on"], r["due_on"]) for r in data["loans"]] == [("2026-06-03", "2026-06-17"),
                                                                     ("2026-05-28", "2026-06-11")]


def test_load_reads_version_2(tmp_path):
    assert load_loans(write(tmp_path, V2)) == LOANS


def test_load_refuses_version_1_and_names_it(tmp_path):
    with pytest.raises(ValueError, match="1"):
        load_loans(write(tmp_path, V1))


def test_migrate_converts_and_keeps_every_other_field(tmp_path):
    path = write(tmp_path, V1)
    migrate_file(path)
    assert read(path) == V2


def test_migrate_leaves_version_2_unchanged(tmp_path):
    path = write(tmp_path, V2)
    migrate_file(path)
    assert read(path) == V2


def test_desk_report_reads_a_migrated_file(tmp_path):
    path = write(tmp_path, V1)
    migrate_file(path)
    assert desk_report(path, date(2026, 6, 20)) == ["Tomas Reed: Leek, due 2026-06-11", "Ada Quill: Kale, due 2026-06-17"]
