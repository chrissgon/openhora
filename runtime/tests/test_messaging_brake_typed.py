"""#1414: a typed `/cancel`, `/stop-task` and `/retry` run at once while the planning agent answers. Their rows call no model, so their job takes no model slot
(`messaging_bridge.SLOT_FREE_COMMANDS`, `slot_free`); every other typed command keeps "Still working on the last message.", and a line that is no command gets the help at once
(#1435, test_messaging_command_forms.py).

Over the real messaging bridge, the real operations layer and the stand-in model of test_commands_in_words.py, in both languages; the runs that are stopped are real child
processes (test_cancel_running.py) and the container tool is a fake. No network, no model. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_brake_typed.py
"""
from __future__ import annotations

import os
import signal
import threading

import pytest

import standin_tree as st
from closed_heads import closed_heads  # noqa: F401
from test_calendar_write import world as calendar_world  # noqa: F401
from test_cancel_running import FakeDocker, holder, make_request, running
from test_commands_in_words import OWNER, BARE, docs, make_plan, op, rig, says, status_of, world  # noqa: F401
from test_file_read import drives  # noqa: F401
from test_messaging_brake_leg import ROUTE, busy_sentences, deliver, hold_agent, until
from test_ops_natural import router_says

ops = st.load("ops")
ops_core = st.load("ops_core")
ops_interpret = st.load("ops_interpret")
lab = st.load("lab")
run_stop = st.load("run_stop")
phrases = st.load("phrases")
phone_errors = st.load("phone_errors")

UNLISTED = "55119000000099"
COMMANDS = {"cancel": "cancel", "stop-task": "stop_task", "retry": "retry"}      # the typed command and the operation's function
LINE_TAKES = 15.0


@pytest.fixture
def real(rig, monkeypatch):
    """The rig's project seen from the store, and the child processes a test starts in it, every one ended here."""
    monkeypatch.setattr(lab, "container_tool", FakeDocker())
    ctx = ops_core.context(rig.project["path"])
    children = []
    yield {"path": rig.project["path"], "cfg": ctx["cfg"], "store": ctx["store"], "conn": ctx["conn"], "children": children}
    for proc in children:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.wait()


def state_of(real, task_id) -> str:
    return real["store"].task_get(real["conn"], task_id)["state"]


def texts(rig, who=OWNER) -> list:
    return rig.texts(who)


def said(rig, key, who=OWNER, **fields) -> int:
    """How many messages to `who` are exactly the sentence of the phrase `key`."""
    return texts(rig, who).count(phrases.text(key, {"language": rig.language}, **fields))


def operations_recorded(monkeypatch) -> list:
    """The three operations replaced by one record of who was called."""
    calls = []
    def record(function):
        def call(project, channel=None, sender=None, **given):
            number, = given.values()
            calls.append((function, number))
            return {"request": number, "task": number, "task_id": number, "already": False, "cancelled": [], "stopped": [], "pending": []}
        return call
    for function in COMMANDS.values():
        monkeypatch.setattr(ops, function, record(function))
    return calls


# --- 1: each command runs before the agent ends ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("command", ["cancel", "stop-task"])
def test_a_typed_brake_stops_a_real_task_while_the_agent_still_holds_the_slot(rig, real, command):
    rid, ids = make_request(real)
    running(real, ids["a"])
    child = holder(real, ids["a"])
    let_go = hold_agent(rig)
    try:
        number = rid if command == "cancel" else ids["a"]
        deliver(rig, f"/{command} {number}")
        key = "CMD_CANCELLED" if command == "cancel" else "CMD_TASK_STOPPED"
        assert until(lambda: said(rig, key, n=number) == 1, LINE_TAKES), texts(rig)
        assert until(lambda: child.poll() is not None)
        assert state_of(real, ids["a"]) == ("cancelled" if command == "cancel" else "blocked")
        assert rig.bridge.exclusive, "the agent still holds the slot: the brake took none"
        assert not set(texts(rig)) & busy_sentences() and not rig.asked
    finally:
        let_go()


