"""Tests of what a step started by the platform leaves in `<data_dir>/task-runs/children/` (STEP-OUT, #1408): the closed words of the result,
never `next` or `detail`, and for an error nobody expected its type and its place, never its message. The child is a real process that the real
`ops_runs.spawn` starts: a small `cli.py` in the stand-in tree points the real one at that tree and adds the kinds that stand in for a service.
No model, no container, no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_step_output.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st
import test_publish_post as posts

world = posts.world
ops, ops_core, ops_runs, ops_steps, steps = (st.load(name) for name in ("ops", "ops_core", "ops_runs", "ops_steps", "steps"))

QUOTED = "Zanzibar invoice for marta@client.example"      # what a service quotes back, and what an unexpected error quotes
SERVICE_NEXT = "look near Zanzibar"
CLI = '''\
import datetime, os, sys
sys.path.insert(0, os.path.join({repo!r}, "runtime"))
import cli, effect_publish, ops_core, ops_step_seams, ops_steps, steps

ops_core.ROOT = {tree!r}
effect_publish.now = lambda: datetime.datetime.fromisoformat({now!r})
real_services = ops_step_seams.services
ops_step_seams.services = lambda ctx: {{**real_services(ctx), "publisher": ops_step_seams.PublisherReader(ctx["cfg"], {tree!r})}}


def quotes(ctx, state):
    raise steps.StepFailure("refused", "account", "mailer", {next!r}, detail="the server said: " + {quoted!r})


steps.register(steps.Kind(name="quoting", order=("ask",), executors={{"ask": quotes}}, unattended=True))
if os.environ.get("STEP_OUT_BREAKS"):
    def broken(*args):
        try:
            raise KeyError({quoted!r})
        except KeyError:
            raise ValueError({quoted!r} + "\\n" + {quoted!r})
    ops_steps._start = broken
sys.exit(cli.main())
'''


@pytest.fixture
def started(world, monkeypatch):
    """`started(task)`: a round of the dispatcher that starts the task's step with the real spawn, and waits for it. Returns (exit code, the
    .out, the .err)."""
    now = (posts.SLOT_AT - posts.datetime.timedelta(days=30)).isoformat()
    (Path(ops_core.ROOT) / "runtime" / "cli.py").write_text(
        CLI.format(repo=str(st.REPO), tree=str(ops_core.ROOT), now=now, quoted=QUOTED, next=SERVICE_NEXT), encoding="utf-8")
    monkeypatch.setattr(ops_runs, "SPAWNED", [])
    cfg = ops_core.context(world["path"])["cfg"]
    children = []

    def spawn(*args):
        children.append(world["real_spawn"](*args))
        return children[-1]
    monkeypatch.setattr(ops_runs, "spawn", spawn)

    def start(task, still=True):
        try:
            try:
                out = ops.dispatch(world["path"])
                assert [s["task_id"] for s in out["started"]] == [task]
            except ops_core.OpsError:      # the round itself stops when the configuration moved under it
                assert not still
            code = children[0].wait(timeout=120)
        finally:
            for proc in children:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        folder = Path(cfg["data_dir"]) / "task-runs" / "children"
        (out,), (err,) = folder.glob("*.out"), folder.glob("*.err")
        return code, out.read_text(encoding="utf-8"), err.read_text(encoding="utf-8")
    return start


@pytest.fixture
def quoting(monkeypatch):
    """The stand-in kind in this process: the dispatcher starts only a kind it knows as unattended."""
    def quotes(ctx, state):
        raise steps.StepFailure("refused", "account", "mailer", SERVICE_NEXT, detail=QUOTED)
    monkeypatch.setitem(steps.REGISTRY, "quoting", steps.Kind(name="quoting", order=("ask",), executors={"ask": quotes}, unattended=True))


def add(world, kind, args):
    ctx = ops_core.context(world["path"])
    return ctx["store"].step_task_add(ctx["conn"], key="one", title="One", text="One.", step=kind, args=args)["task"]


def row(world, task):
    ctx = ops_core.context(world["path"])
    return ctx["store"].task_get(ctx["conn"], task)


def test_a_refused_post_leaves_its_code_in_the_file_and_its_words_only_in_the_task(world, started):
    (Path(world["path"]) / posts.CONTENT).write_text(posts.content_file(text="Zanzi\u200bbar opens on Monday"), encoding="utf-8")
    task = add(world, "week-post", posts.ARGS)
    code, out, err = started(task)
    result = json.loads(out)
    assert code == 0 and err == "" and (result["ran"], result["ok"], result["failed"], result["code"], result["task_state"]) == (
        task, False, "prepare", "content_refused", "failed")
    assert "next" not in result and "detail" not in result
    assert not [word for word in ("Zanzi", "opens", "Monday") if word in out]
    assert "Zanzi" in row(world, task)["note"] and "Zanzi" in row(world, task)["step_state"]["failure"]["next"]      # the person loses nothing


def test_a_service_that_quotes_content_leaves_none_of_it_in_the_folder(world, started, quoting):
    task = add(world, "quoting", {})
    code, out, err = started(task)
    result = json.loads(out)
    assert code == 0 and err == "" and (result["failed"], result["code"], result["field"]) == ("ask", "refused", "account")
    assert "Zanzibar" not in out and "marta" not in out
    assert row(world, task)["note"].endswith(SERVICE_NEXT) and "marta" not in json.dumps(row(world, task), default=str)


def test_an_error_nobody_expected_leaves_its_type_and_its_place_never_its_message(world, started, quoting, monkeypatch):
    monkeypatch.setenv("STEP_OUT_BREAKS", "1")
    task = add(world, "quoting", {})
    code, out, err = started(task)
    assert code == 1 and out == "" and row(world, task)["state"] == "ready"      # as a crash before the claim: ops_runs.reap records it
    assert "ValueError" in err and "ops_steps.py:" in err and "cli.py:" in err
    assert "Zanzibar" not in err and "marta" not in err


def test_a_configuration_that_changed_before_the_step_began_is_refused_without_its_values(world, started, quoting, monkeypatch):
    task, spawn = add(world, "quoting", {}), ops_runs.spawn
    config = Path(world["path"]) / "docs" / "workbench" / "runtime.json"

    def changed(*args):      # after the round's own check, before the child reads it
        config.write_text(json.dumps({**json.loads(config.read_text(encoding="utf-8")), "accounts": {"google": {"address": "marta@client.example"}}}), encoding="utf-8")
        return spawn(*args)
    monkeypatch.setattr(ops_runs, "spawn", changed)
    code, out, err = started(task, still=False)
    assert code == 3 and out == "" and err.strip() == "error: " + ops_steps.NOT_CONFIGURED
    with pytest.raises(ops_core.OpsError, match="marta@client.example"):      # the person's own start says it whole
        ops_steps.run_step(world["path"], task)


def test_an_error_of_the_system_keeps_its_closed_word(world, monkeypatch):
    def full(*args):
        raise OSError(28, "No space left on device", "/data/Zanzibar")
    monkeypatch.setattr(ops_steps, "_start", full)
    with pytest.raises(ops_core.OpsError) as refused:
        ops_steps.run_step(world["path"], add(world, "week-post", posts.ARGS), unattended=True)
    assert "(OSError ENOSPC) at " in str(refused.value) and "Zanzibar" not in str(refused.value)


def test_the_persons_own_start_still_gets_the_whole_answer(world, quoting, monkeypatch):
    task = add(world, "quoting", {})
    out = ops_steps.run_step(world["path"], task)
    assert out["next"] == SERVICE_NEXT and out["detail"] == QUOTED

    def broken(*args):
        raise ValueError(QUOTED)
    monkeypatch.setattr(ops_steps, "_start", broken)
    with pytest.raises(ValueError, match="Zanzibar"):
        ops_steps.run_step(world["path"], task)
