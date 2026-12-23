"""A calendar line by name when the calendar's authorization expired (CALENDAR-AUTH-NOT-FOUND, #1073, runtime/event_lookup.py).

A provider that exits 3 (`not-configured`) did not read the calendar, so "no such event" would be a guess said as a fact. The lookup says the reason's sentence instead, reads each source at most once for
the line, and opens nothing. Every other failure says the calendar could not be checked. Real snapshots behind the real runtime/item_refs.py (the world of test_event_lookup.py), stand-in providers. Offline; invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_event_lookup_expired_authorization.py
"""
from __future__ import annotations

import datetime

import pytest

import standin_tree as st
import test_sources_mail as tsm
from closed_heads import closed_heads, tier1_forms  # noqa: F401
from test_calendar_write import approve, create, rows, world  # noqa: F401
from test_event_lookup import CANCEL, CFG, LIVE, OWNER, PT, TALKER, add_new_event, alone, build, calendar_reads, carry, op_text
from test_event_lookup_number_account import Model, add_outlook, say
from test_items_fresh import phone_problems
from test_ops_natural_writes import forget  # noqa: F401

event_created = st.load("event_created")
event_lookup = st.load("event_lookup")
ops_interpret = st.load("ops_interpret")
ops_items = st.load("ops_items")
ops_sources = st.load("ops_sources")
ops_step_seams = st.load("ops_step_seams")
turn_gate = st.load("turn_gate")

pytestmark = pytest.mark.usefixtures("tier1_forms")

MISSING = "Cancela a aula de natacao"      # an event no calendar of the world holds
EXPIRED = tsm.Failure("not-configured", "the provider said ZEBRA-SECRET: run uv run providers/calendar/auth.py")
BROKEN = tsm.Failure("failed", "exit 1: ZEBRA-SECRET")
AGES = [{"minutes": 0}, {"minutes": 11}, {"hours": 30}]      # the miss reads it; the read before the search does; the snapshot is refused as old


@pytest.fixture(autouse=True)
def fresh_state():
    def clear():
        event_lookup.forget_lists()
        ops_interpret.forget_all()
        ops_items._CHECKED.clear()
        ops_items._DIRTY.clear()
    clear()
    yield
    clear()


class Some:
    """The stand-in providers with a failure for each implementation named in `faults` ("google", "outlook"); the others answer."""

    def __init__(self, real, faults):
        self.real, self.faults = real, faults

    def __getattr__(self, name):
        return getattr(self.real, name)

    def __call__(self, cls, verb, args, **kwargs):
        fault = self.faults.get(kwargs["implementation"])
        if fault is None:
            return self.real(cls, verb, args, **kwargs)
        self.real.calls.append({"cls": cls, "verb": verb, "args": list(args), **kwargs})
        raise fault


def fail(world, **faults):
    world["snaps"].providers = Some(world["snaps"].providers, faults)


def expired(reply, *services, cfg=PT):
    shown = {"pt-BR": "Agenda do {}", "en": "{} calendar"}[cfg["language"]]      # the calendars' plain names (runtime/source_names.py), as literals
    return alone(reply, "NW_ITEMS_REFUSED_AUTH", cfg, name=", ".join(shown.format(s) for s in services))


def nothing_opened(world, extras):
    return "resend" not in extras and rows(world) == ([], [])


@pytest.mark.parametrize("age", AGES)
def test_a_miss_with_an_expired_authorization_says_so_after_one_read(world, monkeypatch, capfd, age):
    build(world, monkeypatch)
    world["snaps"].later(**age)
    fail(world, google=EXPIRED)
    before = len(calendar_reads(world))
    reply, extras = carry(world, MISSING, CANCEL)
    assert expired(reply, "Google") and nothing_opened(world, extras), reply
    assert len(calendar_reads(world)) - before == 1, "one read of the source for the line, never a second"
    seen = reply + " ".join(capfd.readouterr())
    assert phone_problems(reply) == [] and "ZEBRA" not in seen and "auth.py" not in seen and "not-configured" not in seen


