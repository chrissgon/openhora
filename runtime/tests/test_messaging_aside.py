"""One project that the messaging bridge cannot read is set aside, and the others are served whole (SERVICE-STARTS, #1532)."""
import sqlite3
import threading
from types import SimpleNamespace

import pytest

import standin_tree as st
from test_messaging import SENDER, world  # noqa: F401

phrases, shell_kit, bridges, providers, ops = (st.load(n) for n in ("phrases", "shell_kit", "messaging_bridge", "messaging_provider", "ops"))
LOCKED, BROKEN = sqlite3.OperationalError("database is locked"), sqlite3.DatabaseError("file is not a database")
OTHER = "8123456789"


@pytest.fixture
def two(world):  # noqa: F811
    """Two projects of one sender: the first can be damaged (`w.damage[path] = an error`)."""
    folder = world.tmp / "paper-boats"
    folder.mkdir()
    world.projects.append({"id": shell_kit.project_id(str(folder)), "name": "paper-boats", "path": str(folder), "data_dir": str(world.tmp / "data")})
    world.damage, world.reads, good = {}, [], world.fake.config_answer

    def config(path):
        world.reads.append(path)
        if path in world.damage:
            raise world.damage[path]
        return good(path)
    world.fake.config_answer = config
    world.bridge = world.make()
    world.first, world.second = world.projects
    world.bridge.recheck()
    world.said = []
    world.bridge.messenger.send = lambda chat, message: world.said.append((chat, message["text"])) or str(len(world.said))
    world.say = lambda text, **more: world.bridge.handle_safely({"private": True, "chat": SENDER, "sender": SENDER, "text": text, **more})
    return world


def ran(w):
    for thread in threading.enumerate():
        if thread is not threading.current_thread() and thread.daemon:
            thread.join(2)
    return [c[1] for c in w.fake.calls if c[0] == "say"]


ASIDE = phrases.en("PROJECT_ASIDE").replace("{name}", "northwind-shop")


@pytest.mark.parametrize("error", [LOCKED, BROKEN, FileExistsError("x"), RecursionError(), ops.OpsError("runtime.json is odd", 3)], ids=lambda e: type(e).__name__)
def test_a_project_that_fails_is_set_aside_and_the_other_is_served(two, error):
    two.damage[two.first["path"]] = error
    two.bridge.recheck()
    assert [p["name"] for p in two.bridge.projects] == ["paper-boats"]
    two.bridge.tick_safely()
    two.bridge.recheck()
    assert len([line for line in two.log if line.startswith("skipping northwind-shop")]) == 1
    assert str(two.tmp) not in " ".join(two.log)


def test_a_line_for_a_project_set_aside_is_answered_and_never_given_to_the_other(two):
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.say("what is new?")
    assert two.said == [(SENDER, ASIDE + " " + phrases.en("PROJECT_ASIDE_OTHERS"))] and ran(two) == []
    two.say("/project paper-boats")
    two.say("what is new?")
    assert ran(two) == [two.second["path"]]


def test_a_repaired_project_answers_the_next_line_with_no_new_start(two):
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.damage.clear()
    two.say("what is new?")
    assert ran(two) == [two.first["path"]] and ASIDE not in [t for _, t in two.said]


def test_a_store_that_does_not_answer_is_waited_for_once_and_not_at_each_line(two):
    two.damage[two.first["path"]] = LOCKED
    two.reads.clear()
    for _ in range(4):
        two.say("what is new?")
    two.bridge.recheck()
    assert two.reads.count(two.first["path"]) == 1 and len(two.said) == 4


def test_a_stranger_is_told_nothing(two):
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.bridge.handle_safely({"private": True, "chat": OTHER, "sender": OTHER, "text": "hello"})
    two.bridge.handle_safely({"private": False, "chat": "-100", "sender": SENDER, "text": "hello"})
    assert two.said == []


def test_a_tap_on_a_card_of_a_project_set_aside_does_nothing_and_is_answered(two):
    two.bridge.ledger.add({"project": two.first["id"], "pending_id": 7, "kind": "decision", "content_sha256": "b" * 64, "chat": SENDER, "message_id": "9", "actions": {"1:approve": "approve"},
                           "sent_at": "2026-10-11T10:00:00+00:00", "whole": True, "approvable": True, "blocked": None, "effect_word": None})
    acked = []
    two.bridge.messenger.ack = acked.append
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.bridge.chosen[SENDER] = two.second["id"]
    two.say(None, action="1:approve", action_ref="r1")
    assert acked == ["r1"] and two.said[0][1].startswith(ASIDE) and not [c for c in two.fake.calls if c[0] == "approve"]


