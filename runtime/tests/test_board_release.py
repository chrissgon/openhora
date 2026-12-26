"""A release from the task board is followed by the same steps as one from the platform (issue #1480). Offline: the tree of
test_plan_deliveries.py plus the local task board; the blocked and unread change sets come from test_changeset.py. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_board_release.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys

import pytest

import phrase_kit as pk
import standin_tree as st
from test_changeset import code, git_project
from test_changeset import tree as code_tree  # noqa: F401  (a fixture)
from test_changeset_unread import FILES, RUN, break_difference
from test_plan_deliveries import BACKLOG, CLARIFY, FLOW, WRITES, approve, reply, routed
from test_plan_deliveries import tree as plan_tree  # noqa: F401  (a fixture)

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_cancel = st.load("ops_cancel")
ops_round = st.load("ops_round")
simple_route = st.load("ops_simple_route")
phrases = st.load("phrases")

ASK = "Make the invented studio known."


def add_board(built, tmp_path, **extra):
    """The local task board on a temporary folder, in the configuration the person accepted."""
    provider = built["tree"] / "providers" / "issue-tracker"
    provider.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(st.REPO / "providers" / "issue-tracker" / "local.py", provider / "local.py")
    board = tmp_path / "board"
    board.mkdir()
    path = built["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw.update(extra, task_board={"provider": "local", "dir": str(board)})
    path.write_text(json.dumps(raw), encoding="utf-8")
    project = str(built["project"])
    ops.accept_config(project, ops.project_config.load(project)["sha256"])
    return {**built, "board": board, "path": project}


@pytest.fixture
def tree(plan_tree, tmp_path):
    return add_board(plan_tree, tmp_path)


def item(tree, task_id):
    return tree["board"] / (ops.task(tree["path"], task_id)["task"]["remote_id"] + ".md")


def set_state(tree, task_id, new, old="waiting"):
    path = item(tree, task_id)
    text = path.read_text(encoding="utf-8")
    assert f"State: {old}" in text, text
    path.write_text(text.replace(f"State: {old}", f"State: {new}", 1), encoding="utf-8")


def state_of(tree, task_id) -> str:
    return ops.task(tree["path"], task_id)["task"]["state"]


def status_of(tree, pending_id) -> str:
    return ops.pending(tree["path"], pending_id)["status"]


def delivered(tree, text=CLARIFY) -> dict:
    """One approved request whose first task ran and waits on its review, shown on the board."""
    reply(tree, text)
    reply(tree, FLOW, "reroute-reply.md")
    out = routed(tree, ASK)
    approve(tree, out["pending_id"])
    ran = ops.run_next(tree["path"])
    assert ran["status"] == "ok" and ran["pending_id"], ran
    ops.sync(tree["path"])
    return {"request": out["request"], "task": ran["ran"], "pending": ran["pending_id"]}


def router_calls(tree) -> int:
    return len([c for c in st.calls(tree["adapter"]) if c.startswith("core-orchestrator")])


# --- the same steps as on the platform -----------------------------------------------------------------------------------


def test_a_brief_released_from_the_board_is_routed_again_as_on_the_platform(tree):
    made = delivered(tree)
    set_state(tree, made["task"], "done")
    out = ops.sync(tree["path"])["board"]
    assert out["refused"] == [] and "release_later" not in out
    [released] = out["released"]
    assert released["task_id"] == made["task"] and released["pending_id"] == made["pending"]
    after = released["after"]["reroute"]
    assert after["routed"] is True
    card = ops.pending(tree["path"], after["pending_id"])
    assert card["kind"] == "acceptance" and card["payload"]["what"] == "subtasks"
    assert [t["key"] for t in card["payload"]["tasks"]] == ["d1-market", "d1-profile"]
    assert ops.pending(tree["path"], made["pending"])["resolved_by"] == "board"
    assert "State: done" in item(tree, made["task"]).read_text(encoding="utf-8") and made["task"] in out["pushed"]


def test_a_backlog_released_from_the_board_creates_its_sub_tasks(tree):
    made = delivered(tree, BACKLOG)
    set_state(tree, made["task"], "done")
    out = ops.sync(tree["path"])["board"]
    after = out["released"][0]["after"]["subtasks"]
    assert after["pending_id"] is None and len(after["created"]) == 3
    assert all(item(tree, i).is_file() for i in after["created"])


def test_the_router_runs_with_the_write_lock_free(tree, monkeypatch):
    made = delivered(tree)
    lock = tree["data"] / "locks" / "write.lock"
    probe = "import fcntl,os,sys\nfcntl.flock(os.open(sys.argv[1],os.O_RDWR|os.O_CREAT),fcntl.LOCK_EX|fcntl.LOCK_NB)\n"
    taken, real = [], simple_route.run

    def run(*args, **kwargs):
        taken.append(subprocess.run([sys.executable, "-c", probe, str(lock)], capture_output=True).returncode)
        return real(*args, **kwargs)

    monkeypatch.setattr(simple_route, "run", run)
    set_state(tree, made["task"], "done")
    ops.sync(tree["path"])
    assert taken == [0]


def test_a_sync_with_no_release_says_nothing_of_one(tree):
    delivered(tree)
    assert "released" not in ops.sync(tree["path"])["board"]


# --- a release that is refused -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "pt-BR"])
@pytest.mark.parametrize("state", ["unread", "blocked"])
def test_work_that_nobody_may_release_stays_waiting_and_the_item_says_so(code_tree, tmp_path, monkeypatch, state, language):
    tree = add_board(code_tree, tmp_path, language=language)
    path = git_project(tree, FILES)
    code(tree, RUN if state == "unread" else "echo 'KEY=AKIA" + "Q" * 16 + "' > leak.txt\n")
    ops.request(path, "Change the app.", "code-demo")
    if state == "unread":
        break_difference(monkeypatch, "timeout")
    out = ops.run_next(path)
    ops.sync(path)
    set_state(tree, out["ran"], "done")
    refused = ops.sync(path)["board"]
    assert [r["task"] for r in refused["refused"]] == [out["ran"]] and "released" not in refused
    said = phrases.text("BOARD_NOT_RELEASED", {"language": language})
    for _ in range(2):
        text = item(tree, out["ran"]).read_text(encoding="utf-8")
        assert "State: waiting" in text and said in text
        assert state_of(tree, out["ran"]) == "waiting" and status_of(tree, out["pending_id"]) == "open"
        ops.sync(path)


def test_a_busy_router_leaves_the_review_open_and_the_next_done_works(tree, monkeypatch):
    made = delivered(tree)
    monkeypatch.setattr(ops_core, "ROUTE_LOCK_WAIT", 0.1)
    held = ops_core._try_lock(ops_core.context(tree["path"])["cfg"], "route.lock")
    try:
        set_state(tree, made["task"], "done")
        out = ops.sync(tree["path"])["board"]
    finally:
        ops_cancel.os.close(held)
    assert [(r["task"], r["state"]) for r in out["refused"]] == [(made["task"], "done")] and "released" not in out
    text = item(tree, made["task"]).read_text(encoding="utf-8")
    assert "State: waiting" in text and pk.said(text.split("note: ", 1)[1].splitlines()[0], "RUN_BUSY")
    assert status_of(tree, made["pending"]) == "open"
    set_state(tree, made["task"], "done")
    again = ops.sync(tree["path"])["board"]
    assert again["refused"] == [] and again["released"][0]["after"]["reroute"]["routed"] is True


def test_a_review_answered_between_the_pull_and_the_release_is_refused_and_the_newer_one_stays_open(tree, monkeypatch):
    made = delivered(tree)
    set_state(tree, made["task"], "done")
    real, newer, calls = ops_cancel.after_sync, [], router_calls(tree)

    def after_sync(ctx, out):
        ops.answer(tree["path"], made["pending"], "Say more about clinics.")
        newer.append(ops.run_next(tree["path"])["pending_id"])
        return real(ctx, out)

    monkeypatch.setattr(ops_cancel, "after_sync", after_sync)
    out = ops.sync(tree["path"])["board"]
    assert [r["task"] for r in out["refused"]] == [made["task"]] and "released" not in out
    assert newer[0] != made["pending"] and status_of(tree, newer[0]) == "open"
    assert state_of(tree, made["task"]) == "waiting" and router_calls(tree) == calls
    text = item(tree, made["task"]).read_text(encoding="utf-8")
    assert phrases.en("BOARD_NOT_RELEASED") not in text   # the refusal was of the older review


def test_a_request_cancelled_with_its_task_done_is_cancelled_and_the_router_does_not_run(tree):
    made = delivered(tree)
    calls = router_calls(tree)
    set_state(tree, made["task"], "done")
    request = item(tree, made["request"])
    text = request.read_text(encoding="utf-8")
    state = state_of(tree, made["request"])
    request.write_text(text.replace(f"State: {state}", "State: cancelled", 1), encoding="utf-8")
    out = ops.sync(tree["path"])["board"]
    assert state_of(tree, made["request"]) == "cancelled" and state_of(tree, made["task"]) == "cancelled"
    assert router_calls(tree) == calls and "released" not in out


def test_the_second_release_is_made_when_the_first_is_refused(tree, monkeypatch):
    first = delivered(tree)
    reply(tree, WRITES)
    other = routed(tree, "Choose the invented profile.")
    approve(tree, other["pending_id"])
    second = ops.run_next(tree["path"])
    assert second["pending_id"], second
    ops.sync(tree["path"])
    monkeypatch.setattr(ops_core, "ROUTE_LOCK_WAIT", 0.1)
    held = ops_core._try_lock(ops_core.context(tree["path"])["cfg"], "route.lock")
    try:
        set_state(tree, first["task"], "done")
        set_state(tree, second["ran"], "done")
        out = ops.sync(tree["path"])["board"]
    finally:
        ops_cancel.os.close(held)
    assert [r["task"] for r in out["refused"]] == [first["task"]]
    assert [r["task_id"] for r in out["released"]] == [second["ran"]]
    assert status_of(tree, first["pending"]) == "open" and state_of(tree, second["ran"]) == "done"


def test_a_stop_between_the_pull_and_the_release_leaves_the_board_waiting_and_the_review_open(tree, monkeypatch):
    made = delivered(tree)
    set_state(tree, made["task"], "done")

    def stop(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(ops_round, "_release", stop)
    with pytest.raises(KeyboardInterrupt):
        ops.sync(tree["path"])
    assert "State: waiting" in item(tree, made["task"]).read_text(encoding="utf-8")
    assert status_of(tree, made["pending"]) == "open" and state_of(tree, made["task"]) == "waiting"
