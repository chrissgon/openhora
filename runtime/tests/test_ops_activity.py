"""PAGE-TODAY (#1522): when things happened, as a room's board and the city's day read it (runtime/ops_activity.py). The rows are written here,
with times of their own; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ops_activity.py
"""
from __future__ import annotations

import datetime
import json
import sqlite3
import time
import types

import pytest

import standin_tree as st
import test_service as ts
from test_interface_mocks import SHAPES, check_shape
from test_send_back import failed_repair, review_card, tasks, tree  # noqa: F401  (`tree` is a fixture)

lab, ops, ops_core, local = (st.load(n) for n in ("lab", "ops", "ops_core", "ops_reminders"))
UTC = datetime.timezone.utc
SECRET = "Zanzibar"      # in every text a line must not carry


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """A project of a machine in New York, whose clock changes on 2026-03-08 (23 hours) and 2026-11-01 (25 hours)."""
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    path = str(built["project"])
    ops.accept_config(path, ops.config(path)["sha256"])
    yield Desk(built, monkeypatch)
    monkeypatch.undo()
    time.tzset()


class Desk:
    def __init__(self, built, monkeypatch):
        self.path, self.db, self.patch = str(built["project"]), sqlite3.connect(built["db"]), monkeypatch
        self.db.execute("PRAGMA foreign_keys = OFF")

    def put(self, table, **row):
        with self.db:
            return self.db.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", tuple(row.values())).lastrowid

    def task(self, title="Bread", at="2026-07-01T12:00:00.000000Z", end=None, parent=None, state="done", **more):
        return self.put("tasks", title=title, text=SECRET, note=SECRET, state=state, created_at=at, updated_at=end or at, parent_id=parent, **more)

    def run(self, task, start, end=None, status="ok", **more):
        return self.put("task_runs", task_id=task, skill="s", model="m", adapter="h", started_at=start, ended_at=end, status=status, error=SECRET, **more)

    def decision(self, task, at, kind="review", end=None, resolution=None, by=None, run=None, status=None):
        return self.put("pending_decisions", task_id=task, run_id=run, kind=kind, title=f"Write back: docs/{SECRET}.md", body=SECRET, answer=SECRET, created_at=at,
                        status=status or ("resolved" if end else "open"), resolution=resolution, resolved_at=end, resolved_by=by)

    def now(self, text):
        moment = datetime.datetime.fromisoformat(text).replace(tzinfo=UTC)
        self.patch.setattr(local, "now", lambda: moment.astimezone())


# --- the day -----------------------------------------------------------------

def test_today_is_the_day_of_the_machine_and_not_of_utc(desk):
    desk.now("2026-07-02T02:30:00")                       # 22:30 of July 1 in New York
    clock = ops.clock()
    assert (clock["day"], clock["day_start"], clock["offset_minutes"], clock["zone"]) == ("2026-07-01", "2026-07-01T04:00:00.000000Z", -240, "America/New_York")
    assert (clock["day_end"], clock["approximate"]) == ("2026-07-02T04:00:00.000000Z", False)
    desk.now("2026-11-01T20:00:00")                       # after the clock went back: the day began at the offset it had then
    assert ops.clock()["day_end"] == "2026-11-02T05:00:00.000000Z"      # 25 hours
    assert (ops.clock()["day_start"], ops.clock()["offset_minutes"]) == ("2026-11-01T04:00:00.000000Z", -300)
    desk.now("2026-03-08T20:00:00")                       # and after it went forward
    assert (ops.clock()["day_start"], ops.clock()["offset_minutes"]) == ("2026-03-08T05:00:00.000000Z", -240)
    assert ops.clock()["day_end"] == "2026-03-09T04:00:00.000000Z"      # 23 hours


