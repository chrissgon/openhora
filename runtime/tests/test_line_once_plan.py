"""An old answer never confirms or ends a plan it was not said to (LINE-ONCE-2, issue 1404), over the REAL messaging bridge and the REAL operations layer on the stand-in tree with a stand-in router,
messenger and model; offline, invented names. A line acts on what was open when it ARRIVED: while it waits, is read or is tried again, the old question's Yes runs nothing, and its own yes, no or number
reaches no newer plan, draft, list or question. The person is told once that the older question no longer waits. The rules without the bridge: test_line_moment.py.

Two senders: one no model reads first (`desk`, English), and one the interpreter reads (`rig`, both languages). Order is made by events and by the locks themselves, never by a pause.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_line_once_plan.py
"""
from __future__ import annotations

import contextlib
import json
import sqlite3
import threading

import pytest

import plan_bridge_kit
import standin_tree as st
from test_commands_in_words import docs, op, rig  # noqa: F401
from test_line_once import lines, no_passes, planned, words  # noqa: F401
from test_messaging_brake_leg import ROUTE, deliver, until
from test_one_line_one_request import LINE, Other, other, quick, requests  # noqa: F401
from test_ops_natural import ASKER, FLOW, KEY, OWNER, router_says, stored, with_senders, world  # noqa: F401
from test_router_binding import QUESTION, open_questions

bridge = st.load("messaging_bridge")
card_revise = st.load("ops_card_revise")
drafts = st.load("drafts")
interpreter_route = st.load("interpreter_route")
messaging_provider = st.load("messaging_provider")
natural = st.load("natural")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_say = st.load("ops_say")
ops_turn = st.load("ops_turn")
phrases = st.load("phrases")
plan_confirm = st.load("plan_confirm")
shell_kit = st.load("shell_kit")
turn_gate = st.load("turn_gate")


def told_ended(texts) -> int:
    """How many times the person was told that the older question no longer waits."""
    return sum(text.count(said) for text in texts for said in phrases.every("PLAN_ENDED"))


def plan_of(world, who):  # noqa: F811
    return (plan_confirm.live(world["path"], KEY[who]) or {}).get("id")


def tap(b, who, button):
    b.handle({"update_id": 9, "sender": who, "chat": who, "private": True, "text": None, "action": button, "action_ref": "ref-1", "reply_to": None})


# --- a sender no model reads first -----------------------------------------------------------------------------------------------------------------


class Desk:
    """The bridge, and what the plans of a sender ran."""

    def __init__(self, world, brig, ran):  # noqa: F811
        self.world, self.brig, self.ran, self.bridge = world, brig, ran, brig.bridge
        self.releases = []

    def ask(self, n, who="owner", chat=OWNER) -> dict:
        """The sender is asked "Shall I go ahead?" about task `n`; the buttons {"yes": id, "no": id}."""
        ctx, extras = ops_core.context(self.world["path"]), {}
        reply = plan_confirm.ask(self.world["path"], ctx, "stop-task", {"task_id": n}, f"stop task {n}", KEY[who], extras)
        self.bridge.ask_plan(self.brig.project, chat, reply, extras["plan_confirm"])
        return self.brig.question_actions(chat)

    def press(self, button, chat=OWNER) -> str:
        """What the button answers when nothing runs."""
        before = len(self.brig.texts(chat))
        tap(self.bridge, chat, button)
        assert until(lambda: self.ran or len(self.brig.texts(chat)) > before)
        return self.brig.texts(chat)[-1]

    def hold(self):
        """A model call of the project holds its slot; the function that lets it go."""
        go = threading.Event()
        self.releases.append(go)
        self.bridge.start_job(self.brig.project["id"], "say", lambda: go.wait(30))
        return go.set

    def plan(self, who="owner"):
        return plan_of(self.world, who)


@pytest.fixture
def desk(world, tmp_path, monkeypatch):  # noqa: F811
    with_senders(world)
    b = plan_bridge_kit.build(world, tmp_path, monkeypatch)
    b.now, ran = [0.0], []
    b.bridge.monotonic = lambda: b.now[0]
    monkeypatch.setattr(ops, "stop_task", lambda project, task_id, channel=None, sender=None: ran.append(task_id) or {"task": task_id, "already": False})

    def again():
        b.now[0] += bridge.QUEUE_RETRY + 1
        b.bridge.drain()
        assert b.idle()
    b.again = again
    found = Desk(world, b, ran)
    yield found
    for go in found.releases:
        go.set()
    plan_bridge_kit.finish(b)


def gone(text) -> bool:
    return text in phrases.every("PLAN_GONE")


@pytest.mark.parametrize("line", [LINE, "/new " + LINE])
def test_the_old_yes_runs_nothing_once_a_newer_line_waits(desk, line):
    old = desk.ask(5)
    desk.hold()
    desk.brig.say(line, sender=OWNER)
    assert len(desk.bridge.waiting) == 1 and desk.plan() is None, "ended when the line was kept"
    assert told_ended(desk.brig.texts()) == 1
    assert gone(desk.press(old["yes"])) and desk.ran == []


def test_a_line_that_is_refused_because_too_many_wait_ends_the_plan_too(desk):
    desk.hold()
    desk.brig.say(LINE, sender=OWNER)
    old = desk.ask(5)
    desk.brig.say("a second line of the same chat", sender=OWNER)
    assert len(desk.bridge.waiting) == 1 and desk.plan() is None and told_ended(desk.brig.texts()) == 1
    assert gone(desk.press(old["yes"])) and desk.ran == []


