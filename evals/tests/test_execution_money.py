"""Tests of how evals/execution.py hands a run's limit in dollars to its key proxy (issue 1590): only a box that carries "money" does, so a
test of the lab starts its key proxy as before. Offline, with a stand-in executor.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_execution_money.py
"""
from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "execution.py"
sys.path.insert(0, str(SCRIPT.parent))
spec = importlib.util.spec_from_file_location("execution_money", SCRIPT)
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)


@pytest.mark.parametrize("money, given", [
    (None, {}),
    ({"usd": 0.6, "prices": {"m": {}}, "tokens": 100}, {"budget": 100, "money": {"usd": 0.6, "prices": {"m": {}}}})])
def test_only_a_box_with_money_changes_what_the_key_proxy_is_given(tmp_path, monkeypatch, money, given):
    seen = []

    class Stop(Exception):
        pass

    def hold(run_id, model, env, network, **options):
        seen.append({k: v for k, v in options.items() if k != "meter_dir"})
        raise Stop
    monkeypatch.setattr(ex, "EXECUTOR", "container")
    monkeypatch.setattr(ex, "load_executor", lambda: types.SimpleNamespace(
        ExecutorError=Stop, held_route=lambda *a: "r", new_run_id=lambda: "0123456789abcdef", meter_folder=lambda base: str(tmp_path),
        hold=hold, release=lambda *a, **k: None))
    box = {"root": str(tmp_path), "pass": ["K"], "network": "proxy", "model": "m", **({"money": money} if money else {})}
    assert ex.run_group(["true"], 5, box=box).returncode == 1 and seen == [given]


@pytest.mark.parametrize("meter, said", [
    ({"limit_usd_reached": True, "budget_reached": False}, "limit in dollars"), ({"budget_reached": True}, "token budget"),
    ({"limit_usd_reached": False, "budget_reached": True}, "token budget")])
def test_the_reason_names_the_limit_that_was_reached(tmp_path, monkeypatch, meter, said):
    monkeypatch.setattr(ex, "write_meter", lambda out, box: box.update(meter=meter))
    monkeypatch.setattr(ex, "run_group", lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="", stderr="refused"))
    why = ex.run_failure("r", "p", str(tmp_path), "m", str(tmp_path), box={})
    assert why == f"adapter exit 1: refused (the key proxy stopped the run at its {said})"
