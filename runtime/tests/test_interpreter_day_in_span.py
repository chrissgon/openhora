"""The model's day is believed only when the time span names one day (IX-REVISION, the review of PR 1501, on top of #1465 repair 2). Offline.

`interpreter._time` for a language code has no time table: the model's `time_iso` stands only when the span names the day. A part of the day that is written with a day word ("de la
mañana"), a second day written as a number, a length of days and two days in the span are asked, as before the repair. A negated day ("no el viernes a las 20:30") needs no list of
negations and is accepted: the card shows the date and waits for the person's yes.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interpreter_day_in_span.py
"""
from __future__ import annotations

import datetime
from zoneinfo import ZoneInfo

import pytest

import standin_tree as st

interpreter = st.load("interpreter")

ZONE = "America/Sao_Paulo"
NOW = datetime.datetime(2026, 10, 18, 14, 0, tzinfo=ZoneInfo(ZONE))      # a Sunday
FRIDAY, TOMORROW, SATURDAY = ("2026-10-23", "fri"), ("2026-10-19", "mon"), ("2026-10-24", "sat")


def read(line, span, day, hour):
    time, _, why = interpreter._time(span, line, f"{day[0]}T{hour}", day[1], NOW, ZONE)
    return time["local"] if time else why[0]


@pytest.mark.parametrize("line, span, day, hour", [
    ("cita con Ana a las 10:00 de la mañana en el calendario Casa", "a las 10:00 de la mañana", TOMORROW, "10:00"),
    ("cita con Ana por la mañana a las 10 en el calendario Casa", "por la mañana a las 10", TOMORROW, "10:00"),
    ("cita con Ana en la mañana a las 10 en el calendario Casa", "en la mañana a las 10", TOMORROW, "10:00"),
    ("cita con Ana esta mañana a las 10 en el calendario Casa", "esta mañana a las 10", TOMORROW, "10:00"),
    ("apunta cena con Marta el viernes a las 20:30 el 30 en el calendario Casa", "el viernes a las 20:30 el 30", FRIDAY, "20:30"),
    ("apunta cena con Marta el viernes a las 20:30 el 30 en el calendario Casa", "el viernes a las 20:30", FRIDAY, "20:30"),
    ("note dîner avec Marta vendredi à 20:30 le 1er dans l'agenda Maison", "vendredi à 20:30 le 1er", FRIDAY, "20:30"),
    ("apunta cena con Marta en dos semanas, viernes a las 20:30", "en dos semanas, viernes a las 20:30", FRIDAY, "20:30"),
    ("apunta cena con Marta en dos semanas, viernes a las 20:30", "viernes a las 20:30", FRIDAY, "20:30"),
    ("note dîner avec Marta samedi ou dimanche à 20:30", "samedi ou dimanche à 20:30", SATURDAY, "20:30"),
])
def test_a_span_that_does_not_name_one_day_is_asked(line, span, day, hour):
    assert read(line, span, day, hour) == "time-ask"


@pytest.mark.parametrize("line, span, day, hour", [
    ("apunta cena con Marta el viernes a las 20:30 en el calendario Casa", "el viernes a las 20:30", FRIDAY, "20:30"),
    ("apunta cena con Marta mañana a las 10 en el calendario Casa", "mañana a las 10", TOMORROW, "10:00"),
    ("apunta cena con Marta mañana por la mañana a las 10 en el calendario Casa", "mañana por la mañana a las 10", TOMORROW, "10:00"),
    ("apunta cena con Marta no el viernes a las 20:30", "no el viernes a las 20:30", FRIDAY, "20:30"),      # accepted: the card shows the date and waits for the yes
])
def test_a_span_that_names_one_day_is_still_read(line, span, day, hour):
    assert read(line, span, day, hour) == f"{day[0]}T{hour}"


OCTOBER_30, OCTOBER_23 = ("2026-10-30", "fri"), ("2026-10-23", "fri")


@pytest.mark.parametrize("line, span, day", [
    ("apunta cena con Marta el 30 de octubre a las 10:00 en el calendario Casa", "el 30 de octubre a las 10:00", OCTOBER_30),
    ("apunta cena con Marta del 30 de octubre a las 10:00 en el calendario Casa", "del 30 de octubre a las 10:00", OCTOBER_30),
    ("segna cena con Marta il 30 ottobre alle 10:00 nel calendario Casa", "il 30 ottobre alle 10:00", OCTOBER_30),
    ("Abendessen mit Marta am 23. Oktober um 10:00 im Kalender Haus", "am 23. Oktober um 10:00", OCTOBER_23),
])
def test_a_full_date_is_one_day(line, span, day):
    assert read(line, span, day, "10:00") == f"{day[0]}T10:00"


@pytest.mark.parametrize("span", ["el 30 de octubre", "del 30 de octubre", "il 30 ottobre", "le 30 octobre", "le 30 du octobre", "am 23. Oktober"])
def test_the_article_of_a_full_date_is_no_second_day(span):
    assert interpreter._day_in_span(span, span) is True


def test_zum_and_a_number_is_a_second_day_for_this_rule():
    span = "Freitag um 10:00 zum 30"      # a whole German line with no word of any table takes the older path, which never reaches this rule (a known limit of the decision file)
    assert interpreter._day_in_span(span, span) is False and interpreter._day_in_span("Freitag um 10:00", "Freitag um 10:00") is True


def test_a_french_line_with_a_doubt_of_the_engine_is_still_asked():
    line = "note dîner avec Marta le 30 octobre à 10h00 dans l'agenda Maison"      # asked before the model's day too: `natural_time.doubt` flags the line
    assert interpreter.nt.doubt(line) and read(line, "le 30 octobre à 10h00", OCTOBER_30, "10:00") == "time-ask"


@pytest.mark.parametrize("line, span", [
    ("note dîner avec Marta vendredi à 10:00 du 30 dans l'agenda Maison", "vendredi à 10:00 du 30"),
    ("apunta cena con Marta el viernes a las 10:00 del 30 en el calendario Casa", "el viernes a las 10:00 del 30"),
])
def test_an_article_and_a_number_with_no_month_is_still_a_second_day(line, span):
    assert read(line, span, FRIDAY, "10:00") == "time-ask"


def test_the_hour_code_read_is_not_moved_on_the_branch_of_the_named_day():
    line = "apunta cena con Marta el viernes a las 8:30 en el calendario Casa"
    assert read(line, "el viernes a las 8:30", FRIDAY, "20:30") == "time-ask"
    assert read(line, "el viernes a las 8:30", FRIDAY, "08:30") == "2026-10-23T08:30", "control: the same line with the hour code read"