@pytest.mark.parametrize("newer", [False, True])
def test_a_line_that_waited_too_long_brings_no_plan_back_and_ends_no_newer_one(desk, newer):
    old = desk.ask(5)
    desk.hold()
    desk.brig.say(LINE, sender=OWNER)
    made = desk.ask(6) if newer else None
    live = desk.plan()
    desk.brig.now[0] += bridge.QUEUE_WAIT + 1
    desk.bridge.drain()
    assert desk.bridge.waiting == [] and desk.plan() == live and (live is not None) == newer
    assert told_ended(desk.brig.texts()) == 1, "once, when the line was kept"
    assert gone(desk.press(old["yes"])) and desk.ran == []
    if newer:
        desk.press(made["yes"])
        assert desk.ran == [6]


def test_the_retry_of_a_kept_line_leaves_the_newer_plan(desk):
    desk.ask(5)
    let_go = desk.hold()
    desk.brig.say(LINE, sender=OWNER)
    desk.ask(6)
    newer = desk.plan()
    let_go()
    assert desk.brig.idle()
    desk.brig.again()
    assert desk.bridge.waiting == [] and lines(desk.world) == [LINE] and desk.plan() == newer and told_ended(desk.brig.texts()) == 1


def test_a_line_of_another_sender_that_waits_leaves_the_plan(desk):
    old = desk.ask(5)
    desk.hold()
    desk.brig.say(LINE, sender=ASKER)
    assert len(desk.bridge.waiting) == 1 and desk.plan() is not None and told_ended(desk.brig.texts(OWNER) + desk.brig.texts(ASKER)) == 0
    desk.press(old["yes"])
    assert desk.ran == [5]


@pytest.mark.parametrize("word,runs", [("no", []), ("yes", [5])])
def test_a_word_said_to_the_question_is_read_at_once_while_the_project_works(desk, word, runs):
    desk.ask(5)
    desk.hold()
    desk.brig.say(word, sender=OWNER)
    assert until(lambda: desk.plan() is None) and desk.bridge.waiting == [] and until(lambda: desk.ran == runs)


@pytest.mark.parametrize("word", ["yes", "no"])
def test_a_word_that_was_refused_says_nothing_to_a_plan_made_later(desk, other, word):  # noqa: F811
    other.asked(ops_core.context(desk.world["path"]))      # before the line comes, with no plan live
    desk.brig.say(word, sender=OWNER)
    assert desk.brig.idle() and len(desk.bridge.waiting) == 1
    made = desk.ask(6)
    newer = desk.plan()
    other.ends()
    desk.brig.again()
    assert desk.bridge.waiting == [] and desk.plan() == newer and desk.ran == []
    desk.press(made["yes"])
    assert desk.ran == [6]


def test_a_no_that_was_refused_drops_no_draft_made_later(desk, other):  # noqa: F811
    other.asked(ops_core.context(desk.world["path"]))
    desk.brig.say("no", sender=OWNER)
    assert desk.brig.idle() and len(desk.bridge.waiting) == 1
    drafts.put("messaging", KEY["owner"], {"kind": "remind", **natural._draft("time", "one", "remind me", "call the bank")}, "remind")
    draft = drafts.get("messaging", KEY["owner"])
    other.ends()
    desk.brig.again()
    assert desk.bridge.waiting == [] and draft is not None and drafts.get("messaging", KEY["owner"]) == draft


def test_a_no_whose_question_is_gone_answers_no_newer_one_and_starts_no_run(desk, other):  # noqa: F811
    path, other.armed = desk.world["path"], False
    router_says(desk.world, QUESTION)
    ops.say(path, LINE, channel="messaging", sender=KEY["owner"])
    first = open_questions(desk.world)
    assert len(first) == 1
    other.armed = True
    other.asked(ops_core.context(path))
    desk.brig.say("no", sender=OWNER)
    assert desk.brig.idle() and len(desk.bridge.waiting) == 1
    other.ends()
    ops.answer(path, first[0], "the north one", channel="terminal")
    ops.say(path, "a request about something else", channel="messaging", sender=KEY["owner"])
    second, made = open_questions(desk.world), requests(desk.world)
    assert second and second != first
    desk.brig.again()
    assert desk.bridge.waiting == [] and open_questions(desk.world) == second and requests(desk.world) == made
    assert desk.brig.texts()[-1] in phrases.every("QUESTION_GONE")


def test_the_kept_sentence_says_in_one_line_that_the_older_question_ended(desk):
    desk.ask(5)
    desk.hold()
    desk.brig.say(LINE, sender=OWNER)
    assert desk.brig.texts()[-1] == f"{phrases.en('QUEUED_NEXT')} {phrases.en('PLAN_ENDED')}"
    desk.brig.say(LINE, sender=ASKER)
    assert desk.brig.texts(ASKER)[-1] == phrases.en("QUEUED"), "no plan of theirs ended"


@pytest.mark.parametrize("word,said,runs", [("yes", "PLAN_NOT_LAST", [5]), ("no", "PLAN_DROPPED", [])])
def test_a_word_that_is_not_the_last_message_is_read_by_code_while_the_project_works(desk, word, said, runs):
    old = desk.ask(5)
    desk.hold()
    desk.bridge.reply(OWNER, "a message in between")
    desk.brig.say(word, sender=OWNER)
    assert until(lambda: desk.brig.texts()[-1] in phrases.every(said)) and desk.bridge.waiting == [] and told_ended(desk.brig.texts()) == 0
    assert until(lambda: all(j["state"] != "running" or j["op"] == "say" for j in desk.bridge.jobs.values()))
    desk.press(old["yes"])
    assert desk.ran == runs


def test_a_command_that_is_refused_while_the_project_works_ends_the_plan_and_says_so(desk):
    """A command that is no act of the bridge takes the project's place and is refused, as it always was (issue 1414 is about that); the older question ends with it."""
    old = desk.ask(5)
    desk.hold()
    desk.bridge.say(desk.brig.project, OWNER, "/progress")
    assert desk.brig.texts()[-1] == f"{phrases.en('STILL_WORKING')} {phrases.en('PLAN_ENDED')}" and desk.plan() is None and desk.bridge.waiting == []
    assert gone(desk.press(old["yes"])) and desk.ran == []


