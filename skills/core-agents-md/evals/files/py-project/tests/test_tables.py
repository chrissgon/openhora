from datetime import datetime

from tidepool import next_low_tide


def test_next_low_tide(tmp_path):
    table = tmp_path / "t.csv"
    table.write_text("time,kind\n2026-11-01T04:10,low\n2026-11-01T10:30,high\n")
    assert next_low_tide(str(table), datetime(2038, 11, 1, 0, 0)) == datetime(2038, 11, 1, 4, 10)
