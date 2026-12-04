"""Tests for the pure helpers and the setup of the EFF measurement's runner (evals/pilots/eff/run_round.py). Offline, no model call."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "evals/pilots/eff/run_round.py"
PROTOCOL = ROOT / "evals/pilots/eff/PROTOCOL.md"


def load():
    spec = importlib.util.spec_from_file_location("eff_run_round", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _env():
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    return env


def _dry_run(tmp_path, arms, extra=(), env=None):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(RUNNER), "--arms", arms, "--fixtures", "f1", "--rounds", "1",
                        "--out", str(out), "--dry-run-setup", *extra], capture_output=True, text=True, env=env or _env())
    return r, (json.loads(r.stdout) if r.returncode == 0 else None)


def _git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True).stdout


def test_allowed_matches_protocol():
    text = PROTOCOL.read_text(encoding="utf-8")
    m = re.search(r'--allowedTools "([^"]+)"', text)
    assert m, "PROTOCOL.md must give the --allowedTools list"
    out = "/tmp/pilot-out"
    assert load().allowed_tools(out) == m.group(1).replace("<out>", out)


def test_allowed_has_no_dlg_only_scripts():
    mod = load()
    items = mod.allowed_tools("/tmp/pilot-out").split(",")
    assert items[:5] == ["Bash(python3 -m pytest:*)", "Bash(python -m pytest:*)", "Bash(pytest:*)",
                         "Bash(git diff:*)", "Bash(git status:*)"]
    text = ",".join(items)
    for gone in ("flow_walk.py", "check_brief.py", "pick_model.py"):
        assert gone not in text
    for kept in ("scripts/evidence.py", "eng-implement/scripts/task.py", "eng-code-review/scripts/change_scope.py"):
        assert kept in text
    assert items[-3:-1] == ["Read(/tmp/pilot-out/workbench/**)", "Read(//tmp/pilot-out/workbench/**)"]
    assert items[-1] == "Bash(python3 scripts/repro-*)" and items[-1] == mod.REPRO_RULE
    assert not any(i.startswith(("Bash(env", "Bash(printenv")) or i == "Bash(python3:*)" for i in items)
    import inspect
    assert list(inspect.signature(mod.allowed_tools).parameters) == ["out"]


def test_dry_run_setup_arm_e(tmp_path):
    r, folders = _dry_run(tmp_path, "E")
    assert r.returncode == 0, r.stderr
    work, base = Path(folders["E-f1-1"]["work"]), Path(folders["E-f1-1"]["base"])
    for p in (work, base):
        assert "<!-- workbench:start -->" in (p / "AGENTS.md").read_text(encoding="utf-8")
        assert (p / "docs/workbench/state.md").is_file()
        assert (p / "CLAUDE.md").read_text(encoding="utf-8") == "@AGENTS.md\n"
    assert _git(work, "status", "--porcelain") == ""
    assert _git(work, "log", "--format=%s") == "baseline\n"
    assert load().tree_changes(str(work), str(base)) == []
    wb = Path(folders["workbench"])
    assert wb == tmp_path / "out" / "workbench"
    assert not any("pilots" in dirs for _, dirs, _ in os.walk(wb))
    assert (wb / "adapters/claude-code/build/default").is_dir()


def test_dry_run_setup_arm_a(tmp_path):
    r, folders = _dry_run(tmp_path, "A")
    assert r.returncode == 0, r.stderr
    work, base = Path(folders["A-f1-1"]["work"]), Path(folders["A-f1-1"]["base"])
    for p in (work, base):
        assert not (p / "docs/workbench").exists() and not (p / "AGENTS.md").exists()
        assert not (p / "CLAUDE.md").exists()
    assert _git(work, "status", "--porcelain") == ""
    assert "workbench" not in folders and not (tmp_path / "out" / "workbench").exists()


def test_cells_shuffled_and_done_skipped():
    mod = load()
    args = (["A", "E"], ["f1", "f2", "f3"], [1, 2, 3], 20261204)
    first = mod.cells(*args, set())
    assert first == mod.cells(*args, set())
    assert sorted(first) == sorted((a, f, n) for a in "AE" for f in ("f1", "f2", "f3") for n in (1, 2, 3))
    assert first != sorted(first)
    assert mod.cells(*args[:3], 1, set()) != first
    done = {first[0], first[5]}
    assert mod.cells(*args, done) == [c for c in first if c not in done]


def test_may_start_cap():
    mod = load()
    assert mod.may_start(10.0, 3.0, 2.0, 15.0) is True
    assert mod.may_start(10.0, 3.01, 2.0, 15.0) is False
    assert mod.may_start(0.1 + 0.2, 0.0, 14.7, 15.0) is True
    assert mod.may_start(13.0, 0.0, 2.01, 15.0) is False
    assert mod.need_of("f3") == 4.0 and mod.need_of("f1") == 2.0


def test_tree_changes_ignores_process_owned(tmp_path):
    mod = load()
    a, b = tmp_path / "a", tmp_path / "b"
    for root in (a, b):
        (root / "src").mkdir(parents=True)
        (root / ".git").mkdir()
        (root / "src" / "same.py").write_text("x = 1\n")
    assert mod.tree_changes(str(a), str(b)) == []
    (b / "docs" / "workbench" / "tasks").mkdir(parents=True)
    (b / "docs" / "workbench" / "tasks" / "t.md").write_text("brief\n")
    (a / ".workbench-local").mkdir()
    (a / ".workbench-local" / "e.json").write_text("{}\n")
    (b / ".git" / "ignored").write_text("i\n")
    assert mod.tree_changes(str(a), str(b)) == []
    (b / "docs" / "engineering").mkdir()
    (b / "docs" / "engineering" / "plan.md").write_text("p\n")
    (b / "src" / "new.py").write_text("n\n")
    assert mod.tree_changes(str(a), str(b)) == [str(Path("docs/engineering/plan.md")), str(Path("src/new.py"))]


def test_classify():
    c = load().classify
    assert c(-1, {}, True) == "incomplete"
    assert c(1, {"is_error": True, "result": "You hit your usage limit"}, False) == "incomplete"
    assert c(1, {"is_error": True, "result": "quota exceeded"}, False) == "incomplete"
    assert c(0, {"is_error": True, "subtype": "error_max_budget_usd"}, False) == "over_budget"
    assert c(1, {"subtype": "Error_Max_Budget"}, False) == "over_budget"
    assert c(1, {"is_error": True, "result": "boom"}, False) == "error"
    assert c(2, {}, False) == "error"
    assert c(0, {"is_error": False, "subtype": "success"}, False) == "ok"


def test_denials_from_result_json():
    d = load().denials_of
    assert d([{"permission_denials": [{"tool_name": "Bash"}, {"tool_name": "Bash"}]}, {"permission_denials": [{}]}]) == 3
    assert d([{}, {"permission_denials": None}, {"permission_denials": "2"}, {"permission_denials": {"a": 1}}]) == 0
    assert d([]) == 0


def test_refuses_api_key_and_out_in_checkout(tmp_path):
    env = dict(os.environ, ANTHROPIC_API_KEY="sk-test-not-real")
    r, _ = _dry_run(tmp_path, "A", env=env)
    assert r.returncode == 2 and "ANTHROPIC_API_KEY" in r.stderr
    assert not (tmp_path / "out").exists()
    inside = ROOT / "evals" / ".eff-out-test"
    try:
        p = subprocess.run([sys.executable, str(RUNNER), "--out", str(inside), "--arms", "A", "--dry-run-setup"],
                           capture_output=True, text=True, env=_env())
        assert p.returncode == 2 and "inside a git checkout" in p.stderr
        assert not inside.exists()
    finally:
        if inside.exists():
            inside.rmdir()
    for bad in (["--arms", "B"], ["--fixtures", "f4"], ["--rounds", "4"]):
        p = subprocess.run([sys.executable, str(RUNNER), "--out", str(tmp_path / "x"), *bad], capture_output=True, text=True, env=_env())
        assert p.returncode == 2
