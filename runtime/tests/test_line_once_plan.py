"""An old answer never confirms or ends a plan it was not said to (LINE-ONCE-2, issue 1404), over the REAL messaging bridge and the REAL operations layer on the stand-in tree with a stand-in router,
messenger and model; offline, invented names. A line acts on what was open when it ARRIVED: while it waits, is read or is tried again, the old question's Yes runs nothing, and its own yes, no or number
reaches no newer plan, draft, list or question. The person is told once that the older question no longer waits. The rules without the bridge: test_line_moment.py.

Two senders: one no model reads first (`desk`, English), and one the interpreter reads (`rig`, both languages). Order is made by events and by the locks themselves, never by a pause.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_line_once_plan.py
"""
from __future__ import annotations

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
drafts = st.load("drafts")
interpreter_route = st.load("interpreter_route")
natural = st.load("natural")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_say = st.load("ops_say")
phrases = st.load("phrases")
plan_confirm = st.load("plan_confirm")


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


@pytest.mark.parametrize("result,stays", [({"say": "Changed.", "resend": None}, True), ({"notice": True}, True), (None, False)])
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

    def complete(*a, **k):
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
