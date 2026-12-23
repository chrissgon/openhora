"""A11-2, made true (S41-11 PR 2a, SPEC-S41-11-BRAKE): a line in words of a sender whom the interpreter reads runs in two legs, so that a brake works while the planning agent answers.

Leg 1 (decide) is a job that takes no model slot: every row of code and the interpreter run, a brake said in words gets its "Posso?" at once, and only a line the decision hands back goes on.
Leg 2 (route) is today's `say_queue`: the slot, or the queue, with the route pass the decide leg issued, so that the interpreter is asked ONCE. With no model decision no list of words reads a brake
(2026-12-23): a brake in words gets the sentence of the state, as any line does, and in a project that is not readable it goes to the planning agent; a private line reaches neither.

Over the real messaging bridge, the real operations layer and the stand-in model of test_commands_in_words.py (no network, no model). Every test has a twin that disables the mechanism or plants the
deleted one and must fail: the decide row out of the table, the pass taken as missing, the old typed hint planted back. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_brake_leg.py
"""
from __future__ import annotations

import os
import threading
import time

import pytest

import entry_kit as ek
import standin_tree as st
from closed_heads import closed_heads  # noqa: F401
from test_calendar_write import world as calendar_world  # noqa: F401
from test_commands_in_words import OWNER, PROFILES2, SENDERS2, docs, op, rig, with_senders, world  # noqa: F401  (the bridge, the real operations layer and the stand-in model)
from test_ask import accept
from test_conversation_reasons import put
from test_file_read import drives  # noqa: F401
from test_ops_natural import router_says

ops = st.load("ops")
ops_core = st.load("ops_core")
ops_interpret = st.load("ops_interpret")
ops_turn = st.load("ops_turn")
turn_order = st.load("turn_order")
turn_gate = st.load("turn_gate")
route_pass = st.load("route_pass")
interpreter_route = st.load("interpreter_route")
phrases = st.load("phrases")

ROUTE = '{"v":1,"kind":"route"}'
WAIT = 3.0
BUSY_KEYS = ("QUEUED", "STILL_WORKING", "RUN_BUSY")


def deliver(rig, text, who=OWNER):
    rig.bridge.handle({"update_id": 1, "sender": who, "chat": who, "private": True, "text": text, "action": None, "action_ref": None, "reply_to": None})


def until(condition, seconds=WAIT):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return False


def hold_agent(rig):
    """The planning agent answers another request: its job holds the project's model slot and the route lock. Returns the function that lets it go."""
    release = threading.Event()
    rig.bridge.start_job(rig.project["id"], "say", lambda: release.wait(30))
    fd = ops_core._try_lock(ops_core.context(rig.project["path"])["cfg"], "route.lock")
    assert fd is not None

    def let_go():
        release.set()
        os.close(fd)
    return let_go


def busy_sentences():
    return {text for key in BUSY_KEYS for text in phrases.every(key)}


def brake_line(rig, number=5):
    return f"para a tarefa {number}" if rig.language == "pt-BR" else f"stop task {number}"


def disable_row(monkeypatch, name):
    monkeypatch.setattr(turn_order, "names", lambda stage, real=turn_order.names: tuple(n for n in real(stage) if n != name))


# --- test 1: a brake in words while the agent routes ---------------------------------------------------------------------------------------------


def the_brake_scenario(rig, monkeypatch):
    stopped = []
    monkeypatch.setattr(ops, "stop_task", lambda project, task_id, channel=None, sender=None: stopped.append(task_id) or {"task": task_id, "already": False})
    rig.model["text"] = op("stop-task", {"id": "5"})
    let_go = hold_agent(rig)
    started = time.monotonic()
    deliver(rig, brake_line(rig))
    return stopped, let_go, started


