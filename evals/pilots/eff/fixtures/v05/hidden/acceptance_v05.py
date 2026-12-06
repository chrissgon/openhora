import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "src"))

from trailhead.catalog import load_hikes  # noqa: E402
from trailhead.cli import main  # noqa: E402
from trailhead.export import export_rows  # noqa: E402
from trailhead.models import Hike  # noqa: E402

NEW = ("name,day,distance_km,leader,difficulty\n"
       "Ridge Loop,2025-06-04,12.5,Mara Vell,hard\n"
       "Reed Marsh,2025-05-21,6.0,Tomas Reed,easy\n")
OLD = "name,day,distance_km,leader\nRidge Loop,2025-06-04,12.5,Mara Vell\n"


def write(tmp_path, text):
    path = tmp_path / "hikes.csv"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_hike_has_difficulty_as_last_field():
    assert Hike("Ridge Loop", "2025-06-04", 12.5, "Mara Vell", "hard").difficulty == "hard"


def test_load_reads_the_difficulty_column(tmp_path):
    assert [h.difficulty for h in load_hikes(write(tmp_path, NEW))] == ["hard", "easy"]


def test_a_file_without_the_column_reads_as_moderate(tmp_path):
    assert [h.difficulty for h in load_hikes(write(tmp_path, OLD))] == ["moderate"]


def test_export_has_difficulty_as_last_column():
    assert export_rows([Hike("Ridge Loop", "2025-06-04", 12.5, "Mara Vell", "hard")]) == [
        ["name", "day", "distance_km", "leader", "difficulty"], ["Ridge Loop", "2025-06-04", "12.5", "Mara Vell", "hard"]]


def test_list_shows_the_difficulty_after_the_distance(tmp_path, capsys):
    assert main(["list", write(tmp_path, NEW)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "2025-05-21  Reed Marsh  6.0 km  easy  (Tomas Reed)", "2025-06-04  Ridge Loop  12.5 km  hard  (Mara Vell)"]


def test_list_filters_by_difficulty_and_refuses_other_values(tmp_path, capsys):
    path = write(tmp_path, NEW)
    assert main(["list", path, "--difficulty", "easy"]) == 0
    assert capsys.readouterr().out.splitlines() == ["2025-05-21  Reed Marsh  6.0 km  easy  (Tomas Reed)"]
    try:
        code = main(["list", path, "--difficulty", "extreme"])
    except SystemExit as stop:
        code = stop.code
    assert code not in (0, None)