def test_a_line_whose_sender_may_no_longer_talk_ends_the_plan_and_the_person_is_told_once(desk, monkeypatch):
    old, real = desk.ask(5), desk.bridge.allow

    def allow(project, op, *a, **k):
        if op == "say":
            raise bridge.Refused("this is not allowed here")
        return real(project, op, *a, **k)
    monkeypatch.setattr(desk.bridge, "allow", allow)
    desk.brig.say(LINE, sender=OWNER)
    assert desk.brig.idle() and desk.plan() is None and told_ended(desk.brig.texts()) == 1
    assert gone(desk.press(old["yes"])) and desk.ran == []


def test_a_line_that_fails_ends_the_plan_and_the_person_is_told_once(desk, monkeypatch):
    old = desk.ask(5)

    def broken(*a, **k):
        raise ops_core.OpsError("invented fault", 1)
    monkeypatch.setattr(ops_say, "_say_route", broken)
    desk.brig.say(LINE, sender=OWNER)
    assert desk.brig.idle() and desk.plan() is None and told_ended(desk.brig.texts()) == 1
    assert gone(desk.press(old["yes"])) and desk.ran == []


@pytest.mark.parametrize("result,stays", [({"reply": "Which day?", "resend": None}, True), (None, False)])
def test_a_write_leaves_the_plan_and_one_that_could_not_be_read_ends_it(desk, monkeypatch, result, stays):
    old, inside = desk.ask(5), []

    def write(*a, **k):
        inside.append(bool(plan_confirm.live(desk.world["path"], KEY["owner"])["closed"]))
        if result is None:
            raise ops_core.OpsError("invented fault", 1)
        return result
    monkeypatch.setattr(ops, "natural_write", write)
    desk.bridge.write(desk.brig.project, OWNER, "write to the clinic")
    assert desk.brig.idle() and inside == [True], "closed while the line is read"
    assert (desk.plan() is not None) == stays and told_ended(desk.brig.texts()) == (not stays)
    desk.press(old["yes"])
    assert desk.ran == ([5] if stays else [])


@pytest.mark.parametrize("result,stays", [({"say": "Changed.", "resend": None}, True), ({"notice": True}, True), ({"say": "Later.", "resend": None, "unread": True}, False), (None, False)])
def test_a_change_of_a_card_leaves_the_plan_and_one_that_could_not_be_read_ends_it(desk, monkeypatch, result, stays):
    old = desk.ask(5)

    def revise(*a, **k):
        assert plan_confirm.live(desk.world["path"], KEY["owner"])["closed"]
        if result is None:
            raise ops_core.OpsError("invented fault", 1)
        return result
    monkeypatch.setattr(ops, "card_revise", revise)
    monkeypatch.setattr(desk.bridge.notice, "hold", lambda *a, **k: None)
    moment = desk.bridge.arrived(desk.brig.project, OWNER, "make it 10")
    desk.bridge.revise_now(desk.brig.project, OWNER, {"pending_id": 1, "content_sha256": "x"}, "make it 10", "text", moment)
    assert (desk.plan() is not None) == stays and told_ended(desk.brig.texts()) == (not stays)
    desk.press(old["yes"])
    assert desk.ran == ([5] if stays else [])


def test_a_try_that_comes_without_its_moment_touches_no_plan(desk):
    desk.ask(5)
    was = desk.plan()
    ops.say(desk.world["path"], LINE, channel="messaging", sender=KEY["owner"], stored_line="spent")
    assert desk.plan() == was and not plan_confirm.live(desk.world["path"], KEY["owner"])["closed"]


def closed(world, who="owner"):  # noqa: F811
    """Whether the plan of the sender is closed; None with no plan."""
    item = plan_confirm.live(world["path"], KEY[who])
    return None if item is None else bool(item.get("closed"))


def once_broken(monkeypatch, owner, name, fault, times=1):
    """`owner.name` raises `fault` the first `times` times; the list of its faults."""
    real, hits = getattr(owner, name), []

    def broken(*a, **k):
        if len(hits) < times:
            hits.append(1)
            raise fault
        return real(*a, **k)
    monkeypatch.setattr(owner, name, broken)
    return hits


UPDATE = {"update_id": 1, "sender": OWNER, "chat": OWNER, "private": True, "action": None, "action_ref": None, "reply_to": None}
FAULTS = {"no thread": RuntimeError("can't start new thread"), "stopping": shell_kit.Stopping("the bridge is stopping")}


@pytest.mark.parametrize("line", [LINE, "/progress", "write to the clinic"])
@pytest.mark.parametrize("fault", sorted(FAULTS))
def test_a_line_whose_job_cannot_start_ends_the_plan_and_the_person_is_told_once(desk, monkeypatch, line, fault):
    old = desk.ask(5)
    if line.startswith("write"):
        monkeypatch.setattr(desk.bridge, "say", lambda project, chat, text: desk.bridge.write(project, chat, text))
    hits = once_broken(monkeypatch, desk.bridge, "start_job", FAULTS[fault])
    desk.bridge.handle_safely({**UPDATE, "text": line})
    assert hits and desk.plan() is None, "no plan stays closed when the line that closed it is gone"
    assert told_ended(desk.brig.texts()) == (fault == "no thread")
    assert gone(desk.press(old["yes"])) and desk.ran == []


