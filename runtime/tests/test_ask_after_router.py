"""A line the router names as an `ask` is answered once, inside the router's lock its own run took (ASK-AFTER-ROUTER, issue 1370; runtime/ops_say.py `_say_route`, `_drain_route`, `_run_named`;
runtime/ops_ask.py `ask_held`), and a queued `/ask` that meets the router taken keeps its place.

The router's run ended and let the lock go, and the `ask` took it again: another shell could take it in between, and the person was told to send the line again. The tests try to take it there, as
another shell would. Over the REAL operations layer on the stand-in tree with a stand-in router and the stand-in answer skill; offline, invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ask_after_router.py
"""
from __future__ import annotations

import inspect
import os
import signal
import sqlite3
import threading
import time

import pytest

import standin_tree as st
from test_ask import ANSWER
from test_one_line_one_request import free, queue, quick, requests  # noqa: F401
from test_ops_natural import FLOW, KEY, OPERATION, docs, router_says, stored, with_senders, world  # noqa: F401

operations = st.load("operations")
ops = st.load("ops")
ops_ask = st.load("ops_ask")
ops_core = st.load("ops_core")
ops_natural = st.load("ops_natural")
ops_say = st.load("ops_say")
phrases = st.load("phrases")

QUESTION = "what is the deadline of the contract"
WAYS = ["terminal", "chat", "page", "queued-line", "queued-request"]
ONCE = ["core-orchestrator 1", f"{ANSWER} 1"]


@pytest.fixture
def asking(docs):  # noqa: F811
    router_says(docs, OPERATION.format(name="ask"))
    return docs


class Between:
    """Another shell that tries to take the router the moment after the request the router named was cancelled, and keeps it when it can."""

    def __init__(self, monkeypatch):
        self.tried, self.fd, real = 0, None, ops_say._close_by_code

        def close(ctx, request_id, by):
            real(ctx, request_id, by)
            self.tried += 1
            self.fd = self.fd or ops_core._try_lock(ctx["cfg"], "route.lock")
        monkeypatch.setattr(ops_say, "_close_by_code", close)


@pytest.fixture
def between(monkeypatch):
    found = Between(monkeypatch)
    yield found
    if found.fd is not None:
        os.close(found.fd)


def busy(world):  # noqa: F811
    return ops_core._route_lock(ops_core.context(world["path"])["cfg"])


def prepare(world, how):  # noqa: F811
    """What stands before the router's run: a queued line, or a request that a page line left in the queue."""
    if how == "queued-line":
        with busy(world):
            assert ops.say(world["path"], QUESTION, channel="page")["queued"] is True
    elif how == "queued-request":
        made = ops.request(world["path"], QUESTION)["request"]
        ops_say.queue_route(ops_core.context(world["path"]), made)


def go(world, how):  # noqa: F811
    return ops.route_queued(world["path"]) if how.startswith("queued") else ops.say(world["path"], QUESTION, channel=how)


def replies(world) -> list:  # noqa: F811
    return [m["text"] for m in stored(world) if m["role"] == "assistant"]


@pytest.mark.parametrize("how", WAYS)
def test_an_ask_the_router_named_is_answered_once_whatever_shell_wants_the_router_in_between(asking, between, how):
    prepare(asking, how)
    out = go(asking, how)
    assert between.tried == 1 and between.fd is None, "the other shell tried, and found the router taken"
    assert st.calls(asking["adapter"]) == ONCE, "one run of the router, one answer"
    assert [state for _, state in requests(asking)] == ["cancelled", "done"], "the request the router named, and the question"
    assert len(replies(asking)) == 1 and "[lease-contract]" in replies(asking)[0]
    assert replies(asking)[0] not in phrases.every("RUN_BUSY") and queue(asking) == [] and free(asking)
    if how.startswith("queued"):
        assert out["routed"] == {"queued-line": "line", "queued-request": "route"}[how]