@pytest.mark.parametrize("rules, zone, approximate, offset", [
    ("Asia/Kolkata", "Asia/Kolkata", False, 330),
    ("EST5EDT", "EST5EDT", True, -240),          # rules and no place
    ("<-03>3", None, True, -180),                # rules that are no name at all
    ("", None, True, 0),
    ("Mars/Olympus", "Mars/Olympus", True, 0),   # a name no zone file has: the machine reads UTC
])
def test_the_clocks_zone_offset_and_day_come_from_one_source(desk, monkeypatch, rules, zone, approximate, offset):
    desk.now("2026-07-02T02:30:00")
    monkeypatch.setenv("TZ", rules)       # no tzset here: a service that runs for days sees a changed zone only if the read asks for it
    clock = ops.clock()
    assert (clock["zone"], clock["approximate"], clock["offset_minutes"]) == (zone, approximate, offset)
    day = (datetime.datetime(2026, 7, 2, 2, 30) + datetime.timedelta(minutes=offset)).date()
    assert clock["day"] == day.isoformat()


def test_status_gives_done_at_to_a_task_done_today_and_to_no_other(desk):
    desk.now("2026-07-01T18:00:00")       # the day is 04:00 of July 1 to 04:00 of July 2
    ask = desk.task("Bread", state="planned")
    edges = ["2026-07-01T03:59:59.999999Z", "2026-07-01T04:00:00.000000Z", "2026-07-02T03:59:59.999999Z", "2026-07-02T04:00:00.000000Z", "2030-01-01T00:00:00.000000Z"]
    for n, end in enumerate(edges):
        desk.task(f"Task {n}", end=end, parent=ask)
    desk.task("Old board", end=edges[0], parent=ask, remote_id="old")
    sent = desk.task("Send", end="2026-07-01T14:00:00.000000Z", parent=ask, remote_id="sent")
    desk.decision(sent, "2026-07-01T12:20:00.000000Z", "effect", "2026-07-01T12:30:00.000000Z", "approved", "user")
    said = [t.get("done_at", "no key") for t in ops.status(desk.path, channel="page")["requests"][0]["tasks"]]
    assert said == ["no key", edges[1], edges[2], "no key", "no key", "no key", "2026-07-01T12:30:00.000000Z"]


# --- one task ----------------------------------------------------------------

def test_the_pages_status_says_when_a_task_was_done_and_nothing_when_the_task_board_moved_its_time(desk):
    desk.now("2026-07-01T18:00:00")
    ask = desk.task("Bread", state="planned")
    end = "2026-07-01T14:00:00.000000Z"
    desk.task("Flour", end=end, parent=ask)
    released = desk.task("Prices", end=end, parent=ask, remote_id="r2")
    desk.task("Shelves", end=end, parent=ask, remote_id="r3")
    desk.task("Window", end=end, parent=ask, state="failed")
    desk.decision(released, "2026-07-01T12:20:00.000000Z", end="2026-07-01T12:30:00.000000Z", resolution="released", by="user")
    said = lambda **who: [t.get("done_at", "no key") for t in ops.status(desk.path, **who)["requests"][0]["tasks"]]
    assert said(channel="page") == [end, "2026-07-01T12:30:00.000000Z", None, "no key"]
    for who in ({}, {"channel": "terminal"}, {"channel": "mcp"}, {"channel": "messaging"}):      # no other reader's answer changes
        assert said(**who) == ["no key"] * 4, who


def test_the_history_of_a_task_says_each_change_a_record_holds(desk):
    ask = desk.task("Bread", "2026-07-01T12:00:00.000000Z", "2026-07-01T13:00:00.000000Z")
    good = desk.task("Prices", "2026-07-01T12:05:00.000000Z", "2026-07-01T12:30:00.000000Z", ask)
    first = desk.run(good, "2026-07-01T12:10:00.000000Z", "2026-07-01T12:20:00.000000Z")
    desk.decision(good, "2026-07-01T12:20:00.000000Z", "review", "2026-07-01T12:30:00.000000Z", "released", "mode:milestones", first)
    bad = desk.task("Shelves", "2026-07-01T12:05:00.000000Z", "2026-07-01T12:40:00.000000Z", ask, "failed")
    desk.run(bad, "2026-07-01T12:35:00.000000Z", "2026-07-01T12:40:00.000000Z", "failed", failure="timeout")
    at = lambda task: [(c["from"], c["to"], c["at"][11:16]) for c in ops.task_history(desk.path, task)["changes"]]
    assert at(good) == [(None, "planned", "12:05"), ("ready", "running", "12:10"), ("running", "waiting", "12:20"), ("waiting", "done", "12:30")]
    assert at(bad)[-1] == ("running", "failed", "12:40") and at(ask) == [(None, "done", "13:00")]
    assert SECRET not in str(ops.task_history(desk.path, good))
    with pytest.raises(ops.OpsError):
        ops.task_history(desk.path, 999)