def test_a_typed_retry_makes_a_stopped_task_ready_while_the_agent_still_holds_the_slot(rig, real):
    _, ids = make_request(real)
    running(real, ids["a"])
    real["store"].task_stop(real["conn"], ids["a"], by="user")
    real["store"].task_stopped(real["conn"], ids["a"])
    assert state_of(real, ids["a"]) == "blocked"
    let_go = hold_agent(rig)
    try:
        deliver(rig, f"/retry {ids['a']}")
        assert until(lambda: said(rig, "CMD_TASK_RETRY", n=ids["a"]) == 1, LINE_TAKES), texts(rig)
        assert state_of(real, ids["a"]) == "ready" and rig.bridge.exclusive and not rig.asked
    finally:
        let_go()


# --- 2: the rights are today's ------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("command", COMMANDS)
def test_a_sender_without_the_group_is_refused_at_once_and_an_unlisted_one_gets_nothing(rig, monkeypatch, command):
    calls = operations_recorded(monkeypatch)
    let_go = hold_agent(rig)
    try:
        deliver(rig, f"/{command} 5", UNLISTED)
        deliver(rig, f"/{command} 5", BARE)
        assert until(lambda: len(texts(rig, BARE)) == 1)
        assert texts(rig, BARE) == [rig.say_for["refusal"]] and calls == []
        assert until(lambda: all(not t.is_alive() for t in rig.bridge.threads if t is not rig.bridge.threads[0]))
        assert texts(rig, UNLISTED) == []
    finally:
        let_go()


# --- 3 and 4: two brakes at once -------------------------------------------------------------------------------------------------------------------------


def two_brakes(rig, real, mode):
    _, ids = make_request(real)
    running(real, ids["a"])
    child = holder(real, ids["a"], mode)
    let_go = hold_agent(rig)
    try:
        for _ in range(2):
            deliver(rig, f"/stop-task {ids['a']}")
        assert until(lambda: len(texts(rig)) == 2, LINE_TAKES), texts(rig)
        assert until(lambda: child.poll() is not None) and state_of(real, ids["a"]) == "blocked"
        assert said(rig, "CMD_TASK_STOPPED", n=ids["a"]) == 1, "stopped once"
    finally:
        let_go()
    return ids["a"]


def test_two_brakes_at_once_stop_the_task_once_and_the_second_says_it_was_not_running(rig, real):
    task = two_brakes(rig, real, "obey")
    assert said(rig, "CMD_TASK_NOT_RUNNING", n=task) == 1, texts(rig)


def test_two_brakes_on_a_slow_run_the_second_is_refused_while_the_first_ends_it(rig, real, monkeypatch):
    """As it is today in every shell: the refusal gives an effect as the reason, which is false here (an issue of its own)."""
    monkeypatch.setattr(run_stop, "STOP_GRACE", 4.0)
    task = two_brakes(rig, real, "ignore")
    refused = [text for text in texts(rig) if text != phrases.text("CMD_TASK_STOPPED", {"language": rig.language}, n=task)]
    assert len(refused) == 1, texts(rig)
    if rig.language == "en":      # an English phone gets the operations layer's own text, any other the general sentence of a failure (phone_errors)
        assert "is executing; nothing was stopped" in refused[0], refused
    else:
        assert refused == [phone_errors.said("an effect is executing", {"language": rig.language}, failure=True)], refused


# --- 5: beside the end of the agent's job -----------------------------------------------------------------------------------------------------------------


