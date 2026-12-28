"""A new event keeps the words the person gave (part of issue 1378; runtime/ops_interpret.py, runtime/natural_writes_calendar.py `from_words`, runtime/ops_natural_writes.py).

The title, the calendar and the account of a new event are the model's checked words, never a closed form's reading of the line. When the check asks about the time, code reads
the model's TIME words: a start and an end with no doubt, whose start is the model's, open the card; a day alone, or two possible hours, keep the title and the day and ask the
hour; anything else asks when, with the title kept. No start alone that the check doubted ever opens a card.

The real family path and cards over test_calendar_write.py's stand-in services, a stand-in clock (Wednesday 2026-10-21 15:00 at -03:00) and a stood-in model: no model is
called. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_event_words.py
"""
from __future__ import annotations

import json

import pytest

import phrase_kit as pk
import standin_tree as st
from test_calendar_write import world  # noqa: F401  (the calendar world and its stand-in providers)
from test_event_lookup import CFG, PT, alone, op_text
from test_event_lookup_own_events import Model, build, cards, fresh, pending, say, writes  # noqa: F401
from test_ops_natural_writes import forget  # noqa: F401

natural = st.load("natural")
NONE = '{"v":1,"kind":"none"}'


def created(title=None, time=None, iso=None, day="fri", **slots):
    found = dict(slots, **({"title": title} if title else {}), **({"time": time} if time else {}))
    return op_text("event-create", found, **({"time_iso": iso, "weekday": day} if iso else {}))


def turn(world, monkeypatch, line, *texts, then=()):
    """(the reply to the line and to each later line, the cards opened): the model answers `texts` in order."""
    model = Model(monkeypatch, *texts, *[NONE for _ in then])
    before = cards(world)
    replies = [say(world, line)] + [say(world, later) for later in then]
    assert model.calls >= 1
    return replies, [n for n in cards(world) if n not in before]


def card_says(world, number, title, when):
    body = pending(world, number)["body"]
    return pk.said(body, "CARD_CAL_TITLE", CFG, title=title) and pk.said(body, "CARD_CAL_WHEN", CFG, when=f"{when} (America/Sao_Paulo)")


def ready(world, monkeypatch, calendars=2):
    """A project with one account, so that no card waits on the question which account, and with two calendars or one."""
    build(world, monkeypatch)
    path = world["path"] + "/docs/workbench/runtime.json"
    raw = json.loads(open(path).read())
    raw["accounts"] = {"google": raw["accounts"]["google"]}
    if calendars == 1:
        raw["accounts"]["google"]["calendars"] = dict(list(raw["accounts"]["google"]["calendars"].items())[:1])
    open(path, "w").write(json.dumps(raw))
    ops = st.load("ops")
    shown = ops.config(world["path"])
    ops.accept_config(world["path"], shown["sha256"], widen=shown["widening_sha256"])
    return world


# --- a start and an end -----------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("line,title,time", [
    ("marca reunião com o João sexta das 14h às 16h", "reunião com o João", "sexta das 14h às 16h"),          # validate: allow english-only -- the line under test
    ("book a meeting with Bob on friday from 2pm to 4pm", "meeting with Bob", "on friday from 2pm to 4pm"),
])
def test_a_start_and_an_end_open_the_card_with_both(world, monkeypatch, line, title, time):
    ready(world, monkeypatch)
    _, opened = turn(world, monkeypatch, line, created(title, time, "2026-10-23T14:00"))
    assert len(opened) == 1 and card_says(world, opened[0], title, "Fri 23/10/2026 14:00-16:00")
    assert writes(world) == []


@pytest.mark.parametrize("line,time,iso", [
    ("marca reunião sexta das 14h às 16h", "sexta das 14h às 16h", "2026-10-23T09:00"),          # validate: allow english-only -- the model's start is not the one code reads
    ("marca reunião sexta às 14h até as 16h", "sexta às 14h", "2026-10-23T14:00"),          # validate: allow english-only -- an end outside the model's time words
    ("marca reunião sexta das 14h às 16h ou sábado", "sexta das 14h às 16h", "2026-10-23T14:00"),          # validate: allow english-only -- a second day outside them
])
def test_a_doubt_about_the_range_opens_no_card_and_asks_when_with_the_title(world, monkeypatch, line, time, iso):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, line, created("reunião", time, iso))          # validate: allow english-only -- the model's span
    assert opened == [] and alone(replies[0], "NW_ASK_TIME", PT, title="reunião"), replies          # validate: allow english-only -- the model's span


def test_a_start_in_the_past_keeps_its_sentence(world, monkeypatch):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "marca reunião 20/10/2026 das 14h às 16h", created("reunião", "20/10/2026 das 14h às 16h", "2026-10-20T14:00", "tue"))          # validate: allow english-only -- the line under test
    assert opened == [] and alone(replies[0], "IX_ASK_PAST", PT), replies