def test_a_history_ends_at_the_decision_that_ended_the_task_and_says_when_no_record_does(desk):
    ask = desk.task("Bread", state="planned")
    end = "2026-07-01T14:00:00.000000Z"      # the task board's mirror wrote the row later than the task ended
    sent, silent = (desk.task(t, end=end, parent=ask, remote_id=t) for t in ("Send", "Shelves"))
    desk.decision(sent, "2026-07-01T12:20:00.000000Z", "effect", "2026-07-01T12:30:00.000000Z", "approved", "user")
    dropped = desk.task("Window", end=end, parent=ask, state="cancelled", remote_id="w")
    desk.decision(dropped, "2026-07-01T12:20:00.000000Z", "effect", "2026-07-01T12:40:00.000000Z", "rejected", "user")
    said = lambda task: ops.task_history(desk.path, task)
    last = lambda task: tuple((c["from"], c["to"], c["at"][11:16]) for c in said(task)["changes"])[-1]
    assert last(sent) == ("waiting", "done", "12:30") and last(dropped) == ("waiting", "cancelled", "12:40")
    assert said(sent)["left_out"] == ["states"] == said(dropped)["left_out"]
    assert [c["to"] for c in said(silent)["changes"]] == ["planned"] and said(silent)["left_out"] == ["states", "ends"]


def told(desk, task):
    answer = ops.task_history(desk.path, task)
    return [(c["from"], c["to"], c["at"][11:16]) for c in answer["changes"]], answer["left_out"]


def day(hhmm):
    return f"2026-07-01T{hhmm}:00.000000Z"


def test_a_history_says_a_run_that_left_the_task_blocked_and_a_stop_by_the_person(desk):
    ask = desk.task("Bread", state="planned")
    stuck = desk.task("Prices", day("12:00"), day("12:20"), ask, "blocked")
    desk.run(stuck, day("12:10"), day("12:20"), ending="blocked")
    assert told(desk, stuck) == ([(None, "planned", "12:00"), ("ready", "running", "12:10"), ("running", "blocked", "12:20")], ["states"])
    stopped = desk.task("Shelves", day("12:00"), day("12:30"), ask, "blocked")
    desk.run(stopped, day("12:10"), day("12:30"), "cancelled")
    assert told(desk, stopped)[0][-1] == ("running", "blocked", "12:30")
    gone = desk.task("Old bread", day("12:00"), state="cancelled", end=day("12:40"), stop_requested_at=day("12:35"))
    cut = desk.task("Window", day("12:00"), day("12:40"), gone, "cancelled")
    desk.run(cut, day("12:05"), day("12:15"), "cancelled")      # stopped alone, before the request was cancelled
    desk.run(cut, day("12:20"), day("12:40"), "cancelled")
    assert [(f, t) for f, t, _ in told(desk, cut)[0]] == [(None, "planned"), ("ready", "running"), ("running", "blocked"), ("ready", "running"), ("running", "cancelled")]
    board = desk.task("Door", day("12:00"), day("18:00"), ask, "blocked", remote_id="d")      # a status no row says it arrived at
    assert told(desk, board) == ([(None, "planned", "12:00")], ["states", "ends"])


def test_a_history_says_the_stops_of_a_step_task_and_its_failure(desk):
    ask = desk.task("Bread", state="planned")
    step = desk.task("Reply", day("12:00"), day("12:30"), ask, "ready", step_kind="reply")
    desk.decision(step, day("12:10"), "question", day("12:30"), "answered", "user")
    assert told(desk, step) == ([(None, "planned", "12:00"), ("running", "waiting", "12:10"), ("waiting", "ready", "12:30")], ["states"])
    failed = desk.task("Post", day("12:00"), day("12:50"), ask, "failed", step_kind="reply", step_state=json.dumps({"failure": {"at": day("12:45")}}))
    assert told(desk, failed) == ([(None, "planned", "12:00"), ("running", "failed", "12:45")], ["states"])
    stopped = desk.task("Ring", day("12:00"), day("12:20"), ask, "blocked", step_kind="reply", stop_requested_at=day("12:15"))
    assert told(desk, stopped)[0][-1] == ("running", "blocked", "12:20")


