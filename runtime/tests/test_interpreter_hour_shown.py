"""An hour is believed only when the line shows it, and a weekly series starts on the weekday it names (runtime/interpreter.py `_hour_shown` and `_series_day`).

The fault: in a language no time table holds, a line with a day and no hour got an hour the model made up (00:00 or 09:00), and "every Thursday at 8" got the next 8:00, whatever its weekday.
The clock is fixed (Tuesday 2026-10-20 09:00 in the project's zone, as the other time tests) and every expected date is a literal. Offline, no model; invented words.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interpreter_hour_shown.py
"""
from __future__ import annotations

import datetime
import json

import pytest

import interpreter_kit as kit
import phrase_kit as pk
import standin_tree as st
from test_calendar_write import world  # noqa: F401  (the calendar world)
from test_series_cancel import OWNER, clock_and_snapshots, configure

interp = st.load("interpreter")
ops = st.load("ops")
ops_interpret = st.load("ops_interpret")
interpreter_route = st.load("interpreter_route")


@pytest.fixture(autouse=True)
def forget():
    """The interpreter's daily count and its breaker are the process's: what another test left behind is dropped."""
    ops_interpret.forget_all()
    yield
    ops_interpret.forget_all()


def event(span, time_iso, weekday, title):
    return {"v": 1, "kind": "op", "op": "event-create", "slots": {"title": title, "time": span}, "time_iso": time_iso, "weekday": weekday}


def check(line, span, time_iso, weekday, title, now=None):
    return interp.check(event(span, time_iso, weekday, title), line, None, kit.CATALOG, now or kit.NOW, kit.ZONE, kit.ALL_OPS)


def asked(got):
    assert got["kind"] == "clarify" and got["why"] == "time-ask" and got["op"] == "event-create", got


def believed(got, local):
    assert got["kind"] == "op" and got["time"] is not None and got["time"]["local"] == local, got


# --- a day and no hour ---------------------------------------------------------------------------------------------------------------------------------

NO_HOUR = [          # (line, span, title): a day, no hour; 9 January 2027 is a Saturday
    ("Zahnarzt am 9. Januar", "am 9. Januar", "Zahnarzt"),
    ("Zahnarzt am 9.1.", "am 9.1.", "Zahnarzt"),
    ("dentista el 9 de enero", "el 9 de enero", "dentista"),
    ("dentiste le 9 janvier", "le 9 janvier", "dentiste"),
    ("dentista il 9 gennaio", "il 9 gennaio", "dentista"),
]


@pytest.mark.parametrize("line,span,title", NO_HOUR, ids=[r[1] for r in NO_HOUR])
@pytest.mark.parametrize("hour", ["00:00", "09:00"])
def test_a_day_with_no_hour_is_asked_whatever_hour_the_model_gave(line, span, title, hour):
    assert interp.time_source(span, kit.NOW, kit.ZONE, line) == "model", "the case is about a line code cannot read"
    asked(check(line, span, f"2027-01-09T{hour}", "sat", title))


SHOWN = [          # (line, span, time_iso, weekday): the span shows the hour by its shape
    ("Zahnarzt am 9. Januar um 15 Uhr", "am 9. Januar um 15 Uhr", "2027-01-09T15:00", "sat"),
    ("dentista el 9 a las 9", "el 9 a las 9", "2027-01-09T09:00", "sat"),
    ("Zahnarzt morgen 8h15", "morgen 8h15", "2026-10-21T08:15", "wed"),
    ("Zahnarzt morgen 14.30 Uhr", "morgen 14.30 Uhr", "2026-10-21T14:30", "wed"),
    ("Zahnarzt morgen 9 Uhr 30", "morgen 9 Uhr 30", "2026-10-21T09:30", "wed"),
    ("Zahnarzt am 14.11. um 9 Uhr", "am 14.11. um 9 Uhr", "2026-11-14T09:00", "sat"),
]