@pytest.mark.parametrize("how", WAYS)
def test_the_router_is_taken_once_for_the_whole_line_and_nothing_on_the_way_asks_for_it_again(asking, monkeypatch, how):
    """A second taking would be refused by the first (a false "busy") or wait for it for ever."""
    prepare(asking, how)
    events, real_lock, real_try, real_route, real_answer = [], ops_core._route_lock, ops_core._try_lock, ops_say._requests()._route_run, ops_ask._answer
    inside = []

    def tries(cfg, name, *a, **k):
        if name == "route.lock" and inside:
            events.append("tried again")
        return real_try(cfg, name, *a, **k)

    def lock(cfg):
        manager = real_lock(cfg)

        class Watched:
            def __enter__(self):
                manager.__enter__()
                inside.append(True)
                events.append("taken")

            def __exit__(self, *e):
                inside.clear()
                events.append("free")
                return manager.__exit__(*e)
        return Watched()
    monkeypatch.setattr(ops_core, "_try_lock", tries)
    monkeypatch.setattr(ops_core, "_route_lock", lock)
    monkeypatch.setattr(ops_say._requests(), "_route_run", lambda *a, **k: events.append("router") or real_route(*a, **k))
    monkeypatch.setattr(ops_ask, "_answer", lambda *a, **k: events.append("answer") or real_answer(*a, **k))
    go(asking, how)
    assert events == ["taken", "router", "answer", "free"]


@pytest.mark.parametrize("how", WAYS)
@pytest.mark.parametrize("where", ["_close_by_code", "_answer"])
def test_an_exception_after_the_routers_run_lets_the_router_go(asking, monkeypatch, how, where):
    prepare(asking, how)

    def broken(*a, **k):
        assert not free(asking)
        raise RuntimeError("invented fault")
    monkeypatch.setattr(ops_say if where == "_close_by_code" else ops_ask, where, broken)
    with pytest.raises(RuntimeError, match="invented fault"):
        go(asking, how)
    assert free(asking)


@pytest.mark.parametrize("where", ["_close_by_code", "_answer"])
def test_a_process_killed_between_the_router_and_the_answer_leaves_the_router_free(asking, monkeypatch, where):
    child = os.fork()
    if child == 0:      # the child never comes back to the test runner
        try:
            monkeypatch.setattr(ops_say if where == "_close_by_code" else ops_ask, where, lambda *a, **k: free(asking) or os.kill(os.getpid(), signal.SIGKILL))
            go(asking, "terminal")
        finally:
            os._exit(9)
    end, done = time.monotonic() + 60, (0, 0)
    while done[0] == 0 and time.monotonic() < end:
        time.sleep(0.02)
        done = os.waitpid(child, os.WNOHANG)
    if done[0] == 0:
        os.kill(child, signal.SIGKILL)
        os.waitpid(child, 0)
    assert done[0] == child and os.WIFSIGNALED(done[1]), "it was killed there, with the router held"
    assert free(asking) and [state for _, state in requests(asking)] == [{"_close_by_code": "requested", "_answer": "cancelled"}[where]]
    assert "[lease-contract]" in go(asking, "terminal")["reply"], "the project goes on"


def test_shells_at_once_never_answer_one_line_twice(asking):
    """Another one waits for the router its short while and is refused, or runs after: each line that is answered has one router run and one answer."""
    got = []

    def one(shell):
        try:
            got.append(ops.say(asking["path"], QUESTION, channel=shell)["reply"])
        except ops_core.RunBusy:
            got.append(None)
    threads = [threading.Thread(target=one, args=(shell,)) for shell in ("terminal", "chat", "terminal")]      # shells that may ask: whichever comes first is answered
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    answered = [r for r in got if r is not None and "[lease-contract]" in r]
    calls = st.calls(asking["adapter"])
    assert len(got) == 3 and answered and sum(c.startswith(ANSWER) for c in calls) == len(answered) and free(asking)
    assert not [r for r in got if r in phrases.every("RUN_BUSY")]


def test_any_other_operation_the_router_names_runs_with_the_router_free(asking, monkeypatch):
    router_says(asking, OPERATION.format(name="sources"))
    seen, real = [], ops_natural.run_routed
    monkeypatch.setattr(ops_natural, "run_routed", lambda *a, **k: seen.append((free(asking), k["held"])) or real(*a, **k))
    go(asking, "terminal")
    assert seen == [(True, False)]


@pytest.mark.parametrize("how", ["terminal", "queued-line", "queued-request"])
@pytest.mark.parametrize("name", ["file-ask", "mail-ask", "research"])
def test_the_other_operations_that_run_a_model_keep_the_router_their_line_took(asking, monkeypatch, name, how):
    """LINE-ONCE-2: `file-ask`, `mail-ask` and `research` take the same lock as `ask`, so another shell could take it in between. Their own tests hold what each does with `held`."""
    router_says(asking, OPERATION.format(name=name))
    prepare(asking, how)
    seen = []
    monkeypatch.setattr(ops_natural, "run_routed", lambda *a, **k: seen.append((free(asking), k["held"])) or "done")
    go(asking, how)
    assert seen == [(False, True)] and free(asking) and queue(asking) == []