def test_an_event_that_exists_is_not_said_missing_when_its_old_snapshot_cannot_be_read_again(world, monkeypatch):
    build(world, monkeypatch)
    world["snaps"].later(hours=30)
    fail(world, google=EXPIRED)
    reply, extras = carry(world, LIVE, CANCEL)
    assert expired(reply, "Google") and nothing_opened(world, extras), reply


def test_a_change_and_an_english_project_get_the_same_answer(world, monkeypatch):
    build(world, monkeypatch, language="en")
    fail(world, google=EXPIRED)
    change = op_text("event-change", {"time": "friday at 3pm"}, time_iso="2026-10-23T15:00", weekday="fri")
    reply, extras = carry(world, "Move the swimming class to friday at 3pm", change)
    assert expired(reply, "Google", cfg=CFG) and nothing_opened(world, extras), reply
    assert phone_problems(reply) == []


@pytest.mark.parametrize("age", AGES)
def test_any_other_failure_is_the_could_not_check_sentence(world, monkeypatch, age):
    build(world, monkeypatch)
    world["snaps"].later(**age)
    fail(world, google=BROKEN)
    reply, extras = carry(world, MISSING, CANCEL)
    assert alone(reply, "EV_CHECK_FAILED", PT) and nothing_opened(world, extras), reply


def test_a_refused_folder_at_the_refresh_of_an_old_snapshot_is_not_said_as_an_authorization(world, monkeypatch):
    build(world, monkeypatch)
    world["snaps"].later(hours=30)
    refused = tsm.Failure("failed", "ZEBRA-SECRET")
    refused.why = "folder"      # the reason only the computer solves that is not an authorization (ops_items.reason_of)

    def refuse(*args, **kwargs):
        raise refused

    monkeypatch.setattr(ops_sources, "source_refresh", refuse)
    reply, extras = carry(world, MISSING, CANCEL)
    assert alone(reply, "NW_ITEMS_REFUSED_FOLDER", PT, name="Agenda do Google") and nothing_opened(world, extras), reply


def test_an_event_found_in_the_snapshot_opens_its_card_as_before(world, monkeypatch):
    build(world, monkeypatch)
    world["snaps"].later(minutes=11)
    fail(world, google=EXPIRED)
    assert alone(carry(world, LIVE, CANCEL)[0], "ACCT_CARD_SENT", PT, pending=1)


@pytest.mark.parametrize("age", AGES)
def test_two_calendars_and_none_holds_it_names_only_the_expired_one(world, monkeypatch, age):
    build(world, monkeypatch)
    add_outlook(world)
    world["snaps"].later(**age)
    fail(world, google=EXPIRED)
    before = len(calendar_reads(world))
    reply, extras = carry(world, MISSING, CANCEL)
    assert expired(reply, "Google") and nothing_opened(world, extras), reply
    assert len(calendar_reads(world)) - before == 2, "each source once"


def test_two_expired_calendars_are_one_sentence_with_both_names(world, monkeypatch):
    build(world, monkeypatch)
    add_outlook(world)
    fail(world, google=EXPIRED, outlook=EXPIRED)
    assert expired(carry(world, MISSING, CANCEL)[0], "Google", "Outlook")


def test_one_expired_and_one_broken_names_the_expired_one(world, monkeypatch):
    build(world, monkeypatch)
    add_outlook(world)
    fail(world, google=BROKEN, outlook=EXPIRED)
    assert expired(carry(world, MISSING, CANCEL)[0], "Outlook")


def test_two_calendars_and_the_other_one_holds_it_opens_its_card_as_before(world, monkeypatch):
    build(world, monkeypatch, events=[("22", "18:00", "19:00", "Yoga", "evyoga")])
    add_outlook(world)
    world["snaps"].later(hours=30)
    fail(world, google=EXPIRED)
    reply, _ = carry(world, LIVE, CANCEL)
    assert alone(reply, "ACCT_CARD_SENT", PT, pending=1), reply


def test_an_account_word_narrows_the_reason_to_that_account(world, monkeypatch):
    build(world, monkeypatch)
    add_outlook(world)
    fail(world, google=EXPIRED)
    assert alone(carry(world, MISSING + " no outlook", CANCEL)[0], "EV_NAME_NONE", PT, days=30), "the calendar the line names was read: the event is not there"
    assert expired(carry(world, MISSING + " no google", CANCEL)[0], "Google")


