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
    desk.now("2026-11-01T20:00:00")                       # after the clock went back: the day began at the offset it had then
    assert (ops.clock()["day_start"], ops.clock()["offset_minutes"]) == ("2026-11-01T04:00:00.000000Z", -300)
    desk.now("2026-03-08T20:00:00")                       # and after it went forward
    assert (ops.clock()["day_start"], ops.clock()["offset_minutes"]) == ("2026-03-08T05:00:00.000000Z", -240)


# --- one task ----------------------------------------------------------------

def test_the_pages_status_says_when_a_task_was_done_and_nothing_when_the_task_board_moved_its_time(desk):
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
