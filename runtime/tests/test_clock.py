"""The runtime's one clock (runtime/clock.py, ADR-1303; runtime-reads REQ-5, NFR-3, AC-5, AC-27, AC-35, EDGE-1, EDGE-2, EDGE-3, EDGE-20): the zone named
from TZ, else from where the local-time file points, else the `Etc/` zone of the offset; the bounds of a local day, 23 or 25 hours long on a day the clock
changes; the local day of a time; all of it resolved again at every call. Offline: TZ is set per test and the local-time file is a file of the test's own.

Run: uv run --with pytest==9.1.1 pytest -q runtime/tests/test_clock.py
"""
from __future__ import annotations

import datetime
import os
import time

import pytest

import standin_tree as st

clock = st.load("clock")

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 11, 28, 13, 0, tzinfo=UTC)


def set_tz(value):
    """TZ set to value (None removes it), and the C library told to read it again."""
    if value is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = value
    time.tzset()


@pytest.fixture(autouse=True)
def machine(monkeypatch, tmp_path):
    """No test reads the machine's own zone: the local-time file is a plain file of the test (not a link into a zone database), and TZ is put back after."""
    kept = os.environ.get("TZ")
    plain = tmp_path / "localtime"
    plain.write_text("not a link\n", encoding="utf-8")
    monkeypatch.setattr(clock, "LOCALTIME", str(plain))
    yield tmp_path
    set_tz(kept)


def link_localtime(monkeypatch, tmp_path, key):
    """The local-time file as a link to <tmp>/db/zoneinfo/<key>, the way a system links /etc/localtime into its zone database."""
    target = tmp_path / "db" / "zoneinfo" / key
    target.parent.mkdir(parents=True)
    target.write_bytes(b"")
    link = tmp_path / "localtime-link"
    link.symlink_to(target)
    monkeypatch.setattr(clock, "LOCALTIME", str(link))


def test_tz_names_the_zone_and_its_offset():                       # AC-5
    set_tz("America/Sao_Paulo")
    assert clock.zone(NOW) == {"zone": "America/Sao_Paulo", "approximate": False, "offset_minutes": -180}
    assert clock.zone()["zone"] == "America/Sao_Paulo"


def test_a_leading_colon_of_tz_is_dropped():
    set_tz(":America/Sao_Paulo")
    assert clock.zone(NOW)["zone"] == "America/Sao_Paulo"


def test_without_tz_the_zone_is_where_the_local_time_file_points(monkeypatch, tmp_path):
    set_tz(None)
    link_localtime(monkeypatch, tmp_path, "Asia/Kolkata")
    assert clock.zone(NOW) == {"zone": "Asia/Kolkata", "approximate": False, "offset_minutes": 330}


def test_a_tz_no_zone_database_knows_gives_way_to_the_local_time_file(monkeypatch, tmp_path):
    set_tz("Mars/Olympus_Mons")
    link_localtime(monkeypatch, tmp_path, "America/Sao_Paulo")
    assert clock.zone(NOW)["zone"] == "America/Sao_Paulo"


def test_no_zone_name_at_utc_minus_3_gives_etc_gmt_plus_3():        # AC-27, EDGE-1
    set_tz("<-03>3")
    assert clock.zone(NOW) == {"zone": "Etc/GMT+3", "approximate": False, "offset_minutes": -180}
    assert clock.day_bounds("2026-11-28") == ("2026-11-28T03:00:00.000000Z", "2026-11-29T03:00:00.000000Z")


def test_no_zone_name_at_plus_5_30_is_approximate_and_the_day_starts_at_local_midnight():   # AC-35, EDGE-1
    set_tz("<+0530>-5:30")
    assert clock.zone(NOW) == {"zone": "Etc/GMT-6", "approximate": True, "offset_minutes": 330}
    assert clock.day_bounds("2026-11-28") == ("2026-11-27T18:30:00.000000Z", "2026-11-28T18:30:00.000000Z")
    assert clock.today(datetime.datetime(2026, 11, 27, 18, 30, tzinfo=UTC)) == "2026-11-28"
    assert clock.today(datetime.datetime(2026, 11, 27, 18, 29, 59, tzinfo=UTC)) == "2026-11-27"