@pytest.mark.parametrize("held", [False, True])
@pytest.mark.parametrize("name", ["file-ask", "mail-ask", "research"])
def test_the_dispatcher_tells_each_operation_whether_its_caller_holds_the_router(asking, monkeypatch, name, held):
    seen = []
    monkeypatch.setattr(st.load("ops_" + name.replace("-", "_")), "reply", lambda *a, **k: seen.append(k["held"]) or "done")
    args = {"file-ask": {"file": "the contract"}, "mail-ask": {"match": "the contract"}, "research": {"question": QUESTION}}[name]
    assert ops_natural.run(asking["path"], ops_core.context(asking["path"]), name, args, QUESTION, "terminal", None, {}, confirmed=True, held=held) == "done" and seen == [held]


# --- a process that dies between the answer and the queue (LINE-ONCE-2) -------------------------------------------------------------------------------


def dies(run) -> None:
    """`run` in a child process, which kills itself there; the child never comes back to the test runner."""
    child = os.fork()
    if child == 0:
        try:
            run()
        finally:
            os._exit(9)
    end, done = time.monotonic() + 60, (0, 0)
    while done[0] == 0 and time.monotonic() < end:
        time.sleep(0.02)
        done = os.waitpid(child, os.WNOHANG)
    if done[0] == 0:
        os.kill(child, signal.SIGKILL)
        os.waitpid(child, 0)
    assert done[0] == child and os.WIFSIGNALED(done[1]), "it was killed there"


@pytest.mark.parametrize("how", ["queued-line", "queued-request"])
def test_a_process_killed_right_after_the_answer_was_stored_never_says_that_the_line_was_not_answered(asking, monkeypatch, how):
    prepare(asking, how)
    store = ops_core.context(asking["path"])["store"]
    real = store.message_add

    def add(conn, *a, **k):
        out = real(conn, *a, **k)
        if k.get("role") == "assistant":
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    def run():
        store.message_add = add
        go(asking, how)
    dies(run)
    answered = replies(asking)
    assert len(answered) == 1 and queue(asking) == [], "the answer and the queue are one write"
    monkeypatch.setattr(ops_say, "queue_stale", lambda: -1.0)
    ops.route_queued(asking["path"])
    assert replies(asking) == answered


@pytest.mark.parametrize("state", ["planned", "as it was", "cancelled by code"])
def test_a_request_that_a_dead_process_left_in_the_queue_is_told_as_not_planned_only_when_it_was_not(asking, monkeypatch, state):
    path = asking["path"]
    ctx = ops_core.context(path)
    made = ops.request(path, QUESTION)["request"]
    ops_say.queue_route(ctx, made)
    if state == "planned":
        router_says(asking, FLOW)
        ops_say._take(ctx)
        ops_say._requests()._route_request(ctx, made)
    elif state == "cancelled by code":
        ops_say._close_by_code(ctx, made, "code:operation")
    ops_say._take(ctx)
    monkeypatch.setattr(ops_say, "queue_stale", lambda: -1.0)
    assert ops_say._take(ctx) is None and queue(asking) == []
    assert len(replies(asking)) == (state != "planned")


def test_a_queued_line_whose_plan_is_there_is_not_told_as_unanswered_when_the_process_died_before_the_reply(asking, monkeypatch):
    prepare(asking, "queued-line")
    router_says(asking, FLOW)

    def die(*a, **k):
        raise KeyboardInterrupt
    with monkeypatch.context() as patched:
        patched.setattr(ops_say, "_say_and_unqueue", die)
        patched.setattr(ops_say, "_unqueue", lambda *a, **k: None)      # a dead process takes nothing off
        with pytest.raises(KeyboardInterrupt):
            ops.route_queued(asking["path"])
    ctx = ops_core.context(asking["path"])
    [entry] = ops_say._queue_read(ctx)
    assert ctx["store"].pending_list(ctx["conn"], "open", entry["request"]), "the plan is there"
    monkeypatch.setattr(ops_say, "queue_stale", lambda: -1.0)
    assert ops_say._take(ctx) is None and queue(asking) == [] and replies(asking) == []