@pytest.mark.parametrize("line,span,time_iso,weekday", SHOWN, ids=[r[1] for r in SHOWN])
def test_an_hour_the_span_shows_is_believed(line, span, time_iso, weekday):
    believed(check(line, span, time_iso, weekday, line.split()[0]), time_iso)


def test_an_hour_from_1_to_12_is_read_on_both_halves_of_the_day():
    # "a las 5 de la tarde" as 17:00. The whole line is asked today for another reason ("tarde" is also a Portuguese word), so the rule is read here alone.
    for hour, shown in ((17, True), (5, True), (6, False)):
        assert interp._hour_shown("a las 5 de la tarde", datetime.datetime(2026, 10, 21, hour, 0), kit.NOW) is shown, hour


RELATIVE = [          # (line, span, text, time_iso): a span of time from now (Tuesday 2026-10-20 09:00), shown by its number alone
    ("erinnere mich in 2 Stunden an Ana", "in 2 Stunden", "an Ana", "2026-10-20T11:00"),
    ("ricordami tra 3 ore di chiamare Ana", "tra 3 ore", "di chiamare Ana", "2026-10-20T12:00"),
    ("erinnere mich in 90 Minuten an Ana", "in 90 Minuten", "an Ana", "2026-10-20T10:30"),
]


def reminder(line, span, text, time_iso, now=None):
    obj = {"v": 1, "kind": "op", "op": "remind", "slots": {"text": text, "when": span}, "time_iso": time_iso, "weekday": "tue"}
    return interp.check(obj, line, None, kit.CATALOG, now or kit.NOW, kit.ZONE, kit.ALL_OPS)


@pytest.mark.parametrize("line,span,text,time_iso", RELATIVE, ids=[r[1] for r in RELATIVE])
def test_a_time_from_now_is_believed_when_the_span_holds_its_number(line, span, text, time_iso):
    believed(reminder(line, span, text, time_iso), time_iso)
    believed(reminder(line, span, text, time_iso, kit.NOW.replace(second=40)), time_iso)          # the model is shown the minute, the clock has seconds


def test_a_time_from_now_that_is_not_the_number_of_the_span_is_asked():
    line, span, text = RELATIVE[0][:3]
    for time_iso in ("2026-10-20T12:00", "2026-10-20T11:02"):
        got = reminder(line, span, text, time_iso)
        assert got["kind"] == "clarify" and got["why"] == "time-ask", (time_iso, got)


@pytest.mark.parametrize("number,hours,minutes,shown", [(23, 23, 0, True), (24, 24, 0, False), (120, 0, 120, True), (121, 0, 121, False), (0, 0, 0, False)])
def test_a_time_from_now_is_read_only_under_a_day_in_hours_and_two_hours_in_minutes(number, hours, minutes, shown):
    naive = datetime.datetime(2026, 10, 20, 9, 0) + datetime.timedelta(hours=hours, minutes=minutes)
    assert interp._from_now(number, naive, kit.NOW) is shown


def test_an_hour_the_span_does_not_show_is_asked():
    asked(check("Zahnarzt morgen 15 Uhr", "morgen 15 Uhr", "2026-10-21T03:00", "wed", "Zahnarzt"))          # above 12 the number is read one way only
    asked(check("Zahnarzt morgen 8h15", "morgen 8h15", "2026-10-21T08:00", "wed", "Zahnarzt"))          # the minutes the line gives are not the model's to drop


def test_vacuity_without_the_hour_rule_the_made_up_hour_is_believed(monkeypatch):
    monkeypatch.setattr(interp, "_hour_shown", lambda span, naive, now_local: True)
    believed(check("Zahnarzt am 9. Januar", "am 9. Januar", "2027-01-09T09:00", "sat", "Zahnarzt"), "2027-01-09T09:00")


# --- a weekly event starts on its weekday --------------------------------------------------------------------------------------------------------------

