import csv
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from ferry.manifest import export_manifest  # noqa: E402
from ferry.models import Passenger, Sailing  # noqa: E402


def sailing(*passengers):
    return Sailing("North Pier to Gull Island", list(passengers))


def rows_of(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def test_header_row(tmp_path):
    path = tmp_path / "m.csv"
    export_manifest(sailing(Passenger("Ada Quill", "B2", 1250)), str(path))
    assert rows_of(path)[0] == ["name", "seat", "fare"]


def test_one_row_per_passenger_in_seat_order(tmp_path):
    path = tmp_path / "m.csv"
    export_manifest(sailing(Passenger("Ada Quill", "B2", 1250), Passenger("Tomas Reed", "A1", 900)), str(path))
    assert rows_of(path) == [
        ["name", "seat", "fare"],
        ["Tomas Reed", "A1", "9.00"],
        ["Ada Quill", "B2", "12.50"],
    ]


def test_fare_has_two_decimals(tmp_path):
    path = tmp_path / "m.csv"
    export_manifest(sailing(Passenger("Ivo Marsh", "C3", 5), Passenger("Una Fell", "C4", 1000)), str(path))
    assert [row[2] for row in rows_of(path)[1:]] == ["0.05", "10.00"]


def test_names_with_commas_stay_in_one_column(tmp_path):
    path = tmp_path / "m.csv"
    export_manifest(sailing(Passenger("Quill, Ada", "A1", 100)), str(path))
    assert rows_of(path)[1] == ["Quill, Ada", "A1", "1.00"]


def test_empty_sailing_has_only_the_header(tmp_path):
    path = tmp_path / "m.csv"
    export_manifest(sailing(), str(path))
    assert rows_of(path) == [["name", "seat", "fare"]]
