"""Tests of how evals/execution.py starts a run of a model evals/eval-gate.json does not list (package ANY-MODEL-1): the key proxy is started
from the one entry the task runtime hands over, and the commands given to docker differ from those of a listed model of the same route in the
name of the model and in nothing else. A box without "other", as every one of the lab, is started as before. Offline, docker is a stand-in.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_execution_other_model.py
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evals"))
spec = importlib.util.spec_from_file_location("execution_other_model", ROOT / "evals" / "execution.py")
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)

MODELS = json.loads((ROOT / "evals" / "eval-gate.json").read_text(encoding="utf-8"))["models"]
LISTED = next(name for name, entry in MODELS.items() if entry["route"] == "anthropic")
OTHER, HELD = "a-model-of-my-own-1", "a-held-value"
RUNNER = str(ROOT / "adapters" / MODELS[LISTED]["adapter"] / "run-prompt.sh")


@pytest.fixture
def started(tmp_path, monkeypatch):
    """start(model, **box): (the result, the commands given to docker and the run's own), with a fixed run id."""
    executor = ex.load_executor()
    (tmp_path / "meter").mkdir()
    (tmp_path / "root").mkdir()
    monkeypatch.setattr(ex, "EXECUTOR", "container")
    monkeypatch.setattr(executor, "image_platform", lambda: "linux/amd64")
    monkeypatch.setattr(executor, "new_run_id", lambda: "0123456789abcdef")
    monkeypatch.setattr(executor, "meter_folder", lambda base: str(tmp_path / "meter"))
    monkeypatch.setattr(ex, "wait_idle", lambda *a: None)
    monkeypatch.setattr(ex.shutil, "rmtree", lambda *a, **k: None)

    def start(model, **box):
        seen = []

        def docker(*args, **_kwargs):
            seen.append([str(a) for a in args])
            return subprocess.CompletedProcess(args, 0, "", "keyproxy: listening")
        monkeypatch.setattr(executor, "docker", docker)
        monkeypatch.setattr(ex, "_run_group", lambda cmd, *a: (seen.append(cmd), subprocess.CompletedProcess(cmd, 0, "", ""))[1])
        names = MODELS[LISTED]["pass_env"]
        done = ex.run_group(["bash", RUNNER, "--model", model], 5, env={name: HELD for name in names},
                            box={"root": str(tmp_path / "root"), "runner": RUNNER, "pass": names, "network": "proxy", "model": model, **box})
        return done, seen
    return start


def handed(tmp_path, **changes):
    path = tmp_path / "entry.json"
    own = [OTHER] + [m for m in MODELS[LISTED]["upstream_models"] if m != LISTED]
    path.write_text(json.dumps({"models": {OTHER: {**MODELS[LISTED], "aliases": [], "upstream_models": own, **changes}}}), encoding="utf-8")
    return {"gate": str(path), "route_model": LISTED}


def test_only_the_name_of_the_model_differs_from_a_run_of_a_listed_one(tmp_path, started):
    done, listed = started(LISTED)
    assert done.returncode == 0
    done, own = started(OTHER, other=handed(tmp_path))
    assert done.returncode == 0 and own == [[word.replace(LISTED, OTHER) for word in command] for command in listed]
    assert HELD not in json.dumps(own), "the key stays with the key proxy"
    [proxy] = [c for c in own if f"--model={OTHER}" in c]
    assert [w for w in proxy if w.startswith("--upstream-model=")] == [f"--upstream-model={m}" for m in [OTHER, *MODELS[LISTED]["upstream_models"][1:]]]


def test_a_model_with_no_entry_starts_nothing(started):
    done, seen = started(OTHER)
    assert done.returncode == 1 and "has no object entry with a route" in done.stderr and not [c for c in seen if "run" in c[:2]]


def test_the_entry_of_another_model_or_a_route_that_does_not_exist_starts_nothing(tmp_path, started):
    for other, model in ((handed(tmp_path), "a-third-model-1"), (handed(tmp_path, route="https://elsewhere.example"), OTHER)):
        done, seen = started(model, other=other)
        assert done.returncode == 1 and not [c for c in seen if "run" in c[:2]]


def test_the_trial_call_of_a_paused_account_hands_the_entry_over_too(tmp_path, monkeypatch):
    seen, other = [], handed(tmp_path)
    monkeypatch.setattr(ex, "run_prompt", lambda *a, **k: (seen.append(k["box"]), True)[1])
    assert ex.probe_call(RUNNER, OTHER, [], other=other) and ex.probe_call(RUNNER, LISTED, [])
    assert seen[0]["other"] == other and "other" not in seen[1]


def test_what_is_left_in_tokens_takes_the_place_of_the_entrys_budget(tmp_path, started):
    _done, seen = started(OTHER, other={**handed(tmp_path), "tokens": 123_456})
    assert [w for c in seen for w in c if w.startswith("--budget-tokens=")] == ["--budget-tokens=123456"]