def test_a_waiting_line_waits_for_its_project_and_runs_once_when_it_is_back(two):
    two.bridge.keep(two.first, SENDER, "what is new?")
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.bridge.drain_safely()
    assert len(two.bridge.waiting) == 1 and ran(two) == []
    two.damage.clear()
    two.bridge.recheck()
    two.bridge.drain_safely()
    assert ran(two) == [two.first["path"]] and two.bridge.waiting == []


def test_a_line_that_breaks_in_the_middle_is_told(two):
    def broken(*a, **k):
        raise BROKEN
    two.fake.say = broken
    two.say("what is new?")
    ran(two)
    assert [t for _, t in two.said] == [phrases.en("LINE_BROKE")]


def test_a_reminder_that_went_out_and_could_not_be_marked_is_marked_first_and_never_sent_twice(two):
    sent, marks = {"id": 3, "chat": SENDER, "text": "water the plants", "due_local": "2026-10-11T10:00", "late": False}, []
    two.fake.reminders_due = lambda path, platform: {"send": [sent] if path == two.first["path"] and 3 not in marks else [], "missed": 0, "dropped": 0}

    def mark(path, ident):
        if two.damage.get("mark"):
            raise LOCKED
        marks.append(ident)
    two.fake.reminders_sent = mark
    two.damage["mark"] = True
    two.bridge.remind.deliver()
    two.bridge.remind.deliver()
    assert len(two.said) == 1
    two.damage.clear()
    two.bridge.remind.deliver()
    assert len(two.said) == 1 and marks == [3]


def test_a_fault_of_a_tick_never_ends_the_loop(two, monkeypatch):
    stop, ticks = threading.Event(), []

    def tick():
        ticks.append(1)
        if len(ticks) == 2:
            stop.set()
        raise BROKEN
    monkeypatch.setattr(two.bridge, "tick", tick)
    monkeypatch.setattr(two.bridge, "poll_once", lambda wait: 0)
    two.bridge.serve_loop(stop, 0.0)
    assert len(ticks) == 2 and len([line for line in two.log if line.startswith("the notices failed")]) == 1


def test_what_could_not_be_marked_is_tried_again_until_it_is_marked_or_refused(two):
    marks, answers, calls = two.bridge.marks, [BROKEN, BROKEN, ops.OpsError("no such item", 1), None], []

    def call():
        calls.append(1)
        found = answers.pop(0)
        if found:
            raise found
    with pytest.raises(sqlite3.DatabaseError):
        marks.mark(two.first, call)
    with pytest.raises(sqlite3.DatabaseError):
        marks.settle(two.first)
    marks.settle(two.second)
    marks.settle(two.first)
    marks.settle(two.first)
    assert len(calls) == 3      # a refusal says that the item is no longer there to mark


# --- what an answer was said to (CARD-CANCEL, #1495) ---------------------------------------------------------------------------------------------------


def card_of(w, project, message_id="9", kind="decision"):
    w.bridge.ledger.add({"project": project["id"], "pending_id": 7, "kind": kind, "content_sha256": "b" * 64, "chat": SENDER, "message_id": message_id,
                         "actions": {f"{message_id}:approve": "approve"}, "sent_at": "2026-10-11T10:00:00+00:00", "whole": True, "approvable": True, "blocked": None, "effect_word": None})


def done(w) -> list:
    return [c[0] for c in w.fake.calls if c[0] in ("say", "approve", "reject", "release", "answer")]


def test_a_bare_word_after_a_card_of_a_project_set_aside_is_about_that_project(two):
    card_of(two, two.first)
    two.bridge.last_sent[SENDER] = "9"
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.bridge.chosen[SENDER] = two.second["id"]
    two.say("yes")
    ran(two)
    assert done(two) == [] and two.said == [(SENDER, ASIDE + " " + phrases.en("PROJECT_ASIDE_OTHERS"))]


