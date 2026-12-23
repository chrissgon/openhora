"""A calendar line by name when a calendar could not be read: the locked store, the refused folder under an old snapshot, and an account word that belongs to the event's name (SOURCES-REFUSED-NOT-FOUND,
#1275, and EVENT-TITLE-BRAND-WORD, #1277; runtime/event_lookup.py `_unread_text`).

"No such event" is a guess when a calendar that may hold the event was not read. Real snapshots behind the real runtime/item_refs.py (the world of test_event_lookup.py), stand-in providers, a stand-in
secret store. Offline; invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_event_lookup_unread_calendar.py
"""
from __future__ import annotations

import datetime

import pytest

import phrase_kit as pk
import standin_tree as st
from closed_heads import closed_heads, tier1_forms  # noqa: F401
from test_calendar_write import world  # noqa: F401
from test_event_lookup import CANCEL, CFG, LIVE, PT, TALKER, alone, build, calendar_reads, carry, op_text
from test_event_lookup_expired_authorization import BROKEN, EXPIRED, MISSING, expired, fail, fresh_state, nothing_opened, own_event  # noqa: F401
from test_event_lookup_number_account import add_outlook
from test_items_fresh import phone_problems
from test_items_refused_reason import refuse_folder
from test_ops_natural_writes import forget  # noqa: F401
from test_sources_mail_secret_store import store_in_state

event_lookup = st.load("event_lookup")
ops_core = st.load("ops_core")
secret_state = st.load("secret_state")
turn_gate = st.load("turn_gate")

pytestmark = pytest.mark.usefixtures("tier1_forms")

EN_NAME, PT_NAME = "Google calendar", "Agenda do Google"
LANGUAGES = [("en", CFG, "Cancel the swimming class", EN_NAME), ("pt-BR", PT, MISSING, PT_NAME)]
AGES = [{"minutes": 0}, {"minutes": 11}, {"hours": 30}]
WORK = [("22", "10:00", "11:00", "outlook meeting", "evwork")]
TRABALHO = [("22", "10:00", "11:00", "reuniao do outlook", "evwork")]


@pytest.fixture(autouse=True)
def store(monkeypatch):
    """The secret store answers, so that exit 3 is an expired authorization whatever the machine; a test locks it with `store_in_state`."""
    store_in_state(monkeypatch, "ok")
    yield
    secret_state.forget()


def two_calendars(world, monkeypatch, events, language="en", age=None):
    build(world, monkeypatch, language=language, events=events)
    add_outlook(world)
    world["snaps"].later(**(age or {"hours": 30}))


# --- #1275: the locked store ---------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("age", AGES)
@pytest.mark.parametrize("language, cfg, line, name", LANGUAGES)
def test_a_locked_store_is_said_and_never_a_missing_event(world, monkeypatch, capfd, language, cfg, line, name, age):
    build(world, monkeypatch, language=language)
    world["snaps"].later(**age)
    store_in_state(monkeypatch, "locked")
    fail(world, google=EXPIRED)
    before = len(calendar_reads(world))
    reply, extras = carry(world, line, CANCEL)
    assert alone(reply, "EV_STORE_LOCKED", cfg, name=name) and nothing_opened(world, extras), reply
    assert len(calendar_reads(world)) - before == 1, "one read of the source for the line"
    seen = reply + " ".join(capfd.readouterr())
    assert phone_problems(reply) == [] and "ZEBRA" not in seen and "auth.py" not in seen


def test_a_store_that_cannot_be_asked_is_not_a_missing_event_either(world, monkeypatch):
    build(world, monkeypatch)
    fail(world, google=EXPIRED)

    def broken(root):
        raise RuntimeError("the resolver does not run here")
    monkeypatch.setattr(secret_state, "_resolver", broken)
    assert alone(carry(world, MISSING, CANCEL)[0], "EV_STORE_LOCKED", PT, name=PT_NAME)


def test_an_event_found_in_an_accepted_snapshot_opens_its_card_although_the_store_is_locked(world, monkeypatch):
    build(world, monkeypatch)
    world["snaps"].later(minutes=11)
    store_in_state(monkeypatch, "locked")
    fail(world, google=EXPIRED)
    assert alone(carry(world, LIVE, CANCEL)[0], "ACCT_CARD_SENT", PT, pending=1)


def test_a_read_back_that_fails_with_the_store_locked_keeps_try_again(world, monkeypatch):
    build(world, monkeypatch)
    store_in_state(monkeypatch, "locked")
    fail(world, google=EXPIRED)
    own_event(monkeypatch, "google", "error")
    assert alone(carry(world, MISSING, CANCEL)[0], "EV_CHECK_FAILED", PT)