@pytest.mark.parametrize("tz, expected", [
    ("<-0330>3:30", {"zone": "Etc/GMT+4", "approximate": True, "offset_minutes": -210}),
    ("<+0545>-5:45", {"zone": "Etc/GMT-6", "approximate": True, "offset_minutes": 345}),
    ("<+0515>-5:15", {"zone": "Etc/GMT-5", "approximate": True, "offset_minutes": 315}),
    ("<+00>0", {"zone": "Etc/GMT", "approximate": False, "offset_minutes": 0}),
    ("<+14>-14", {"zone": "Etc/GMT-14", "approximate": False, "offset_minutes": 840}),
])
def test_the_fallback_zone_of_each_offset(tz, expected):
    set_tz(tz)
    assert clock.zone(NOW) == expected


def test_a_day_of_a_named_zone_runs_from_local_midnight_to_local_midnight():
    set_tz("America/Sao_Paulo")
    assert clock.day_bounds("2026-11-28") == ("2026-11-28T03:00:00.000000Z", "2026-11-29T03:00:00.000000Z")


@pytest.mark.parametrize("tz, day, bounds, hours", [
    ("America/New_York", "2026-03-08", ("2026-03-08T05:00:00.000000Z", "2026-03-09T04:00:00.000000Z"), 23),
    ("America/New_York", "2026-11-01", ("2026-11-01T04:00:00.000000Z", "2026-11-02T05:00:00.000000Z"), 25),
    ("America/Sao_Paulo", "2018-11-04", ("2018-11-04T03:00:00.000000Z", "2018-11-05T02:00:00.000000Z"), 23),   # midnight itself skipped
])
def test_a_day_the_clock_changes_is_23_or_25_hours_long(tz, day, bounds, hours):   # EDGE-3
    set_tz(tz)
    assert clock.day_bounds(day) == bounds
    start, end = (datetime.datetime.strptime(b, clock.STAMP) for b in bounds)
    assert end - start == datetime.timedelta(hours=hours)


def test_each_event_belongs_to_the_day_of_its_own_time():          # EDGE-20
    set_tz("America/Sao_Paulo")
    started = datetime.datetime(2026, 11, 28, 2, 59, 59, tzinfo=UTC)   # 23:59:59 of 2026-11-27, local
    ended = datetime.datetime(2026, 11, 28, 3, 0, 1, tzinfo=UTC)       # 00:00:01 of 2026-11-28, local
    assert (clock.today(started), clock.today(ended)) == ("2026-11-27", "2026-11-28")
    first, second = clock.day_bounds("2026-11-27"), clock.day_bounds("2026-11-28")
    started_text, ended_text = started.strftime(clock.STAMP), ended.strftime(clock.STAMP)
    assert first[0] <= started_text < first[1] and not second[0] <= started_text < second[1]
    assert second[0] <= ended_text < second[1] and not first[0] <= ended_text < first[1]
    assert first[1] == second[0]


def test_today_without_a_time_is_the_local_day_of_now_across_midnight(monkeypatch):   # the day GET /versions carries (AC-40)
    set_tz("America/Sao_Paulo")
    moments = iter([datetime.datetime(2026, 11, 28, 2, 59, 59, tzinfo=UTC), datetime.datetime(2026, 11, 28, 3, 0, 0, tzinfo=UTC)])
    monkeypatch.setattr(clock, "_utcnow", lambda: next(moments))
    assert clock.today() == "2026-11-27"
    assert clock.today() == "2026-11-28"


def test_the_zone_is_resolved_again_at_every_call():               # EDGE-2
    late = datetime.datetime(2026, 11, 28, 16, 0, tzinfo=UTC)
    set_tz("America/Sao_Paulo")
    assert (clock.zone(late)["zone"], clock.today(late)) == ("America/Sao_Paulo", "2026-11-28")
    set_tz("Asia/Tokyo")
    assert (clock.zone(late)["zone"], clock.today(late)) == ("Asia/Tokyo", "2026-11-29")
    assert clock.day_bounds("2026-11-29") == ("2026-11-28T15:00:00.000000Z", "2026-11-29T15:00:00.000000Z")
    set_tz("<-03>3")
    assert clock.zone(late)["zone"] == "Etc/GMT+3"


@pytest.mark.parametrize("day", ["2026-11-28T00:00", "20261128", "28/11/2026", "", None, "2026-13-01"])
def test_day_bounds_refuses_what_is_not_a_day(day):
    set_tz("America/Sao_Paulo")
    with pytest.raises(ValueError):
        clock.day_bounds(day)