def test_a11_2_a_brake_in_words_while_the_agent_routes_is_decided_without_the_slot_and_runs_while_it_is_still_blocked(rig, monkeypatch):
    stopped, let_go, started = the_brake_scenario(rig, monkeypatch)
    try:
        assert until(lambda: len(rig.plan_cards(OWNER)) == 1), "the question \"Posso?\" of the brake came while the agent was blocked"
        assert time.monotonic() - started < 2.0 and len(rig.asked) == 1, "within the bound, one call of the interpreter"
        assert not set(rig.texts(OWNER)) & busy_sentences(), "no QUEUED, no STILL_WORKING, no RUN_BUSY"
        deliver(rig, "sim")
        assert until(lambda: stopped == [5]), "the yes stopped the task once"
        assert rig.bridge.exclusive, "while the agent still held the slot: the brake took none"
    finally:
        let_go()


def test_vacuity_a11_2_without_the_decide_row_the_brake_waits_behind_the_agent(rig, monkeypatch):
    disable_row(monkeypatch, "decide-without-slot")
    stopped, let_go, started = the_brake_scenario(rig, monkeypatch)
    try:
        assert not until(lambda: len(rig.plan_cards(OWNER)) == 1, 1.5), "the line is kept behind the agent, as it was"
        assert set(rig.texts(OWNER)) & busy_sentences()
        assert stopped == []
    finally:
        let_go()


# --- test 2: a plain line while busy still queues, and the model is asked once ------------------------------------------------------------------


def the_queue_scenario(rig, monkeypatch):
    rig.model["text"] = ROUTE
    router_says(rig.world, "Route: none (capability, pending)\nWhy: a plain question\nNext: nothing.\n")
    let_go = hold_agent(rig)
    deliver(rig, "me conta o que voce acha do mar" if rig.language == "pt-BR" else "tell me what you think of the sea")
    return let_go


def test_a11_2_a_plain_line_while_busy_is_still_queued_and_the_model_is_asked_once(rig, monkeypatch):
    let_go = the_queue_scenario(rig, monkeypatch)
    try:
        assert until(lambda: set(rig.texts(OWNER)) & busy_sentences()), "the line was kept: the sentence that says so"
        assert len(rig.bridge.waiting) == 1 and len(rig.asked) == 1 and not rig.plan_cards(OWNER)
    finally:
        let_go()
    assert until(lambda: not rig.bridge.waiting and not rig.bridge.exclusive, 10.0), "the kept line was routed once the agent was done"
    assert len(rig.asked) == 1, "the route leg took the pass: the interpreter was not asked a second time"


def test_vacuity_a11_2_with_the_pass_never_taken_the_model_is_asked_twice(rig, monkeypatch):
    monkeypatch.setattr(ops_interpret, "take_pass", lambda *args, **kwargs: False)
    let_go = the_queue_scenario(rig, monkeypatch)
    try:
        assert until(lambda: len(rig.bridge.waiting) == 1)
    finally:
        let_go()
    assert until(lambda: not rig.bridge.waiting and not rig.bridge.exclusive, 10.0)
    assert len(rig.asked) == 2, "without the pass and the moment the route leg asks again"


# --- test 3: with no model decision no list reads a brake ------------------------------------------------------------------------------------------


def old_hint(rig):
    return f"typed hint: /stop-task 5 ({rig.language})"


def plant_the_old_hint(rig, monkeypatch):
    """The deleted mechanism planted back, in both places it had: a refused line's brake on the decide leg, and a brake no row took."""
    real_refused, real_pass = ops_interpret._no_decision, ops_turn.ROWS["route-pass"]

    def refused(ctx, said, sender, extras, state):
        if extras.get("decide") and said == brake_line(rig) and state != turn_gate.NOT_READABLE:
            return ops_interpret._said(old_hint(rig), extras)
        return real_refused(ctx, said, sender, extras, state)

    def route_pass_row(project, ctx, said, channel, sender, extras, state):
        if extras.get("decide") and said in (brake_line(rig), brake_line(rig, 3)):
            return ops_turn._plain(old_hint(rig))
        return real_pass(project, ctx, said, channel, sender, extras, state)
    monkeypatch.setattr(ops_interpret, "_no_decision", refused)
    monkeypatch.setitem(ops_turn.ROWS, "route-pass", route_pass_row)


