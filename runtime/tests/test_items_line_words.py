"""A list of e-mails keeps the words of the person's sender, subject and day out of what code reads from the line (issue 1382, runtime/ops_items.py `items_args`, runtime/plan_confirm.py).

The slots are the model's checked spans of the line, given here by hand. Offline, no model; invented lines.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_items_line_words.py
"""
from __future__ import annotations

import datetime

import pytest

import phrase_kit as pk
import standin_tree as st

ops_items = st.load("ops_items")
plan_confirm = st.load("plan_confirm")

NOW = datetime.datetime(2026, 10, 19, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-3)))
PT = {"language": "pt-BR"}


def test_a_day_inside_the_subject_is_no_day_of_the_list_and_none_of_the_question(monkeypatch):
    line = "os e-mails sobre a viagem de sexta"      # validate: allow english-only -- the Portuguese line under test
    args = ops_items.items_args(line, NOW, None, {"target": "viagem de sexta"})
    assert args["kind"] == "mail" and "first" not in args and "last" not in args
    ops_natural = st.load("ops_natural")
    monkeypatch.setattr(ops_natural, "_clock", lambda: NOW)
    asked = plan_confirm.understood({"cfg": PT}, "items", args, line)
    assert "/10/2026" not in asked and pk.said(asked, "UNDERSTOOD_ITEMS_MAIL_MATCH", PT, words="viagem sexta")


def test_a_calendar_noun_inside_the_subject_leaves_a_list_of_e_mails():
    args = ops_items.items_args("my messages about the meeting", NOW, None, {"target": "the meeting"})
    assert args["kind"] == "mail"


@pytest.mark.parametrize("line, day", [("les mails de la semaine dernière", "semaine dernière"),      # validate: allow english-only -- the French and Portuguese lines under test
                                       ("os e-mails dos últimos três dias", "últimos três dias")])      # validate: allow english-only -- as above
def test_the_words_of_the_day_are_no_count(line, day):
    assert "count" not in ops_items.items_args(line, NOW, None, {"day": day})


def test_an_agenda_decision_on_a_new_line_is_the_calendar_whatever_noun_the_line_holds():
    assert ops_items.items_args("what is there tomorrow? I saw your e-mail", NOW, None, {}, default_kind="calendar")["kind"] == "calendar"


def test_a_new_line_with_a_day_and_no_day_slot_reads_the_day_from_the_line():
    args = ops_items.items_args("liste os e-mails que chegaram hoje", NOW, None, {})      # validate: allow english-only -- the Portuguese line under test
    assert (args["first"], args["last"]) == ("2026-10-19", "2026-10-19")


@pytest.mark.parametrize("line, day", [("não, os de amanhã", "2026-10-20"), ("no, the one for Friday", "2026-10-23")])      # validate: allow english-only -- the Portuguese line under test
def test_a_correction_with_no_day_slot_takes_the_day_the_line_names(line, day):
    old = {"kind": "mail", "first": "2026-10-19", "last": "2026-10-19"}
    args = ops_items.items_args(line, NOW, old, {})
    assert (args["kind"], args["first"], args["last"]) == ("mail", day, day)


def test_a_target_that_holds_the_mail_noun_stays_in_the_line_for_the_kind():
    calendar = {"kind": "calendar", "first": "2026-10-19", "last": "2026-10-19"}
    args = ops_items.items_args("não, os e-mails da Ana", NOW, calendar, {"target": "e-mails da Ana"}, default_kind="calendar")      # validate: allow english-only -- the Portuguese line under test
    assert args["kind"] == "mail"


def test_a_target_that_holds_the_mail_noun_stays_in_the_line_for_the_count():
    assert ops_items.items_args("os 3 últimos e-mails do banco", NOW, None, {"target": "últimos e-mails do banco"})["count"] == 3      # validate: allow english-only -- the Portuguese line under test


@pytest.mark.parametrize("line, count", [("os 3 últimos e-mails", 3), ("o último e-mail da Ana", 1)])      # validate: allow english-only -- the Portuguese lines under test
def test_guard_a_count_the_person_asks_for_stays(line, count):
    assert ops_items.items_args(line, NOW, None, {"target": "da Ana"} if "Ana" in line else {})["count"] == count


def test_guard_the_name_of_an_account_as_the_whole_target_is_still_read():
    assert ops_items.items_args("my e-mails via outlook", NOW, None, {"target": "outlook"})["account"] == "microsoft"


def test_guard_a_no_after_a_calendar_list_that_names_the_e_mails_lists_the_e_mails():
    calendar = {"kind": "calendar", "first": "2026-10-19", "last": "2026-10-19"}
    assert ops_items.items_args("não, os e-mails", NOW, calendar, {}, default_kind="calendar")["kind"] == "mail"      # validate: allow english-only -- the Portuguese line under test
