"""A line that the platform tries again stands once in the conversation and once in what the router reads (LINE-ONCE, issue 1365; runtime/ops_say.py `say`, `_stored_before`, `_again`;
runtime/route_pass.py; `Bridge.line` and `keep` of runtime/messaging_bridge.py).

`say` stores the line, another shell takes the router, the line is refused and the messaging bridge says it again by itself. The tests take the router in between, as another shell would. Over the REAL
operations layer and the REAL bridge on the stand-in tree with a stand-in router; offline, invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_line_once.py
"""
from __future__ import annotations

import os
import signal
import time

import pytest

import entry_kit as ek
import plan_bridge_kit
import standin_tree as st
from test_commands_in_words import docs, op, rig  # noqa: F401  (the bridge, the real operations layer and the stand-in model, in each language)
from test_conversation_notice import LINE as FREE_LINE, fresh, held, notices, say as say_free, tap, world as told_world  # noqa: F401
from test_messaging_brake_leg import ROUTE, deliver, until
from test_one_line_one_request import LINE, Other, other, requests, quick  # noqa: F401
from test_ops_natural import FLOW, KEY, OWNER, router_says, stored, with_senders, world  # noqa: F401

bridge = st.load("messaging_bridge")
operations = st.load("operations")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_say = st.load("ops_say")
phrases = st.load("phrases")
plan_confirm = st.load("plan_confirm")
route_pass = st.load("route_pass")


@pytest.fixture(autouse=True)
def no_passes():
    route_pass.forget_all()
    yield
    route_pass.forget_all()


def lines(world) -> list:  # noqa: F811
    return [m["text"] for m in stored(world) if m["role"] == "user"]


@pytest.fixture
def prompts(monkeypatch):
    """The text of every request a line made or tried to make: what the router is given."""
    seen, real = [], ops_say._with_memory
    monkeypatch.setattr(ops_say, "_with_memory", lambda *a: seen.append(real(*a)) or seen[-1])
    return seen


def refused(world, line=LINE, who="owner", **more) -> dict:  # noqa: F811
    """What the bridge is given back with the refusal of a line that met the router taken after the first look."""
    with pytest.raises(ops_core.RunBusy) as busy:
        ops.say(world["path"], line, channel="messaging", sender=KEY[who], **more)
    return busy.value.again


# --- through the bridge -------------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def brig(world, tmp_path, monkeypatch):  # noqa: F811
    with_senders(world)
    b = plan_bridge_kit.build(world, tmp_path, monkeypatch)
    b.now = [0.0]
    b.bridge.monotonic = lambda: b.now[0]

    def again():
        b.now[0] += bridge.QUEUE_RETRY + 1
        b.bridge.drain()
        assert b.idle()
    b.again = again
    yield b
    plan_bridge_kit.finish(b)


@pytest.mark.parametrize("line", [LINE, "/new " + LINE])
def test_a_line_of_a_phone_that_met_a_busy_router_once_stands_once_and_the_router_reads_it_once(world, other, brig, prompts, line):  # noqa: F811
    brig.say(line, sender=OWNER)
    assert brig.idle() and len(brig.bridge.waiting) == 1 and lines(world) == [line], "refused, kept, and in the conversation"
    other.ends()
    brig.again()
    assert brig.bridge.waiting == [] and lines(world) == [line] and len(requests(world)) == 1
    assert prompts[-1].count(LINE) == 1, "not in the memory in front of itself"


def test_a_line_that_meets_a_busy_router_at_every_kind_of_look_stands_once(world, other, brig, prompts):  # noqa: F811
    brig.say(LINE, sender=OWNER)
    assert brig.idle()
    brig.again()      # the router is still taken: refused at the first look, where nothing is stored and no pass is used
    assert len(brig.bridge.waiting) == 1 and lines(world) == [LINE]
    other.ends()
    other.armed = True
    brig.again()      # and taken once more after the look
    assert other.fd is not None and len(brig.bridge.waiting) == 1 and lines(world) == [LINE]
    other.ends()
    brig.again()
    assert brig.bridge.waiting == [] and lines(world) == [LINE] and len(requests(world)) == 1 and prompts[-1].count(LINE) == 1


def test_the_same_line_sent_twice_by_the_person_stands_twice(world, other, brig):  # noqa: F811
    brig.say(LINE, sender=OWNER)
    assert brig.idle()
    other.ends()
    brig.again()
    brig.say(LINE, sender=OWNER)
    assert brig.idle() and lines(world) == [LINE, LINE]