def test_a_sender_who_may_not_read_learns_nothing_of_the_store(world, monkeypatch):
    build(world, monkeypatch)
    store_in_state(monkeypatch, "locked")
    fail(world, google=EXPIRED)
    assert alone(carry(world, MISSING, CANCEL, sender=TALKER)[0], "NW_REF_NOT_READABLE", PT)


# --- #1275: the refused folder under an old snapshot -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("language, cfg, line, name", LANGUAGES)
def test_a_refused_folder_under_an_old_snapshot_is_the_folder_sentence(world, monkeypatch, language, cfg, line, name):
    build(world, monkeypatch, language=language)
    world["snaps"].later(hours=30)
    refuse_folder(world)
    before = len(calendar_reads(world))
    reply, extras = carry(world, line, CANCEL)
    assert alone(reply, "NW_ITEMS_REFUSED_FOLDER", cfg, name=name) and nothing_opened(world, extras), reply
    assert len(calendar_reads(world)) == before, "no provider is read for a folder it cannot cure"


def test_two_calendars_that_failed_for_two_reasons_are_two_sentences(world, monkeypatch):
    build(world, monkeypatch)
    ctx = ops_core.context(world["path"])
    add_outlook(world)
    with turn_gate.turn():
        turn_gate.note_reason("outlook", None, "store")
        turn_gate.note_reason("agenda", "authorization", "not-configured")
        said = event_lookup._unread_text(ctx, None, {}, MISSING, MISSING, datetime.date(2026, 10, 21))
    first, second = said.split("\n")
    assert alone(first, "NW_ITEMS_REFUSED_AUTH", PT, name=PT_NAME) and alone(second, "EV_STORE_LOCKED", PT, name="Agenda do Outlook")


# --- any other failed read ---------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("why", ["lease", "convert", "integrity", "missing", None])
def test_a_read_that_failed_with_no_closed_word_never_says_the_event_is_missing(world, monkeypatch, why):
    build(world, monkeypatch)
    world["snaps"].later(hours=30)

    def refuse(project, source_id):
        error = RuntimeError("ZEBRA-SECRET")
        error.why = why
        raise error
    monkeypatch.setattr(st.load("ops_sources"), "source_refresh", refuse)
    reply, extras = carry(world, LIVE, CANCEL)
    assert alone(reply, "EV_CHECK_FAILED", PT) and nothing_opened(world, extras), reply


def test_the_dentist_on_outlook_with_only_google_broken_is_still_not_found(world, monkeypatch):
    two_calendars(world, monkeypatch, DENTIST)
    fail(world, google=BROKEN)
    assert alone(carry(world, "Cancel the dentist on outlook", CANCEL)[0], "EV_NAME_NONE", CFG, days=30)


# --- #1277: an account word that may be part of the event's name ------------------------------------------------------------------------------------


@pytest.mark.parametrize("language, events, line", [
    ("en", WORK, "Cancel my outlook meeting"), ("en", WORK, "Cancel the meeting of outlook"), ("en", WORK, "Cancel the outlook meeting"),
    ("pt-BR", TRABALHO, "Cancela a reuniao do outlook"), ("pt-BR", TRABALHO, "Cancela minha reuniao do outlook"),
])
def test_an_account_word_of_the_events_title_does_not_hide_the_expired_calendar(world, monkeypatch, language, events, line):
    two_calendars(world, monkeypatch, events, language)
    fail(world, google=EXPIRED)
    before = len(calendar_reads(world))
    reply, extras = carry(world, line, CANCEL)
    assert expired(reply, "Google", cfg={"language": language}) and nothing_opened(world, extras), reply
    assert len(calendar_reads(world)) - before == 2, "each source once"


@pytest.mark.parametrize("language, line, target", [("en", "Cancel my outlook meeting", "outlook meeting"), ("pt-BR", "Cancela minha outlook sync", "outlook sync")])
def test_an_event_no_snapshot_holds_is_known_by_the_name_the_model_read(world, monkeypatch, language, line, target):
    two_calendars(world, monkeypatch, [("22", "18:00", "19:00", "Yoga", "evyoga")], language)
    fail(world, google=EXPIRED)
    assert expired(carry(world, line, op_text("event-cancel", {"target": target}))[0], "Google", cfg={"language": language})


