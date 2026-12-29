"""In a list of e-mails a weekday is the last such day, today included; "next" keeps the coming one; the calendar list is as before (issue 1382, runtime/ops_items.py `_range_args`).

E-mails have already come, so "the e-mails of Friday" are of the Friday that passed. The time engine reads the weekday in Portuguese and English; it reads none in Spanish or German,
and code adds no word for them. Offline, no model; invented lines.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_items_weekday.py
"""
from __future__ import annotations

import datetime

import pytest

import standin_tree as st

ops_items = st.load("ops_items")
plan_confirm = st.load("plan_confirm")
ops_natural = st.load("ops_natural")
ops_interpret = st.load("ops_interpret")

ZONE = datetime.timezone(datetime.timedelta(hours=-3))
PT = {"language": "pt-BR"}


def at(day):
    return datetime.datetime.fromisoformat(day + "T09:00").replace(tzinfo=ZONE)


def days_of(line, today, spans=None, previous=None, **more):
    args = ops_items.items_args(line, at(today), previous, spans or {}, **more)
    return args.get("first"), args.get("last")


@pytest.mark.parametrize("today, line, span, day", [
    ("2026-10-19", "me mostra os emails de sexta", "sexta", "2026-10-16"),      # a Monday      # validate: allow english-only -- the Portuguese line under test
    ("2026-10-23", "me mostra os emails de sexta", "sexta", "2026-10-23"),      # the day itself      # validate: allow english-only -- the Portuguese line under test
    ("2026-10-25", "me mostra os emails de sexta", "sexta", "2026-10-23"),      # a Sunday      # validate: allow english-only -- the Portuguese line under test
    ("2027-01-02", "os emails de segunda", "segunda", "2026-12-28"),      # the first days of January      # validate: allow english-only -- the Portuguese line under test
    ("2027-01-04", "show me the emails from friday", "friday", "2027-01-01"),
    ("2026-10-19", "os emails de domingo", "domingo", "2026-10-18"),      # validate: allow english-only -- the Portuguese line under test
    ("2026-10-23", "os emails de segunda", "segunda", "2026-10-19"),      # validate: allow english-only -- the Portuguese line under test
])
@pytest.mark.parametrize("with_slot", [True, False])
def test_a_weekday_of_a_list_of_e_mails_is_the_last_one(today, line, span, day, with_slot):
    assert days_of(line, today, {"day": span} if with_slot else None) == (day, day)


@pytest.mark.parametrize("line, span", [
    ("os emails de sexta que vem", "sexta que vem"),      # validate: allow english-only -- the Portuguese line under test
    ("os emails de sexta que vem", "sexta"),      # validate: allow english-only -- the Portuguese line under test
    ("os emails da próxima sexta", "próxima sexta"),      # validate: allow english-only -- the Portuguese line under test
    ("the emails of next friday", "next friday"),
])
def test_a_weekday_the_person_calls_next_stays_the_coming_one(line, span):
    assert days_of(line, "2026-10-19", {"day": span}) == ("2026-10-23", "2026-10-23")


@pytest.mark.parametrize("line, span", [("los correos del viernes", "viernes"), ("die E-Mails vom Freitag", "Freitag")])      # validate: allow english-only -- the Spanish and German lines under test
def test_a_weekday_the_engine_does_not_read_stays_as_it_was(line, span):
    assert days_of(line, "2026-10-19", {"day": span}) == (None, None)
    assert ops_items.unreadable_filter({"day": span}, at("2026-10-19")) == "NW_ITEMS_MATCH_DAY"


def test_a_day_of_the_month_is_the_last_one_and_other_days_are_as_they_were():
    assert days_of("os emails de amanhã", "2026-10-19") == ("2026-10-20", "2026-10-20")      # validate: allow english-only -- the Portuguese line under test
    assert days_of("os emails do dia 25", "2026-10-19") == ("2026-09-25", "2026-09-25")      # validate: allow english-only -- the Portuguese line under test
    assert days_of("os emails desta semana", "2026-10-19") == ("2026-10-19", "2026-10-25")      # validate: allow english-only -- the Portuguese line under test


MONDAY = "2026-12-28"


@pytest.mark.parametrize("today, span, day", [
    (MONDAY, "09/10", "2026-10-09"), (MONDAY, "28/12", "2026-12-28"), (MONDAY, "31/12", "2025-12-31"), ("2027-01-04", "31/12", "2026-12-31"),
    (MONDAY, "dia 12", "2026-12-12"), (MONDAY, "dia 30", "2026-11-30"), (MONDAY, "12 de outubro", "2026-10-12"),      # validate: allow english-only -- the Portuguese spans
    (MONDAY, "sexta 09/10", "2026-10-09"), (MONDAY, "sexta 09/10/2026", "2026-10-09"), (MONDAY, "09/10/2027", "2027-10-09"),      # validate: allow english-only -- the Portuguese spans
    (MONDAY, "29/02", None), (MONDAY, "quinta 09/10", None), (MONDAY, "de 09/10 a 12/10", None), (MONDAY, "9/10/026", None),      # validate: allow english-only -- the Portuguese spans
])
def test_a_written_date_of_a_list_of_e_mails(today, span, day):
    assert days_of(f"os emails de {span}", today, {"day": span}) == (day, day)      # validate: allow english-only -- the Portuguese line
    assert ops_items.unreadable_filter({"day": span}, at(today), True) == (None if day else "NW_ITEMS_MATCH_DAY")