@pytest.mark.parametrize("how", ["queued-line", "queued-request"])
def test_an_entry_of_a_dead_process_waits_when_the_store_cannot_be_written_and_is_told_later(asking, monkeypatch, how):
    prepare(asking, how)
    ctx = ops_core.context(asking["path"])
    assert ops_say._take(ctx) is not None
    monkeypatch.setattr(ops_say, "queue_stale", lambda: -1.0)
    real, hits = ctx["store"].message_add, []

    def add(conn, *a, **k):
        if not hits:
            hits.append(1)
            raise ctx["store"].StoreError("the store is busy")
        return real(conn, *a, **k)
    monkeypatch.setattr(ctx["store"], "message_add", add)
    assert ops_say._take(ctx) is None and hits and len(queue(asking)) == 1 and replies(asking) == []
    assert ops_say._take(ctx) is None and queue(asking) == [] and len(replies(asking)) == 1


def test_the_note_of_a_queued_line_that_a_locked_store_refuses_stops_nothing(asking, monkeypatch):
    prepare(asking, "queued-line")
    hits = []

    def mark(*a, **k):
        hits.append(1)
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(ops_say, "_mark", mark)
    go(asking, "queued-line")
    assert hits and len(replies(asking)) == 1 and queue(asking) == []


def test_an_answer_is_stored_when_the_queue_is_held_for_too_long(asking, monkeypatch):
    prepare(asking, "queued-line")
    real, left = ops_say._queue_lock, [None]

    def lock(cfg):
        if left and st.calls(asking["adapter"]):      # the write of the answer finds it held, the one after it does not
            left.pop()
            raise ops_core.OpsError("the queue is being changed by another process: try again in a moment", 1)
        return real(cfg)
    monkeypatch.setattr(ops_say, "_queue_lock", lock)
    go(asking, "queued-line")
    assert left == [] and len(replies(asking)) == 1 and queue(asking) == []


def test_a_phone_is_asked_first_and_the_router_is_free_while_it_waits(asking):
    with_senders(asking)
    out = ops.say(asking["path"], QUESTION, channel="messaging", sender=KEY["owner"])
    assert "plan_confirm" in out and free(asking) and st.calls(asking["adapter"]) == ONCE[:1]


# --- the public `ask` ---------------------------------------------------------------------------------------------------------------------------


def test_the_public_ask_takes_the_router_itself_and_no_caller_can_say_that_it_holds_it(asking):
    assert list(inspect.signature(ops.ask).parameters) == ["project", "text", "channel", "sender"]
    assert not hasattr(ops, "ask_held") and "ask_held" not in {row["call"] for row in operations.OPERATIONS}
    with busy(asking), pytest.raises(ops_core.RunBusy):
        ops.ask(asking["path"], QUESTION, channel="terminal")
    assert st.calls(asking["adapter"]) == []


# --- a queued /ask -------------------------------------------------------------------------------------------------------------------------------


def test_a_queued_ask_that_meets_the_router_taken_waits_in_its_place_and_the_lines_behind_it_keep_their_order(asking, monkeypatch):
    with busy(asking):
        first = ops.say(asking["path"], "/ask " + QUESTION, channel="page")["message_id"]
        second = ops.say(asking["path"], QUESTION, channel="page")["message_id"]
    before, looks, real = ops_say._queue_read(ops_core.context(asking["path"])), [], ops_say.route_busy
    monkeypatch.setattr(ops_say, "route_busy", lambda ctx: looks.append(1) and False)      # the router is taken right after the look
    with busy(asking):
        for n in (1, 2):      # each drain tries it once and ends: the queue does not turn on it
            out = ops.route_queued(asking["path"])
            assert out["routed"] is None and out["queued"] == 2 and "dropped" not in out and len(looks) == n
            assert ops_say._queue_read(ops_core.context(asking["path"])) == before, "in its place, not marked as taken"
    assert replies(asking) == [] and st.calls(asking["adapter"]) == [] and requests(asking) == []
    monkeypatch.setattr(ops_say, "route_busy", real)
    assert [ops.route_queued(asking["path"]).get("message_id") for _ in range(2)] == [first, second]
    assert ops.route_queued(asking["path"]) == {"routed": None, "queued": 0}
    assert len(replies(asking)) == 2 and all("[lease-contract]" in r for r in replies(asking))


def test_an_ask_typed_in_the_terminal_that_meets_the_router_taken_is_still_answered_with_the_refusal(asking, monkeypatch):
    monkeypatch.setattr(ops_say, "route_busy", lambda ctx: False)
    with busy(asking):
        out = ops.say(asking["path"], "/ask " + QUESTION, channel="terminal")
    assert out["reply"].startswith("error: the planning agent is answering another request")
