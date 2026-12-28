"""An event that exists is found by what the model named (part of issues 1381 and 1378; runtime/ops_interpret.py, runtime/event_lookup.py, runtime/event_series.py).

No verb list chooses the operation for an unusable answer; a question mark does not refuse a change or a cancel the model named (a condition and two verbs still do); the model's
own words for the event are not refused by the list of other objects; a number the model gave opens no card when the line is no numbered form; and the day of a series is read
from the model's day or event words, never from the rest of the line.

The real family path and cards over test_calendar_write.py's stand-in services (a Google calendar source read on 2026-10-21, the clock at 2026-10-21 15:00, -03:00) and a
stood-in model: no model is called. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_event_by_model_words.py
"""
from __future__ import annotations

import pytest

import phrase_kit as pk
from test_calendar_write import world  # noqa: F401  (the calendar world and its stand-in providers)
from test_event_lookup import CFG, PT, alone, build, op_text
from test_event_lookup_own_events import Model, cards, fresh, pending, say, writes  # noqa: F401
from test_ops_natural_writes import forget  # noqa: F401
from test_series_cancel import cancel, google_series, text_of

EVENTS = [
    ("21", "09:00", "10:00", "Dentist", "evden"),                      # 1
    ("22", "13:00", "14:00", "corte de cabelo", "evhair"),             # 2
    ("23", "14:00", "15:00", "entrega dos documentos", "evdocs"),      # 3
    ("24", "14:00", "15:00", "jornal do bairro", "evpaper"),           # 4
    ("25", "14:00", "15:00", "pasta de fotos", "evphotos"),            # 5
]


def turn(world, monkeypatch, line, answer):
    """(the reply, the cards opened) for a line and the model's answer to it."""
    Model(monkeypatch, answer, answer)
    before = cards(world)
    reply = say(world, line)
    return reply, [n for n in cards(world) if n not in before]


def ready(world, monkeypatch):
    build(world, monkeypatch, events=EVENTS)
    return world


def removes(world, number, title):
    return pk.said(pending(world, number)["body"], "CARD_CAL_DROP_TITLE", CFG, title=title)


@pytest.mark.parametrize("answer", ["nope", '{"v":1,"kind":"clarify","slot":"event"}'])
def test_an_unusable_answer_is_asked_again_and_no_verb_chooses_an_event(world, monkeypatch, answer):
    ready(world, monkeypatch)
    reply, opened = turn(world, monkeypatch, "cancela a assinatura do jornal", answer)          # validate: allow english-only -- the line under test
    assert opened == [] and alone(reply, "IX_ASK_AGAIN", PT), reply


@pytest.mark.parametrize("line", ["pode cancelar o corte de cabelo?", "can you cancel the corte de cabelo?"])
def test_a_question_mark_does_not_refuse_a_cancel_the_model_named(world, monkeypatch, line):
    ready(world, monkeypatch)
    reply, opened = turn(world, monkeypatch, line, op_text("event-cancel", {"target": "corte de cabelo"}))
    assert len(opened) == 1 and removes(world, opened[0], "corte de cabelo"), reply
    assert writes(world) == []


@pytest.mark.parametrize("line", ["cancela o corte de cabelo se chover", "cancela o corte de cabelo e muda o Dentist para sábado", "cancela o corte de cabelo se chover?"])          # validate: allow english-only -- the lines under test
def test_guard_a_condition_and_two_verbs_still_open_nothing(world, monkeypatch, line):
    ready(world, monkeypatch)
    reply, opened = turn(world, monkeypatch, line, op_text("event-cancel", {"target": "corte de cabelo"}))
    assert opened == [] and alone(reply, "IX_ASK_AGAIN", PT), reply


@pytest.mark.parametrize("line,target", [("cancela a entrega dos documentos", "entrega dos documentos"), ("remova a pasta de fotos", "pasta de fotos")])          # validate: allow english-only -- the lines under test
def test_the_models_words_for_the_event_are_not_refused_by_the_other_objects(world, monkeypatch, line, target):
    ready(world, monkeypatch)
    reply, opened = turn(world, monkeypatch, line, op_text("event-cancel", {"target": target}))
    assert len(opened) == 1 and removes(world, opened[0], target), reply


