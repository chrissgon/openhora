"""The three stop paths of runtime/lab.py keep a stopped run's count (the rule is evals/execution.py's; its orders of
threads are in evals/tests/test_run_stop_meter.py): a signal inside session(), the end of session() and stop_runs().
Docker is the stand-in of evals/tests/stop_standin.py, in a child process of each test. No model, no container."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals" / "tests"))
sys.path.insert(0, str(ROOT / "runtime"))
import costs  # noqa: E402
import lab  # noqa: E402
import ops  # noqa: E402,F401
import ops_runs  # noqa: E402
import ops_simple_route  # noqa: E402
import stop_standin as s  # noqa: E402

CHILD = """
import os, sys, threading, time
sys.path.insert(0, sys.argv[3]); sys.path.insert(0, sys.argv[4])
import stop_standin as s, lab
tmp, path = sys.argv[1], sys.argv[2]
kit = lab.load()
docker = s.install(kit, tmp)
stopped = threading.Event()
def run():
    try:
        s.start(kit, root)
    except OSError:
        pass
def wait_ready():
    end = time.monotonic() + s.WAIT
    while not s.ready(tmp, root).exists():
        assert time.monotonic() < end
        time.sleep(0.01)
with lab.session():
    root = kit.new_run_root(os.path.join(tmp, "dest"))
    print(root, flush=True)
    if path == "signal":  # the handler runs on top of the run's own thread, the main one
        run()
    else:  # the run is on another thread, which the stop goes ahead of
        worker = threading.Thread(target=run, daemon=True)
        docker.hooks["remove"] = lambda name: threading.current_thread() is worker and stopped.wait(s.WAIT)
        worker.start()
        wait_ready()
        if path == "stop_runs":
            lab.stop_runs()
            os._exit(0)  # the process ends with the run's thread still waiting
    # "session_end": leaving session() is the stop