def test_a_review_sent_back_is_told_and_an_unknown_resolution_is_named(desk):
    ask = desk.task("Bread", state="planned")
    review = desk.task("Review", day("12:00"), day("12:30"), ask, "planned")
    run = desk.run(review, day("12:10"), day("12:20"))
    desk.decision(review, day("12:20"), "review", day("12:30"), "sent_back", "user", run)
    assert told(desk, review)[0][-1] == ("waiting", "planned", "12:30") and told(desk, review)[1] == ["states"]
    other = desk.task("Prices", day("12:00"), day("12:30"), ask, "planned")
    run = desk.run(other, day("12:10"), day("12:20"))
    desk.decision(other, day("12:20"), "review", day("12:30"), "a_new_word", "user", run)
    assert told(desk, other)[0][-1] == ("running", "waiting", "12:20") and told(desk, other)[1] == ["states", "resolutions"]


def test_a_history_after_the_clock_was_set_back_keeps_the_order_the_rows_were_written_in(desk):
    ask = desk.task("Bread", state="planned")
    task = desk.task("Prices", day("15:00"), day("11:20"), ask)
    first = desk.run(task, day("15:10"), day("15:20"))
    desk.decision(task, day("15:20"), "question", day("11:00"), "answered", "user", first)
    second = desk.run(task, day("11:05"), day("11:10"))
    desk.decision(task, day("11:10"), "review", day("11:20"), "released", "user", second)
    assert [(t, at) for _, t, at in told(desk, task)[0]] == [("planned", "15:00"), ("running", "15:10"), ("waiting", "15:20"), ("ready", "11:00"),
                                                            ("running", "11:05"), ("waiting", "11:10"), ("done", "11:20")]


def test_a_second_decision_on_one_run_is_a_second_wait_as_when_a_failed_repair_gives_its_review_back(desk):
    ask = desk.task("Bread", state="planned")
    review = desk.task("Review", day("12:00"), day("13:10"), ask)
    run = desk.run(review, day("12:10"), day("12:20"))
    desk.decision(review, day("12:20"), "review", day("12:30"), "sent_back", "user", run)
    desk.decision(review, day("13:00"), "review", day("13:10"), "released", "user", run)      # given back, then released by the person
    assert told(desk, review)[0] == [(None, "planned", "12:00"), ("ready", "running", "12:10"), ("running", "waiting", "12:20"), ("waiting", "planned", "12:30"),
                                     ("planned", "waiting", "13:00"), ("waiting", "done", "13:10")]


def test_a_task_cancelled_while_it_waited_is_told_at_its_decision_also_on_a_task_board(desk):
    ask = desk.task("Bread", state="planned")
    for name, moved, board in (("Prices", day("12:30"), {}), ("Door", day("18:00"), {"remote_id": "d"})):
        task = desk.task(name, day("12:00"), moved, ask, "cancelled", **board)
        run = desk.run(task, day("12:10"), day("12:20"))
        desk.decision(task, day("12:20"), "review", day("12:30"), None, "user", run, "cancelled")
        assert told(desk, task) == ([(None, "planned", "12:00"), ("ready", "running", "12:10"), ("running", "waiting", "12:20"), ("waiting", "cancelled", "12:30")], ["states"]), name
    step = desk.task("Post", day("12:00"), day("18:00"), ask, "cancelled", step_kind="reply", remote_id="p")
    desk.decision(step, day("12:10"), "question", day("12:15"), None, "code", status="cancelled")      # replaced by a later wait: not the task's cancel
    assert told(desk, step) == ([(None, "planned", "12:00"), ("running", "waiting", "12:10")], ["states", "ends"])


def test_only_the_last_run_is_told_cancelled_when_the_clock_was_set_back_before_a_whole_cancel(desk):
    gone = desk.task("Old bread", day("12:00"), day("12:06"), state="cancelled", stop_requested_at=day("12:05"))
    cut = desk.task("Window", day("12:00"), day("12:06"), gone, "cancelled")
    desk.run(cut, day("12:10"), day("12:15"), "cancelled")      # stopped alone, then the clock was set back
    desk.run(cut, day("12:02"), day("12:06"), "cancelled")
    assert [t for _, t, _ in told(desk, cut)[0]] == ["planned", "running", "blocked", "running", "cancelled"]