@pytest.mark.parametrize("line,number", [("cancela o jantar para 4 pessoas", "4"), ("apaga a tarefa 3", "3"), ("cancela os eventos 1 e 3", "1")])          # validate: allow english-only -- the lines under test
def test_guard_a_number_the_model_gave_opens_no_card_outside_the_numbered_form(world, monkeypatch, line, number):
    ready(world, monkeypatch)
    reply, opened = turn(world, monkeypatch, line, op_text("event-cancel", {"event": number}))
    assert opened == [] and writes(world) == [], reply


def test_guard_a_number_after_an_old_list_moves_no_other_event(world, monkeypatch):
    ready(world, monkeypatch)
    turn(world, monkeypatch, "cancela o corte", op_text("event-cancel", {"target": "corte"}))          # validate: allow english-only -- the line under test
    reply, opened = turn(world, monkeypatch, "o evento 3 tem que ser sexta às 10h", op_text("event-change", {"event": "3", "time": "sexta às 10h"}, time_iso="2026-10-23T10:00", weekday="fri"))          # validate: allow english-only -- the line under test
    assert opened == [] and writes(world) == [], reply


# --- a series: the day is the model's day or event words ----------------------------------------------------------------------------------------------------


def test_the_day_of_a_series_is_never_read_from_the_rest_of_the_line(world, monkeypatch):
    google_series(world, monkeypatch)
    reply, extras = cancel(world, "cancela a Academia teste, dia 16 eu viajo", target="Academia teste")          # validate: allow english-only -- the line under test
    assert "resend" not in extras and "16/11" not in reply.split("\n")[0] and reply.startswith(text_of("RECUR_WHICH", title="Academia teste", rule="x", example="x")[:12]), reply


def test_guard_a_day_the_model_named_chooses_the_occurrence(world, monkeypatch):
    google_series(world, monkeypatch)
    reply, extras = cancel(world, "cancela a Academia teste do dia 16", target="Academia teste", day="dia 16")          # validate: allow english-only -- the line under test
    assert "resend" in extras, reply


# --- the end of a range is never the new start of a change ------------------------------------------------------------------------------------------------


def moved(line, time, iso):
    return line, op_text("event-change", {"target": "corte de cabelo", "time": time}, time_iso=iso, weekday="fri")


@pytest.mark.parametrize("line,answer", [
    moved("move corte de cabelo to friday 9-10am", "friday 9-10am", "2026-10-23T09:00"),
    moved("move corte de cabelo to friday from 9 to 10am", "friday from 9 to 10am", "2026-10-23T09:00"),
    moved("move corte de cabelo to friday from 9 to 10am", "friday from 9 to 10am", "2026-10-23T10:00"),
    moved("muda o corte de cabelo para sexta 13-15h", "sexta 13-15h", "2026-10-23T13:00"),          # validate: allow english-only -- the line under test
])
def test_a_change_never_takes_the_end_of_a_range_for_the_new_start(world, monkeypatch, line, answer):
    ready(world, monkeypatch)
    reply, opened = turn(world, monkeypatch, line, answer)
    assert opened == [] and alone(reply, "IX_ASK_TIME", PT), reply


def test_guard_a_change_to_one_hour_opens_its_card(world, monkeypatch):
    ready(world, monkeypatch)
    reply, opened = turn(world, monkeypatch, *moved("move corte de cabelo to friday at 10am", "friday at 10am", "2026-10-23T10:00"))
    assert len(opened) == 1 and "Fri 23/10/2026 10:00" in pending(world, opened[0])["body"], reply


def test_this_week_in_the_rest_of_the_line_is_read_when_the_model_named_no_day_and_the_card_waits(world, monkeypatch):
    google_series(world, monkeypatch)
    reply, extras = cancel(world, "cancela a Academia teste, essa semana eu viajo", target="Academia teste")          # validate: allow english-only -- the line under test
    assert reply == text_of("ACCT_CARD_SENT", pending=extras.get("resend")), reply
    assert [r for r in world["google"].requests if r["method"] != "GET" and not r["path"].endswith("/token")] == [], "a card waits: nothing is cancelled"
