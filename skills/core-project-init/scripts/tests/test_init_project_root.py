"""Tests for the `Workbench root:` line of the state file written by init_project.py. Offline, fictional data."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SKILL = ROOT / "skills/core-project-init"


def run(script, *args):
    r = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True)
    return r.returncode, (json.loads(r.stdout) if r.stdout.strip().startswith("{") else r.stdout), r.stderr


def fake_checkout(tmp_path, with_gate):
    """A copy of the skill in a fake workbench root, with or without the orchestrator's gate.py."""
    wb = tmp_path / "wb"
    shutil.copytree(SKILL / "scripts", wb / "skills/core-project-init/scripts", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    shutil.copytree(SKILL / "assets", wb / "skills/core-project-init/assets")
    if with_gate:
        gate = wb / "skills/core-orchestrator/scripts/gate.py"
        gate.parent.mkdir(parents=True)
        gate.write_text("# stub\n", encoding="utf-8")
    return wb, wb / "skills/core-project-init/scripts/init_project.py"


def proj(tmp_path):
    p = tmp_path / "proj"
    p.mkdir()
    (p / "package.json").write_text('{"name": "widgets"}\n', encoding="utf-8")
    return p


def state(p):
    return (p / "docs/workbench/state.md").read_text(encoding="utf-8")


def test_apply_writes_the_root_after_docs_in_git_when_gate_exists(tmp_path):
    wb, script = fake_checkout(tmp_path, True)
    p = proj(tmp_path)
    code, out, err = run(script, "--root", str(p), "--apply", "--name", "widgets", "--autonomy", "end", "--docs", "code")
    assert code == 0, err
    real = str(wb.resolve())
    assert f"- Docs in git: code\n- Workbench root: {real}\n\n## Autonomy" in state(p)
    assert out["workbench_root"] == real


def test_apply_omits_the_root_when_gate_is_missing(tmp_path):
    _, script = fake_checkout(tmp_path, False)
    p = proj(tmp_path)
    code, out, err = run(script, "--root", str(p), "--apply", "--name", "widgets", "--autonomy", "end")
    assert code == 0, err
    assert "Workbench root" not in state(p) and out["workbench_root"] is None


def test_update_adds_a_missing_root_line_once(tmp_path):
    wb, script = fake_checkout(tmp_path, False)
    p = proj(tmp_path)
    assert run(script, "--root", str(p), "--apply", "--name", "widgets", "--autonomy", "end", "--docs", "all")[0] == 0
    assert "Workbench root" not in state(p)
    gate = wb / "skills/core-orchestrator/scripts/gate.py"
    gate.parent.mkdir(parents=True)
    gate.write_text("# stub\n", encoding="utf-8")
    code, out, err = run(script, "--root", str(p), "--set-autonomy", "milestones")
    assert code == 0, err
    assert "workbench root recorded" in out["changes"]
    assert state(p).count(f"- Docs in git: all\n- Workbench root: {wb.resolve()}\n") == 1
    code, out, _ = run(script, "--root", str(p), "--set-autonomy", "milestones")
    assert "workbench root recorded" not in out["changes"] and state(p).count("Workbench root:") == 1


def test_update_keeps_an_existing_root_line(tmp_path):
    wb, script = fake_checkout(tmp_path, True)
    p = proj(tmp_path)
    assert run(script, "--root", str(p), "--apply", "--name", "widgets", "--autonomy", "end", "--docs", "all")[0] == 0
    path = p / "docs/workbench/state.md"
    path.write_text(state(p).replace(f"Workbench root: {wb.resolve()}", "Workbench root: /elsewhere/openhora"), encoding="utf-8")
    code, out, err = run(script, "--root", str(p), "--set-autonomy", "milestones")
    assert code == 0, err
    assert state(p).count("Workbench root:") == 1 and "- Workbench root: /elsewhere/openhora\n" in state(p)