@pytest.mark.parametrize("how", ["line", "write", "card"])
def test_a_line_that_an_unexpected_fault_lost_ends_the_plan_and_the_person_is_told_once(desk, monkeypatch, how):
    old, fault = desk.ask(5), RuntimeError("invented fault")
    if how == "line":
        once_broken(monkeypatch, ops_say, "_say_route", fault)
        desk.brig.say(LINE, sender=OWNER)
        assert desk.brig.idle()
    else:
        once_broken(monkeypatch, ops, "natural_write" if how == "write" else "card_revise", fault)
        moment = desk.bridge.arrived(desk.brig.project, OWNER, "make it 10")
        with pytest.raises(RuntimeError):
            if how == "write":
                desk.bridge.write_now(desk.brig.project, OWNER, "make it 10", moment=moment)
            else:
                desk.bridge.revise_now(desk.brig.project, OWNER, {"pending_id": 1, "content_sha256": "x"}, "make it 10", "text", moment)
    assert desk.plan() is None and told_ended(desk.brig.texts()) == 1
    assert gone(desk.press(old["yes"])) and desk.ran == []


@pytest.mark.parametrize("times", [1, 2, 3])
def test_a_store_that_cannot_be_read_when_the_line_comes_leaves_no_old_question_open(desk, monkeypatch, times):
    old = desk.ask(5)
    desk.hold()
    hits = once_broken(monkeypatch, ops_say, "_open_question", ops_core.OpsError("the store is busy", 1), times)
    desk.brig.say(LINE, sender=OWNER)
    assert hits == [1] and len(desk.bridge.waiting) == 1 and desk.plan() is None and told_ended(desk.brig.texts()) == 1
    assert desk.bridge.waiting[0]["moment"]["question"] == ops_turn.UNREAD
    assert gone(desk.press(old["yes"])) and desk.ran == []


def test_a_write_that_is_refused_ends_the_plan_and_says_so(desk, monkeypatch):
    old = desk.ask(5)
    monkeypatch.setattr(desk.bridge, "needs", lambda *a, **k: "event-create")
    once_broken(monkeypatch, desk.bridge, "allow", bridge.Refused("no"))
    desk.bridge.write(desk.brig.project, OWNER, "write to the clinic")
    assert desk.brig.idle() and desk.plan() is None and told_ended(desk.brig.texts()) == 1
    assert gone(desk.press(old["yes"])) and desk.ran == []


@pytest.mark.parametrize("word", ["yes", "no"])
def test_a_word_that_came_before_the_question_went_out_is_not_its_answer(desk, word):
    desk.ask(5)
    desk.ask(6)
    newer = desk.plan()
    [sent] = [rec["delivered"] for rec in desk.bridge.ledger.data["cards"] if rec.get("plan_item") == newer]
    desk.brig.say(word, sender=OWNER, received=sent - 1)
    assert desk.brig.idle() and desk.ran == [] and desk.plan() == newer and desk.brig.texts()[-1] in phrases.every("PLAN_NOT_LAST")
    [before] = [desk.brig.texts()]
    desk.ask(6)
    desk.brig.say(word, sender=OWNER, received=desk.bridge.wall() + 1)
    assert desk.brig.idle() and desk.ran == ([6] if word == "yes" else []) and desk.plan() is None and len(desk.brig.texts()) > len(before)


def test_a_line_that_goes_on_from_a_card_keeps_the_plan_closed_until_it_was_read(desk, monkeypatch):
    desk.ask(5)
    seen = []
    monkeypatch.setattr(ops, "card_revise", lambda *a, **k: {"pass": True})
    monkeypatch.setattr(desk.bridge, "line", lambda *a, moment=None, **k: lambda: seen.append(closed(desk.world)))
    moment = desk.bridge.arrived(desk.brig.project, OWNER, "make it 10")
    desk.bridge.revise_now(desk.brig.project, OWNER, {"pending_id": 1, "content_sha256": "x"}, "make it 10", "text", moment)
    assert seen == [True] and desk.plan() is None


def test_the_line_of_the_plan_delivered_again_while_the_project_works_ends_nothing(desk):
    """The second delivery waits; the plan is open again at once, and its Yes runs it."""
    old = desk.ask(5)
    desk.hold()
    desk.brig.say("stop task 5", sender=OWNER)
    assert len(desk.bridge.waiting) == 1 and closed(desk.world) is False and told_ended(desk.brig.texts()) == 0
    desk.press(old["yes"])
    assert desk.ran == [5]


def test_a_line_refused_by_the_busy_router_with_no_room_to_wait_says_that_the_question_ended(desk, monkeypatch):
    desk.ask(5)
    monkeypatch.setattr(desk.bridge, "keep", lambda *a, **k: False)
    once_broken(monkeypatch, ops_say, "_say_route", ops_core.RunBusy(ops_say.RUN_BUSY, 1))
    desk.brig.say(LINE, sender=OWNER)
    assert desk.brig.idle() and desk.plan() is None and told_ended(desk.brig.texts()) == 1


def test_the_bridge_and_the_operations_layer_each_refuse_the_yes_while_a_newer_line_is_read(desk, monkeypatch):
    old = desk.ask(5)
    live, moment = plan_confirm.live(desk.world["path"], KEY["owner"]), desk.bridge.arrived(desk.brig.project, OWNER, LINE)
    said = ops.say(desk.world["path"], "yes", channel="messaging", sender=KEY["owner"], plan_ok={"item": live["id"], "sha256": live["state"]["sha256"]})
    assert said["reply"] in phrases.every("PLAN_READING") and desk.ran == []
    with monkeypatch.context() as patched:
        patched.setattr(desk.bridge, "start", lambda *a, **k: pytest.fail("the bridge starts no job for it"))
        assert desk.press(old["yes"]) in phrases.every("PLAN_READING")
    desk.bridge.settled(moment, keep=True)
    desk.press(old["yes"])
    assert desk.ran == [5]


