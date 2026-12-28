"""The words for this week, given by the model as the day or inside the event's name (part of issue 1381; runtime/event_lookup.py `_by_target`).

The model may put "this week" in `day` or in `target`: the reply is then the one the same words in the line get. For a series, the card of the week's one (weekly) or the list of
days (daily); for an event that is no series, the week narrows the search: never an event of another week, and never one of several.

The real family path and cards over the stand-in calendar services and a stand-in clock; no model is called. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_event_week_day.py
"""
from __future__ import annotations

import pytest

from test_calendar_write import world  # noqa: F401  (the calendar world and its stand-in providers)
from test_event_lookup import PT, alone, build, op_text
from test_event_lookup_own_events import Model, cards, fresh, pending, say  # noqa: F401
from test_occurrence_cancel import daily, weekly
from test_ops_natural_writes import forget  # noqa: F401
from test_series_cancel import TITLE, cancel, text_of

# The clock of `build` is Wednesday 2026-10-21 15:00: this week is Wednesday 21 to Tuesday 27.
EVENTS = [
    ("22", "13:00", "14:00", "corte de cabelo", "evhair"),
    ("29", "13:00", "14:00", "jornal do bairro", "evpaper"),          # next week only
    ("22", "18:00", "19:00", "Yoga", "evyoga1"),
    ("24", "18:00", "19:00", "Yoga", "evyoga2"),
]


@pytest.mark.parametrize("line,slots", [
    ("cancela a academia teste dessa semana", {"target": "academia teste", "day": "dessa semana"}),          # validate: allow english-only -- the lines under test
    ("cancela a academia teste dessa semana", {"target": "academia teste dessa semana"}),          # validate: allow english-only
    ("cancel the academia teste this week", {"target": "academia teste", "day": "this week"}),
])
def test_the_week_as_the_day_of_a_weekly_series_opens_the_card_of_its_one(world, monkeypatch, line, slots):
    weekly(world, monkeypatch)
    reply, extras = cancel(world, line, **slots)
    assert reply.splitlines()[-1] == text_of("ACCT_CARD_SENT", pending=1) and "resend" in extras, reply          # a name with the week in it is near, not the same: a line that says which was found may come first


def test_the_week_as_the_day_of_a_daily_series_lists_its_days(world, monkeypatch):
    daily(world, monkeypatch)
    reply, extras = cancel(world, "cancela a academia teste dessa semana", target="academia teste", day="dessa semana")          # validate: allow english-only -- the line under test
    assert reply == text_of("RECUR_WHICH_DAY", title=TITLE, days="Wed 04/11, Thu 05/11, Fri 06/11, Sat 07/11", example="Wed 04/11") and "resend" not in extras, reply


def turn(world, monkeypatch, line, op, slots, **more):
    build(world, monkeypatch, events=EVENTS)
    Model(monkeypatch, op_text(op, slots, **more))
    before = cards(world)
    reply = say(world, line)
    return reply, [n for n in cards(world) if n not in before]


@pytest.mark.parametrize("slots", [{"target": "corte de cabelo", "day": "dessa semana"}, {"target": "corte de cabelo dessa semana"}])          # validate: allow english-only -- the model's spans
def test_the_week_finds_the_one_event_of_the_week(world, monkeypatch, slots):
    reply, opened = turn(world, monkeypatch, "cancela o corte de cabelo dessa semana", "event-cancel", slots)          # validate: allow english-only -- the line under test
    assert len(opened) == 1 and "corte de cabelo" in pending(world, opened[0])["body"], reply


@pytest.mark.parametrize("slots", [{"target": "jornal do bairro", "day": "dessa semana"}, {"target": "jornal do bairro dessa semana"}])          # validate: allow english-only -- the model's spans
def test_the_week_never_picks_an_event_of_another_week(world, monkeypatch, slots):
    reply, opened = turn(world, monkeypatch, "cancela o jornal do bairro dessa semana", "event-cancel", slots)          # validate: allow english-only -- the line under test
    assert opened == [] and alone(reply, "EV_NAME_NONE_DAY", PT), reply


def test_the_week_never_picks_one_of_several(world, monkeypatch):
    reply, opened = turn(world, monkeypatch, "cancela o Yoga dessa semana", "event-cancel", {"target": "Yoga", "day": "dessa semana"})          # validate: allow english-only -- the line under test
    assert opened == [] and "22/10" in reply and "24/10" in reply, reply


def test_the_week_narrows_a_change_too(world, monkeypatch):
    reply, opened = turn(world, monkeypatch, "muda o jornal do bairro dessa semana, o nome é Feira", "event-change", {"target": "jornal do bairro", "day": "dessa semana", "title": "Feira"})          # validate: allow english-only -- the line under test
    assert opened == [] and alone(reply, "EV_NAME_NONE_DAY", PT), reply


# --- the week words that are the event's own name -------------------------------------------------------------------------------------------------------------

NAMED = [("22", "13:00", "14:00", "This week in tech", "evtech1"), ("29", "13:00", "14:00", "This week in tech", "evtech2")]


def named(world, monkeypatch, events, line, name):
    build(world, monkeypatch, events=events)
    Model(monkeypatch, op_text("event-cancel", {"target": name}))
    before = cards(world)
    reply = say(world, line)
    return reply, [n for n in cards(world) if n not in before]


def test_a_name_that_holds_the_week_words_is_not_a_week(world, monkeypatch):
    reply, opened = named(world, monkeypatch, NAMED, "cancela o This week in tech", "This week in tech")          # validate: allow english-only -- the line under test
    assert opened == [] and "22/10" in reply and "29/10" in reply, reply


def test_an_event_of_another_week_whose_name_holds_the_week_words_is_found(world, monkeypatch):
    reply, opened = named(world, monkeypatch, NAMED[1:], "cancela o This week in tech", "This week in tech")          # validate: allow english-only -- the line under test
    assert len(opened) == 1 and "29/10" in pending(world, opened[0])["body"], reply


def test_the_exact_name_with_the_week_words_is_the_one_found(world, monkeypatch):
    events = [("22", "13:00", "14:00", "Resumo", "evres1"), ("30", "13:00", "14:00", "Resumo dessa semana", "evres2")]          # validate: allow english-only -- invented titles
    reply, opened = named(world, monkeypatch, events, "cancela o Resumo dessa semana", "Resumo dessa semana")          # validate: allow english-only -- the line under test
    assert len(opened) == 1 and "30/10" in pending(world, opened[0])["body"], reply
