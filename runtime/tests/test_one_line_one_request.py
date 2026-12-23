"""One line of a person makes one request, whatever shell takes the project's router in the middle (ONE-LINE-ONE-REQUEST, issue 1364;
runtime/ops_say.py `_say_route`, runtime/ops_core.py `_route_lock`, runtime/ops.py `route`).

`say` asks whether the router is free, and the request of a line is recorded after that. The tests take the router in between, as another shell would, and count
the requests after the line was tried again by whoever tries it again: the messaging bridge by itself, or the person who was told to. Over the REAL operations layer (and the
REAL bridge) on the stand-in tree with a stand-in router; offline, invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_one_line_one_request.py
"""
from __future__ import annotations

import os
import signal
import time

import pytest

import plan_bridge_kit
import standin_tree as st
from test_ops_natural import FLOW, KEY, OWNER, phone, router_says, with_senders, world  # noqa: F401  (the real-operations world fixture)
from test_router_binding import ANSWER, QUESTION

bridge = st.load("messaging_bridge")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_requests = st.load("ops_requests")
ops_say = st.load("ops_say")
pending_items = st.load("pending_items")

LINE = "which market first for the launch"


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(ops_core, "ROUTE_LOCK_WAIT", 0.2)
    pending_items.clear()
    yield
    pending_items.clear()


class Other:
    """Another shell that takes the router the moment after `say` was told that it is free, and keeps it until `ends`."""

    def __init__(self, world, monkeypatch):
        self.world, self.fd, self.real = world, None, ops_say.route_busy
        monkeypatch.setattr(ops_say, "route_busy", self.asked)
        self.armed = True

    def asked(self, ctx):
        busy = self.real(ctx)
        if self.armed and not busy:
            self.armed = False
            self.fd = ops_core._try_lock(ctx["cfg"], "route.lock")
            assert self.fd is not None
        return busy

    def ends(self):
        assert self.fd is not None, "the router was never taken: the test proves nothing"
        os.close(self.fd)
        self.fd = None


@pytest.fixture
def other(world, monkeypatch):  # noqa: F811
    found = Other(world, monkeypatch)
    yield found
    if found.fd is not None:
        os.close(found.fd)


def requests(world) -> list:  # noqa: F811
    ctx = ops_core.context(world["path"])
    return [(t["id"], t["state"]) for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] is None]


def tried_again(world, other, line, **shell):  # noqa: F811
    """The line meets the router taken after the check, is refused, and is said again when the router is free: the second result."""
    with pytest.raises(ops_core.RunBusy):
        ops.say(world["path"], line, **shell)
    assert requests(world) == [], "nothing of the refused line is left"
    other.ends()
    return ops.say(world["path"], line, **shell)


@pytest.mark.parametrize("line", [LINE, "/new " + LINE])
@pytest.mark.parametrize("shell", ["messaging", "terminal", "chat", "mcp"])
def test_a_line_refused_after_the_check_leaves_no_request_and_said_again_makes_one(world, other, shell, line):  # noqa: F811
    with_senders(world)
    out = tried_again(world, other, line, channel=shell, sender=KEY["owner"] if shell == "messaging" else None)
    assert out["pending_id"] is not None
    assert requests(world) == [(out["request_id"], "requested")]


def test_the_bridge_that_tries_the_line_again_by_itself_makes_one_request(world, other, tmp_path, monkeypatch):  # noqa: F811
    with_senders(world)
    rig = plan_bridge_kit.build(world, tmp_path, monkeypatch)
    clock = [0.0]
    rig.bridge.monotonic = lambda: clock[0]
    rig.say(LINE, sender=OWNER)
    assert rig.idle()
    assert len(rig.bridge.waiting) == 1, "the line is kept: its turn met a busy router"
    other.ends()
    clock[0] += bridge.QUEUE_RETRY + 1
    rig.bridge.drain()
    assert rig.idle()
    assert rig.bridge.waiting == []
    assert len(requests(world)) == 1
    plan_bridge_kit.finish(rig)