@pytest.mark.parametrize("span, day", [
    ("12 de outubro de 2025", None), ("October 12, 2025", None), ("09/10 de 2025", None), ("12 de outubro de 2027", None),      # validate: allow english-only -- the Portuguese spans
    ("12 de outubro de 2026", "2026-10-12"), ("October 12, 2026", "2026-10-12"), ("09/10 de 2026", "2026-10-09"),      # validate: allow english-only -- the Portuguese spans
])
def test_a_year_beside_the_date_that_is_not_its_year_is_asked(span, day):
    assert days_of(f"os emails de {span}", MONDAY, {"day": span}) == (day, day)      # validate: allow english-only -- the Portuguese line
    assert ops_items.unreadable_filter({"day": span}, at(MONDAY), True) == (None if day else "NW_ITEMS_MATCH_DAY")
    got = ops_interpret._day_read(span, at(MONDAY))
    assert (got["kind"], got["value"]) == (("day", day) if day else ("unread", None))


@pytest.mark.parametrize("spans", [{"day": "12 de outubro", "target": "orçamento 2025"}, {"target": "orçamento 2025"}, {}])      # validate: allow english-only -- the Portuguese spans
def test_a_year_of_a_subject_does_not_move_the_day(spans):
    line = "os emails de 12 de outubro sobre o orçamento 2025"      # validate: allow english-only -- the Portuguese line
    assert days_of(line, MONDAY, spans) == ("2026-10-12", "2026-10-12")


def test_the_calendar_does_not_read_a_year_beside_the_date():
    assert days_of("minha agenda de 12 de outubro de 2025", MONDAY, {"day": "12 de outubro de 2025"}, default_kind="calendar") == ("2027-10-12", "2027-10-12")      # validate: allow english-only -- the Portuguese line


@pytest.mark.parametrize("span, day", [("09/10", "2027-10-09"), ("dia 12", "2027-01-12"), ("quinta 31/12", "2026-12-31"), ("sexta 09/10", None), ("sexta", "2027-01-01")])      # validate: allow english-only -- the Portuguese spans
def test_a_written_date_of_the_calendar_is_the_coming_one(span, day):
    assert days_of(f"minha agenda de {span}", MONDAY, {"day": span}, default_kind="calendar") == (day, day)      # validate: allow english-only -- the Portuguese line
    assert ops_items.unreadable_filter({"day": span}, at(MONDAY)) == (None if day else "NW_ITEMS_MATCH_DAY")


@pytest.mark.parametrize("span, read", [("sexta", ("weekday", 4)), ("friday", ("weekday", 4)), ("09/10", ("day", "2026-10-09")), ("sexta 25/12", ("day", "2026-12-25")), ("quinta 25/12", ("unread", None))])      # validate: allow english-only -- the Portuguese spans
def test_the_day_of_one_message_is_read_the_same_way(span, read):
    got = ops_interpret._day_read(span, at(MONDAY))
    assert (got["kind"], got["value"]) == read


def test_the_calendar_keeps_the_coming_weekday():
    assert days_of("minha agenda de sexta", "2026-10-19", {"day": "sexta"}, default_kind="calendar") == ("2026-10-23", "2026-10-23")      # validate: allow english-only -- the Portuguese line under test
    assert days_of("não, a de sexta", "2026-10-19", {"day": "sexta"}, {"kind": "calendar"}) == ("2026-10-23", "2026-10-23")      # validate: allow english-only -- the Portuguese line under test


def test_a_correction_of_a_list_of_e_mails_takes_the_last_one():
    old = {"kind": "mail", "first": "2026-10-19", "last": "2026-10-19"}
    assert days_of("não, os de sexta", "2026-10-19", {"day": "sexta"}, old) == ("2026-10-16", "2026-10-16")      # validate: allow english-only -- the Portuguese line under test


def test_the_question_names_the_day_of_the_list(monkeypatch):
    line = "me mostra os emails de sexta"      # validate: allow english-only -- the Portuguese line under test
    monkeypatch.setattr(ops_natural, "_clock", lambda: at("2026-10-19"))
    args = ops_items.items_args(line, at("2026-10-19"), None, {"day": "sexta"})
    asked = plan_confirm.understood({"cfg": PT}, "items", args, "")
    assert "16/10/2026" in asked and "23/10/2026" not in asked


def test_a_next_weekday_inside_the_subject_does_not_move_the_day_of_the_list():
    line = "os emails sobre a próxima sexta de domingo"      # validate: allow english-only -- the Portuguese line under test
    assert days_of(line, "2026-10-19", {"target": "próxima sexta", "day": "domingo"}) == ("2026-10-18", "2026-10-18")      # validate: allow english-only -- the Portuguese spans