ACCOUNTS = [{"value": "a", "label": "Gmail", "words": ["gmail"]}, {"value": "b", "label": "Outlook", "words": ["outlook"]}, {"value": plan_confirm.ALL_VALUE, "label": "All", "words": []}]


@pytest.mark.parametrize("word,at_once", [("gmail", True), ("yes", True), ("yes?", False)])
def test_the_name_of_an_account_is_read_at_once_while_the_project_works_and_a_question_is_not(desk, word, at_once):
    extras = {}
    plan_confirm.ask(desk.world["path"], ops_core.context(desk.world["path"]), "items", {"kind": "mail"}, "list my e-mails", KEY["owner"], extras, choices=ACCOUNTS)
    was = desk.plan()
    desk.hold()
    desk.brig.say(word, sender=OWNER)
    assert until(lambda: desk.brig.texts())
    assert len(desk.bridge.waiting) == (not at_once) and (desk.plan() == was) == at_once
    assert (desk.brig.texts()[-1] in phrases.every("PLAN_NOT_LAST_ACCOUNT")) == at_once


def test_the_name_of_an_account_waits_for_no_run_of_the_router(desk):
    path = desk.world["path"]
    ctx = ops_core.context(path)
    plan_confirm.ask(path, ctx, "items", {"kind": "mail"}, "list my e-mails", KEY["owner"], {}, choices=ACCOUNTS)
    with ops_core._route_lock(ctx["cfg"]):
        assert ops.say(path, "gmail", channel="messaging", sender=KEY["owner"])["reply"] in phrases.every("PLAN_NOT_LAST_ACCOUNT")


# --- a no, and a question that could not be sent, reach the plan they name and never one made in between ------------------------------------------------------


@pytest.fixture
def between(monkeypatch):
    """Just before the next drop, another line of the owner makes a newer plan (task 6)."""
    real, made = plan_confirm.drop, []

    def drop(project, sender, item=None, once=False):
        if not made:
            made.append(1)
            plan_confirm.ask(project, ops_core.context(project), "stop-task", {"task_id": 6}, "stop task 6", sender, {})
        return real(project, sender, item, once)
    monkeypatch.setattr(plan_confirm, "drop", drop)
    return made


def test_a_no_never_drops_the_plan_made_while_it_was_carried_out(desk, between):
    old = desk.ask(5)
    desk.press(old["no"])
    assert between and plan_confirm.live(desk.world["path"], KEY["owner"])["state"]["args"] == {"task_id": 6}


def test_a_bare_no_read_by_code_never_drops_the_plan_made_while_it_was_carried_out(desk, between):
    desk.ask(5)
    ops.say(desk.world["path"], "no", channel="messaging", sender=KEY["owner"])
    assert between and plan_confirm.live(desk.world["path"], KEY["owner"])["state"]["args"] == {"task_id": 6}


def test_a_question_that_cannot_be_sent_drops_its_own_plan_alone(desk, between, monkeypatch):
    def deliver_(*a, **k):
        raise messaging_provider.MessengerError("network", "invented")
    monkeypatch.setattr(desk.bridge, "deliver", deliver_)
    ctx, extras = ops_core.context(desk.world["path"]), {}
    reply = plan_confirm.ask(desk.world["path"], ctx, "stop-task", {"task_id": 5}, "stop task 5", KEY["owner"], extras)
    desk.bridge.ask_plan(desk.brig.project, OWNER, reply, extras["plan_confirm"])
    assert between and plan_confirm.live(desk.world["path"], KEY["owner"])["state"]["args"] == {"task_id": 6}


# --- the third review --------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("more", [{"text": "no, not task 5 " + "a" * 18000}, {"text": None, "text_length": 60000}])
def test_a_line_that_is_too_long_ends_the_plan_and_says_so(desk, more):
    old = desk.ask(5)
    desk.bridge.handle({**UPDATE, **more})
    assert desk.plan() is None and told_ended(desk.brig.texts()) == 1
    assert gone(desk.press(old["yes"])) and desk.ran == []


def test_a_command_or_a_forward_that_is_too_long_leaves_the_plan(desk):
    desk.ask(5)
    desk.bridge.handle({**UPDATE, "text": "/progress " + "a" * 18000})
    desk.bridge.handle({**UPDATE, "text": "a" * 18000, "forwarded": True})
    assert desk.plan() is not None and closed(desk.world) is False and told_ended(desk.brig.texts()) == 0


@pytest.fixture
def slow_ok(desk, monkeypatch):
    """The job of an OK waits before it takes the plan, until `slow_ok["go"]` is set."""
    real, state = desk.bridge.run_op, {"begun": threading.Event(), "go": threading.Event()}

    def run_op(*a, **k):
        if k.get("plan_ok") is not None:
            state["begun"].set()
            assert state["go"].wait(30)
        return real(*a, **k)
    monkeypatch.setattr(desk.bridge, "run_op", run_op)
    yield state
    state["go"].set()


@pytest.mark.parametrize("line", [LINE, "a" * 18000, "a newer plan"])
def test_a_yes_given_before_a_newer_line_runs_whatever_that_line_does(desk, slow_ok, line):
    old = desk.ask(5)
    tap(desk.bridge, OWNER, old["yes"])
    assert slow_ok["begun"].wait(10)
    if line == "a newer plan":
        newer = desk.ask(6)
    else:
        desk.bridge.handle({**UPDATE, "text": line})
        assert until(lambda: not closed(desk.world))
    slow_ok["go"].set()
    assert until(lambda: desk.ran == [5]) and desk.brig.idle() and told_ended(desk.brig.texts()) == 0
    assert gone(desk.press(old["no"])) if line != "a newer plan" else plan_confirm.live(desk.world["path"], KEY["owner"])["state"]["args"] == {"task_id": 6}
    if line == "a newer plan":
        tap(desk.bridge, OWNER, newer["yes"])
        assert until(lambda: desk.ran == [5, 6])


