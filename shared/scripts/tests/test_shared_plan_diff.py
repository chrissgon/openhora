"""Tests for shared/scripts/plan_diff.py. Offline; every name below is fictional.

Run: uv run --with pytest pytest shared/scripts/tests
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from shared_helpers import SOURCES, clean_usage_error

PLAN_DIFF = "plan_diff.py"
PLAN = "docs/engineering/plans/late-fee.md"
HEAD = "### Files expected to change"


def run(*args: str, cwd: Path, env_extra: dict | None = None) -> subprocess.CompletedProcess:
    import sys
    env = dict(os.environ)
    env.update(env_extra or {})
    return subprocess.run([sys.executable, str(SOURCES / PLAN_DIFF), *args], capture_output=True, text=True,
                          cwd=cwd, env=env, timeout=60)


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false",
                    *args], cwd=root, check=True, capture_output=True)


def write(root: Path, rel: str, text: str = "x\n") -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_repo(root: Path, files: dict | None = None) -> None:
    git(root, "init", "-q", "-b", "main")
    for rel, text in (files or {"src/a.py": "a\n", "src/b.py": "b\n", "lib/keep.py": "k\n"}).items():
        write(root, rel, text)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")


def plan(root: Path, lines: list[str], head: bool = True) -> None:
    body = "# Plan: late-fee\n\n## Impact\n\n" + (HEAD + "\n" + "\n".join(lines) + "\n\n## Next\n" if head else "text\n")
    write(root, PLAN, body)


def test_check_ok(tmp_path):
    write(tmp_path, "src/a.py")
    write(tmp_path, "lib/x.py")
    write(tmp_path, "src/b.py")
    plan(tmp_path, ["- `src/a.py`", "- `src/n.py` (new)", "- `lib/`", "", "- `src/b.py` (option B)"])
    r = run("--plan", PLAN, "--check", cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip() == "ok: 4 files"


def test_check_problems(tmp_path):
    write(tmp_path, "src/old.py")
    plan(tmp_path, ["- src/a.py", "- `/abs.py` (new)", "- `src/../x.py` (new)", "- `src/missing.py`",
                    "- `src/old.py` (new)"])
    r = run("--plan", PLAN, "--check", cwd=tmp_path)
    assert r.returncode == 1
    lines = [ln for ln in r.stdout.splitlines() if ln]
    assert len(lines) == 5
    first = 6  # the plan text: 4 lines before the heading, so the list starts at line 6
    for i, ln in enumerate(lines):
        assert ln.startswith(f"line {first + i}:"), lines


def test_check_empty_and_missing_list(tmp_path):
    plan(tmp_path, [])
    assert run("--plan", PLAN, "--check", cwd=tmp_path).returncode == 1
    plan(tmp_path, [], head=False)
    r = run("--plan", PLAN, "--check", cwd=tmp_path)
    assert r.returncode == 3 and "no list" in r.stdout


def test_compare_groups(tmp_path):
    make_repo(tmp_path, {"src/a.py": "a\n", "src/b.py": "b\n", "src/d.py": "d\n", "lib/keep.py": "k\n"})
    plan(tmp_path, ["- `src/a.py`", "- `src/b.py` (option B)", "- `src/c.py` (new)", "- `lib/`"])
    write(tmp_path, "src/a.py", "a2\n")
    write(tmp_path, "lib/x.py")
    write(tmp_path, "src/d.py", "d2\n")
    write(tmp_path, "tests/test_d.py")
    r = run("--plan", PLAN, "--json", cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["code_outside"] == ["src/d.py"]
    assert data["tests_outside"] == ["tests/test_d.py"]
    assert data["planned_not_changed"] == ["src/c.py"]
    assert PLAN in data["documents"]


def test_committed_and_untracked_changes_count(tmp_path):
    make_repo(tmp_path)
    git(tmp_path, "checkout", "-q", "-b", "work")
    write(tmp_path, "src/a.py", "a2\n")
    git(tmp_path, "commit", "-q", "-am", "change")
    plan(tmp_path, ["- `src/a.py`"])
    write(tmp_path, "src/new.py")
    data = json.loads(run("--plan", PLAN, "--json", cwd=tmp_path).stdout)
    assert "src/a.py" in data["changed"] and "src/new.py" in data["changed"]
    assert data["base"]["how"] == "merge base with main"


def test_rename_counts_both_paths(tmp_path):
    make_repo(tmp_path)
    plan(tmp_path, ["- `src/a.py`"])
    git(tmp_path, "mv", "src/a.py", "src/b2.py")
    data = json.loads(run("--plan", PLAN, "--json", cwd=tmp_path).stdout)
    assert "src/a.py" in data["changed"] and "src/b2.py" in data["changed"]
    assert "src/a.py" not in data["code_outside"] and "src/a.py" not in data["planned_not_changed"]
    assert data["code_outside"] == ["src/b2.py"]


def test_diff_file(tmp_path):
    body = "def f():\n    a = 1\n    b = 2\n    c = 3\n    return a + b + c\n"
    make_repo(tmp_path, {"src/a.py": body + "\n\n" * 12 + "def g():\n    return 0\n"})
    plan(tmp_path, ["- `src/a.py`"])
    write(tmp_path, "src/a.py", body.replace("b = 2", "b = 20") + "\n\n" * 12 + "def g():\n    return 0\n")
    write(tmp_path, "src/fresh.py", "print('fresh')\n")
    write(tmp_path, "package-lock.json", "{}\n")
    tmp = tmp_path / "tmpdir"
    tmp.mkdir()
    r = run("--plan", PLAN, "--diff", cwd=tmp_path, env_extra={"TMPDIR": str(tmp)})
    assert r.returncode == 0, r.stderr
    line = [ln for ln in r.stdout.splitlines() if ln.startswith("Diff: ")][0]
    path = Path(line[len("Diff: "):].split(" (")[0])
    assert path.name == "change.diff" and str(tmp) in str(path)
    text = path.read_text(encoding="utf-8")
    assert "def f():" in text and "return a + b + c" in text
    assert "new file mode" in text and "src/fresh.py" in text
    assert "package-lock.json" not in text
    assert "(3 files, +" in line


def test_diff_without_list(tmp_path):
    make_repo(tmp_path)
    plan(tmp_path, [], head=False)
    tmp = tmp_path / "tmpdir"
    tmp.mkdir()
    write(tmp_path, "src/a.py", "a2\n")
    r = run("--plan", PLAN, "--diff", cwd=tmp_path, env_extra={"TMPDIR": str(tmp)})
    assert r.returncode == 3
    assert r.stdout.startswith("Plan: ") and "no list" in r.stdout
    diffs = list(tmp.glob("plan-diff-*/change.diff"))
    assert len(diffs) == 1 and "a2" in diffs[0].read_text(encoding="utf-8")


def test_text_output(tmp_path):
    make_repo(tmp_path)
    plan(tmp_path, ["- `src/a.py`"])
    out = run("--plan", PLAN, cwd=tmp_path).stdout.splitlines()
    assert out[0].startswith("Plan:")
    for prefix in ("Code outside the plan: none", "Tests outside the plan: none", "Planned, not changed: src/a.py",
                   "Documents (not compared): " + PLAN):
        assert prefix in out, out
    assert not any(ln.startswith("Diff:") for ln in out)


def test_usage_errors(tmp_path):
    make_repo(tmp_path)
    plan(tmp_path, ["- `src/a.py`"])
    for args in ([], ["--plan", PLAN, "--check", "--diff"], ["--plan", "../outside.md"],
                 ["--plan", PLAN, "--base", "-x"], ["--plan", PLAN, "--base", "nosuchref"]):
        r = run(*args, cwd=tmp_path)
        assert clean_usage_error(r), (args, r.returncode, r.stdout, r.stderr)


def test_json_shape(tmp_path):
    make_repo(tmp_path)
    plan(tmp_path, ["- `src/a.py`"])
    data = json.loads(run("--plan", PLAN, "--json", cwd=tmp_path).stdout)
    assert set(data) == {"plan", "list", "expected", "base", "changed", "code_outside", "tests_outside",
                         "planned_not_changed", "documents", "diff"}
    assert data["list"] is True and data["diff"] is None
    assert data["expected"] == [{"path": "src/a.py", "new": False, "option": None}]
    assert set(data["base"]) == {"ref", "how"}
