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


def said_on(tree, task_id, key, language="en") -> bool:
    return phrases.text(key, {"language": language}) in item(tree, task_id).read_text(encoding="utf-8")


def hold_router(tree, monkeypatch) -> int:
    monkeypatch.setattr(ops_core, "ROUTE_LOCK_WAIT", 0.1)
    return ops_core._try_lock(ops_core.context(tree["path"])["cfg"], "route.lock")


def done_and_synced(tree, made) -> dict:
    set_state(tree, made["task"], "done")
    return ops.sync(tree["path"])["board"]


def nothing_made(tree, calls) -> None:
    assert ops.dispatch(tree["path"]).get("released", []) == [] and router_calls(tree) == calls


def router_calls(tree) -> int:
    return len([c for c in st.calls(tree["adapter"]) if c.startswith("core-orchestrator")])


# --- the same steps as on the platform -----------------------------------------------------------------------------------


@pytest.mark.parametrize("job", ["sync", "poll"])
@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_a_brief_released_from_the_board_waits_for_dispatch_and_is_routed_there(plan_tree, tmp_path, job, language):
    tree = add_board(plan_tree, tmp_path, language=language)
    made = delivered(tree)
    calls = router_calls(tree)
    set_state(tree, made["task"], "done")
    out = ops.sync(tree["path"])["board"] if job == "sync" else ops.poll(tree["path"])["synced"]["board"]
    assert out["refused"] == [] and "release_later" not in out and "released" not in out
    assert out["kept_for_dispatch"] == [{"task_id": made["task"], "pending_id": made["pending"]}]
    assert router_calls(tree) == calls and status_of(tree, made["pending"]) == "open"
    assert "State: waiting" in item(tree, made["task"]).read_text(encoding="utf-8")
    assert said_on(tree, made["task"], "BOARD_RELEASE_WAITS", language)
    [released] = ops.dispatch(tree["path"])["released"]
    assert (released["task_id"], released["pending_id"], released["by"]) == (made["task"], made["pending"], "board")
    after = released["after"]["reroute"]
    assert after["routed"] is True
    card = ops.pending(tree["path"], after["pending_id"])
    assert card["kind"] == "acceptance" and card["payload"]["what"] == "subtasks"
    assert [t["key"] for t in card["payload"]["tasks"]] == ["d1-market", "d1-profile"]
    assert ops.pending(tree["path"], made["pending"])["resolved_by"] == "board"
    ops.sync(tree["path"])
    assert "State: done" in item(tree, made["task"]).read_text(encoding="utf-8")
    assert not said_on(tree, made["task"], "BOARD_RELEASE_WAITS", language)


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
    done_and_synced(tree, made)
    ops.dispatch(tree["path"])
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


def test_a_busy_router_keeps_the_release_for_the_next_dispatch(tree, monkeypatch):
    made = delivered(tree)
    done_and_synced(tree, made)
    held = hold_router(tree, monkeypatch)
    try:
        assert ops.dispatch(tree["path"]).get("released", []) == []
    finally:
        ops_cancel.os.close(held)
    ops.sync(tree["path"])
    assert status_of(tree, made["pending"]) == "open" and said_on(tree, made["task"], "BOARD_RELEASE_WAITS")
    [released] = ops.dispatch(tree["path"])["released"]
    assert released["after"]["reroute"]["routed"] is True


def without_key(monkeypatch):
    """The router has no key from here on; returns what gives it back."""
    models = st.load("ops_models")
    real = models.router_route
    monkeypatch.setattr(models, "router_route", lambda ctx, keys: {**real(ctx, keys), "key_missing": True})
    return lambda: monkeypatch.setattr(models, "router_route", real)


def test_a_missing_key_releases_nothing_from_the_board_and_the_item_says_so(tree, monkeypatch):
    made = delivered(tree)
    done_and_synced(tree, made)
    calls = router_calls(tree)
    restore = without_key(monkeypatch)
    nothing_made(tree, calls)
    ops.sync(tree["path"])
    assert status_of(tree, made["pending"]) == "open" and said_on(tree, made["task"], "BOARD_NOT_RELEASED")
    restore()
    nothing_made(tree, calls)   # the person was told to answer on the platform: not made behind their back
    set_state(tree, made["task"], "done")
    ops.sync(tree["path"])
    assert len(ops.dispatch(tree["path"])["released"]) == 1


def test_a_missing_key_refuses_a_release_on_the_platform_and_leaves_the_review_open(tree, monkeypatch):
    made = delivered(tree)
    without_key(monkeypatch)
    with pytest.raises(ops.OpsError, match="no key was found for"):
        ops.release(tree["path"], made["pending"])
    assert status_of(tree, made["pending"]) == "open" and state_of(tree, made["task"]) == "waiting"