def test_a_reply_to_a_card_of_a_project_never_read_here_is_told_and_never_given_to_the_other(two):
    card_of(two, two.first, kind="question")
    two.bridge = two.make()      # a new start: nothing is known of the first project
    two.bridge.messenger.send = lambda chat, message: two.said.append((chat, message["text"])) or "1"
    two.damage[two.first["path"]] = BROKEN
    two.say("Tuesday", reply_to="9")
    ran(two)
    assert done(two) == [] and [t.startswith(ASIDE) for _, t in two.said] == [True]


def test_a_tap_of_a_sender_who_was_removed_from_a_project_set_aside_does_nothing(two):
    card_of(two, two.first)
    two.bridge.aside.known[two.first["id"]] = {"senders": [OTHER], "cfg": {}, "said": {}}
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.say(None, action="9:approve")
    assert done(two) == [] and two.said == []


@pytest.mark.parametrize("line", ["what is new?", "/pending"])
def test_a_project_that_fails_while_a_line_is_read_is_told_in_the_approved_words(two, line):
    def fails(path, *a, **k):
        two.damage[two.first["path"]] = BROKEN
        refused = two.fake.OpsError(f"the store at {path}: no such table: pending", 1)
        refused.of_store = True
        raise refused
    two.fake.say, two.fake.answers["pending"] = fails, fails
    two.say(line)
    ran(two)
    assert [t.startswith(ASIDE) for _, t in two.said] == [True], two.said


def test_a_served_project_whose_saved_work_fails_in_part_stops_no_word_to_another(two):
    def fails(path, *a, **k):
        if path == two.first["path"]:
            raise BROKEN
        return {} if not a or isinstance(a[0], str) else None
    two.fake.asked_open = fails
    card_of(two, two.first)
    two.fake.answers["pending"] = fails
    listed = two.bridge.projects_for(SENDER)
    assert two.bridge.asked(listed, SENDER) == {}
    assert two.bridge.word_cards(listed, SENDER) == []
    card_of(two, two.first, "10", "question")
    assert two.bridge.question_waits(listed, SENDER) is False
    two.fake.plan_live = fails
    card_of(two, two.first, "11", "plan-confirm")
    assert two.bridge.plan_waits(listed, SENDER) is False


def test_a_mark_that_is_refused_by_a_project_that_reads_well_blocks_nothing(two):
    def refused():
        error = two.fake.OpsError("the store at x: reminder 3 is sent, not sending", 1)
        error.of_store = True
        raise error
    with pytest.raises(two.fake.OpsError):
        two.bridge.marks.mark(two.first, refused)
    two.bridge.marks.settle(two.first)
    assert not two.bridge.marks.left[two.first["id"]]
    dropped = [line for line in two.log if "could not be marked" in line]
    assert len(dropped) == 1 and "reminder 3" not in dropped[0] and two.first["name"] not in dropped[0]


def test_the_reminders_of_the_other_project_go_out_while_one_is_set_aside(two):
    two.damage[two.first["path"]] = BROKEN
    two.fake.reminders_due = lambda path, platform: {"send": [{"id": 1, "chat": SENDER, "text": "water the plants", "due_local": "2026-10-11T10:00", "late": False}]
                                                     if path == two.second["path"] else [], "missed": 0, "dropped": 0}
    two.fake.reminders_sent = lambda path, ident: None
    two.bridge.tick_safely()
    assert [t for _, t in two.said if "water the plants" in t]


@pytest.mark.parametrize("line", ["Tuesday", "a word about it"])
def test_a_reply_that_reaches_the_rows_never_goes_to_another_project(two, monkeypatch, line):
    """A project may be set aside between the look at the start of an update and the row that reads the reply (a job's thread found it): the row drops it too."""
    card_of(two, two.first, kind="question")
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    monkeypatch.setattr(two.bridge.aside, "answer", lambda *given: False)
    two.say(line, reply_to="9")
    ran(two)
    assert done(two) == [] and two.said == []


# --- what the first review asked for -------------------------------------------------------------------------------------------------------------------


def per_project(two, accepted=(), senders=None):
    """The settings of the first project changed: `accepted` False, or another list of senders."""
    good = two.fake.config_answer

    def config(path):
        found = good(path)
        if path == two.first["path"]:
            found = {**found, **({"accepted": False} if accepted is False else {}),
                     **({"messaging": {**found["messaging"], "senders": {"telegram": senders}}} if senders is not None else {})}
        return found
    two.fake.config_answer = config