def test_an_account_with_no_calendar_keeps_its_own_sentence(world, monkeypatch):
    build(world, monkeypatch)
    world["snaps"].later(minutes=11)
    fail(world, google=EXPIRED)
    assert alone(carry(world, MISSING + " no outlook", CANCEL)[0], "EV_ACCOUNT_NONE", PT, service="Microsoft")


def own_event(monkeypatch, account, state):
    """One event the platform created, on `account`, whose read-back answers `state`."""
    row = {"source": event_created.SOURCE, "pending": 7, "account": account, "calendar": "personal", "calendar_id": "cal", "event_id": "evown", "title": "aula de natacao", "start": "2026-10-23T10:00",
           "end": "2026-10-23T11:00", "start_at": "2026-10-23T10:00:00-03:00", "end_at": "2026-10-23T11:00:00-03:00", "day": datetime.date(2026, 10, 23), "time": "10:00-11:00", "all_day": False, "recurring": False}
    monkeypatch.setattr(event_created, "created", lambda ctx: [row])
    monkeypatch.setattr(event_created, "live", lambda ctx, r: state)


def test_a_read_back_that_fails_on_the_expired_account_is_the_reason_and_not_try_again(world, monkeypatch):
    build(world, monkeypatch)
    fail(world, google=EXPIRED)
    own_event(monkeypatch, "google", "error")
    assert expired(carry(world, MISSING, CANCEL)[0], "Google")


def test_an_event_created_here_that_reads_back_opens_its_card_although_the_calendar_did_not(world, monkeypatch):
    build(world, monkeypatch)
    approve(world, create(world, account="google", title="aula de natacao", start="2026-10-23T10:00"))
    fail(world, google=EXPIRED)
    assert alone(carry(world, MISSING, CANCEL)[0], "ACCT_CARD_SENT", PT, pending=2)


def test_a_read_back_that_fails_on_another_account_or_for_another_reason_keeps_its_sentence(world, monkeypatch):
    build(world, monkeypatch)
    fail(world, google=EXPIRED)
    own_event(monkeypatch, "microsoft", "error")
    assert alone(carry(world, MISSING, CANCEL)[0], "EV_CHECK_FAILED", PT)
    fail(world, google=BROKEN)
    own_event(monkeypatch, "google", "error")
    assert alone(carry(world, MISSING, CANCEL)[0], "EV_CHECK_FAILED", PT)


def test_a_sender_who_may_not_read_learns_nothing_of_it(world, monkeypatch):
    build(world, monkeypatch)
    fail(world, google=EXPIRED)
    before = len(calendar_reads(world))
    reply, _ = carry(world, MISSING, CANCEL, sender=TALKER)
    assert alone(reply, "NW_REF_NOT_READABLE", PT) and len(calendar_reads(world)) == before


def test_the_next_line_starts_clean_when_the_account_works_again(world, monkeypatch):
    build(world, monkeypatch)
    real = world["snaps"].providers
    fail(world, google=EXPIRED)
    assert expired(carry(world, "Cancela a reuniao com a Bia", CANCEL)[0], "Google")
    world["snaps"].providers = real
    add_new_event(world)
    assert alone(carry(world, "Cancela a reuniao com a Bia", CANCEL)[0], "ACCT_CARD_SENT", PT, pending=1)
    assert alone(carry(world, MISSING, CANCEL)[0], "EV_NAME_NONE", PT, days=30)


def test_the_whole_turn_of_a_phone_says_it(world, monkeypatch):
    build(world, monkeypatch)
    fail(world, google=EXPIRED)
    Model(monkeypatch, CANCEL)
    assert expired(say(world, MISSING), "Google")


def test_a_reason_is_never_read_outside_a_turn(world, monkeypatch):
    build(world, monkeypatch)
    turn_gate.note_reason("agenda", "authorization")
    assert event_lookup._unread(st.load("ops_core").context(world["path"]), None) == {}