def test_a_missing_key_stops_a_mode_s_release_and_the_round_goes_on(tree, monkeypatch):
    made = delivered(tree)
    dispatcher = st.load("dispatcher")
    real = dispatcher.decide
    def decide(snapshot, *args):
        open_still = any(r["pending"]["id"] == made["pending"] for r in snapshot["reviews"])
        return {**real(snapshot, *args), "release": [made["pending"]] if open_still else []}

    monkeypatch.setattr(dispatcher, "decide", decide)
    calls = router_calls(tree)
    restore = without_key(monkeypatch)
    out = ops.dispatch(tree["path"])
    assert out["released"] == [] and router_calls(tree) == calls
    assert status_of(tree, made["pending"]) == "open" and state_of(tree, made["task"]) == "waiting"
    skipped = {"task_id": made["task"], "pending_id": made["pending"], "why": "credential"}
    assert skipped in out["held"]
    [shown] = ops.status(tree["path"])["held"]
    assert (shown["task_id"], shown["pending_id"], shown["reason"]) == (made["task"], made["pending"], "credential")
    assert shown["next"] and all(agent["held"] == 0 for agent in ops.agents(tree["path"])["agents"])
    restore()
    assert [r["pending_id"] for r in ops.dispatch(tree["path"])["released"]] == [made["pending"]]
    assert not [h for h in ops.status(tree["path"])["held"] if h.get("pending_id")]


def test_the_entry_of_a_skipped_release_goes_with_its_cause_and_equal_rounds_write_nothing(tree, monkeypatch):
    made = delivered(tree)
    dispatcher = st.load("dispatcher")
    real, releasing = dispatcher.decide, [made["pending"]]
    monkeypatch.setattr(dispatcher, "decide", lambda snapshot, *args: {**real(snapshot, *args), "release": list(releasing)})
    restore = without_key(monkeypatch)
    store = ops_core.context(tree["path"])["store"]
    write, written = store.cursor_set, []
    monkeypatch.setattr(store, "cursor_set", lambda conn, name, value: written.append(name) or write(conn, name, value))
    ops.dispatch(tree["path"])
    ops.dispatch(tree["path"])
    assert [n for n in written if n.startswith("release:refused")] == ["release:refused"]
    ops.poll(tree["path"])   # the short job releases no brief: it says nothing about them
    assert [h["pending_id"] for h in ops.status(tree["path"])["held"]] == [made["pending"]]
    releasing.clear()        # the mode no longer releases it
    restore()
    ops.dispatch(tree["path"])
    assert ops.status(tree["path"])["held"] == [] and status_of(tree, made["pending"]) == "open"


def test_an_item_written_with_no_stored_review_gets_one_and_its_first_done_releases(tree):
    made = delivered(tree, BACKLOG)
    ctx = ops_core.context(tree["path"])
    with ctx["conn"]:
        ctx["conn"].execute("DELETE FROM cursors WHERE name = ?", (f"board:shown:{made['task']}",))
    ops.sync(tree["path"])   # nothing changed: the item is not written again
    out = done_and_synced(tree, made)
    assert out["refused"] == [] and [r["pending_id"] for r in out["released"]] == [made["pending"]]


@pytest.mark.parametrize("moved", ["cancelled", "ready", "blocked"])
def test_a_kept_release_is_taken_back_by_another_state_on_the_board(tree, moved):
    made = delivered(tree)
    done_and_synced(tree, made)
    calls = router_calls(tree)
    set_state(tree, made["task"], moved)
    ops.sync(tree["path"])
    assert not said_on(tree, made["task"], "BOARD_RELEASE_WAITS")
    nothing_made(tree, calls)
    assert status_of(tree, made["pending"]) == "open" and state_of(tree, made["task"]) == "waiting"
    set_state(tree, made["task"], "done")
    ops.sync(tree["path"])
    assert len(ops.dispatch(tree["path"])["released"]) == 1


def test_an_edit_of_the_words_keeps_the_kept_release(tree):
    made = delivered(tree)
    done_and_synced(tree, made)
    path = item(tree, made["task"])
    path.write_text(path.read_text(encoding="utf-8").replace("# ", "# Invented: ", 1), encoding="utf-8")
    ops.sync(tree["path"])
    assert len(ops.dispatch(tree["path"])["released"]) == 1


def test_run_next_makes_the_kept_releases_also_with_no_task_ready(tree):
    made = delivered(tree)
    done_and_synced(tree, made)
    out = ops.run_next(tree["path"])
    assert out["ran"] is None and [r["pending_id"] for r in out["released"]] == [made["pending"]]
    assert out["released"][0]["after"]["reroute"]["routed"] is True
    assert "released" not in ops.run_next(tree["path"])


@pytest.mark.parametrize("then", ["cancelled", "answered", "newer review"])
def test_a_kept_release_is_dropped_when_its_review_is_no_longer_open(tree, then):
    made = delivered(tree)
    done_and_synced(tree, made)
    if then == "cancelled":
        ops.cancel(tree["path"], made["request"])
    else:
        ops.answer(tree["path"], made["pending"], "Say more about clinics.")
    newer = ops.run_next(tree["path"])["pending_id"] if then == "newer review" else None
    nothing_made(tree, router_calls(tree))
    if newer:
        assert status_of(tree, newer) == "open"
        ops.sync(tree["path"])
        assert not said_on(tree, made["task"], "BOARD_RELEASE_WAITS")