@pytest.mark.parametrize("line", ["Tuesday", "no", "a word about it"])
@pytest.mark.parametrize("kind", ["question", "plan", "effect"])
@pytest.mark.parametrize("how", ["waits to be accepted", "no longer lists the sender"])
def test_a_reply_to_a_card_of_a_project_that_does_not_serve_the_sender_reaches_no_other(two, how, kind, line):
    card_of(two, two.first, kind=kind)
    per_project(two, accepted=False) if how == "waits to be accepted" else per_project(two, senders=[OTHER])
    two.bridge.recheck()
    two.say(line, reply_to="9")
    ran(two)
    assert done(two) == []
    assert [t for _, t in two.said] == ([phrases.en("CONFIG_PENDING")] if how == "waits to be accepted" else [])


def test_a_late_read_that_succeeds_does_not_end_the_time_aside(two):
    """A job's thread began to read before the project was set aside, and got its answer after: the project stays aside until a look of the bridge reads it."""
    good = two.fake.config_answer

    def config(path):
        if path == two.first["path"]:
            two.bridge.aside.put(two.first, LOCKED)
        return good(path)
    two.fake.config_answer = config
    two.bridge.settings(two.first)
    assert two.first["id"] in two.bridge.aside.why and [p["name"] for p in two.bridge.projects] == ["paper-boats"]
    two.fake.config_answer = good
    two.bridge.aside.why[two.first["id"]] = ("busy", 0.0)
    two.bridge.recheck()
    assert two.bridge.aside.why == {} and len(two.bridge.projects) == 2


def test_a_part_of_a_tick_that_fails_stops_no_other_part(two, monkeypatch):
    ran_parts = []

    def fails():
        raise BROKEN
    monkeypatch.setattr(two.bridge.remind, "deliver", fails)
    monkeypatch.setattr(two.bridge.handovers, "deliver", lambda: ran_parts.append("hand-overs"))
    two.bridge.tick()
    assert ran_parts == ["hand-overs"]


def test_the_notices_of_one_project_that_fail_stop_no_other(two, monkeypatch):
    looked = []

    def notify(project, *a, **k):
        looked.append(project["name"])
        if project["id"] == two.first["id"]:
            raise BROKEN
        return 0
    monkeypatch.setattr(two.bridge, "notify_project", notify)
    two.bridge.tick()
    assert looked == ["northwind-shop", "paper-boats"]


def test_a_kept_line_whose_project_fails_as_it_starts_is_not_dropped_in_silence(two):
    two.bridge.keep(two.first, SENDER, "what is new?")
    two.damage[two.first["path"]] = BROKEN
    two.bridge.drain_safely()
    ran(two)
    assert [t for _, t in two.said] == [ASIDE] and done(two) == []


def test_a_project_that_is_busy_is_not_read_again_for_a_line(two, monkeypatch):
    """Also while another project of the sender, broken and not busy, is read again for that same line."""
    monkeypatch.setattr(bridges.aside, "AGAIN", 0.0)
    two.damage[two.first["path"]], two.damage[two.second["path"]] = LOCKED, BROKEN
    two.bridge.recheck()
    two.reads.clear()
    for _ in range(3):
        two.say("what is new?")
    assert two.reads.count(two.first["path"]) == 0 and two.reads.count(two.second["path"]) == 3
    two.damage.pop(two.second["path"])
    two.bridge.aside.why.pop(two.second["id"])
    two.reads.clear()
    two.say("what is new?")
    assert two.reads.count(two.first["path"]) == 0


def test_a_sender_of_an_unaccepted_file_is_not_remembered(two):
    good = two.fake.config_answer
    per_project(two, accepted=False, senders=[OTHER])
    two.bridge.recheck()
    two.fake.config_answer = good
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.bridge.handle_safely({"private": True, "chat": OTHER, "sender": OTHER, "text": "hello"})
    assert two.said == []


@pytest.fixture
def stopping(world):  # noqa: F811
    """A bridge that stops, over one project that is set aside, with a session that holds what arrived."""
    stop = st.load("messaging_stop")
    broken = []
    good = world.fake.config_answer

    def config(path):
        if broken:
            raise BROKEN
        return good(path)
    world.fake.config_answer = config
    plain = world.make()
    bridge = stop.StopBridge(world.fake, world.projects, plain.messenger, plain.ledger, "telegram", world.log.append, state_dir=str(world.tmp))
    bridge.recheck()
    broken.append(True)
    bridge.recheck()
    bridge.messenger.session = SimpleNamespace(inbox=[], inbox_cv=threading.Condition(), generation=1)
    bridge.messenger.send = lambda chat, message: "1"
    assert bridge.projects == []
    return bridge


