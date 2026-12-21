from trailhead.catalog import load_hikes
from trailhead.cli import main
from trailhead.export import export_rows

HIKES = "name,day,distance_km,leader\nRidge Loop,2025-06-04,12.5,Mara Vell\nReed Marsh,2025-05-21,6.0,Tomas Reed\n"


def write(tmp_path):
    path = tmp_path / "hikes.csv"
    path.write_text(HIKES, encoding="utf-8")
    return str(path)


def test_load_hikes(tmp_path):
    hikes = load_hikes(write(tmp_path))
    assert [(h.name, h.distance_km) for h in hikes] == [("Ridge Loop", 12.5), ("Reed Marsh", 6.0)]


def test_export_rows_in_date_order(tmp_path):
    rows = export_rows(load_hikes(write(tmp_path)))
    assert rows[0] == ["name", "day", "distance_km", "leader"]
    assert [r[0] for r in rows[1:]] == ["Reed Marsh", "Ridge Loop"]


def test_list_prints_one_line_per_hike(tmp_path, capsys):
    assert main(["list", write(tmp_path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "2025-05-21  Reed Marsh  6.0 km  (Tomas Reed)", "2025-06-04  Ridge Loop  12.5 km  (Mara Vell)"]