def test_an_end_before_the_start_is_asked(world, monkeypatch):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "marca reunião sexta das 14h às 13h", created("reunião", "sexta das 14h às 13h", "2026-10-23T14:00"), then=("16h",))          # validate: allow english-only -- the line under test
    assert alone(replies[0], "NW_ASK_END", PT), replies
    assert len(opened) == 1 and card_says(world, opened[0], "reunião", "Fri 23/10/2026 14:00-16:00")          # validate: allow english-only -- the title under test


# --- a day alone, or two hours ----------------------------------------------------------------------------------------------------------------------------


def test_a_day_alone_keeps_the_title_and_the_day_and_asks_the_hour(world, monkeypatch):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "marca almoço com a Ana na sexta", created("almoço com a Ana", "na sexta", "2026-10-23T12:00"), then=("13h",))          # validate: allow english-only -- the line under test
    assert alone(replies[0], "NT_ASK_TIME_DAY", PT, day=natural.capital(natural.describe_day({"date": "2026-10-23", "rel": 2, "weekday": 4, "far": False}, PT))), replies
    assert len(opened) == 1 and card_says(world, opened[0], "almoço com a Ana", "Fri 23/10/2026 13:00-14:00")          # validate: allow english-only -- the title under test


def test_two_possible_hours_are_asked_and_no_card_opens(world, monkeypatch):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "marca dentista sexta às 3", created("dentista", "sexta às 3", "2026-10-23T15:00"))          # validate: allow english-only -- the line under test
    assert opened == [] and "03:00" in replies[0] and "15:00" in replies[0], replies


@pytest.mark.parametrize("line,title,time,iso", [
    ("pon comida con Ana el jueves", "comida con Ana", "el jueves", "2026-10-22T12:00"),
    ("pon comida con Ana el 5 de mayo a las 9:15", "comida con Ana", "el 5 de mayo", "2027-05-05T09:15"),          # validate: allow english-only -- the hour is outside the model's time words
])
def test_time_words_code_cannot_read_ask_when_and_keep_the_title(world, monkeypatch, line, title, time, iso):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, line, created(title, time, iso, "thu" if "jueves" in time else "wed"))
    assert opened == [] and alone(replies[0], "NW_ASK_TIME", PT, title=title), replies


def test_a_repetition_code_cannot_read_opens_nothing(world, monkeypatch):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "marca academia toda segunda e quarta às 7h", created("academia", "toda segunda e quarta às 7h", "2026-10-26T07:00", "mon"))          # validate: allow english-only -- the line under test
    assert opened == [] and alone(replies[0], "RECUR_NOT_READ", PT), replies


# --- the model gave no time -------------------------------------------------------------------------------------------------------------------------------


def test_a_line_with_no_time_asks_when_with_the_title_of_the_model(world, monkeypatch):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "put lunch with Ana on my calendar", created("lunch with Ana"), then=("friday at 1pm",))
    assert alone(replies[0], "NW_ASK_TIME", PT, title="lunch with Ana"), replies
    assert len(opened) == 1 and card_says(world, opened[0], "lunch with Ana", "Fri 23/10/2026 13:00-14:00")


def test_the_title_is_the_models_not_the_words_around_it(world, monkeypatch):
    ready(world, monkeypatch)
    _, opened = turn(world, monkeypatch, "bota um dentista aí pra mim na sexta", created("dentista"), then=("15h",))          # validate: allow english-only -- the line under test
    assert len(opened) == 1 and card_says(world, opened[0], "dentista", "Fri 23/10/2026 15:00-16:00")


def test_with_no_title_from_the_model_the_title_is_asked(world, monkeypatch):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "bota um negócio aí pra mim sexta às 15h", created())          # validate: allow english-only -- the line under test
    assert opened == [] and pk.said(replies[0], "NW_ASK_TITLE", PT), replies


# --- the calendar -----------------------------------------------------------------------------------------------------------------------------------------


CALENDAR_LINES = [("marca dentista sexta às 14h, coloca em Trabalho", "Trabalho"), ("marca dentista sexta às 14h, põe na calendar", "calendar")]          # validate: allow english-only -- the lines under test


@pytest.mark.parametrize("line,word", CALENDAR_LINES)
def test_with_one_calendar_a_word_that_is_no_configured_name_opens_the_card_of_that_calendar(world, monkeypatch, line, word):
    ready(world, monkeypatch, calendars=1)
    replies, opened = turn(world, monkeypatch, line, created("dentista", "sexta às 14h", "2026-10-23T14:00", calendar=word))          # validate: allow english-only -- the model's span
    assert len(opened) == 1 and pk.said(pending(world, opened[0])["body"], "CARD_CAL_CALENDAR", CFG, calendar="personal"), replies