def test_a_message_missed_from_a_sender_of_a_project_set_aside_is_owed_a_word(stopping):
    stopping.missed(SENDER)
    assert list(stopping.untold) == [SENDER]


def test_a_stop_owes_a_word_to_the_senders_of_a_project_set_aside(stopping):
    stopping.messenger.session.inbox.append({"chat": SENDER, "sender": SENDER, "text": "hello"})
    stopping.finish()
    assert list(stopping.untold) == [SENDER]


def test_the_log_quotes_no_key_of_the_settings_that_nobody_knows(two):
    said = bridges.reason_of(ops.OpsError("runtime.json area agent garden: unknown key hunter two (known: pack, mode)", 3))
    assert "hunter" not in said and "unknown key" in said and "known: pack, mode" in said


@pytest.mark.parametrize("how", ["waits to be accepted", "no longer lists the sender"])
def test_a_no_to_a_card_of_a_project_that_does_not_serve_the_sender_stops_no_search_of_another(two, how):
    stops = []
    two.fake.research_stop = lambda path, key: stops.append(path) or True
    card_of(two, two.first, kind="plan-confirm")
    per_project(two, accepted=False) if how == "waits to be accepted" else per_project(two, senders=[OTHER])
    two.bridge.recheck()
    two.say("no", reply_to="9")
    ran(two)
    assert stops == [] and done(two) == []


def test_every_mark_left_of_a_project_is_tried_in_one_settle(two):
    marked = []

    def later(n):
        def call():
            if not marked and n == 0 and not two.ready:
                raise LOCKED
            marked.append(n)
        return call
    two.ready = False
    for n in (0, 1):
        two.bridge.marks.left.setdefault(two.first["id"], []).append(later(n))
    two.ready = True
    two.bridge.marks.settle(two.first)
    assert marked == [0, 1]


def test_only_the_project_of_the_card_says_that_it_waits_to_be_accepted(two):
    third = two.tmp / "tin-kettle"
    third.mkdir()
    two.projects.append({**two.second, "id": shell_kit.project_id(str(third)), "name": "tin-kettle", "path": str(third)})
    card_of(two, two.second)
    good = two.fake.config_answer

    def config(path):
        found = good(path)
        if path == two.second["path"]:
            return {**found, "messaging": {**found["messaging"], "senders": {"telegram": [OTHER]}}}
        return {**found, "accepted": False} if path == two.first["path"] else found
    two.fake.config_answer = config
    send = two.bridge.messenger.send
    two.bridge = two.make()
    two.bridge.messenger.send = send
    two.bridge.recheck()
    assert [p["name"] for p in two.bridge.projects] == ["paper-boats", "tin-kettle"]
    two.say("Tuesday", reply_to="9")
    assert two.said == []


def test_a_project_set_aside_does_not_say_that_it_waits_to_be_accepted(two):
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.damage.clear()
    per_project(two, accepted=False)
    two.bridge.config_pending({"private": True, "text": "hello"}, SENDER, SENDER)
    assert two.said == []


def test_the_senders_of_a_settings_file_are_read_when_they_are_given_as_objects(two):
    two.fake.project_config = SimpleNamespace(load=lambda path: {"raw": {"messaging": {"senders": {"telegram": [{"id": SENDER}]}}}})
    two.bridge = two.make()
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    assert [p["name"] for p in two.bridge.aside.of(SENDER)] == ["northwind-shop"]


def test_a_sender_with_no_other_project_is_told_of_no_other(two):
    good = two.fake.config_answer
    two.fake.config_answer = lambda path: good(path) if path == two.first["path"] else {**good(path), "messaging": {**good(path)["messaging"], "senders": {"telegram": [OTHER]}}}
    two.bridge.recheck()
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.say("what is new?")
    assert two.said == [(SENDER, ASIDE)]


def test_a_button_that_cannot_be_acknowledged_is_still_answered(two):
    card_of(two, two.first)

    def ack(ref):
        raise providers.MessengerError("deferred", "no")
    two.bridge.messenger.ack = ack
    two.damage[two.first["path"]] = BROKEN
    two.bridge.recheck()
    two.say(None, action="9:approve", action_ref="r1")
    assert two.said and two.said[0][1].startswith(ASIDE)