@pytest.mark.parametrize("fault, key", [("locked", "EV_STORE_LOCKED"), ("folder", "NW_ITEMS_REFUSED_FOLDER")])
def test_the_other_two_reasons_are_said_for_such_a_name_too(world, monkeypatch, fault, key):
    two_calendars(world, monkeypatch, WORK)
    if fault == "locked":
        store_in_state(monkeypatch, "locked")
        fail(world, google=EXPIRED)
        assert alone(carry(world, "Cancel my outlook meeting", CANCEL)[0], key, CFG, name=EN_NAME)
    else:
        refuse_folder(world)
        reply = carry(world, "Cancel my outlook meeting", CANCEL)[0]
        assert "\n" not in reply and pk.said(reply, key, CFG) and not pk.said(reply, "EV_NAME_NONE", CFG, days=30), reply


DENTIST = [("22", "10:00", "11:00", "Dentist", "evden"), ("23", "10:00", "11:00", "outlook meeting", "evwork"), ("24", "10:00", "11:00", "Outlook review", "evrev")]


@pytest.mark.parametrize("age", AGES)
@pytest.mark.parametrize("language, cfg, line, slots", [
    ("en", CFG, "Cancel the dentist on outlook", {}), ("en", CFG, "Cancel the dentist on outlook", {"target": "dentist"}),
    ("en", CFG, "Cancel the dentist on outlook", {"target": "dentist on outlook"}), ("pt-BR", PT, "Cancela o dentist no outlook", {}),
    ("pt-BR", PT, "Cancela o dentist do outlook", {"target": "dentist"}),
])
def test_the_dentist_on_outlook_with_only_google_expired_is_still_not_found(world, monkeypatch, language, cfg, line, slots, age):
    two_calendars(world, monkeypatch, DENTIST, language, age)
    fail(world, google=EXPIRED)
    reply, extras = carry(world, line, op_text("event-cancel", slots))
    assert alone(reply, "EV_NAME_NONE", cfg, days=30) and nothing_opened(world, extras), reply


@pytest.mark.parametrize("title", ["Outlook", "Outlook review"])
def test_a_title_that_shares_only_the_account_word_with_the_line_is_no_sign(world, monkeypatch, title):
    two_calendars(world, monkeypatch, [("22", "10:00", "11:00", title, "evonly")])
    fail(world, google=EXPIRED)
    assert alone(carry(world, "Cancel the dentist on outlook", CANCEL)[0], "EV_NAME_NONE", CFG, days=30)


@pytest.mark.parametrize("day", ["", " tomorrow", " on friday"])
def test_the_old_snapshot_only_chooses_the_sentence_whatever_the_day(world, monkeypatch, day):
    two_calendars(world, monkeypatch, WORK)
    fail(world, google=EXPIRED)
    reply, extras = carry(world, "Cancel my outlook meeting" + day, CANCEL)
    assert expired(reply, "Google", cfg=CFG) and nothing_opened(world, extras) and "meeting" not in reply and "10:00" not in reply, reply


def test_the_dentist_on_outlook_with_the_outlook_calendar_expired_names_outlook_alone(world, monkeypatch):
    two_calendars(world, monkeypatch, DENTIST)
    fail(world, google=EXPIRED, outlook=EXPIRED)
    assert expired(carry(world, "Cancel the dentist on outlook", CANCEL)[0], "Outlook", cfg=CFG)


def test_such_a_name_is_not_found_only_when_every_calendar_answered(world, monkeypatch):
    two_calendars(world, monkeypatch, [("22", "18:00", "19:00", "Yoga", "evyoga")])
    assert alone(carry(world, "Cancel my outlook meeting", op_text("event-cancel", {"target": "outlook meeting"}))[0], "EV_NAME_NONE", CFG, days=30)
    world["snaps"].later(hours=30)
    fail(world, google=BROKEN)
    assert alone(carry(world, "Cancel my outlook meeting", op_text("event-cancel", {"target": "outlook meeting"}))[0], "EV_CHECK_FAILED", CFG)


def test_the_kind_of_a_failure_is_kept_for_the_line_only():
    turn_gate.note_reason("agenda", None, "store")
    assert turn_gate.failed_kind("agenda") is None, "outside a turn nothing is kept"
    with turn_gate.turn():
        turn_gate.note_reason("agenda", None, "store")
        assert turn_gate.failed_kind("agenda") == "store" and turn_gate.failed_reason("agenda") is None, "the lists read the reason: it stays empty"
    with turn_gate.turn():
        assert turn_gate.failed_kind("agenda") is None