def test_a_lapsed_question_a_mirrored_stopped_step_and_a_broken_step_state(desk):
    ask = desk.task("Bread", state="planned")
    asked = desk.task("Reply", day("12:00"), day("12:30"), ask, "ready", step_kind="reply")
    desk.decision(asked, day("12:10"), "question", day("12:30"), "lapsed", "runtime")
    assert told(desk, asked) == ([(None, "planned", "12:00"), ("running", "waiting", "12:10"), ("waiting", "ready", "12:30")], ["states"])
    stopped = desk.task("Ring", day("12:00"), day("18:00"), ask, "blocked", step_kind="reply", stop_requested_at=day("12:15"), remote_id="r")
    assert told(desk, stopped) == ([(None, "planned", "12:00")], ["states", "ends"])      # the row's time is the board's
    for broken in ("{not json", '"words"', '{"failure": 1}'):
        failed = desk.task("Post", day("12:00"), day("12:50"), ask, "failed", step_kind="reply", step_state=broken)
        ctx = ops_core.context(desk.path)      # the read the page's feed is drawn from: a state it cannot read gives no time, never an error
        assert ctx["store"].moments(ctx["conn"], "", "~", failed)["tasks"][0]["failed_at"] is None, broken


def test_the_pages_status_reads_the_zone_again(desk, monkeypatch):
    desk.now("2026-07-01T18:00:00")
    ask = desk.task("Bread", state="planned")
    desk.task("Flour", end=day("02:00"), parent=ask)      # July 1 in Kolkata, June 30 in New York
    said = lambda: [t.get("done_at") for t in ops.status(desk.path, channel="page")["requests"][0]["tasks"]]
    assert said() == [None]
    monkeypatch.setenv("TZ", "Asia/Kolkata")      # no tzset here
    assert said() == [day("02:00")]


def test_a_real_send_back_and_the_review_given_back_after_its_repair_failed_are_told(tree):
    path, request = failed_repair(tree)      # the review asks for changes, the mode sends the work back, the repair fails
    rows = tasks(path, request)
    said = lambda key: [(c["from"], c["to"]) for c in ops.task_history(path, rows[key]["id"])["changes"]]
    asked = [(None, "planned"), ("ready", "running"), ("running", "waiting"), ("waiting", "planned"), ("planned", "waiting")]
    assert said("review") == asked and ops.task_history(path, rows["review"]["id"])["left_out"] == ["states"]
    assert said("review-repair-1")[-2:] == [("running", "failed"), (None, "cancelled")]
    ops.release(path, review_card(path)["id"])
    assert said("review") == [*asked, ("waiting", "done")]


# --- on the service ----------------------------------------------------------

@pytest.fixture
def served(desk, tmp_path):
    """The real operations behind the service's routes, and what it wrote in its log."""
    lines, project = [], {"id": ts.service.project_id(desk.path), "name": "p", "path": desk.path}
    svc = ts.service.Service(ops, [project], ts.TOKEN, ts.PORT, str(tmp_path), log=lines.append)
    return lambda method, path, body=None, **kw: ts.call(types.SimpleNamespace(svc=svc), method, "/api/v1" + path.replace("{p}", f"/projects/{project['id']}"), body, **kw), lines


@pytest.mark.parametrize("name, method, path, body", [
    ("clock", "GET", "/clock", None),
    ("taskHistory", "GET", "{p}/tasks/2/history", None)])
def test_each_answer_is_in_the_shape_the_page_expects(desk, served, name, method, path, body):
    ask = desk.task("Bread", state="planned")
    desk.run(desk.task("Prices", parent=ask, end="2026-07-01T12:30:00.000000Z"), "2026-07-01T12:10:00.000000Z", "2026-07-01T12:20:00.000000Z")
    status, _, answer = served[0](method, path, body)
    assert status == 200
    check_shape(answer, SHAPES[name]["answer"], name)
