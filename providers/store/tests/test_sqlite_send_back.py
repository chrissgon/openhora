"""The store's side of a review sent back (issue #1449): review_send_back, review_give_back, and a given-up repair that does not keep its request open.
Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest providers/store/tests/test_sqlite_send_back.py
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("send_back_store", Path(__file__).resolve().parents[1] / "sqlite.py")
store = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(store)

REPAIR = {"key": "review-repair-1", "skill": "eng-implement", "title": "Repair", "text": "repair it.", "depends_on": ["change"], "milestone": False}


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "tasks.sqlite"
    store.init_db(path)
    return store.open_db(path)


def run_to(conn, task_id, status="ok", verdict="request changes"):
    store.task_claim(conn, task_id)
    run = store.task_run_start(conn, task_id, skill="demo", model="m", adapter="h")
    if status != "ok":
        store.task_run_finish(conn, run["run_id"], status=status, task_state="failed", ending=None, failure="adapter")
        return run["run_id"], None
    pending = {"kind": "review", "title": "x", "body": "findings", "payload": {"verdict": verdict}}
    return run["run_id"], store.task_run_finish(conn, run["run_id"], status="ok", task_state="waiting", ending="done", pending=pending)["pending_id"]


def waiting_review(conn):
    plan = [{"key": "change", "skill": "demo", "title": "Change", "text": "a", "depends_on": [], "milestone": False},
            {"key": "review", "skill": "demo", "title": "Review", "text": "b", "depends_on": ["change"], "milestone": False},
            {"key": "pull-request", "skill": "demo", "title": "PR", "text": "c", "depends_on": ["review"], "milestone": True}]
    request = store.request_add(conn, title="r", text="t", flow="f", tasks=plan)
    ids = {t["key"]: t["id"] for t in request["tasks"]}
    store.pending_resolve(conn, run_to(conn, ids["change"])[1], resolution="released", by="user")
    run_id, pending_id = run_to(conn, ids["review"])
    return request["request"], ids, pending_id, run_id


def by_key(conn, request):
    return {t["key"]: t for t in store.tasks_list(conn, request) if t["key"]}


def again(conn, review_id, run_id, repair_id):
    return store.review_give_back(conn, repair_id, review_id, run_id, pending={"kind": "review", "title": "x", "body": "again", "payload": {}})


def test_a_review_is_sent_back_once_behind_one_repair(conn):
    request, ids, pending_id, _ = waiting_review(conn)
    out = store.review_send_back(conn, pending_id, repair=REPAIR, by="user")
    rows = by_key(conn, request)
    assert out["repair_state"] == "ready" and rows["review-repair-1"]["id"] == out["repair_id"]
    assert rows["review"]["state"] == "planned" and rows["review"]["depends_on"] == [ids["change"], out["repair_id"]]
    assert rows["pull-request"]["state"] == "planned"
    assert store.pending_get(conn, pending_id)["resolution"] == "sent_back"
    with pytest.raises(store.StoreError, match="only an open review"):
        store.review_send_back(conn, pending_id, repair=REPAIR, by="user")


def test_the_same_key_is_never_added_twice(conn):
    request, ids, pending_id, _ = waiting_review(conn)
    out = store.review_send_back(conn, pending_id, repair=REPAIR, by="user")
    store.pending_resolve(conn, run_to(conn, out["repair_id"])[1], resolution="released", by="user")
    second = run_to(conn, ids["review"])[1]
    with pytest.raises(store.StoreError):
        store.review_send_back(conn, second, repair=REPAIR, by="user")
    assert store.pending_get(conn, second)["status"] == "open"      # nothing was recorded


def test_an_answered_review_is_not_sent_back(conn):
    request, ids, pending_id, _ = waiting_review(conn)
    store.pending_resolve(conn, pending_id, resolution="answered", by="user", answer="look again")
    with pytest.raises(store.StoreError):
        store.review_send_back(conn, pending_id, repair=REPAIR, by="user")
    assert "review-repair-1" not in by_key(conn, request)


def test_a_failed_repair_gives_the_review_back_and_keeps_no_request_open(conn):
    request, ids, pending_id, run_id = waiting_review(conn)
    out = store.review_send_back(conn, pending_id, repair=REPAIR, by="user")
    run_to(conn, out["repair_id"], status="failed")
    done = again(conn, ids["review"], run_id, out["repair_id"])
    rows = by_key(conn, request)
    assert rows["review-repair-1"]["state"] == "cancelled" and rows["review"]["state"] == "waiting"
    assert rows["review"]["depends_on"] == [ids["change"]]
    store.pending_resolve(conn, done["pending_id"], resolution="released", by="user")
    store.pending_resolve(conn, run_to(conn, ids["pull-request"])[1], resolution="released", by="user")
    assert store.task_get(conn, request)["state"] == "done"      # the cancelled repair does not keep it open


def test_a_repair_with_a_run_that_ended_well_is_not_given_back(conn):
    request, ids, pending_id, run_id = waiting_review(conn)
    out = store.review_send_back(conn, pending_id, repair=REPAIR, by="user")
    with pytest.raises(store.StoreError):
        again(conn, ids["review"], run_id, out["repair_id"])      # not failed
    asked = run_to(conn, out["repair_id"])[1]
    store.pending_resolve(conn, asked, resolution="answered", by="user", answer="go")
    run_to(conn, out["repair_id"], status="failed")
    with pytest.raises(store.StoreError, match="ended well"):
        again(conn, ids["review"], run_id, out["repair_id"])


def test_a_task_that_only_looks_like_a_repair_keeps_its_request_open(conn):
    plan = [{"key": "review", "skill": "demo", "title": "Review", "text": "b", "depends_on": [], "milestone": False},
            {"key": "review-repair-1", "skill": "demo", "title": "Other", "text": "b", "depends_on": [], "milestone": False}]
    request = store.request_add(conn, title="r", text="t", flow="f", tasks=plan)
    ids = {t["key"]: t["id"] for t in request["tasks"]}
    store.pending_resolve(conn, run_to(conn, ids["review"])[1], resolution="released", by="user")
    store.task_claim(conn, ids["review-repair-1"])
    store.task_stop(conn, ids["review-repair-1"], by="user")
    store.task_stopped(conn, ids["review-repair-1"])
    assert store.task_get(conn, request["request"])["state"] != "done"      # no decision was sent back


def being_cancelled(conn, request) -> None:
    conn.execute("UPDATE tasks SET stop_requested_at = updated_at, stop_requested_by = 'user' WHERE id = ?", (request,))


def test_a_request_being_cancelled_is_not_sent_back(conn):
    request, ids, pending_id, _ = waiting_review(conn)
    being_cancelled(conn, request)
    with pytest.raises(store.StoreError, match="being cancelled"):
        store.review_send_back(conn, pending_id, repair=REPAIR, by="user")
    assert store.pending_get(conn, pending_id)["status"] == "open" and "review-repair-1" not in by_key(conn, request)


def test_a_request_being_cancelled_gets_no_review_back(conn):
    request, ids, pending_id, run_id = waiting_review(conn)
    out = store.review_send_back(conn, pending_id, repair=REPAIR, by="user")
    run_to(conn, out["repair_id"], status="failed")
    being_cancelled(conn, request)
    with pytest.raises(store.StoreError, match="being cancelled"):
        again(conn, ids["review"], run_id, out["repair_id"])
    assert by_key(conn, request)["review"]["state"] == "planned"