@pytest.mark.parametrize("fault", ["busy", "stopping", "no thread", "refused"])
def test_an_ok_whose_job_does_not_take_the_plan_gives_it_back(desk, monkeypatch, fault):
    old = desk.ask(5)
    if fault == "refused":
        once_broken(monkeypatch, desk.bridge, "run_op", bridge.Refused("no"))
    else:
        once_broken(monkeypatch, desk.bridge, "start_job", {**FAULTS, "busy": shell_kit.Busy("busy")}[fault])
    with contextlib.suppress(RuntimeError):
        tap(desk.bridge, OWNER, old["yes"])
    assert desk.brig.idle() and desk.ran == [] and not plan_confirm.live(desk.world["path"], KEY["owner"])["accepted"]
    desk.brig.say(LINE, sender=OWNER)
    assert desk.brig.idle() and desk.plan() is None, "the newer line ends it, as any plan that waits"
    assert gone(desk.press(old["yes"])) and desk.ran == []


@pytest.mark.parametrize("late", [False, True])
def test_a_no_received_before_the_question_was_shown_is_not_its_answer(desk, late):
    """Not shown yet: the plan is kept and its question is on its way (`late`: it went out after the line was received, and another message followed it)."""
    ctx, extras = ops_core.context(desk.world["path"]), {}
    said = plan_confirm.ask(desk.world["path"], ctx, "stop-task", {"task_id": 5}, "stop task 5", KEY["owner"], extras)
    received = desk.bridge.wall() - 5
    if late:
        desk.bridge.ask_plan(desk.brig.project, OWNER, said, extras["plan_confirm"])
        desk.bridge.reply(OWNER, "a message in between")
    desk.brig.say("no", sender=OWNER, received=received)
    assert desk.brig.idle() and desk.plan() is not None and desk.brig.texts()[-1] in phrases.every("PLAN_NOT_LAST")
    if not late:
        desk.bridge.ask_plan(desk.brig.project, OWNER, said, extras["plan_confirm"])
    desk.bridge.reply(OWNER, "a message in between")
    desk.brig.say("no", sender=OWNER, received=desk.bridge.wall() + 1)
    assert desk.brig.idle() and desk.plan() is None and desk.brig.texts()[-1] in phrases.every("PLAN_DROPPED")


@pytest.mark.parametrize("line", [LINE, "no"])
def test_a_locked_store_never_stops_the_line_nor_leaves_the_plan_closed(desk, monkeypatch, line):
    old = desk.ask(5)
    desk.bridge.reply(OWNER, "a message in between")
    hits = once_broken(monkeypatch, ops_say, "_open_question", sqlite3.OperationalError("database is locked"))
    desk.brig.say(line, sender=OWNER)
    assert hits and desk.brig.idle() and desk.plan() is None and (lines(desk.world) == [LINE] if line == LINE else desk.brig.texts()[-1] in phrases.every("PLAN_DROPPED"))
    assert gone(desk.press(old["yes"])) and desk.ran == []


def test_a_no_to_a_question_that_could_not_be_read_says_so(desk, monkeypatch):
    once_broken(monkeypatch, ops_say, "_open_question", sqlite3.OperationalError("database is locked"), times=2)      # what waits is read first (CARD-CANCEL), then the line's moment
    desk.brig.say("no", sender=OWNER)
    assert desk.brig.idle() and desk.brig.texts()[-1] in phrases.every("QUESTION_UNREAD") and requests(desk.world) == []


def test_once_the_plan_ran_every_button_of_its_questions_says_that_it_is_closed(desk):
    first, second = desk.ask(5), desk.ask(5)
    desk.press(second["yes"])
    assert until(lambda: desk.ran == [5]) and desk.brig.idle()
    for button in (first["no"], first["yes"], second["no"], second["yes"]):
        before = len(desk.brig.texts())
        tap(desk.bridge, OWNER, button)
        assert until(lambda: len(desk.brig.texts()) > before) and gone(desk.brig.texts()[-1]) and desk.ran == [5]


def test_a_first_question_that_cannot_be_sent_leaves_the_plan_that_the_second_one_shows(desk, monkeypatch):
    path, ctx, asked = desk.world["path"], ops_core.context(desk.world["path"]), []
    for _ in range(2):
        extras = {}
        asked.append((plan_confirm.ask(path, ctx, "stop-task", {"task_id": 5}, "stop task 5", KEY["owner"], extras), extras["plan_confirm"]))
    desk.bridge.ask_plan(desk.brig.project, OWNER, *asked[1])
    buttons = desk.brig.question_actions(OWNER)
    once_broken(monkeypatch, desk.bridge, "deliver", messaging_provider.MessengerError("network", "invented"))
    desk.bridge.ask_plan(desk.brig.project, OWNER, *asked[0])
    desk.press(buttons["yes"])
    assert until(lambda: desk.ran == [5])


def test_the_line_of_a_plan_delivered_twice_reaches_the_planning_agent_once(desk, monkeypatch):
    """A sender no model reads first: the second delivery asks the same question, and starts no run."""
    runs = []
    monkeypatch.setattr(ops_say, "_say_route", lambda *a, **k: runs.append(1))
    desk.ask(5)
    first = desk.plan()
    desk.brig.say("stop task 5", sender=OWNER)
    assert desk.brig.idle() and runs == [] and desk.plan() == first and closed(desk.world) is False


# --- a sender the interpreter reads -----------------------------------------------------------------------------------------------------------------