# --- only the review the board showed ------------------------------------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_done_is_taken_only_for_the_review_the_board_showed_and_the_item_says_it_changed(plan_tree, tmp_path, language):
    tree = add_board(plan_tree, tmp_path, language=language)
    made = delivered(tree, BACKLOG)
    set_state(tree, made["task"], "done")
    ops.answer(tree["path"], made["pending"], "Say more about clinics.")
    newer = ops.run_next(tree["path"])["pending_id"]
    out = ops.sync(tree["path"])["board"]
    assert [r["task"] for r in out["refused"]] == [made["task"]] and "released" not in out
    assert status_of(tree, newer) == "open" and state_of(tree, made["task"]) == "waiting"
    assert "State: waiting" in item(tree, made["task"]).read_text(encoding="utf-8")
    assert said_on(tree, made["task"], "BOARD_CHANGED_SINCE", language)
    again = done_and_synced(tree, made)
    assert [r["pending_id"] for r in again["released"]] == [newer]
    assert not said_on(tree, made["task"], "BOARD_CHANGED_SINCE", language)


# --- between the pull and the release -------------------------------------------------------------------------------------


def test_a_review_answered_between_the_pull_and_the_release_is_refused_and_the_newer_one_stays_open(tree, monkeypatch):
    made = delivered(tree, BACKLOG)
    set_state(tree, made["task"], "done")
    real, newer = ops_cancel.after_sync, []

    def after_sync(ctx, out, release):
        ops.answer(tree["path"], made["pending"], "Say more about clinics.")
        newer.append(ops.run_next(tree["path"])["pending_id"])
        return real(ctx, out, release)

    monkeypatch.setattr(ops_cancel, "after_sync", after_sync)
    out = ops.sync(tree["path"])["board"]
    assert [r["task"] for r in out["refused"]] == [made["task"]] and "released" not in out
    assert newer[0] != made["pending"] and status_of(tree, newer[0]) == "open"
    assert state_of(tree, made["task"]) == "waiting"
    assert not said_on(tree, made["task"], "BOARD_NOT_RELEASED")   # the refusal was of the older review


def test_a_request_cancelled_with_its_task_done_is_cancelled_and_the_router_does_not_run(tree):
    made = delivered(tree)
    calls = router_calls(tree)
    set_state(tree, made["task"], "done")
    set_state(tree, made["request"], "cancelled", old=state_of(tree, made["request"]))
    out = ops.sync(tree["path"])["board"]
    assert state_of(tree, made["request"]) == "cancelled" and state_of(tree, made["task"]) == "cancelled"
    assert "released" not in out
    nothing_made(tree, calls)


def test_the_second_release_is_made_when_the_first_is_refused(tree, monkeypatch):
    first = delivered(tree, BACKLOG)
    second = delivered(tree, WRITES)
    set_state(tree, first["task"], "done")
    set_state(tree, second["task"], "done")
    real = ops_round._release

    def release(ctx, pending_id, by, actor=None):
        if pending_id == first["pending"]:
            raise ops_core.OpsError("refused here", 1)
        return real(ctx, pending_id, by, actor)

    monkeypatch.setattr(ops_round, "_release", release)
    out = ops.sync(tree["path"])["board"]
    assert [r["task"] for r in out["refused"]] == [first["task"]]
    assert [r["task_id"] for r in out["released"]] == [second["task"]]
    assert status_of(tree, first["pending"]) == "open" and state_of(tree, second["task"]) == "done"
    assert said_on(tree, first["task"], "BOARD_NOT_RELEASED")


def test_a_stop_between_the_pull_and_the_release_leaves_the_board_waiting_and_the_review_open(tree, monkeypatch):
    made = delivered(tree, BACKLOG)
    set_state(tree, made["task"], "done")

    def stop(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(ops_round, "_release", stop)
    with pytest.raises(KeyboardInterrupt):
        ops.sync(tree["path"])
    assert "State: waiting" in item(tree, made["task"]).read_text(encoding="utf-8")
    assert status_of(tree, made["pending"]) == "open" and state_of(tree, made["task"]) == "waiting"


@pytest.mark.parametrize("state", ["done", "cancelled"])
def test_a_documents_platform_that_fails_does_not_lose_what_was_done_on_the_board(tree, monkeypatch, state):
    made = delivered(tree, BACKLOG)
    if state == "done":
        set_state(tree, made["task"], "done")
    else:
        set_state(tree, made["request"], "cancelled", old=state_of(tree, made["request"]))

    def fail(*args, **kwargs):
        raise ops_core.OpsError("the documents platform: failed", 1)

    monkeypatch.setattr(ops.documents, "enabled", lambda cfg: True)
    monkeypatch.setattr(ops, "_documents", fail)
    with pytest.raises(ops.OpsError, match="documents platform"):
        ops.sync(tree["path"])
    if state == "done":
        assert status_of(tree, made["pending"]) == "resolved"
    else:
        assert state_of(tree, made["request"]) == "cancelled"