def test_the_memory_of_a_line_tried_again_is_what_came_before_it(world, other, prompts):  # noqa: F811
    with_senders(world)
    again = refused(world)
    other.ends()
    ops.say(world["path"], "a line of the terminal in between", channel="terminal")
    ops.say(world["path"], LINE, channel="messaging", sender=KEY["owner"], **again)
    assert prompts[-1] == LINE and lines(world) == [LINE, "a line of the terminal in between"]


# --- a sender the interpreter reads -------------------------------------------------------------------------------------------------------------


def test_a_line_the_interpreter_sent_to_the_planning_agent_stands_once_and_the_model_is_asked_once(rig, monkeypatch, prompts):  # noqa: F811
    rig.model["text"] = ROUTE
    router_says(rig.world, FLOW)
    line = "me conta o que voce acha do mar" if rig.language == "pt-BR" else "tell me what you think of the sea"
    taken = Other(rig.world, monkeypatch)
    deliver(rig, line)
    assert until(lambda: len(rig.bridge.waiting) == 1 and not rig.bridge.exclusive), "refused after the look, and kept"
    assert line in lines(rig.world)
    taken.ends()

    def routed():
        rig.bridge.drain()
        return not rig.bridge.waiting and not rig.bridge.exclusive
    assert until(routed, 10.0)
    assert lines(rig.world).count(line) == 1 and prompts[-1].count(line) == 1 and len(prompts) == 2
    assert len(rig.asked) == 1, "the retry carries out the decision that was made: the model is not asked again"


def test_the_notice_and_its_continue_keep_their_records_when_the_router_is_busy(told_world, monkeypatch):  # noqa: F811
    w = told_world()
    w.model.text = ROUTE
    texts = lambda: [m["text"] for m in ops.conversation(w.path, channel="terminal")["messages"] if m["role"] == "user"]  # noqa: E731
    say_free(w, FREE_LINE)
    assert held(w) == FREE_LINE
    before, real, busy = texts(), ops_say._say_route, [True]
    assert FREE_LINE not in before

    def route(*a, **k):
        if busy:
            busy.clear()
            raise ops_core.RunBusy("the planning agent is answering another request of this project", 1)
        return real(*a, **k)
    monkeypatch.setattr(ops_say, "_say_route", route)
    tap(w, "continue")
    assert until(lambda: (w.b.bridge.drain(), ek.settle(w), not w.b.bridge.waiting)[2] and not busy, 10.0)
    assert texts() == before + [FREE_LINE] and len(notices(w)) == 1


# --- a plan that waits for its OK ----------------------------------------------------------------------------------------------------------------


def words(rig, pt, en):  # noqa: F811
    return pt if rig.language == "pt-BR" else en


def planned(rig, n) -> str:  # noqa: F811
    """A newer line of the owner asks for an act: its plan is live. Its id."""
    was, rig.model["text"] = rig.model["text"], op("stop-task", {"id": str(n)})
    ops_say.say(rig.project["path"], words(rig, f"para a tarefa {n}", f"stop task {n}"), channel="messaging", sender=KEY["owner"], decide=True)
    rig.model["text"] = was
    return plan_confirm.live(rig.project["path"], KEY["owner"])["id"]


@pytest.fixture
def waits(rig, monkeypatch):  # noqa: F811
    """A plan of the owner that waits for its OK; `yes()` presses its old button and answers what ran."""
    stopped = []
    monkeypatch.setattr(ops, "stop_task", lambda project, task_id, channel=None, sender=None: stopped.append(task_id) or {"task": task_id, "already": False})
    rig.line(OWNER, words(rig, "para a tarefa 5", "stop task 5"), model=op("stop-task", {"id": "5"}), confirm=False)
    button = next(action for action, word in rig.plan_cards(OWNER)[-1]["actions"].items() if word == "yes")
    rig.model["text"] = ROUTE
    router_says(rig.world, FLOW)
    rig.live = lambda: (plan_confirm.live(rig.project["path"], KEY["owner"]) or {}).get("id")
    assert rig.live()

    def yes():
        rig.bridge.handle({"update_id": 9, "sender": OWNER, "chat": OWNER, "private": True, "text": None, "action": button, "action_ref": "ref-1", "reply_to": None})
        assert until(lambda: stopped or rig.texts(OWNER)[-1] in phrases.every("PLAN_GONE"))
        return stopped
    rig.yes = yes
    rig.retried = lambda: until(lambda: (rig.bridge.drain(), not rig.bridge.waiting and not rig.bridge.exclusive)[1], 10.0)
    return rig