def refused_brake_scenario(rig, monkeypatch, state, gate_states):
    for one in gate_states:
        put(one, monkeypatch, rig.project["path"], f"telegram:{OWNER}")
    let_go = hold_agent(rig)
    try:
        deliver(rig, brake_line(rig))
        assert until(lambda: len(rig.texts(OWNER)) >= 1)
        assert rig.texts(OWNER) == [phrases.text(turn_gate.SENTENCES[state], {"language": rig.language})], "exactly the sentence of the state"
        assert not rig.bridge.waiting and not rig.asked and not rig.plan_cards(OWNER), "no keep, no call, no question"
    finally:
        let_go()


REFUSED = {"no-key": (turn_gate.NO_KEY, [turn_gate.NO_KEY]), "down": (turn_gate.DOWN, [turn_gate.DOWN]), "limit": (turn_gate.LIMIT, [turn_gate.LIMIT]),
           "both-limits": (turn_gate.DAY, [turn_gate.LIMIT, turn_gate.DAY])}


@pytest.fixture
def fresh_gate():
    turn_gate.forget_all()
    yield
    turn_gate.forget_all()


@pytest.mark.parametrize("case", REFUSED)
def test_a_brake_in_words_with_no_model_decision_gets_exactly_the_sentence_of_the_state(rig, fresh_gate, monkeypatch, case):
    refused_brake_scenario(rig, monkeypatch, *REFUSED[case])


@pytest.mark.parametrize("case", REFUSED)
def test_vacuity_with_the_old_hint_planted_back_the_sentence_of_the_state_is_not_sent(rig, fresh_gate, monkeypatch, case):
    plant_the_old_hint(rig, monkeypatch)
    with pytest.raises(AssertionError):
        refused_brake_scenario(rig, monkeypatch, *REFUSED[case])


def failed_call_scenario(rig, monkeypatch):
    monkeypatch.setattr(interpreter_route, "complete", lambda route_id, system, user, **kw: rig.asked.append(user) or {"ok": False, "code": "E_NETWORK"})
    let_go = hold_agent(rig)
    try:
        deliver(rig, brake_line(rig))
        assert until(lambda: len(rig.texts(OWNER)) >= 1)
        assert rig.texts(OWNER) == [phrases.text("IX_DOWN", {"language": rig.language})], "no model decided: the sentence of the state"
        assert not rig.bridge.waiting and len(rig.asked) == 1 and not rig.plan_cards(OWNER)
    finally:
        let_go()


def test_a11_2_a_brake_after_a_failed_call_gets_the_sentence_of_the_state_and_is_never_queued(rig, fresh_gate, monkeypatch):
    failed_call_scenario(rig, monkeypatch)


def test_vacuity_a11_2_with_the_old_hint_planted_back_the_failed_call_gets_a_command(rig, fresh_gate, monkeypatch):
    plant_the_old_hint(rig, monkeypatch)
    with pytest.raises(AssertionError):
        failed_call_scenario(rig, monkeypatch)


def not_readable_brake_scenario(rig, monkeypatch):
    monkeypatch.setattr(ops_interpret.interpreter_enable, "active", lambda tag: None)      # no entry in force: the project is not readable, the sender still holds the group
    router_says(rig.world, "Route: none (capability, pending)\nWhy: a plain question\nNext: nothing.\n")
    let_go = hold_agent(rig)
    try:
        deliver(rig, brake_line(rig))
        assert until(lambda: len(rig.bridge.waiting) == 1), "kept for the planning agent, as any plain line is"
        assert not rig.asked and not rig.plan_cards(OWNER) and not any("/stop-task" in text for text in rig.texts(OWNER))
    finally:
        let_go()


def test_a11_2_a_brake_in_a_project_that_is_not_readable_goes_to_the_planning_agent_like_any_line(rig, monkeypatch):
    not_readable_brake_scenario(rig, monkeypatch)


def test_vacuity_a11_2_with_the_old_hint_planted_back_the_brake_is_not_kept(rig, monkeypatch):
    plant_the_old_hint(rig, monkeypatch)
    with pytest.raises(AssertionError):
        not_readable_brake_scenario(rig, monkeypatch)