@pytest.mark.parametrize("shell", ["messaging", "terminal"])
def test_an_answer_refused_after_the_check_leaves_the_question_open_and_said_again_answers_it(world, monkeypatch, shell):  # noqa: F811
    with_senders(world)
    who = {"channel": shell, "sender": KEY["owner"] if shell == "messaging" else None}
    router_says(world, QUESTION)
    asked = ops.say(world["path"], "count the stock of the warehouse", **who)
    router_says(world, FLOW)
    slot = ops_say._binding_key(ops_core.context(world["path"]), who["sender"])
    bound = pending_items.find(slot, "router")
    assert (bound is not None) is (shell == "messaging")
    other = Other(world, monkeypatch)
    with pytest.raises(ops_core.RunBusy):
        ops.say(world["path"], ANSWER, **who)
    assert ops.pending(world["path"], asked["pending_id"])["status"] == "open"
    assert pending_items.find(slot, "router") == bound, "still bound to the sender it was asked of"
    other.ends()
    out = ops.say(world["path"], ANSWER, **who)
    assert out["request_id"] == asked["request_id"] and len(requests(world)) == 1
    assert ops.pending(world["path"], asked["pending_id"])["resolution"] == "answered"


def test_a_page_line_makes_one_request_that_waits_and_is_routed_later(world, other):  # noqa: F811
    out = ops.say(world["path"], LINE, channel="page")
    assert out["request_id"] is not None and out["ran"] is False
    other.ends()
    assert ops.route_queued(world["path"])["routed"] == "route"
    assert requests(world) == [(out["request_id"], "requested")]


def test_a_page_line_that_meets_a_full_queue_after_the_check_records_no_request(world, other, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ops_say, "QUEUE_MAX", 0)
    with pytest.raises(ops_core.OpsError, match="nothing was stored"):
        ops.say(world["path"], LINE, channel="page")
    assert requests(world) == [] and not ops_say.waiting(ops_core.context(world["path"]))


def test_a_page_answer_that_meets_a_full_queue_leaves_its_question_open(world, monkeypatch):  # noqa: F811
    router_says(world, QUESTION)
    asked = ops.say(world["path"], "count the stock of the warehouse", channel="page")
    other = Other(world, monkeypatch)
    monkeypatch.setattr(ops_say, "QUEUE_MAX", 0)
    with pytest.raises(ops_core.OpsError, match="nothing was stored"):
        ops.say(world["path"], ANSWER, channel="page")
    assert ops.pending(world["path"], asked["pending_id"])["status"] == "open" and len(requests(world)) == 1
    other.ends()


def test_an_answer_that_could_not_be_recorded_leaves_the_question_bound_to_its_sender(world, monkeypatch):  # noqa: F811
    with_senders(world)
    router_says(world, QUESTION)
    asked = phone(world, "owner", "count the stock of the warehouse")
    router_says(world, FLOW)

    def broken(*a, **k):
        raise ops_core.OpsError("invented fault of the store", 1)
    with monkeypatch.context() as patch:
        patch.setattr(ops, "answer", broken)
        with pytest.raises(ops_core.OpsError, match="invented fault"):
            phone(world, "owner", ANSWER)
    assert phone(world, "owner", ANSWER)["request_id"] == asked["request_id"] and len(requests(world)) == 1


def test_a_queued_page_line_that_meets_the_router_taken_makes_one_request(world, other, monkeypatch):  # noqa: F811
    other.armed = False
    with ops_core._route_lock(ops_core.context(world["path"])["cfg"]):
        assert ops.say(world["path"], LINE, channel="page")["queued"] is True
    other.armed = True
    before = ops_say._queue_read(ops_core.context(world["path"]))
    assert ops.route_queued(world["path"])["routed"] is None
    assert ops_say._queue_read(ops_core.context(world["path"])) == before and requests(world) == [], "the line keeps its place, and is no request yet"
    other.ends()
    assert ops.route_queued(world["path"])["routed"] == "line"
    assert len(requests(world)) == 1 and not ops_say.waiting(ops_core.context(world["path"]))


def queue(world) -> list:  # noqa: F811
    return [(e["kind"], e["id"], e["group"]) for e in ops_say._queue_read(ops_core.context(world["path"]))]


def test_a_request_a_page_line_made_waits_under_the_group_of_a_line(world, other):  # noqa: F811
    """`talk`, not `request`: a page that may talk and may not ask for a route would lose the line at the drain."""
    out = ops.say(world["path"], LINE, channel="page")
    assert queue(world) == [("route", out["request_id"], "talk")]