@pytest.mark.parametrize("newer", [False, True])
@pytest.mark.parametrize("look", ["after", "first"])
def test_a_refused_line_ends_the_plan_that_waited_and_its_retry_keeps_a_newer_one(waits, monkeypatch, look, newer):
    """The old Yes, pressed after the retry, must run nothing (limit L65): the line was refused after it was stored, or at the first look (`/new`, which no model reads first)."""
    rig = waits  # noqa: F811
    taken = Other(rig.world, monkeypatch)
    if look == "first":
        taken.asked(ops_core.context(rig.project["path"]))      # before the line comes
        line = "/new which market first"
    else:
        line = words(rig, "me conta o que voce acha do mar", "tell me what you think of the sea")
    rig.bridge.line(rig.project, OWNER, line, None)()
    assert len(rig.bridge.waiting) == 1 and lines(rig.world).count(line) == (look == "after")
    assert rig.live() is None, "ended at the refusal"
    made = planned(rig, 6) if newer else None
    taken.ends()
    assert rig.retried() and lines(rig.world).count(line) == 1
    assert rig.live() == made, "the retry neither brings a plan back nor ends a newer one"
    assert rig.yes() == []


def test_a_plan_made_while_the_line_waits_for_the_router_is_not_the_one_it_ends(waits, monkeypatch):
    rig = waits  # noqa: F811
    real, made = ops_say._say_route, []

    def route(*a, **k):      # a newer line of the person is planned between the look at the plan and the refusal
        monkeypatch.setattr(ops_say, "_say_route", real)
        made.append(planned(rig, 6))
        raise ops_core.RunBusy("the planning agent is answering another request of this project", 1)
    monkeypatch.setattr(ops_say, "_say_route", route)
    rig.bridge.line(rig.project, OWNER, "/new which market first", None)()
    assert len(rig.bridge.waiting) == 1 and rig.live() == made[0]
    assert rig.retried() and rig.live() == made[0] and rig.yes() == []


def test_a_line_the_interpreter_has_yet_to_read_leaves_the_plan_when_it_is_refused_at_the_first_look(waits, monkeypatch):
    """It may be a correction of the plan ("no, task 7"): only the model can tell, so the plan ends when the line is read, not before."""
    rig = waits  # noqa: F811
    was, taken = rig.live(), Other(rig.world, monkeypatch)
    taken.asked(ops_core.context(rig.project["path"]))      # before the line comes
    rig.bridge.line(rig.project, OWNER, words(rig, "me conta o que voce acha do mar", "tell me what you think of the sea"), None)()
    assert len(rig.bridge.waiting) == 1 and rig.live() == was
    taken.ends()
    assert rig.retried() and rig.live() is None and rig.yes() == []


@pytest.mark.parametrize("line", ["outlook", "the second"])
def test_the_answer_to_an_account_question_keeps_the_plan_when_it_is_refused_at_the_first_look(world, other, brig, line):  # noqa: F811
    """A sender no model reads first: a row of code answers the word at the retry, so the refusal does not end the plan and the router is given no request."""
    ctx, path, key = ops_core.context(world["path"]), world["path"], KEY["owner"]
    choices = [{"value": "g", "label": "Gmail", "words": ["gmail"]}, {"value": "o", "label": "Outlook", "words": ["outlook"]}]
    plan_confirm.ask(path, ctx, "items", {"kind": "mail"}, "my mail", key, {}, choices=choices)
    was = plan_confirm.live(path, key)["id"]
    other.asked(ctx)
    brig.say(line, sender=OWNER)
    assert brig.idle() and len(brig.bridge.waiting) == 1 and plan_confirm.live(path, key)["id"] == was
    other.ends()
    brig.again()
    assert brig.bridge.waiting == [] and plan_confirm.live(path, key)["id"] == was and requests(world) == []


# --- the pass ----------------------------------------------------------------------------------------------------------------------------------


def test_a_refused_line_hands_its_pass_back_and_one_refused_at_the_first_look_a_pass_with_no_message(world, other):  # noqa: F811
    with_senders(world)
    again = refused(world)
    assert set(again) == {"stored_line"}, "no decision of the interpreter was made, so none is carried"
    early = refused(world)
    assert set(early) == {"stored_line"} and lines(world) == [LINE], "refused before it was stored"
    assert refused(world, **early) is None, "a retry keeps the pass it has"
    other.ends()
    ops.say(world["path"], LINE, channel="messaging", sender=KEY["owner"], **early)
    assert lines(world) == [LINE, LINE], "that pass names no message: the second line is stored, and is a second line"