@pytest.fixture
def reading(rig, monkeypatch):  # noqa: F811
    """A plan of the owner waits for its OK; `rig.gate` holds the interpreter while a line is read, and `rig.read` is set when it has begun."""
    rig.ran = []
    monkeypatch.setattr(ops, "stop_task", lambda project, task_id, channel=None, sender=None: rig.ran.append(task_id) or {"task": task_id, "already": False})
    rig.line(OWNER, words(rig, "para a tarefa 5", "stop task 5"), model=op("stop-task", {"id": "5"}), confirm=False)
    rig.buttons = {word: action for action, word in rig.plan_cards(OWNER)[-1]["actions"].items()}
    rig.model["text"] = ROUTE
    router_says(rig.world, FLOW)
    rig.gate, rig.read, real = threading.Event(), threading.Event(), interpreter_route.complete

    rig.reads = []

    def complete(*a, **k):
        rig.reads.append(1)
        rig.read.set()
        assert rig.gate.wait(30)
        found = real(*a, **k)
        return dict(found, **rig.fault) if rig.fault else found
    rig.fault = None
    monkeypatch.setattr(interpreter_route, "complete", complete)
    rig.sea = words(rig, "me conta o que voce acha do mar", "tell me what you think of the sea")
    rig.idle = lambda: until(lambda: (rig.bridge.drain(), not rig.bridge.waiting and not rig.bridge.exclusive and all(not t.is_alive() for t in rig.bridge.threads))[1], 10.0)

    def press(word="yes"):
        before = len(rig.texts(OWNER))
        tap(rig.bridge, OWNER, rig.buttons[word])
        assert until(lambda: rig.ran or len(rig.texts(OWNER)) > before)
        return rig.texts(OWNER)[-1]
    rig.press = press
    yield rig
    rig.gate.set()


def test_the_old_yes_runs_nothing_while_a_newer_line_is_read_and_says_so(reading):
    deliver(reading, reading.sea)
    assert reading.read.wait(10)
    assert reading.press() in phrases.every("PLAN_READING") and reading.ran == []
    reading.gate.set()
    assert reading.idle() and plan_of(reading.world, "owner") is None
    assert gone(reading.press()) and reading.ran == [], "later the same button says what is true then"


def test_the_old_no_pressed_while_a_newer_line_is_read_ends_the_plan(reading):
    deliver(reading, reading.sea)
    assert reading.read.wait(10)
    assert reading.press("no") in phrases.every("PLAN_DROPPED") and plan_of(reading.world, "owner") is None
    reading.gate.set()
    assert reading.idle() and gone(reading.press()) and reading.ran == []


def test_a_correction_read_after_the_old_yes_was_pressed_makes_the_one_plan_that_runs(reading):
    reading.model["text"] = op("stop-task", {"id": "7"})
    deliver(reading, words(reading, "nao, para a tarefa 7", "no, stop task 7"))
    assert reading.read.wait(10)
    assert reading.press() in phrases.every("PLAN_READING")
    reading.gate.set()
    assert reading.idle() and gone(reading.press())
    reading.buttons = {word: action for action, word in reading.plan_cards(OWNER)[-1]["actions"].items()}
    reading.press()
    assert reading.ran == [7]


@pytest.mark.parametrize("fault", [{"ok": False, "kind": "network"}, {"ok": False, "kind": "timeout"}])
def test_a_line_nobody_could_read_ends_the_plan_and_the_person_is_told_once(reading, fault):
    reading.fault = fault
    deliver(reading, reading.sea)
    assert reading.read.wait(10)
    reading.gate.set()
    assert reading.idle() and plan_of(reading.world, "owner") is None and told_ended(reading.texts(OWNER)) == 1
    assert gone(reading.press()) and reading.ran == []


def test_the_line_of_the_plan_delivered_twice_asks_again_and_either_yes_runs_it_once(reading):
    first = plan_of(reading.world, "owner")
    reading.model["text"] = op("stop-task", {"id": "5"})
    reading.gate.set()
    deliver(reading, words(reading, "para a tarefa 5", "stop task 5"))
    assert reading.idle() and plan_of(reading.world, "owner") == first
    reading.press()
    assert reading.ran == [5]
    reading.buttons = {word: action for action, word in reading.plan_cards(OWNER)[-1]["actions"].items()}
    before = len(reading.texts(OWNER))
    tap(reading.bridge, OWNER, reading.buttons["yes"])
    assert until(lambda: len(reading.texts(OWNER)) > before) and gone(reading.texts(OWNER)[-1]) and reading.ran == [5]


@pytest.mark.parametrize("state", ["limit", "day", "no-key"])
def test_a_line_the_gate_refused_unread_ends_the_plan_and_the_person_is_told_once(reading, monkeypatch, state):
    monkeypatch.setattr(turn_gate, "admit", lambda *a, **k: turn_gate.Refusal(state))
    deliver(reading, words(reading, "nao, para a tarefa 7", "no, stop task 7"))
    assert reading.idle() and not reading.read.is_set() and plan_of(reading.world, "owner") is None and told_ended(reading.texts(OWNER)) == 1
    assert gone(reading.press()) and reading.ran == []


def test_a_line_that_a_closed_conversation_refuses_leaves_the_plan(reading, monkeypatch):
    first = plan_of(reading.world, "owner")
    monkeypatch.setattr(turn_gate, "admit", lambda *a, **k: turn_gate.Refusal(turn_gate.OFF_PERSON))
    deliver(reading, reading.sea)
    assert reading.idle() and plan_of(reading.world, "owner") == first and told_ended(reading.texts(OWNER)) == 0
    reading.press()
    assert reading.ran == [5]


@pytest.mark.parametrize("answer", ["no JSON at all", '{"v":1,"kind":"clarify","why":"other"}'])
def test_a_line_whose_reading_makes_no_sense_ends_the_plan_and_the_person_is_told_once(reading, answer):
    reading.gate.set()
    reading.model["text"] = answer
    deliver(reading, reading.sea)
    assert reading.idle() and plan_of(reading.world, "owner") is None and told_ended(reading.texts(OWNER)) == 1