@pytest.mark.parametrize("line,word", CALENDAR_LINES)
def test_with_two_calendars_a_word_that_is_no_configured_name_is_asked(world, monkeypatch, line, word):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, line, created("dentista", "sexta às 14h", "2026-10-23T14:00", calendar=word))          # validate: allow english-only -- the model's span
    assert opened == [] and f"'{word.lower()}'" in replies[0], replies


def test_a_configured_calendar_the_model_named_is_the_cards(world, monkeypatch):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "marca dentista sexta às 14h na side", created("dentista", "sexta às 14h", "2026-10-23T14:00", calendar="side"))          # validate: allow english-only -- the line under test
    assert len(opened) == 1 and pk.said(pending(world, opened[0])["body"], "CARD_CAL_CALENDAR", CFG, calendar="side"), replies


@pytest.mark.parametrize("line,time", [("marca almoço na primeira sexta de novembro", "na primeira sexta de novembro"), ("marca almoço na primeira sexta de novembro às 3", "na primeira sexta de novembro às 3")])          # validate: allow english-only -- the lines under test
def test_a_day_that_is_not_the_models_is_not_kept(world, monkeypatch, line, time):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, line, created("almoço", time, "2026-11-06T15:00"))          # validate: allow english-only -- the model's title
    assert opened == [] and alone(replies[0], "NW_ASK_TIME", PT, title="almoço"), replies          # validate: allow english-only -- the model's title


def test_guard_a_start_with_no_doubt_opens_its_card_as_before(world, monkeypatch):
    ready(world, monkeypatch)
    _, opened = turn(world, monkeypatch, "marca dentista sexta às 14h", created("dentista", "sexta às 14h", "2026-10-23T14:00"))          # validate: allow english-only -- the line under test
    assert len(opened) == 1 and card_says(world, opened[0], "dentista", "Fri 23/10/2026 14:00-15:00")


# --- the end of a range is never the start ----------------------------------------------------------------------------------------------------------------


def noun(line):
    """The title the model reads: the line's own word for the meal."""
    return "lunch" if "lunch" in line else "almoço"          # validate: allow english-only -- the word of the lines under test


@pytest.mark.parametrize("line,time,iso", [
    ("book lunch friday 9-10am", "friday 9-10am", "2026-10-23T09:00"),
    ("book lunch friday 1-2pm", "friday 1-2pm", "2026-10-23T13:00"),
    ("book lunch friday 10-11:30am", "friday 10-11:30am", "2026-10-23T10:00"),
    ("book lunch friday from 9 to 10am", "friday from 9 to 10am", "2026-10-23T09:00"),
    ("marca almoço sexta 13-15h", "sexta 13-15h", "2026-10-23T13:00"),          # validate: allow english-only -- the line under test
    ("marca almoço sexta 9-10h", "sexta 9-10h", "2026-10-23T09:00"),          # validate: allow english-only -- the line under test
])
def test_a_range_whose_end_would_be_the_start_is_asked(world, monkeypatch, line, time, iso):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, line, created(noun(line), time, iso))
    assert opened == [] and alone(replies[0], "NW_ASK_TIME", PT, title=noun(line)), replies


@pytest.mark.parametrize("line,time,start,when", [
    ("book lunch friday 1pm-3pm", "friday 1pm-3pm", "13:00", "13:00-15:00"),
    ("book lunch friday 9am-10am", "friday 9am-10am", "09:00", "09:00-10:00"),
    ("marca almoço sexta 14h-16h", "sexta 14h-16h", "14:00", "14:00-16:00"),          # validate: allow english-only -- the line under test
    ("marca almoço sexta das 9h às 10h", "sexta das 9h às 10h", "09:00", "09:00-10:00"),          # validate: allow english-only -- the line under test
])
def test_guard_a_range_with_both_marks_opens_its_own_hours(world, monkeypatch, line, time, start, when):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, line, created(noun(line), time, f"2026-10-23T{start}"))
    assert len(opened) == 1 and card_says(world, opened[0], noun(line), f"Fri 23/10/2026 {when}"), replies


@pytest.mark.parametrize("iso", ["2026-10-23T09:00", "2026-10-23T10:00"])
def test_a_range_of_bare_hour_and_am_is_read_as_a_range(world, monkeypatch, iso):
    ready(world, monkeypatch)
    replies, opened = turn(world, monkeypatch, "book lunch friday from 9 to 10am", created("lunch", "friday from 9 to 10am", iso))
    assert opened == [] and alone(replies[0], "NW_ASK_TIME", PT, title="lunch"), replies
