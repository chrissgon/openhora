"""Offline tests for providers/store/sqlite.py `_refresh` and `pending_resolve`: a planned request ends when nothing of it can
move. All its tasks cancelled, at least one by a rejected `effect`: `cancelled` (finding 1 of the phone test of 2026-11-02:
every rejected or replaced card left its request `planned` for ever). One thing turned down and the rest done: `done`, with
what depended on the rejected task cancelled (OPEN-2, decided on 2026-12-29). Every name and text below is invented.

Run: uv run --with pytest==9.1.1 pytest providers/store/tests/test_sqlite_reject_ends_request.py

The functions are called in process, the way runtime/ops.py calls them; each test has its own database.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "sqlite.py"
spec = importlib.util.spec_from_file_location("store_sqlite_reject_ends_request", SCRIPT)
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)

HASH = "a" * 64
NOTE = "replaced by a revised card"
ONE = [{"key": "send", "skill": "ops-pull-request", "title": "Send", "text": "open it.", "depends_on": []}]
TWO = [{"key": "write", "skill": "eng-implement", "title": "Write", "text": "make the change.", "depends_on": []},
       {"key": "send", "skill": "ops-pull-request", "title": "Send", "text": "open it.", "depends_on": []}]


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "state" / "tasks.sqlite"
    store.init_db(path)
    return store.open_db(path)


def claim(conn, task_id):
    task = store.task_claim(conn, task_id)["task"]
    run = store.task_run_start(conn, task["id"], skill=task["skill"], model="m", adapter="h")["run_id"]
    return task, run


def tasks_of(conn, request_id):
    return [t["id"] for t in conn.execute("SELECT id FROM tasks WHERE parent_id = ? ORDER BY id", (request_id,))]


def state(conn, task_id):
    return conn.execute("SELECT state FROM tasks WHERE id = ?", (task_id,)).fetchone()["state"]


def effect_for(conn, title="Carry the providers", plan=ONE, which=-1):
    """A request, planned from `plan`, whose task `which` ran to a gate and waits on one open effect."""
    request = store.request_add(conn, title=title, text="The installer of Lumen Desk.", flow="code-change",
                                tasks=plan)["request"]
    ids = tasks_of(conn, request)
    task, run = claim(conn, ids[which])
    out = store.task_run_finish(conn, run, status="ok", ending="gate", task_state="waiting",
                                pending={"kind": "effect", "title": "Pull request", "body": "Repository, base, head.",
                                         "payload_sha256": HASH})
    return {"request": request, "tasks": ids, "task": task["id"], "pending": out["pending_id"]}


def test_a_rejected_effect_ends_a_one_step_request_cancelled(conn):
    case = effect_for(conn)
    out = store.pending_resolve(conn, case["pending"], resolution="rejected", by="user")
    assert out["task_state"] == "cancelled" and out["completed"] == [], "cancelled is not done"
    assert state(conn, case["task"]) == "cancelled" and state(conn, case["request"]) == "cancelled"


def test_the_same_with_the_note_of_a_revised_card(conn):
    case = effect_for(conn)
    store.pending_resolve(conn, case["pending"], resolution="rejected", by="user", answer=NOTE)
    assert state(conn, case["task"]) == "cancelled" and state(conn, case["request"]) == "cancelled"
    row = store.pending_get(conn, case["pending"])
    assert row["status"] == "resolved" and row["resolution"] == "rejected" and row["answer"] == NOTE


def item(key, *needs):
    return {"key": key, "skill": "eng-implement", "title": key.title(), "text": "do it.", "depends_on": list(needs)}


def planned(conn, *plan, **more):
    """A request planned from `plan`, with the ids of its tasks by their keys."""
    request = store.request_add(conn, title="Several steps", text="The installer of Lumen Desk.", flow="code-change",
                                tasks=list(plan), **more)["request"]
    return request, dict(zip([p["key"] for p in plan], tasks_of(conn, request)))


def gate(conn, task_id):
    """Run a task to its gate: the open effect it waits on."""
    task, run = claim(conn, task_id)
    return store.task_run_finish(conn, run, status="ok", ending="gate", task_state="waiting",
                                 pending={"kind": "effect", "title": "Send", "body": "Repository.",
                                          "payload_sha256": HASH})["pending_id"]


def review(conn, task_id):
    task, run = claim(conn, task_id)
    return store.task_run_finish(conn, run, status="ok", ending="done", task_state="waiting",
                                 pending={"kind": "review", "title": "Review", "body": "Changed two files."})["pending_id"]


def finish(conn, task_id):
    return store.pending_resolve(conn, review(conn, task_id), resolution="released", by="user")


def turn_down(conn, task_id):
    return store.pending_resolve(conn, gate(conn, task_id), resolution="rejected", by="user")


def test_a_request_with_a_done_task_and_a_rejected_effect_is_done(conn):
    # OPEN-2 of 2026-11-02 pinned `planned` here; changed on purpose (decision of 2026-12-29, request-ends)
    request, ids = planned(conn, item("write"), item("send"))
    finish(conn, ids["write"])
    resolved = turn_down(conn, ids["send"])
    assert resolved["completed"] == [request]
    assert state(conn, ids["write"]) == "done" and state(conn, ids["send"]) == "cancelled"
    assert state(conn, request) == "done"


def test_the_tasks_behind_a_rejected_effect_are_cancelled_and_the_request_is_done(conn):
    request, ids = planned(conn, item("write"), item("send"), item("tell", "send"), item("file", "tell"))
    finish(conn, ids["write"])
    resolved = turn_down(conn, ids["send"])
    assert [state(conn, ids[k]) for k in ("send", "tell", "file")] == ["cancelled"] * 3
    assert state(conn, request) == "done" and resolved["completed"] == [request] and resolved["ready"] == []


def test_nothing_done_one_rejected_and_one_after_it_is_cancelled(conn):
    request, ids = planned(conn, item("send"), item("tell", "send"))
    resolved = turn_down(conn, ids["send"])
    assert state(conn, ids["tell"]) == "cancelled" and state(conn, request) == "cancelled"
    assert resolved["completed"] == []


def test_a_request_told_to_run_after_this_one_starts(conn):
    request, ids = planned(conn, item("write"), item("send"))
    later, later_ids = planned(conn, item("next"))
    store.request_after_set(conn, later, request)
    store.waits_sync(conn, [{"task_id": later_ids["next"], "awaited_id": request, "kind": "after",
                             "reason": "the person said so"}], [later_ids["next"]])
    assert state(conn, later_ids["next"]) == "planned"
    finish(conn, ids["write"])
    resolved = turn_down(conn, ids["send"])
    assert state(conn, later_ids["next"]) == "ready" and later_ids["next"] in resolved["ready"]


def fail(conn, task_id):
    task, run = claim(conn, task_id)
    store.task_run_finish(conn, run, status="failed", failure="adapter", task_state="failed")


def stopped(conn, task_id):
    claim(conn, task_id)
    store.task_stop(conn, task_id, by="user")
    store.task_stopped(conn, task_id)


@pytest.mark.parametrize("leave, state_left", [(fail, "failed"), (stopped, "blocked"), (gate, "waiting"), (None, "ready")])
def test_a_request_that_still_owes_a_task_stays_open(conn, leave, state_left):
    request, ids = planned(conn, item("write"), item("send"), item("owed"))
    finish(conn, ids["write"])
    if leave:
        leave(conn, ids["owed"])
    turn_down(conn, ids["send"])
    assert state(conn, ids["owed"]) == state_left and state(conn, request) == "planned"


def test_a_task_after_a_failed_one_is_not_cancelled(conn):
    request, ids = planned(conn, item("write"), item("send"), item("later", "write"))
    fail(conn, ids["write"])
    turn_down(conn, ids["send"])
    assert state(conn, ids["later"]) == "planned" and state(conn, request) == "planned"


def test_a_request_being_cancelled_is_left_to_the_cancel(conn):
    request, ids = planned(conn, item("write"), item("send"), item("tell", "send"))
    finish(conn, ids["write"])
    pending = gate(conn, ids["send"])
    # the shape between the two halves of a cancel: the stop request is on the row, the cancel ends the rest
    conn.execute("UPDATE tasks SET stop_requested_at = updated_at, stop_requested_by = 'user' WHERE id = ?", (request,))
    store.pending_resolve(conn, pending, resolution="rejected", by="user")
    assert state(conn, ids["tell"]) == "planned" and state(conn, request) == "planned"


def test_a_request_being_cancelled_with_nothing_behind_is_not_done(conn):
    request, ids = planned(conn, item("write"), item("send"))
    finish(conn, ids["write"])
    pending = gate(conn, ids["send"])
    conn.execute("UPDATE tasks SET stop_requested_at = updated_at, stop_requested_by = 'user' WHERE id = ?", (request,))
    out = store.pending_resolve(conn, pending, resolution="rejected", by="user")
    assert state(conn, request) == "planned" and out["completed"] == []


@pytest.mark.parametrize("beside_a_rejected_effect", [False, True])
def test_a_step_with_nothing_to_do_still_cancels_the_request_with_its_code(conn, beside_a_rejected_effect):
    first = store.step_task_add(conn, key="write", title="Write", text="Write.", step="ingest")
    request = first["request"]
    claim_step = store.task_claim(conn, first["task"])
    assert claim_step["task"] is not None
    store.step_task_move(conn, first["task"], state="done")
    empty = store.step_task_add(conn, key="empty", title="Empty", text="Empty.", step="ingest", request_id=request)
    other = store.step_task_add(conn, key="send", title="Send", text="Send.", step="ingest", request_id=request) \
        if beside_a_rejected_effect else None
    store.task_claim(conn, empty["task"])
    if other:
        store.task_claim(conn, other["task"])
        waiting = store.step_task_move(conn, other["task"], state="waiting",
                                       pending={"kind": "effect", "title": "Send", "body": "x", "payload_sha256": HASH})
    store.step_task_nothing(conn, empty["task"], code="no_topics", note="nothing to do.", note_after="nothing before it.")
    if other:
        store.pending_resolve(conn, waiting["pending_id"], resolution="rejected", by="user")
    row = store.task_get(conn, request)
    assert (row["state"], row["nothing_code"]) == ("cancelled", "no_topics")


def test_nothing_done_one_rejected_and_one_with_nothing_to_do_takes_the_code(conn):
    empty = store.step_task_add(conn, key="empty", title="Empty", text="Empty.", step="ingest")
    request = empty["request"]
    other = store.step_task_add(conn, key="send", title="Send", text="Send.", step="ingest", request_id=request)
    store.task_claim(conn, empty["task"])
    store.task_claim(conn, other["task"])
    waiting = store.step_task_move(conn, other["task"], state="waiting",
                                   pending={"kind": "effect", "title": "Send", "body": "x", "payload_sha256": HASH})
    store.step_task_nothing(conn, empty["task"], code="no_topics", note="nothing to do.", note_after="nothing before it.")
    store.pending_resolve(conn, waiting["pending_id"], resolution="rejected", by="user")
    row = store.task_get(conn, request)
    assert (row["state"], row["nothing_code"]) == ("cancelled", "no_topics")


def test_a_request_left_open_before_ends_at_the_next_resolution_of_another(conn):
    request, ids = planned(conn, item("write"), item("send"), item("tell", "send"))
    finish(conn, ids["write"])
    pending = gate(conn, ids["send"])
    other = effect_for(conn, title="Another request")   # made first: making a request refreshes the store too
    conn.execute("UPDATE pending_decisions SET status = 'resolved', resolution = 'rejected' WHERE id = ?", (pending,))
    conn.execute("UPDATE tasks SET state = 'cancelled' WHERE id = ?", (ids["send"],))
    assert state(conn, request) == "planned" and state(conn, ids["tell"]) == "planned"
    out = store.pending_resolve(conn, other["pending"], resolution="answered", by="user", answer="Name the flag.")
    assert state(conn, ids["tell"]) == "cancelled" and state(conn, request) == "done" and out["completed"] == [request]


def test_a_request_whose_only_task_was_stopped_stays_planned(conn):
    request = store.request_add(conn, title="Stopped", text="One step.", flow="code-change", tasks=ONE)["request"]
    (only,) = tasks_of(conn, request)
    task, run = claim(conn, only)
    store.task_stop(conn, only, by="user")
    store.task_stopped(conn, only)
    assert state(conn, only) == "blocked"
    # the shape the spec names: the task settled `cancelled` (a request-wide stop does it) with no rejected effect anywhere
    conn.execute("UPDATE tasks SET state = 'cancelled' WHERE id = ?", (only,))
    other = effect_for(conn, title="Another request")
    store.pending_resolve(conn, other["pending"], resolution="rejected", by="user")
    assert state(conn, request) == "planned", "no rejected effect: the stop alone ends nothing"
    assert state(conn, other["request"]) == "cancelled"


def leak(conn, title):
    """The shape the live store holds: a planned request whose one task is cancelled, its effect resolved rejected,
    written by direct SQL (what the old code left behind)."""
    case = effect_for(conn, title=title)
    conn.execute("UPDATE pending_decisions SET status = 'resolved', resolution = 'rejected', answer = ? WHERE id = ?",
                 (NOTE, case["pending"]))
    conn.execute("UPDATE tasks SET state = 'cancelled' WHERE id = ?", (case["task"],))
    assert state(conn, case["request"]) == "planned"
    return case


def test_a_leaked_request_is_healed_by_the_next_resolution_of_another_request(conn):
    old = leak(conn, "Leaked one")
    fresh = effect_for(conn, title="Fresh")
    store.pending_resolve(conn, fresh["pending"], resolution="answered", by="user", answer="Name the flag.")
    assert state(conn, old["request"]) == "cancelled", "the heal"
    assert state(conn, fresh["request"]) == "planned", "a request that is not over is not touched"


def test_a_leaked_request_is_healed_by_the_cancel_of_another_request(conn):
    old = leak(conn, "Leaked two")
    fresh = effect_for(conn, title="Fresh")
    store.request_cancel(conn, fresh["request"], by="user")
    assert state(conn, old["request"]) == "cancelled" and state(conn, fresh["request"]) == "cancelled"