SERIES = [          # (line, span): a weekly series on Thursday at 8; the clock is Tuesday, so the first is the 22nd
    ("marca academia todas as quintas às 8h", "todas as quintas às 8h"),          # validate: allow english-only -- the Portuguese line under test
    ("marca academia quintas às 8h", "quintas às 8h"),          # validate: allow english-only -- the Portuguese line under test
    ("book gym every Thursday at 8am", "every Thursday at 8am"),
]


@pytest.mark.parametrize("line,span", SERIES, ids=["todas-as-quintas", "quintas", "every-thursday"])
def test_a_weekly_event_starts_on_the_first_named_weekday_after_now(line, span):
    got = check(line, span, "2026-10-22T08:00", "thu", line.split()[1])
    believed(got, "2026-10-22T08:00")
    assert got["time"]["source"] == "code" and got["time_disagree"] is False
    other = check(line, span, "2026-10-21T08:00", "wed", line.split()[1])          # the model's date is not believed over the line's weekday
    believed(other, "2026-10-22T08:00")
    assert other["time_disagree"] is True


@pytest.mark.parametrize("wall,first", [("2026-10-22 07:00", "2026-10-22T08:00"), ("2026-10-22 09:00", "2026-10-29T08:00")], ids=["before-8", "after-8"])
def test_said_on_its_own_weekday_a_series_starts_today_before_the_hour_and_a_week_later_after_it(wall, first):
    line = "marca academia todas as quintas às 8h"          # validate: allow english-only -- the Portuguese line under test
    believed(check(line, "todas as quintas às 8h", first, "thu", "academia", kit.now_at(wall)), first)          # validate: allow english-only -- the Portuguese line under test


def test_every_thursday_said_on_a_thursday_is_still_asked():
    asked(check("book gym every Thursday at 8am", "every Thursday at 8am", "2026-10-29T08:00", "thu", "gym", kit.now_at("2026-10-22 09:00")))


def test_a_series_that_starts_on_a_later_day_is_still_asked():
    line = "marca academia toda quinta às 8h a partir de amanhã"          # validate: allow english-only -- the Portuguese line under test
    asked(check(line, "toda quinta às 8h", "2026-10-22T08:00", "thu", "academia"))          # validate: allow english-only -- the Portuguese line under test


def test_two_weekdays_are_left_as_they_were():
    line = "marca academia toda segunda e quinta às 8h"          # validate: allow english-only -- the Portuguese line under test
    time = {"local": "2026-10-21T08:00", "source": "code"}
    assert interp._series_day("segunda e quinta às 8h", line, time, kit.NOW, kit.ZONE) is None          # validate: allow english-only -- the Portuguese line under test


# --- through the real seam ------------------------------------------------------------------------------------------------------------------------------

def test_the_phone_says_every_thursday_and_the_first_thursday(world, monkeypatch):
    configure(world, language="en")
    clock_and_snapshots(world, monkeypatch)          # Tuesday 2026-11-03 10:00
    line = "marca academia teste todas as quintas às 8h no google"          # validate: allow english-only -- the Portuguese line under test
    answer = {"v": 1, "kind": "op", "op": "event-create", "slots": {"title": "academia teste", "time": "todas as quintas às 8h", "repeat": "todas as quintas", "service": "google"},          # validate: allow english-only -- the Portuguese words under test
              "time_iso": "2026-11-05T08:00", "weekday": "thu"}
    monkeypatch.setattr(interpreter_route, "complete", lambda *a, **k: {"ok": True, "text": json.dumps(answer), "finish": "stop", "usage": {}, "latency_ms": 5, "upstream": "deepinfra"})
    out = ops.say(world["path"], line, channel="messaging", sender=OWNER)
    assert "resend" in out, out
    card = ops.pending(world["path"], out["resend"])["body"]
    assert pk.said(card, "CARD_CAL_REPEAT_WEEKLY_TH", None), card
    assert pk.said(card, "CARD_CAL_WHEN", None, when="Thu 05/11/2026 08:00-09:00 (America/Sao_Paulo)"), card
