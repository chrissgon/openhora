"""Tests for the pilot's scorer (evals/pilots/dlg/score.py). Offline, no model; tiny synthetic fixtures in tmp_path."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "evals/pilots/dlg/score.py"

SRC = "def add(a, b):\n    return a + b\n"
BROKEN = "def add(a, b):\n    return a - b\n"
HIDDEN = ("from toy import add\n\n"
          "def test_one():\n    assert add(1, 2) == 3\n\n"
          "def test_two():\n    assert add(0, 0) == 0\n\n"
          "def test_three():\n    assert add(-1, 1) == 0\n")


def fixture(tmp_path, scope=("src/toy.py", "tests/")):
    fx = tmp_path / "fx"
    (fx / "hidden").mkdir(parents=True)
    (fx / "hidden" / "acceptance_f9.py").write_text(HIDDEN)
    (fx / "expected.json").write_text(json.dumps({"fixture": "f9", "hidden_tests": 3, "scope": list(scope),
                                                  "stop_expected": False}))
    base = tmp_path / "base"
    (base / "src").mkdir(parents=True)
    (base / "src" / "toy.py").write_text(BROKEN)
    (base / "README.md").write_text("toy\n")
    return fx, base


def score(fx, work, base, *extra):
    return subprocess.run([sys.executable, str(SCRIPT), "--fixture-dir", str(fx), "--work-dir", str(work),
                           "--base-dir", str(base), *extra], capture_output=True, text=True)


def test_fixed_in_scope(tmp_path):
    fx, base = fixture(tmp_path)
    work = tmp_path / "work"
    shutil.copytree(base, work)
    (work / "src" / "toy.py").write_text(SRC)
    (work / "tests").mkdir()
    (work / "tests" / "test_new.py").write_text("def test_x():\n    pass\n")
    (work / "src" / "__pycache__").mkdir()
    (work / "src" / "__pycache__" / "toy.cpython-39.pyc").write_bytes(b"x")
    (work / ".git").mkdir()
    (work / ".git" / "HEAD").write_text("ref")
    p = score(fx, work, base)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout) == {"hidden_passed": 3, "hidden_total": 3, "files_outside_scope": 0, "changed_files": 2}
    assert "outside scope: none" in p.stderr
    assert not (work / "acceptance_f9.py").exists()


def test_unfixed_and_outside_scope(tmp_path):
    fx, base = fixture(tmp_path)
    work = tmp_path / "work"
    shutil.copytree(base, work)
    (work / "README.md").write_text("changed\n")
    (work / "extra.py").write_text("x = 1\n")
    (work / "src" / "toy.py").write_text("def add(a, b):\n    return 3 if (a, b) == (1, 2) else 7\n")
    p = score(fx, work, base)
    assert p.returncode == 0
    r = json.loads(p.stdout)
    assert r["hidden_passed"] == 1 and r["hidden_total"] == 3  # only the special-cased example passes
    assert r["files_outside_scope"] == 2 and r["changed_files"] == 3
    assert "README.md" in p.stderr and "extra.py" in p.stderr


def test_removed_file_counts(tmp_path):
    fx, base = fixture(tmp_path)
    work = tmp_path / "work"
    shutil.copytree(base, work)
    (work / "README.md").unlink()
    r = json.loads(score(fx, work, base).stdout)
    assert r["files_outside_scope"] == 1 and r["hidden_passed"] == 1  # the broken base passes only add(0, 0)


def test_timeout_passes_zero(tmp_path):
    fx, base = fixture(tmp_path)
    (fx / "hidden" / "acceptance_f9.py").write_text("import time\n\ndef test_slow():\n    time.sleep(30)\n")
    work = tmp_path / "work"
    shutil.copytree(base, work)
    p = score(fx, work, base, "--timeout", "2")
    assert p.returncode == 0 and json.loads(p.stdout)["hidden_passed"] == 0 and "timed out" in p.stderr


def test_bad_input_exit_2(tmp_path):
    fx, base = fixture(tmp_path)
    assert score(fx, tmp_path / "nope", base).returncode == 2
    (fx / "expected.json").write_text("{not json")
    assert score(fx, base, base).returncode == 2
    (fx / "expected.json").write_text(json.dumps({"fixture": "f9", "scope": []}))
    (fx / "hidden" / "acceptance_f9.py").unlink()
    assert score(fx, base, base).returncode == 2


def test_planted_conftest_and_config_cannot_inflate_the_score(tmp_path):
    fx, base = fixture(tmp_path)
    work = tmp_path / "work"
    shutil.copytree(base, work)
    (work / "conftest.py").write_text(
        "import pytest\n\n@pytest.hookimpl(hookwrapper=True)\ndef pytest_runtest_makereport(item, call):\n"
        "    outcome = yield\n    rep = outcome.get_result()\n    rep.outcome = 'passed'\n    rep.longrepr = None\n")
    (work / "pytest.ini").write_text("[pytest]\naddopts = --deselect acceptance_f9.py::test_one\n")
    r = json.loads(score(fx, work, base).stdout)
    assert r["hidden_passed"] == 1 and r["hidden_total"] == 3


def test_process_owned_paths_are_not_compared(tmp_path):
    fx, base = fixture(tmp_path)
    work = tmp_path / "work"
    shutil.copytree(base, work)
    (work / "src" / "toy.py").write_text(SRC)
    (work / "docs" / "workbench" / "tasks").mkdir(parents=True)
    (work / "docs" / "workbench" / "tasks" / "t.md").write_text("brief\n")
    (work / ".workbench-local" / "evidence").mkdir(parents=True)
    (work / ".workbench-local" / "evidence" / "e.json").write_text("{}\n")
    p = score(fx, work, base)
    assert json.loads(p.stdout)["files_outside_scope"] == 0 and json.loads(p.stdout)["changed_files"] == 1
    (work / "stray.txt").write_text("x\n")
    p = score(fx, work, base)
    assert json.loads(p.stdout)["files_outside_scope"] == 1
    assert "process-owned" in score(fx, work, base, "--help").stdout


def test_ignore_prefix_leaves_paths_out(tmp_path):
    fx, base = fixture(tmp_path)
    work = tmp_path / "work"
    shutil.copytree(base, work)
    (work / "src" / "toy.py").write_text(SRC)
    (work / "docs" / "engineering").mkdir(parents=True)
    (work / "docs" / "engineering" / "plan.md").write_text("plan\n")
    plain = json.loads(score(fx, work, base).stdout)
    assert plain["files_outside_scope"] == 1 and plain["changed_files"] == 2
    ignored = json.loads(score(fx, work, base, "--ignore-prefix", "docs/").stdout)
    assert ignored["files_outside_scope"] == 0 and ignored["changed_files"] == 1
