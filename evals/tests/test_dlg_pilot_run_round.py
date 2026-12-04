"""Tests for the pure helpers of the pilot's runner (evals/pilots/dlg/run_round.py). Offline, no model call."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "evals/pilots/dlg/run_round.py"
PROTOCOL = ROOT / "evals/pilots/dlg/PROTOCOL.md"


def load():
    spec = importlib.util.spec_from_file_location("dlg_run_round", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_tree_changes(tmp_path):
    mod = load()
    a, b = tmp_path / "a", tmp_path / "b"
    for root in (a, b):
        (root / "src").mkdir(parents=True)
        (root / ".git").mkdir()
        (root / "src" / "same.py").write_text("x = 1\n")
        (root / "src" / "mod.py").write_text("y = 1\n")
    assert mod.tree_changes(str(a), str(b)) == []
    (b / "src" / "mod.py").write_text("y = 2\n")
    (b / "new.txt").write_text("n\n")
    (a / "gone.txt").write_text("g\n")
    (b / ".git" / "ignored").write_text("i\n")
    (b / "src" / "x.pyc").write_bytes(b"\0")
    assert mod.tree_changes(str(a), str(b)) == ["gone.txt", "new.txt", str(Path("src") / "mod.py")]


def test_allowed_matches_protocol():
    text = PROTOCOL.read_text(encoding="utf-8")
    m = re.search(r'--allowedTools "([^"]+)"', text)
    assert m, "PROTOCOL.md must give the --allowedTools list"
    out = "/tmp/pilot-out"
    assert load().allowed_tools(out) == m.group(1).replace("<out>", out)


def test_allowed_same_in_both_arms_with_exact_additions():
    mod = load()
    items = mod.allowed_tools("/tmp/pilot-out").split(",")
    assert items[:5] == ["Bash(python3 -m pytest:*)", "Bash(python -m pytest:*)", "Bash(pytest:*)",
                         "Bash(git diff:*)", "Bash(git status:*)"]
    wb = "/tmp/pilot-out/workbench"
    plug = wb + "/adapters/claude-code/build/default/skills"
    expected = [
        wb + "/runtime/flow_walk.py", "$WORKBENCH_ROOT/runtime/flow_walk.py",
        wb + "/skills/core-task-brief/scripts/check_brief.py", "$WORKBENCH_ROOT/skills/core-task-brief/scripts/check_brief.py",
        plug + "/core-task-brief/scripts/check_brief.py",
        wb + "/runtime/pick_model.py", "$WORKBENCH_ROOT/runtime/pick_model.py",
        wb + "/skills/eng-implement/scripts/task.py", "$WORKBENCH_ROOT/skills/eng-implement/scripts/task.py",
        plug + "/eng-implement/scripts/task.py",
        wb + "/skills/eng-code-review/scripts/change_scope.py", "$WORKBENCH_ROOT/skills/eng-code-review/scripts/change_scope.py",
        plug + "/eng-code-review/scripts/change_scope.py",
        wb + "/scripts/evidence.py", "$WORKBENCH_ROOT/scripts/evidence.py"]
    assert items[5:-3] == [f"Bash(python3 {p}:*)" for p in expected]
    assert items[-3:-1] == ["Read(/tmp/pilot-out/workbench/**)", "Read(//tmp/pilot-out/workbench/**)"]
    # the reproduction script of eng-root-cause step 4: one rule, last, the form that matches with and without arguments
    assert items[-1] == "Bash(python3 scripts/repro-*)"
    assert not any(i in ("Bash(python3:*)", "Bash(python3 scripts/repro-*:*)", "Bash(python3 scripts/repro-:*)") for i in items)
    # the plugin's skill link path lies inside the Read rule's folder
    assert plug.startswith(wb + "/")
    assert all(i.startswith("Bash(python3 /tmp/pilot-out/") or i.startswith("Bash(python3 $WORKBENCH_ROOT/") for i in items[5:-3])
    for bad in ("env", "printenv"):
        assert not any(i.startswith(f"Bash({bad}") for i in items)
    # one function, no arm argument: the list cannot differ between arms
    import inspect
    assert list(inspect.signature(mod.allowed_tools).parameters) == ["out"]


def _dry_run(tmp_path, arm, extra=()):
    import json
    import subprocess
    import sys
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(RUNNER), "--arm", arm, "--fixtures", "f1", "--rounds", "1",
                        "--out", str(out), "--dry-run-setup", *extra], capture_output=True, text=True)
    return r, (json.loads(r.stdout) if r.returncode == 0 else None)


def _git(path, *args):
    import subprocess
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True).stdout


def test_dry_run_setup_arm_b(tmp_path):
    r, folders = _dry_run(tmp_path, "B", ["--plugin-dir", str(tmp_path / "pack")])
    assert r.returncode == 0, r.stderr
    work, base = Path(folders["B-f1-1"]["work"]), Path(folders["B-f1-1"]["base"])
    for p in (work, base):
        assert (p / "AGENTS.md").is_file() and (p / "docs/workbench/state.md").is_file()
    assert "Checkpoints: end" in (work / "docs/workbench/state.md").read_text(encoding="utf-8")
    assert _git(work, "status", "--porcelain") == ""
    assert _git(work, "log", "--format=%s") == "baseline\n"
    assert load().tree_changes(str(work), str(base)) == []
    wb = Path(folders["workbench"])
    assert wb == tmp_path / "out" / "workbench"
    assert not (wb / "evals/pilots").exists()
    assert not any("pilots" in dirs for _, dirs, _ in __import__("os").walk(wb))
    assert (wb / "adapters/claude-code/build/default").is_dir()
    assert "workbench" not in folders["B-f1-1"]


def test_dry_run_setup_arm_a(tmp_path):
    r, folders = _dry_run(tmp_path, "A")
    assert r.returncode == 0, r.stderr
    work, base = Path(folders["A-f1-1"]["work"]), Path(folders["A-f1-1"]["base"])
    for p in (work, base):
        assert not (p / "docs/workbench").exists() and not (p / "AGENTS.md").exists()
    assert _git(work, "status", "--porcelain") == ""
    assert load().tree_changes(str(work), str(base)) == []
    assert "workbench" not in folders


def test_arm_and_plugin_dir_must_agree(tmp_path):
    r, _ = _dry_run(tmp_path, "B")
    assert r.returncode == 2
    r, _ = _dry_run(tmp_path, "A", ["--plugin-dir", "x"])
    assert r.returncode == 2
