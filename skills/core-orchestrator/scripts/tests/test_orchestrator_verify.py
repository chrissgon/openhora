"""Tests for skills/core-orchestrator/scripts/verify.py (rule 11 of levels-large.md). Offline.

Each test makes a git repository in tmp_path with one base commit on main, then a change, and runs the script.
Commands in fixtures are python3 one-liners, so no tool needs installing. Secret-like strings are assembled
from pieces so that this file does not trip the scanner.

Run: python3 -m pytest skills/core-orchestrator/scripts/tests
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "verify.py"
AWS = "AKIA" + "Q7ZT2MLP4RX9KW1V"
VALUE = "q8Zt2mLp" + "4Rx9Kw1v"
SHELL_CALL = "subprocess.run(c, shell=" + "True)\n"
PICKLE_CALL = "pickle.load" + "s(b)\n"
ASSIGN = 'API_KEY = "' + VALUE + '"\n'
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.invalid", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t.invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, env=ENV, capture_output=True, text=True, check=True)


def make_repo(tmp_path, files=None, task=True):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    for name, text in (files or {"README.md": "x\n"}).items():
        write(repo, name, text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    if task:
        write_task(repo)
    return repo


TASK = """# Task
Request: {request}
Kind: change
Change at: {change_at}
Lines: 0
Level: {level}
Not the same: {not_same}
Decisions:
{rows}
"""


def write_task(repo, request="Tidy the module.", change_at="unknown", level="large", not_same="none", rows=None,
               answers=(), log=None):
    """A valid task file and one gate.json line (a GO run on a clean tree at the base commit)."""
    rows = rows or {r: "n/a" for r in ("format", "name", "default", "units", "order")}
    text = TASK.format(request=request, change_at=change_at, level=level, not_same=not_same,
                       rows="\n".join(f"- {k}: {v}" for k, v in rows.items()))
    text += "".join(f"Answer: {a}\n" for a in answers)
    write(repo, ".workbench-local/task.md", text)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    records = log if log is not None else [{"result": "GO", "head": head, "changed": {}}]
    write(repo, ".workbench-local/gate.json", "".join(json.dumps(r) + "\n" for r in records))


def write(repo, name, text):
    p = repo / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def agents(rows):
    return "# P\n\n## Commands\n\n| Task | Command |\n|---|---|\n" + "".join(f"| {t} | `{c}` |\n" for t, c in rows)


def py(code):
    return f'python3 -c "{code}"'


def verify(repo, *args, level="standard"):
    return subprocess.run([sys.executable, str(SCRIPT), "--level", level, "--root", str(repo), *args],
                          capture_output=True, text=True, env=ENV)


def changed(repo, name="a.py", text="x = 1\n"):
    write(repo, name, text)


def test_agents_md_table_is_read(tmp_path):
    repo = make_repo(tmp_path, {"AGENTS.md": agents([("Build", py("print(1)")), ("Test", py("print(2)"))])})
    changed(repo)
    r = verify(repo)
    assert r.returncode == 0, r.stdout
    lines = r.stdout.splitlines()
    assert lines[0] == "VERIFY: PASS"
    assert any(l.startswith("build: pass") and "AGENTS.md" in l for l in lines)
    assert "lint: none declared" in lines


def test_placeholders_and_workbench_section_declare_nothing(tmp_path):
    text = ("# P\n\n<!-- workbench:start -->\n## Commands\n\n| Lint | `python3 -c \"print(1)\"` |\n<!-- workbench:end -->\n\n"
            "## Commands\n\n| Task | Command |\n|---|---|\n| Build | `{from scripts}` |\n| Test | none |\n")
    repo = make_repo(tmp_path, {"AGENTS.md": text})
    changed(repo)
    r = verify(repo, "--dry-run")
    assert r.returncode == 0, r.stdout
    for check in ("build", "lint", "test"):
        assert f"{check}: none declared" in r.stdout


def test_detection(tmp_path):
    pkg = json.dumps({"scripts": {"lint": "x", "test": "y"}})
    repo = make_repo(tmp_path, {"package.json": pkg, "bun.lock": ""})
    changed(repo)
    out = verify(repo, "--dry-run", "--level", "large").stdout
    assert "lint: would run: bun run lint (package.json)" in out
    (tmp_path / "two").mkdir()
    repo2 = make_repo(tmp_path / "two", {"pytest.ini": "[pytest]\n"})
    changed(repo2)
    out = verify(repo2, "--dry-run", "--level", "large").stdout
    assert "test: would run: python3 -m pytest (pytest.ini)" in out


def test_failing_test_prints_only_its_tail(tmp_path):
    cmd = py("import sys; print(chr(10).join('line ' + str(i) for i in range(100))); sys.exit(1)")
    repo = make_repo(tmp_path, {"AGENTS.md": agents([("Test", cmd)])})
    changed(repo)
    r = verify(repo, level="large")
    assert r.returncode == 1 and r.stdout.splitlines()[0] == "VERIFY: FAIL"
    shown = [l for l in r.stdout.splitlines() if l.startswith("  line ")]
    assert 0 < len(shown) <= 20 and shown[-1].strip() == "line 99"


def test_pass_prints_no_command_output(tmp_path):
    cmd = py("print(chr(10).join(map(str, range(200))))")
    repo = make_repo(tmp_path, {"AGENTS.md": agents([("Build", cmd), ("Test", cmd)])})
    changed(repo)
    r = verify(repo, level="large")
    assert r.returncode == 0 and not [l for l in r.stdout.splitlines() if l.strip().isdigit()]
    assert len(r.stdout.splitlines()) <= 14


def test_lint_outside_the_change_warns(tmp_path):
    repo = make_repo(tmp_path, {"AGENTS.md": agents([("Lint", py("import sys; print('other.py:1: bad'); sys.exit(1)"))])})
    changed(repo)
    r = verify(repo)
    assert r.returncode == 0 and "lint: WARN: fails outside the change" in r.stdout
    repo2 = tmp_path / "two"
    repo2.mkdir()
    repo2 = make_repo(repo2, {"AGENTS.md": agents([("Lint", py("import sys; print('a.py:3: bad'); sys.exit(1)"))])})
    changed(repo2)
    r = verify(repo2)
    assert r.returncode == 1 and "lint: FAIL" in r.stdout and "a.py:3: bad" in r.stdout


def test_standard_runs_the_tests_of_the_change(tmp_path):
    repo = make_repo(tmp_path, {"pytest.ini": "[pytest]\n", "tests/test_fees.py": "", "tests/test_other.py": "",
                                "src/fees.py": ""})
    write(repo, "src/fees.py", "x = 1\n")
    out = verify(repo, "--dry-run").stdout
    assert "test: would run: python3 -m pytest tests/test_fees.py (pytest.ini)" in out
    assert "test_other" not in out
    out = verify(repo, "--dry-run", level="large").stdout
    assert "test: would run: python3 -m pytest (pytest.ini)" in out


def test_standard_skips_a_detected_whole_suite_runner(tmp_path):
    repo = make_repo(tmp_path, {"package.json": json.dumps({"scripts": {"test": "y"}})})
    changed(repo)
    out = verify(repo).stdout
    assert "test: not run: at standard the session runs the tests of the change (levels rule 7)" in out
    repo2 = tmp_path / "two"
    repo2.mkdir()
    repo2 = make_repo(repo2, {"AGENTS.md": agents([("Test", "npm run test")])})
    changed(repo2)
    assert "test: would run: npm run test (AGENTS.md)" in verify(repo2, "--dry-run").stdout


def test_secrets_fail_masked(tmp_path):
    repo = make_repo(tmp_path)
    write(repo, "a.py", ASSIGN)
    write(repo, "b.py", f'k = "{AWS}"\n')
    r = verify(repo)
    assert r.returncode == 1
    assert "secret-assignment" in r.stdout and "secret-token" in r.stdout
    assert VALUE not in r.stdout and AWS not in r.stdout


def test_secret_file_fails_and_example_passes(tmp_path):
    repo = make_repo(tmp_path)
    write(repo, ".env", "A=1\n")
    r = verify(repo)
    assert r.returncode == 1 and "secret-file" in r.stdout
    repo2 = tmp_path / "two"
    repo2.mkdir()
    repo2 = make_repo(repo2)
    write(repo2, ".env.example", "A=1\n")
    r = verify(repo2)
    assert r.returncode == 0 and "secret-file" not in r.stdout


def test_dangerous_calls_warn(tmp_path):
    repo = make_repo(tmp_path)
    write(repo, "a.py", "import subprocess, pickle\n" + SHELL_CALL + PICKLE_CALL)
    r = verify(repo)
    assert r.returncode == 0 and r.stdout.count("  WARN ") == 2
    assert "security: 2 WARN" in r.stdout
    repo2 = tmp_path / "two"
    repo2.mkdir()
    repo2 = make_repo(repo2)
    write(repo2, "notes.md", SHELL_CALL + PICKLE_CALL)
    assert "security: none" in verify(repo2).stdout


def test_removed_lines_are_not_read(tmp_path):
    repo = make_repo(tmp_path, {"a.py": "import subprocess\n" + SHELL_CALL + "x = 1\n"})
    write(repo, "a.py", "import subprocess\nx = 1\n")
    r = verify(repo)
    assert r.returncode == 0 and "security: none" in r.stdout


def test_assignment_in_a_test_file_warns(tmp_path):
    repo = make_repo(tmp_path)
    write(repo, "tests/test_x.py", ASSIGN)
    r = verify(repo)
    assert r.returncode == 0 and "WARN" in r.stdout and "secret-assignment" in r.stdout
    assert VALUE not in r.stdout


def test_base_and_changed_files(tmp_path):
    repo = make_repo(tmp_path)
    assert verify(repo).returncode == 3
    git(repo, "checkout", "-q", "-b", "work")
    write(repo, "a.py", "x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a")
    write(repo, "b.py", "y = 2\n")
    r = verify(repo, "--json")
    data = json.loads(r.stdout)
    assert sorted(data["changed"]) == ["a.py", "b.py"] and data["base"]["how"] == "merge base with main"


def test_command_not_found_is_not_run(tmp_path):
    repo = make_repo(tmp_path, {"AGENTS.md": agents([("Lint", "nonexistent-tool-x .")])})
    changed(repo)
    r = verify(repo)
    assert r.returncode == 0 and "lint: not run: command not found" in r.stdout


def test_timeout_fails(tmp_path):
    repo = make_repo(tmp_path, {"AGENTS.md": agents([("Build", py("import time; time.sleep(5)"))])})
    changed(repo)
    r = verify(repo, "--timeout", "1")
    assert r.returncode == 1 and "FAIL: timed out after 1 s" in r.stdout


def test_usage_errors(tmp_path):
    repo = make_repo(tmp_path)
    changed(repo)
    for args in (["--level", "medium"], ["--base", "-x"], ["--base", "nosuchref"]):
        cmd = [sys.executable, str(SCRIPT), "--root", str(repo)] + (["--level", "standard"] if args[0] != "--level" else []) + args
        r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
        assert r.returncode == 2 and r.stdout == "" and r.stderr and "Traceback" not in r.stderr, (args, r)


def test_json_shape(tmp_path):
    repo = make_repo(tmp_path, {"AGENTS.md": agents([("Build", py("print(1)"))])})
    changed(repo)
    data = json.loads(verify(repo, "--json").stdout)
    assert {"result", "base", "changed", "checks", "security"} <= set(data)
    assert {"task", "level", "reach", "decisions", "order"} <= set(data)
    assert data["result"] in ("PASS", "FAIL") and set(data["base"]) == {"ref", "how"}
    for c in data["checks"]:
        assert set(c) == {"check", "command", "source", "status", "reason", "lines"}
        assert c["status"] in ("pass", "fail", "warn", "not-run", "none")
    assert [c["check"] for c in data["checks"]] == ["build", "type-check", "lint", "test"]