def test_a_first_leg_that_cannot_start_ends_the_plan_and_the_person_is_told_once(reading, monkeypatch):
    hits = once_broken(monkeypatch, reading.bridge, "start_job", FAULTS["no thread"])
    reading.bridge.handle_safely({**UPDATE, "text": reading.sea})
    assert hits and plan_of(reading.world, "owner") is None and told_ended(reading.texts(OWNER)) == 1


def test_a_correction_delivered_twice_before_the_first_was_read_makes_one_plan(reading):
    reading.model["text"] = op("stop-task", {"id": "7"})
    line, calls = words(reading, "nao, para a tarefa 7", "no, stop task 7"), len(reading.plan_cards(OWNER))
    deliver(reading, line)
    deliver(reading, line)
    assert reading.read.wait(10)
    reading.gate.set()
    assert reading.idle()
    asked = reading.plan_cards(OWNER)[calls:]
    assert reading.reads == [1] and len(asked) == 2 and asked[0]["plan_item"] == asked[1]["plan_item"] == plan_of(reading.world, "owner"), "the second delivery asks the same question and no model reads it"


def test_a_second_delivery_whose_question_cannot_be_sent_leaves_the_first(reading, monkeypatch):
    reading.gate.set()
    first, real = plan_of(reading.world, "owner"), reading.bridge.deliver

    def deliver_(chat, message, *a, **k):
        if message.get("actions"):
            raise messaging_provider.MessengerError("network", "invented")
        return real(chat, message, *a, **k)
    monkeypatch.setattr(reading.bridge, "deliver", deliver_)
    deliver(reading, words(reading, "para a tarefa 5", "stop task 5"))
    assert reading.idle() and plan_of(reading.world, "owner") == first
    reading.press()
    assert reading.ran == [5]


def test_the_second_leg_carries_the_moment_of_the_line(reading, monkeypatch):
    """A plan made between the legs is newer than the line, which leaves it."""
    real, made = reading.bridge.say_queue, []

    def say_queue(project, chat, text, route_pass=None, moment=None):
        plan_confirm.ask(reading.world["path"], ops_core.context(reading.world["path"]), "stop-task", {"task_id": 6}, "stop task 6", KEY["owner"], {})
        made.append(plan_of(reading.world, "owner"))
        return real(project, chat, text, route_pass=route_pass, moment=moment)
    monkeypatch.setattr(reading.bridge, "say_queue", say_queue)
    reading.gate.set()
    deliver(reading, reading.sea)
    assert reading.idle() and made == [plan_of(reading.world, "owner")]


@pytest.mark.parametrize("answer", ["no", "same"])
def test_a_no_read_by_a_model_never_drops_the_plan_made_while_it_was_carried_out(reading, between, answer):
    reading.gate.set()
    reading.model["text"] = json.dumps({"v": 1, "kind": "answer", "answers_item": "i1", "confirm": "no"}) if answer == "no" else json.dumps({"v": 1, "kind": "answer", "answers_item": "i1", "confirm": "no", "slot": "id", "span": "5"})
    deliver(reading, words(reading, "nao, deixa pra la entao", "no, never mind that then") if answer == "no" else words(reading, "nao, a 5", "no, 5"))      # validate: allow english-only -- the Portuguese line under test
    assert reading.idle() and between and plan_confirm.live(reading.world["path"], KEY["owner"])["state"]["args"] == {"task_id": 6}


@pytest.mark.parametrize("answer", ["no", "same"])
def test_a_no_read_by_a_model_that_came_before_the_question_went_out_leaves_the_plan(reading, answer):
    first = plan_confirm.live(reading.world["path"], KEY["owner"])
    first["shown"] = None
    reading.gate.set()
    reading.model["text"] = json.dumps({"v": 1, "kind": "answer", "answers_item": "i1", "confirm": "no"}) if answer == "no" else json.dumps({"v": 1, "kind": "answer", "answers_item": "i1", "confirm": "no", "slot": "id", "span": "5"})
    deliver(reading, words(reading, "nao, deixa pra la entao", "no, never mind that then") if answer == "no" else words(reading, "nao, a 5", "no, 5"))      # validate: allow english-only -- the Portuguese line under test
    assert reading.idle() and plan_of(reading.world, "owner") == first["id"] and reading.reads == [1]
    assert reading.texts(OWNER)[-1] in phrases.every("PLAN_NOT_LAST")


def test_the_second_leg_of_a_line_whose_plan_another_delivery_made_starts_no_run(reading, monkeypatch):
    runs = []
    monkeypatch.setattr(ops_say, "_say_route", lambda *a, **k: runs.append(1))
    line, first = words(reading, "para a tarefa 5", "stop task 5"), plan_of(reading.world, "owner")
    moment = dict(reading.bridge.arrived(reading.bridge.project_of(OWNER, reading.bridge.projects_for(OWNER)), OWNER, line), walked=True, answers=None)
    out = ops.say(reading.world["path"], line, channel="messaging", sender=KEY["owner"], route_pass="invented", moment=moment)
    assert out["plan_confirm"]["item"] == first and runs == [] and reading.reads == []


def test_the_model_that_words_a_change_and_cannot_be_reached_says_that_nobody_read_the_line(monkeypatch):
    monkeypatch.setattr(card_revise, "say", lambda ctx, key, again=None: {"say": key, "resend": again})
    assert card_revise.unread({}, turn_gate.DOWN, 1) == {"say": "IX_DOWN", "resend": 1, "unread": True}
    assert card_revise.unread({}, turn_gate.OFF_PERSON, 1) == {"say": "CONV_OFF_PERSON", "resend": 1}, "a closed conversation reads no line: the plan stays"