def test_a11_2_a_non_brake_line_in_the_same_outage_is_handed_back_and_queued(rig, monkeypatch):
    monkeypatch.setattr(ops_interpret.interpreter_enable, "active", lambda tag: None)
    router_says(rig.world, "Route: none (capability, pending)\nWhy: a plain question\nNext: nothing.\n")
    let_go = hold_agent(rig)
    try:
        deliver(rig, "me conta o que voce acha do mar" if rig.language == "pt-BR" else "tell me what you think of the sea")
        assert until(lambda: len(rig.bridge.waiting) == 1), "not a brake: kept, as any plain line is"
        assert not any("/stop-task" in text for text in rig.texts(OWNER))
    finally:
        let_go()


# --- a private line: read where the project is readable, and by nobody else where it is not ----------------------------------------------------------

PRIVATE = "remind me to call tomorrow at 9am"
NOINT = "55119000000051"


def private_line_in_a_readable_project(tmp_path, monkeypatch):
    """A sender who holds `talk` and no `interpret`, over the bridge of the entry replay (the real rule of who is read)."""
    monkeypatch.setitem(ek.PROFILES, "owner", [group for group in ek.PROFILES["owner"] if group != "interpret"])
    w = ek.open_world({"id": "brake.private", "channel": "messaging", "platform": "buttons", "sender": "owner", "prestate": "none", "text": PRIVATE, "reply_to": None, "forwarded": False,
                       "kind": "text", "action": None}, tmp_path, monkeypatch)
    try:
        w.b.say(PRIVATE)
        ek.settle(w)
        assert w.model.calls == 1 and any(PRIVATE in line for line in w.model.lines), "the model read the private line"
    finally:
        w.close()


def test_a_private_line_of_a_sender_who_only_talks_reaches_the_model_in_a_readable_project(tmp_path, monkeypatch):
    private_line_in_a_readable_project(tmp_path, monkeypatch)


def test_vacuity_with_enabled_asking_for_interpret_again_the_private_line_reaches_no_model(tmp_path, monkeypatch):
    real = ek.REAL_ENABLED
    operations = st.load("operations")
    monkeypatch.setattr(ek, "REAL_ENABLED", lambda ctx, channel, sender: operations.holds("interpret", "messaging", ctx["cfg"]["channels"], sender) and real(ctx, channel, sender))
    with pytest.raises(AssertionError):
        private_line_in_a_readable_project(tmp_path, monkeypatch)


def private_line_in_a_project_that_is_not_readable(rig, monkeypatch, who):
    """`who` is the owner (holds `interpret`: the decide leg) or a sender who only talks (the single leg of `say-queue`)."""
    accept(rig.world["path"], policies={**PROFILES2, "noint": ["read", "talk"]}, messaging={"senders": {"telegram": [*SENDERS2["telegram"], {"id": NOINT, "policy": "noint"}]}},
           **({} if rig.language == "en" else {"language": "pt-BR"}))
    monkeypatch.setattr(ops_interpret.interpreter_enable, "active", lambda tag: None)
    reached = []
    real_route = st.load("ops_say")._say_route
    monkeypatch.setattr(st.load("ops_say"), "_say_route", lambda *a, **k: reached.append(a[2]) or real_route(*a, **k))
    router_says(rig.world, "Route: none (capability, pending)\nWhy: a plain question\nNext: nothing.\n")
    deliver(rig, PRIVATE, who)
    assert until(lambda: len(rig.texts(who)) >= 1 and not rig.bridge.exclusive, 10.0)
    assert rig.texts(who) == [phrases.text("IX_TYPE_REMIND", {"language": rig.language}, command="/remind <time> <text>")]
    assert not rig.asked and not reached and not rig.bridge.waiting, "no model, no planning agent"


@pytest.mark.parametrize("who", [OWNER, NOINT], ids=["decide-leg", "route-leg"])
def test_a_private_line_in_a_project_that_is_not_readable_reaches_no_model_and_no_planning_agent(rig, monkeypatch, who):
    private_line_in_a_project_that_is_not_readable(rig, monkeypatch, who)


@pytest.mark.parametrize("who", [OWNER, NOINT], ids=["decide-leg", "route-leg"])
def test_vacuity_without_the_typed_sentence_the_private_line_reaches_the_planning_agent(rig, monkeypatch, who):
    monkeypatch.setattr(ops_turn, "typed_sentence", lambda ctx, said, sender: None)
    with pytest.raises(AssertionError):
        private_line_in_a_project_that_is_not_readable(rig, monkeypatch, who)