def test_a_page_line_waits_behind_an_entry_that_came_after_the_check_although_the_router_is_free(world, monkeypatch):  # noqa: F811
    first = ops.request(world["path"], "an older request")["request"]
    real = ops_say._planning_may_start      # it runs after the check of `say` and before the router is taken

    def meanwhile(ctx):
        ops_say.queue_route(ctx, first)
        return real(ctx)
    monkeypatch.setattr(ops_say, "_planning_may_start", meanwhile)
    out = ops.say(world["path"], LINE, channel="page")
    assert out["ran"] is False and queue(world) == [("route", first, "request"), ("route", out["request_id"], "talk")]


def test_a_page_answer_to_a_request_that_waits_already_needs_no_second_place(world, monkeypatch):  # noqa: F811
    router_says(world, QUESTION)
    asked = ops.say(world["path"], "count the stock of the warehouse", channel="page")
    ctx, real = ops_core.context(world["path"]), ops_say._planning_may_start

    def meanwhile(ctx):
        ops_say.queue_route(ctx, asked["request_id"])
        monkeypatch.setattr(ops_say, "QUEUE_MAX", 1)      # and that entry fills the queue
        return real(ctx)
    monkeypatch.setattr(ops_say, "_planning_may_start", meanwhile)
    ops.say(world["path"], ANSWER, channel="page")
    assert ops.pending(world["path"], asked["pending_id"])["resolution"] == "answered"
    assert queue(world) == [("route", asked["request_id"], "request")], "one entry, under the group that made it"
    assert ops_say.waiting(ctx) and len(requests(world)) == 1


# --- the lock between the record and the run ---------------------------------------------------------------------------------------------------


def free(world) -> bool:  # noqa: F811
    """Whether another holder could take the router now (a lock of a file: another thread of this process is a holder like any other)."""
    return not ops_say.route_busy(ops_core.context(world["path"]))


def test_the_router_is_held_from_before_the_record_to_the_end_of_its_run_and_free_after(world, monkeypatch):  # noqa: F811
    seen, record, run = [], ops.request, ops_requests._route_run
    monkeypatch.setattr(ops, "request", lambda *a, **k: seen.append(("record", free(world))) or record(*a, **k))
    monkeypatch.setattr(ops_requests, "_route_run", lambda *a, **k: seen.append(("run", free(world))) or run(*a, **k))
    ops.say(world["path"], LINE, channel="terminal")
    assert seen == [("record", False), ("run", False)] and free(world)


@pytest.mark.parametrize("where", ["request", "_route_run"])
def test_an_exception_at_the_record_or_after_it_lets_the_router_go(world, monkeypatch, where):  # noqa: F811
    def broken(*a, **k):
        raise RuntimeError("invented fault")
    monkeypatch.setattr(ops if where == "request" else ops_requests, where, broken)
    with pytest.raises(RuntimeError, match="invented fault"):
        ops.say(world["path"], LINE, channel="terminal")
    assert free(world) and len(requests(world)) == (0 if where == "request" else 1)


def test_a_process_that_dies_between_the_record_and_the_run_lets_the_router_go_and_leaves_one_request(world, monkeypatch):  # noqa: F811
    child = os.fork()
    if child == 0:      # the child never comes back to the test runner: it dies at the first step after the record
        try:
            monkeypatch.setattr(ops_requests, "_route_request", lambda *a, **k: os._exit(7 if not free(world) else 8))
            ops.say(world["path"], LINE, channel="terminal")
        finally:
            os._exit(9)
    end, done = time.monotonic() + 60, (0, 0)      # bounded: a copy of a process with threads could stop on a lock of another thread
    while done[0] == 0 and time.monotonic() < end:
        time.sleep(0.02)
        done = os.waitpid(child, os.WNOHANG)
    if done[0] == 0:
        os.kill(child, signal.SIGKILL)
        os.waitpid(child, 0)
    assert done[0] == child and os.WEXITSTATUS(done[1]) == 7, "it died holding the router, after the record"
    assert free(world) and [state for _, state in requests(world)] == ["requested"]
    assert ops.route(world["path"], requests(world)[0][0])["pending_id"] is not None, "the request it left can be routed"
