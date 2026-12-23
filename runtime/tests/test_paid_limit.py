"""The account's limit in a paid step (API-B7): one press is one start of the model. The lab's own loop waits for the account and starts
the run again with the whole amount; for the web search, the explanation and the director it must not: a start after a pause ends the step,
and an account already paused is refused with nothing sent. Offline: the real `lab.run_skill` with the stand-in adapter of
runtime/tests/standin_tree.py, driven from each operation.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_paid_limit.py
"""
from __future__ import annotations

import contextlib
import json
import time
from pathlib import Path

import pytest

import standin_tree as st
from media_kit import ops, ops_core, world  # noqa: F401  (the fixture)
from test_confirm_bound import BY_NAME, run_rows

lab = st.load("lab")
ops_contained = st.load("ops_contained")
ops_runs = st.load("ops_runs")
phrases = st.load("phrases")

REAL_EXECUTE = ops_contained.execute
PAID = ("WebSearch", "ScanExplain", "ExplainRender", "Direct")


def paid(name, world, monkeypatch):
    """The case of test_confirm_bound.py with the run itself put back: the model is the stand-in adapter `h`."""
    case = BY_NAME[name](world, monkeypatch)
    monkeypatch.setattr(ops_contained, "execute", REAL_EXECUTE)
    case.routing.update(model="m", adapter="h")
    case.adapter = Path(world["tree"]) / "adapters" / "h"
    case.pause = Path(world["tmp"]) / "locks" / "pause-h.json"
    looked = []

    monkeypatch.setattr(ops_runs, "_key_in_environment", lambda routing, keys: contextlib.nullcontext())

    def sleep(seconds):      # a wait that would hold the step ends the test, not the machine
        looked.append(seconds)
        assert len(looked) < 500, "the step waits for the account"
        time.sleep(0.01)
    monkeypatch.setattr(lab.load(), "PAUSE_SLEEP", sleep)
    return case


def pause_now(case):
    """The account paused by some other run, as the kit writes it."""
    path = Path(lab.load().pause_path("h"))
    assert path == case.pause
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"key": "h", "since": time.time(), "until": None, "what": "a test"}), encoding="utf-8")


def sentence(case, key):
    return phrases.text(key, ops_core.context(case.world["path"])["cfg"])


def refusal(case, hash):      # noqa: A002
    with pytest.raises(ops_core.OpsError) as caught:
        case.press(hash)
    return str(caught.value)


def free(case):
    with ops_core._route_lock(ops_core.context(case.world["path"])["cfg"]):
        return True


@pytest.mark.parametrize("name", PAID)
def test_a_limit_met_in_a_paid_run_ends_the_step_after_one_start(world, monkeypatch, name):
    case = paid(name, world, monkeypatch)
    shown = case.call()["sha256"]
    st.fail(case.adapter, "limit", 9)
    said = refusal(case, shown)
    assert len(st.calls(case.adapter)) == 1, ("one start, one amount", said)
    assert sentence(case, "VID_LIMIT_SPENT") in said, said
    assert case.pause.is_file(), "the pause stays set for everybody else"
    assert free(case) and run_rows(world) == 1


@pytest.mark.parametrize("name", PAID)
def test_an_account_already_paused_is_refused_at_once_with_nothing_sent(world, monkeypatch, name):
    case = paid(name, world, monkeypatch)
    shown = case.call()["sha256"]
    monkeypatch.setattr(lab.load(), "PROBE_SECONDS", 600)
    pause_now(case)
    began = time.monotonic()
    said = refusal(case, shown)
    assert time.monotonic() - began < 20
    assert st.calls(case.adapter) == [] and not (case.adapter / "probes.txt").exists()
    assert sentence(case, "VID_LIMIT_BEFORE") in said, said
    assert case.pause.is_file() and free(case) and not lab.LAB.STOPPING.is_set()


def test_a_paused_account_whose_trial_is_due_and_succeeds_runs_the_step(world, monkeypatch):
    """The pause ends the way it always did (one small trial call), so that a paid step does not stay refused for ever."""
    case = paid("WebSearch", world, monkeypatch)
    shown = case.call()["sha256"]
    pause_now(case)
    with pytest.raises(ops_core.OpsError):      # the stand-in writes no answer file: the run is made and its answer refused
        case.press(shown)
    assert len(st.calls(case.adapter)) == 1 and (case.adapter / "probes.txt").is_file() and not case.pause.exists()