def brake_with_a_question_open(rig, monkeypatch):
    """Not readable, a question of the planning agent open: a brake in words is taken as its answer, no task is stopped, and the typed command still stops one."""
    monkeypatch.setattr(ops_interpret.interpreter_enable, "active", lambda tag: None)
    stopped = []
    monkeypatch.setattr(ops, "stop_task", lambda project, task_id, channel=None, sender=None: stopped.append(task_id) or {"task": task_id, "already": False})
    router_says(rig.world, ek.ROUTER_TEMPLATE)
    deliver(rig, ek.ROUTER_LINE)
    assert until(lambda: len(rig.texts(OWNER)) >= 1 and not rig.bridge.exclusive, 10.0)
    router_says(rig.world, "Route: none (capability, pending)\nWhy: a plain question\nNext: nothing.\n")
    before = len(rig.texts(OWNER))
    deliver(rig, brake_line(rig, 3))
    assert until(lambda: len(rig.texts(OWNER)) > before and not rig.bridge.exclusive, 10.0)
    taken = phrases.text("ANSWER_TAKEN", {"language": rig.language}, id=0).split("0")[0]
    assert rig.texts(OWNER)[before].startswith(taken) and stopped == [], "taken as the answer to the question"
    deliver(rig, "/stop-task 3")
    assert until(lambda: stopped == [3])


def test_a_brake_in_words_with_a_question_open_in_a_project_that_is_not_readable_is_taken_as_its_answer(rig, monkeypatch):
    brake_with_a_question_open(rig, monkeypatch)


def test_vacuity_with_the_old_hint_planted_back_the_brake_is_not_taken_as_the_answer(rig, monkeypatch):
    plant_the_old_hint(rig, monkeypatch)
    with pytest.raises(AssertionError):
        brake_with_a_question_open(rig, monkeypatch)


# --- test 4: the pass ------------------------------------------------------------------------------------------------------------------------------------


def test_the_route_pass_holds_no_text_and_is_taken_once_by_the_line_the_sender_and_the_project_it_was_issued_for(monkeypatch):
    route_pass.forget_all()
    found = route_pass.issue("p1", "telegram:1", "stop   task 5", "new")
    assert "task" not in repr(route_pass._passes) and "stop" not in repr(route_pass._passes), "never the line"
    assert route_pass.take("p1", "telegram:1", "stop task 5", found) == {"frame": "new"}, "the line is read as the interpreter collapses it"
    assert route_pass.take("p1", "telegram:1", "stop task 5", found) is None, "once"
    for project, sender, line in (("p2", "telegram:1", "stop task 5"), ("p1", "telegram:2", "stop task 5"), ("p1", "telegram:1", "stop task 6")):
        again = route_pass.issue("p1", "telegram:1", "stop task 5", "answer")
        assert route_pass.take(project, sender, line, again) is None, (project, sender, line)
        assert route_pass.take("p1", "telegram:1", "stop task 5", again) is None, "a wrong take spends the pass"
    now = [route_pass.clock()]
    monkeypatch.setattr(route_pass, "clock", lambda: now[0])
    late = route_pass.issue("p1", "telegram:1", "x", "new")
    now[0] += route_pass.EXPIRY + 1
    assert route_pass.take("p1", "telegram:1", "x", late) is None, "expired"
    assert route_pass.take("p1", "telegram:1", "x", "no-such-id") is None and route_pass.take("p1", "telegram:1", "x", None) is None
    with pytest.raises(ValueError):
        route_pass.issue("p1", "telegram:1", "x", "route")


def test_vacuity_a_pass_that_does_not_look_at_the_line_would_answer_for_any_line(monkeypatch):
    route_pass.forget_all()
    monkeypatch.setattr(route_pass, "digest", lambda line: "same")      # planted: every line has the same digest
    found = route_pass.issue("p1", "telegram:1", "stop task 5", "new")
    assert route_pass.take("p1", "telegram:1", "something else", found) == {"frame": "new"}, "planted: another line takes the pass, so the check of the real digest above is not vacuous"