def test_a_pass_with_another_text_sender_or_project_or_used_before_is_no_pass_and_the_line_is_stored(world, other):  # noqa: F811
    with_senders(world)
    first = refused(world)
    other.ends()
    ops.say(world["path"], "a second line of the person", channel="messaging", sender=KEY["owner"], **first)
    assert lines(world) == [LINE, "a second line of the person"], "another text: stored as its own line"
    ops.say(world["path"], LINE, channel="messaging", sender=KEY["owner"], **first)
    assert lines(world)[2:] == [LINE], "the wrong use spent it"
    other.armed = True
    second = refused(world)
    other.ends()
    ops.say(world["path"], LINE, channel="messaging", sender=KEY["asker"], **second)
    assert len(lines(world)) == 5, "another sender's pass"


@pytest.mark.parametrize("change", ["project", "sender", "line"])
def test_the_pass_of_a_stored_line_is_bound_used_once_and_never_stands_for_the_other_kind(change):
    mine = {"project": "p1", "sender": "telegram:1", "line": "count the stock"}
    found = route_pass.issue_stored(**mine, message_id=7)
    assert "stock" not in repr(route_pass._stored), "never the line"
    assert route_pass.take(**mine, found=found) is None and route_pass.take_stored(**mine, found=found) == 7
    assert route_pass.take_stored(**mine, found=found) is None, "once"
    assert route_pass.take_stored(**{**mine, change: "other"}, found=route_pass.issue_stored(**mine, message_id=7)) is None
    routed = route_pass.issue(**mine)
    assert route_pass.take_stored(**mine, found=routed) is None and route_pass.take(**mine, found=routed) == {"frame": "new"}


def test_a_new_route_pass_is_refused_for_another_text():
    again = ops_say._again("p1", "count the stock", "telegram:1", 7, {"deferred": True, "interpreted": False, "frame": "answer"})
    assert route_pass.take("p1", "telegram:1", "publish the stock", again["route_pass"]) is None
    again = ops_say._again("p1", "count the stock", "telegram:1", 7, {"deferred": True, "interpreted": False, "frame": "answer"})
    assert route_pass.take("p1", "telegram:1", "count the stock", again["route_pass"]) == {"frame": "answer"}
    for extras in ({}, {"deferred": True, "interpreted": True}, {"deferred": True, "interpreted": False, "no_decision": True}):
        assert set(ops_say._again("p1", "count the stock", "telegram:1", 7, extras)) == {"stored_line"}, "no decision to carry"


def test_a_pass_whose_message_is_not_the_persons_line_in_this_conversation_stores_the_line(world):  # noqa: F811
    with_senders(world)
    ctx = ops_core.context(world["path"])
    add = lambda **k: ctx["store"].message_add(ctx["conn"], **{"conversation": ops_say.CONVERSATION, "role": "user", "text": LINE, **k})["id"]  # noqa: E731
    neutral = add(text=phrases.text("IX_PRIVATE_LINE", ctx["cfg"]))
    for bad in (add(role="assistant"), add(text="another line"), add(conversation="elsewhere"), 9999):
        assert ops_say._stored_before(world["path"], ctx, LINE, KEY["owner"], route_pass.issue_stored(world["path"], KEY["owner"], LINE, bad)) is None
    for good in (add(), neutral):
        assert ops_say._stored_before(world["path"], ctx, LINE, KEY["owner"], route_pass.issue_stored(world["path"], KEY["owner"], LINE, good))["id"] == good


@pytest.mark.parametrize("shell", ["terminal", "page", "chat", "mcp", None])
def test_no_public_shell_can_hand_a_pass_and_none_is_given_one(world, other, shell):  # noqa: F811
    for name in ("stored_line", "route_pass"):
        with pytest.raises(ops_core.OpsError, match="messaging arguments"):
            ops.say(world["path"], LINE, channel=shell, **{name: "x"})
    assert [a["name"] for a in operations.by_name("say")["args"]] == ["text"], "what a request can carry"
    if shell != "page":
        with pytest.raises(ops_core.RunBusy) as busy:
            ops.say(world["path"], LINE, channel=shell)
        assert busy.value.again is None and not route_pass._stored


# --- a process that dies ------------------------------------------------------------------------------------------------------------------------


def test_a_process_that_dies_between_the_refusal_and_the_retry_leaves_the_line_in_the_conversation(world, other):  # noqa: F811
    with_senders(world)
    child = os.fork()
    if child == 0:      # the child never comes back to the test runner
        try:
            refused(world)
            os._exit(7)
        finally:
            os._exit(9)
    end, done = time.monotonic() + 60, (0, 0)
    while done[0] == 0 and time.monotonic() < end:
        time.sleep(0.02)
        done = os.waitpid(child, os.WNOHANG)
    if done[0] == 0:
        os.kill(child, signal.SIGKILL)
        os.waitpid(child, 0)
    assert done[0] == child and os.WEXITSTATUS(done[1]) == 7
    assert lines(world) == [LINE] and requests(world) == []