def test_a_brake_beside_the_end_of_the_agents_job_runs_once_and_the_waiting_line_starts(rig, monkeypatch):
    calls, finish = [], threading.Event()
    monkeypatch.setattr(ops, "stop_task", lambda project, task_id, channel=None, sender=None:
                        calls.append(task_id) or finish.wait(10) and {"task": task_id, "already": False})
    rig.model["text"] = ROUTE
    router_says(rig.world, "Route: none (capability, pending)\nWhy: a plain question\nNext: nothing.\n")
    let_go = hold_agent(rig)
    try:
        deliver(rig, "me conta o que voce acha do mar" if rig.language == "pt-BR" else "tell me what you think of the sea")
        assert until(lambda: len(rig.bridge.waiting) == 1)
        kept = rig.bridge.waiting[0]
        deliver(rig, "/stop-task 5")
        assert rig.bridge.waiting == [kept], "the brake left the waiting line in its place"
        let_go()
        assert until(lambda: calls == [5] and not rig.bridge.waiting and not rig.bridge.exclusive, 10.0), "the waiting line ran while the brake was still ending"
        assert until(lambda: said(rig, "PHONE_NOT_UNDERSTOOD") == 1), ("the waiting line was answered, not lost", texts(rig))
    finally:
        finish.set()
    assert until(lambda: said(rig, "CMD_TASK_STOPPED", n=5) == 1, LINE_TAKES) and calls == [5], texts(rig)


# --- 6: what still waits for the agent --------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("line", ["/progress", "/status"])
def test_any_other_command_still_gets_still_working(rig, monkeypatch, line):
    calls = operations_recorded(monkeypatch)
    let_go = hold_agent(rig)
    try:
        deliver(rig, line)
        assert until(lambda: said(rig, "STILL_WORKING") == 1), texts(rig)
        assert len(texts(rig)) == 1 and calls == [] and not rig.bridge.waiting
    finally:
        let_go()


# --- 7: the buttons ---------------------------------------------------------------------------------------------------------------------------------------


def tap(rig, action):
    rig.bridge.handle({"update_id": 2, "sender": OWNER, "chat": OWNER, "private": True, "text": "", "action": action, "action_ref": "ref-1", "reply_to": None})


def button(card, word) -> str:
    return next(action for action, act in card["actions"].items() if act == word)


@pytest.mark.parametrize("command", COMMANDS)
def test_the_yes_of_a_brake_asked_in_words_runs_while_the_agent_holds_the_slot(rig, monkeypatch, command):
    calls = operations_recorded(monkeypatch)
    rig.model["text"] = op(command, {"id": "5"})
    let_go = hold_agent(rig)
    try:
        deliver(rig, {"cancel": "cancel request 5", "stop-task": "stop task 5", "retry": "retry task 5"}[command] if rig.language == "en" else
                {"cancel": "cancela o pedido 5", "stop-task": "para a tarefa 5", "retry": "tenta de novo a tarefa 5"}[command])
        assert until(lambda: len(rig.plan_cards(OWNER)) == 1), texts(rig)
        tap(rig, button(rig.plan_cards(OWNER)[0], "yes"))
        assert until(lambda: calls == [(COMMANDS[command], 5)]), texts(rig)
        assert rig.bridge.exclusive and not set(texts(rig)) & busy_sentences()
    finally:
        let_go()


def test_the_reject_button_of_a_decision_card_decides_while_the_agent_holds_the_slot(rig):
    plan = make_plan(rig)
    card = next(c for c in rig.bridge.ledger.data["cards"] if c.get("pending_id") == plan and c["chat"] == OWNER)
    let_go = hold_agent(rig)
    try:
        tap(rig, button(card, "reject"))
        assert until(lambda: status_of(rig, plan) != "open", LINE_TAKES), texts(rig)
        assert says(rig, [texts(rig)[-1]], "REJECTED", id=plan) and rig.bridge.exclusive
    finally:
        let_go()


# --- 8: no model at all -----------------------------------------------------------------------------------------------------------------------------------


def test_with_the_interpreter_off_a_typed_stop_task_runs_and_no_model_is_called(rig, monkeypatch):
    calls = operations_recorded(monkeypatch)
    monkeypatch.setattr(ops_interpret.interpreter_enable, "active", lambda tag: None)
    let_go = hold_agent(rig)
    try:
        deliver(rig, "/stop-task 5")
        assert until(lambda: said(rig, "CMD_TASK_STOPPED", n=5) == 1, LINE_TAKES), texts(rig)
        assert calls == [("stop_task", 5)] and rig.asked == [] and rig.bridge.exclusive
    finally:
        let_go()