os._exit(0)
"""


def wait_for(path):
    end = time.monotonic() + s.WAIT
    while not Path(path).exists():
        assert time.monotonic() < end, f"{path} never appeared"
        time.sleep(0.01)


@pytest.mark.parametrize("path, code", [("signal", 128 + signal.SIGTERM), ("session_end", 0), ("stop_runs", 0)])
def test_a_stop_path_of_the_lab_keeps_the_count(tmp_path, path, code):
    child = subprocess.Popen([sys.executable, "-c", CHILD, str(tmp_path), path, str(ROOT / "evals" / "tests"),
                              str(ROOT / "runtime")], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        root = child.stdout.readline().strip()
        assert root, child.stderr.read()
        wait_for(s.ready(tmp_path, root))
        if path == "signal":
            child.send_signal(signal.SIGTERM)
        _, err = child.communicate(timeout=s.WAIT)
    finally:
        if child.poll() is None:
            child.kill()
    assert child.returncode == code, err
    meter = tmp_path / "dest" / "outputs" / "meter.json"
    assert meter.is_file() and json.loads(meter.read_text()) == s.AT_STOP
    assert not os.path.exists(root)


@pytest.mark.parametrize("written, tokens, unknown", [
    ('{"lost": true}', None, 1),
    ("", None, 1),
    ('{"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "unknown_responses": 0, "proxy": "not_started"}', 0, 0),
], ids=["lost", "a write that failed", "not started"])
def test_each_reader_of_a_meter_tells_a_lost_count_from_nothing_spent(tmp_path, written, tokens, unknown):
    """The readers of meter.json: costs.metered_usage (and by it costs.usage_of and the costs view), lab.reported_usage
    (the tokens a task's row records), and the eval runner's meter_of."""
    out = tmp_path / "outputs"
    out.mkdir()
    (out / "meter.json").write_text(written)
    (out / "timing.json").write_text('{"total_tokens": 0, "cost_usd": null}')
    assert costs.metered_usage(str(tmp_path))["unknown_responses"] == unknown
    assert lab.reported_usage(str(tmp_path))["total_tokens"] == tokens
    meter = s.executor_module().read_meter(str(out / "meter.json"))
    assert (meter is None) == (tokens is None)


LOST = '{"lost": true}'
COUNT = json.dumps({"input": 100, "output": 10, "cache_read": 0, "cache_write": 0, "unknown_responses": 0})
RUN_SAYS = '{"total_tokens": 7, "cost_usd": 0.5}'


def folder(root, name, meter=None, timing=RUN_SAYS):
    out = root / name / "outputs" if name else root / "outputs"
    out.mkdir(parents=True)
    (out / "timing.json").write_text(timing)
    if meter is not None:
        (out / "meter.json").write_text(meter)


def test_a_lost_count_has_no_recomputed_cost(tmp_path):
    """What the costs page's dollarsOf receives: no number, so it says unknown and never $0.00."""
    folder(tmp_path, None, LOST)
    row = {"started_at": "2026-01-01T12:00:00+00:00", "model": "m", "adapter": "a", "agent": None, "cost_usd": None,
           "tokens": None, "run_dir": str(tmp_path)}
    table = {"models": {"m": {f"{kind}_usd_per_mtok": 1.0 for kind in costs.KINDS}}}
    priced = dict(table["models"]["m"])
    original, costs.price_table.price_of = costs.price_table.price_of, lambda *a: priced
    summary_of, costs.price_table.summary = costs.price_table.summary, lambda *a: None
    try:
        got = costs.summary([row], table)[0]
    finally:
        costs.price_table.price_of, costs.price_table.summary = original, summary_of
    assert got["recomputed_usd"] is None and got["unknown_runs"] == 1 and got["lower_bound_runs"] == 1


def test_a_stop_between_two_attempts_keeps_what_the_earlier_one_spent(tmp_path):
    folder(tmp_path, "paused-1", COUNT)
    folder(tmp_path, "failed-1")  # no key proxy count of its own: nothing is added for it
    assert costs.metered_usage(str(tmp_path)) == {"input": 100, "output": 10, "cache_read": 0, "cache_write": 0,
                                                  "unknown_responses": 1}
    assert lab.reported_usage(str(tmp_path))["total_tokens"] == 110


def test_a_run_with_no_meter_anywhere_has_no_count(tmp_path):
    folder(tmp_path, None)
    folder(tmp_path, "failed-1")
    assert costs.metered_usage(str(tmp_path)) is None


def test_no_caller_takes_the_runs_own_figures_for_a_lost_count(tmp_path):
    """Every caller records `every.get("tokens", <the run's own>)`: the key must be there, holding nothing."""
    folder(tmp_path, None, LOST)
    every = ops_runs._reported_usage(lab.reported_usage(str(tmp_path)), {"billing": "metered"})
    assert every.get("tokens", 7) is None and every.get("cost_usd", 0.5) is None


@pytest.mark.parametrize("status", ["ok", "failed"])
@pytest.mark.parametrize("lost", [0, 1], ids=["the first call", "the second call"])
def test_a_router_call_with_a_lost_count_leaves_the_run_unknown(tmp_path, monkeypatch, lost, status):
    """The simple router's two calls at once: the other call's count alone would be smaller than what was spent."""
    dest = str(tmp_path / "run")

    def run_skill(skill, prompt, files, folder, **kw):
        side = int(os.path.basename(folder) == ops_simple_route.SECOND)
        folder_of = Path(folder) / "outputs"
        folder_of.mkdir(parents=True)
        (folder_of / "timing.json").write_text(RUN_SAYS)
        (folder_of / "meter.json").write_text(LOST if side == lost else COUNT)
        failed = status == "failed" and side == 1
        return {"status": "failed" if failed else "ok", "failure": {"kind": "adapter"} if failed else None,
                "response": "", "counts": {}, "timing": {}, "image_digest": None}

    monkeypatch.setattr(lab, "run_skill", run_skill)
    monkeypatch.setattr(lab, "set_aside_refused", lambda folder: pytest.fail("no retry is expected"))
    monkeypatch.setattr(ops_simple_route.ops_sources, "catalog_block", lambda ctx: "")
    monkeypatch.setattr(ops_simple_route.ops_sources, "known_ids", lambda ctx: [])
    monkeypatch.setattr(ops_simple_route.ops_language, "project_of", lambda cfg: None)
    monkeypatch.setattr(ops_simple_route.ops_cancel, "stop_requested", lambda ctx, task: status == "ok")   # no retry
    got = ops_simple_route.run({"cfg": {"project": str(tmp_path)}}, {"id": 1}, "x", [], dest, answered=[], instructions="",
                               model="m", budget=None)
    assert got["status"] == status and got["reported"] == {"cost_usd": None, "total_tokens": None, "unknown": True}