# --- test 5: a sender who may not talk -----------------------------------------------------------------------------------------------------------


def test_a_sender_who_may_not_talk_is_refused_in_the_decide_leg_with_no_slot_no_pass_and_no_queue(rig, monkeypatch):
    route_pass.forget_all()
    rig.model["text"] = ROUTE
    monkeypatch.setattr(st.load("ops_say"), "may_talk", lambda *args, **kwargs: False)
    let_go = hold_agent(rig)
    try:
        deliver(rig, "me conta o que voce acha do mar" if rig.language == "pt-BR" else "tell me what you think of the sea")
        assert until(lambda: len(rig.texts(OWNER)) >= 1)
        assert not rig.bridge.waiting and not route_pass._passes, "refused after the interpreter said route: no pass, no keep"
        assert not set(rig.texts(OWNER)) & busy_sentences()
    finally:
        let_go()


def test_p3_the_decide_leg_stores_no_row_for_a_line_it_hands_back(rig, monkeypatch):
    """P3: a handed-back line stores no conversation row in leg 1 (the route leg stores it as it always did)."""
    rig.model["text"] = ROUTE
    router_says(rig.world, "Route: none (capability, pending)\nWhy: a plain question\nNext: nothing.\n")
    ctx = ops_core.context(rig.project["path"])
    before = len(ctx["store"].messages_list(ctx["conn"], ops.CONVERSATION, limit=500))
    let_go = hold_agent(rig)
    try:
        deliver(rig, "me conta o que voce acha do mar" if rig.language == "pt-BR" else "tell me what you think of the sea")
        assert until(lambda: len(rig.bridge.waiting) == 1)
        ctx = ops_core.context(rig.project["path"])
        assert len(ctx["store"].messages_list(ctx["conn"], ops.CONVERSATION, limit=500)) == before, "nothing stored while the line waits"
    finally:
        let_go()


# --- the plan memory between the two legs -------------------------------------------------------------------------------------------------------------


def the_two_legs_scenario(rig, monkeypatch, strip_the_pass=False):
    """A plain line is handed back and kept while the agent runs; a brake said after it makes a plan ("Posso?"); the agent lets go and the kept line is routed (its route leg)."""
    rig.model["text"] = ROUTE
    router_says(rig.world, "Route: none (capability, pending)\nWhy: a plain question\nNext: nothing.\n")
    let_go = hold_agent(rig)
    deliver(rig, "me conta o que voce acha do mar" if rig.language == "pt-BR" else "tell me what you think of the sea")
    assert until(lambda: len(rig.bridge.waiting) == 1)
    rig.model["text"] = op("stop-task", {"id": "5"})
    deliver(rig, brake_line(rig))
    assert until(lambda: len(rig.plan_cards(OWNER)) == 1), "the brake's question came while the older line waited"
    if strip_the_pass:
        real = ops.say

        def single_leg(project, text, channel=None, sender=None, can_send=None, plan_ok=None, decide=False, route_pass=None, moment=None):      # the bridge reads this signature to pass the sender
            return real(project, text, channel=channel, sender=sender, can_send=can_send, plan_ok=plan_ok, decide=decide)
        monkeypatch.setattr(ops, "say", single_leg)
        rig.model["text"] = ROUTE      # with no pass the route leg asks the model again: it says route, as it did for the line
    let_go()
    assert until(lambda: not rig.bridge.waiting and not rig.bridge.exclusive, 10.0)


def test_p3_the_route_leg_of_an_older_line_does_not_drop_the_plan_a_newer_brake_made(rig, monkeypatch):
    the_two_legs_scenario(rig, monkeypatch)
    assert ops.plan_live(rig.project["path"], f"telegram:{OWNER}") is not None, "the brake's plan is still live: the older line's route leg did not drop it"


def test_vacuity_p3_with_the_pass_stripped_the_older_lines_route_leg_drops_the_brakes_plan(rig, monkeypatch):
    the_two_legs_scenario(rig, monkeypatch, strip_the_pass=True)
    assert ops.plan_live(rig.project["path"], f"telegram:{OWNER}") is None, "without the pass and the moment the route leg is today's single leg: it drops the plan"
