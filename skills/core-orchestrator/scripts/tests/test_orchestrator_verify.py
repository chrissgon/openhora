"""Tests for skills/core-orchestrator/scripts/verify.py (rule 11 of levels-large.md). Offline.

Each test makes a git repository in tmp_path with one base commit on main, then a change, and runs the script.
Commands in fixtures are python3 one-liners, so no tool needs installing. Secret-like strings are assembled
from pieces so that this file does not trip the scanner.

Run: python3 -m pytest skills/core-orchestrator/scripts/tests
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_orchestrator_gate import install_skills, make_repo as gate_make_repo, run as gate_run, task_text  # noqa: E402

SCRIPT = HERE.parents[0] / "verify.py"
sys.path.insert(0, str(HERE.parents[0]))
import gate as gate_mod  # noqa: E402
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
    install_skills(tmp_path)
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
Change at: {change_at}
Effects: none
Changes a decision: no
Level: {level}
Skill: eng-implement
Lines: 0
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


ALONE = "Run it alone, exactly as written (no cd, &&, pipe or other flags)."


def assert_fix(out, prefix, script="gate.py", writes=False):
    """The line that starts with prefix ends in the exact command: python3, the absolute script path, the word alone."""
    line = next((ln for ln in out.splitlines() if ln.startswith(prefix)), None)
    assert line is not None, out
    m = re.search(r"run: python3 (\S+/" + re.escape(script) + r")\b", line)
    assert m and os.path.isabs(m.group(1)) and os.path.isfile(m.group(1)), line
    assert line.endswith(ALONE) and "alone" in line
    if writes:
        assert "with your file-writing tool, not a shell command" in line


def verify(repo, *args, level="standard"):
    script = repo.parent / "skills" / "core-orchestrator" / "scripts" / "verify.py"
    return subprocess.run([sys.executable, str(script), "--level", level, "--root", str(repo), *args],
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
    assert len(r.stdout.splitlines()) <= 16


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
    assert {"task", "level", "skill", "reach", "decisions", "order", "names", "task_diff"} <= set(data)
    assert data["result"] in ("PASS", "FAIL") and set(data["base"]) == {"ref", "how"}
    for c in data["checks"]:
        assert set(c) == {"check", "command", "source", "status", "reason", "lines"}
        assert c["status"] in ("pass", "fail", "warn", "not-run", "none")
    assert [c["check"] for c in data["checks"]] == ["build", "type-check", "lint", "test"]


# ---- the task, level, reach, decisions and order checks ---------------------------------------------------------

BANK = '"""Bank."""\n\n\ndef _cents(text):\n    whole, _, frac = text.strip().partition(".")\n    return int(whole) * 100 + int(frac or "0")\n'
BANK_FIXED = BANK.replace('int(frac or "0")', 'int((frac + "0")[:2] or "0")')
TERMINAL = ('"""Terminal."""\n\n\ndef _minor_units(raw):\n    units, _, rest = str(raw).partition(".")\n'
            '    return int(units) * 100 + int(rest or 0)\n\n\ndef other():\n    return 1\n')
TERMINAL_FIXED = TERMINAL.replace("int(rest or 0)", 'int((rest + "0")[:2] or 0)')
GIVEN = {"src/bankfile.py": BANK, "src/terminal.py": TERMINAL}


def lines_of(out, name):
    return [l for l in out.splitlines() if l.startswith(name + ":")]


def reach_repo(tmp_path, not_same="none", level="standard"):
    repo = make_repo(tmp_path, GIVEN)
    write_task(repo, change_at="src/bankfile.py:6", level=level, not_same=not_same)
    return repo


def test_small_runs_the_tests_of_the_change(tmp_path):
    repo = make_repo(tmp_path, {"pytest.ini": "[pytest]\n", "tests/test_fees.py": "", "src/fees.py": ""})
    write(repo, "src/fees.py", "x = 1\n")
    out = verify(repo, "--dry-run", level="small").stdout
    assert "test: would run: python3 -m pytest tests/test_fees.py (pytest.ini)" in out


def test_no_task_file_fails(tmp_path):
    repo = make_repo(tmp_path, task=False)
    changed(repo)
    r = verify(repo)
    assert r.returncode == 1
    assert_fix(r.stdout, "task: FAIL: no .workbench-local/task.md;", writes=True)


def test_reach_repeat_in_another_file(tmp_path):
    repo = reach_repo(tmp_path)
    write(repo, "src/bankfile.py", BANK_FIXED)
    r = verify(repo)
    assert r.returncode == 1 and "reach: FAIL src/terminal.py:5 repeats" in r.stdout, r.stdout
    repo2 = reach_repo(tmp_path / "b" if (tmp_path / "b").mkdir() is None else None,
                       not_same="src/terminal.py:5 because the till sends cents already")
    write(repo2, "src/bankfile.py", BANK_FIXED)
    r = verify(repo2)
    assert r.returncode == 0 and "reach: ok" in r.stdout, r.stdout


def test_reach_both_fixed_and_unrelated_change(tmp_path):
    repo = reach_repo(tmp_path)
    write(repo, "src/bankfile.py", BANK_FIXED)
    write(repo, "src/terminal.py", TERMINAL_FIXED)
    assert verify(repo).returncode == 0
    (tmp_path / "b").mkdir()
    repo2 = reach_repo(tmp_path / "b")
    write(repo2, "src/bankfile.py", BANK_FIXED)
    write(repo2, "src/terminal.py", TERMINAL.replace("return 1", "return 2"))
    r = verify(repo2)
    assert r.returncode == 1 and "reach: FAIL src/terminal.py:5" in r.stdout


def test_level_below_the_floor(tmp_path):
    files = {f"src/f{i}.py": "x = 0\n" for i in range(3)}
    repo = make_repo(tmp_path, files)
    for i in range(3):
        write(repo, f"src/f{i}.py", "x = 1\n")
    r = verify(repo, level="small")
    assert r.returncode == 1 and "level: FAIL: the change needs at least standard (3 files, tests not counted)" in r.stdout
    (tmp_path / "b").mkdir()
    repo = make_repo(tmp_path / "b", {"src/a.py": "".join(f"x{i} = 0\n" for i in range(60))})
    write(repo, "src/a.py", "".join(f"x{i} = 1\n" for i in range(60)))
    r = verify(repo, level="small", )
    assert r.returncode == 1 and "level: FAIL" in r.stdout and "about 120 lines" in r.stdout
    (tmp_path / "c").mkdir()
    repo = make_repo(tmp_path / "c", {"src/a.py": "x = 0\n"})
    write(repo, "src/new.py", "".join(f"x{i} = 1\n" for i in range(60)))
    assert "level: FAIL" in verify(repo, level="small").stdout


def test_new_marker_warns_only(tmp_path):
    repo = make_repo(tmp_path, {"src/a.py": "def f(s):\n    return s\n"})
    write(repo, "src/a.py", 'def f(s):\n    return s.partition(".")\n')
    r = verify(repo, level="small")
    assert r.returncode == 0 and "level: WARN: the change now reads outside input (src/a.py:2, .partition()" in r.stdout


def test_level_set_by_the_person(tmp_path):
    files = {f"src/f{i}.py": "x = 0\n" for i in range(3)}
    repo = make_repo(tmp_path, files, task=False)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    earlier = {"result": "FIX", "head": head, "changed": {}, "floor": {"level": "standard", "reason": "3 files"},
               "request_sha256": gate_mod.request_sha("Tidy the module.")}
    write_task(repo, level="small (set by the person)", answers=["small"], log=[earlier])
    for i in range(3):
        write(repo, f"src/f{i}.py", "x = 1\n")
    r = verify(repo, level="small")
    assert "level: ok (set by the person)" in r.stdout and r.returncode == 0, r.stdout


def test_asked_row_without_an_answer_fails(tmp_path):
    repo = make_repo(tmp_path, task=False)
    ask = "ask: How is the date written? Recommended: ISO, because the receipts use it"
    write_task(repo, rows={"format": ask, "name": "n/a", "default": "n/a", "units": "n/a", "order": "n/a"})
    changed(repo)
    r = verify(repo)
    assert r.returncode == 1 and "decisions: FAIL: format was asked and not answered" in r.stdout


def uses_repo(tmp_path, old, new, caller="src/use.py", not_same="none"):
    files = {"src/lib.py": old, "src/use.py": "from lib import go\n\n\ndef run():\n    return go(1)\n",
             "tests/test_use.py": "from lib import go\n\n\ndef test_go():\n    assert go(1)\n"}
    repo = make_repo(tmp_path, files, task=False)
    write_task(repo, change_at="src/lib.py:2", not_same=not_same)
    write(repo, "src/lib.py", new)
    return repo


def test_uses_of_a_changed_definition(tmp_path):
    old = "def go(a):\n    return a\n"
    repo = uses_repo(tmp_path, old, "def renamed(a):\n    return a\n")
    r = verify(repo)
    assert r.returncode == 1 and "reach: FAIL src/use.py:5 uses go" in r.stdout
    assert "reach: WARN tests/test_use.py" in r.stdout
    (tmp_path / "b").mkdir()
    repo = uses_repo(tmp_path / "b", old, "def go(a, b=2):\n    return a\n")
    r = verify(repo)
    assert r.returncode == 0 and "reach: WARN src/use.py:5 uses go" in r.stdout
    (tmp_path / "c").mkdir()
    repo = uses_repo(tmp_path / "c", old, "def go(a, b):\n    return a\n")
    assert verify(repo).returncode == 1
    (tmp_path / "d").mkdir()
    repo = uses_repo(tmp_path / "d", old, "def renamed(a):\n    return a\n",
                     not_same="src/use.py because the caller is updated later; tests/test_use.py because it follows suit")
    r = verify(repo)
    assert "uses go" not in r.stdout and r.returncode == 0, r.stdout


def record(result, head, changed=None):
    return {"result": result, "head": head, "changed": changed or {}}


def test_order_code_before_the_first_gate_run(tmp_path):
    repo = make_repo(tmp_path, task=False)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    write_task(repo, log=[record("GO", head, {"a.py": "x" * 64})])
    changed(repo)
    r = verify(repo)
    assert r.returncode == 1 and "order: FAIL: code changed before the first gate.py run (a.py)" in r.stdout
    assert_fix(r.stdout, "order: FAIL: code changed before the first gate.py run (a.py)", writes=False)
    (tmp_path / "b").mkdir()
    repo = make_repo(tmp_path / "b", task=False)
    write_task(repo, log=[])
    changed(repo)
    assert_fix(verify(repo).stdout, "order: FAIL: no gate.py run is recorded;")


def test_order_code_written_while_ask_was_open(tmp_path):
    repo = make_repo(tmp_path, task=False)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    changed(repo)
    import hashlib
    sha = hashlib.sha256((repo / "a.py").read_bytes()).hexdigest()
    write_task(repo, log=[record("ASK", head), record("GO", head, {"a.py": sha})])
    r = verify(repo)
    assert r.returncode == 1 and "order: FAIL: code written while GATE: ASK was open (a.py)" in r.stdout
    (tmp_path / "b").mkdir()
    repo = make_repo(tmp_path / "b", task=False)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    write_task(repo, log=[record("GO", head)])
    write(repo, "a.py", "x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "by the person")
    head2 = git(repo, "rev-parse", "HEAD").stdout.strip()
    with open(repo / ".workbench-local" / "gate.json", "a") as f:
        f.write(json.dumps(record("GO", head2)) + "\n")
    write(repo, "b.py", "y = 1\n")
    r = verify(repo, "--base", "HEAD")
    assert "order: ok" in r.stdout, r.stdout


def test_pass_moves_the_task_files(tmp_path):
    repo = make_repo(tmp_path)
    changed(repo)
    r = verify(repo)
    assert r.returncode == 0 and "task: moved to .workbench-local/tasks/" in r.stdout
    tasks = sorted(p.name for p in (repo / ".workbench-local" / "tasks").iterdir())
    assert len(tasks) == 2 and tasks[0].endswith(".gate.json") and tasks[1].endswith(".md") or tasks[0].endswith(".md")
    assert not (repo / ".workbench-local" / "task.md").exists()
    r = verify(repo)
    assert r.returncode == 0 and "moved by an earlier VERIFY: PASS" in r.stdout, r.stdout


def test_workbench_local_is_not_a_changed_path_and_is_grepped(tmp_path):
    repo = make_repo(tmp_path)
    changed(repo)
    data = json.loads(verify(repo, "--json", "--dry-run").stdout)
    assert not [p for p in data["changed"] if p.startswith(".workbench-local")]
    (tmp_path / "b").mkdir()
    repo = make_repo(tmp_path / "b")
    changed(repo)
    with open(repo / ".workbench-local" / "task.md", "a") as f:
        f.write(ASSIGN)
    r = verify(repo)
    assert r.returncode == 1 and "secret-assignment" in r.stdout
    (tmp_path / "c").mkdir()
    repo = make_repo(tmp_path / "c", {".gitignore": ".workbench-local/\n"})
    changed(repo)
    with open(repo / ".workbench-local" / "task.md", "a") as f:
        f.write(ASSIGN)
    assert "secret-assignment" not in verify(repo).stdout


# ---- the sizing checks: the task's diff, skill, names and the checks outside git (sizing-spec 4.8) -----------------

BR = {"docs/brand/profile.md": "# Profile\n", "docs/brand/voice.md": "# Voice\n", "README.md": "# Hi\n",
      "src/a.py": "def f():\n    return 1\n", "docs/product/backlog.md": "# B\n"}
REQ = "Tighten the tagline in the brand profile."


def sized(tmp_path, change_at, skill, files=None, extra=None, level="small", request=REQ, code=False, pre=None,
          ignore=True, lines=3):
    """A git project with a fake skills folder, and one real gate.py run for the task: returns the repo."""
    repo = gate_make_repo(tmp_path, dict(files or BR), extra=extra, ignore=ignore)
    for name, text in (pre or {}).items():
        write(repo, name, text)
    r = gate_run(repo, task_text(change_at, request=request, level=level, skill=skill, code=code, lines=lines))
    assert r.returncode == 0, r.stdout
    return repo


def test_docs_only_change_runs_no_command(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md", "brand-profile")
    write(repo, "AGENTS.md", agents([("Build", py("print(1)")), ("Lint", py("print(2)"))]))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "declare")
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    r = verify(repo, level="small")
    assert "build: not run (no code changed)" in r.stdout and "lint: not run (no code changed)" in r.stdout
    assert "test: not run (no code changed)" in r.stdout and r.returncode == 0, r.stdout


def test_ignored_docs_skill_fail(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md", "brand-profile",
                 files={**BR, ".gitignore": ".workbench-local/\ndocs/brand/\n"}, ignore=False)
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    write(repo, "docs/brand/voice.md", "# Voice\nnew\n")
    r = verify(repo, level="small")
    assert r.returncode == 1
    assert_fix(r.stdout, "skill: FAIL docs/brand/voice.md is written by brand-voice, not brand-profile:")
    assert "skill: FAIL docs/brand/profile.md" not in r.stdout


def fake_check(tmp_path, body):
    script = tmp_path / "skills" / "brand-profile" / "scripts" / "check_profile.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(body, encoding="utf-8")
    return script


def test_names_fail_shows_no_keyword(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md, docs/brand/voice.md", "none", level="standard",
                 files={**BR, ".gitignore": ".workbench-local/\ndocs/brand/\n"}, ignore=False)
    fake_check(tmp_path, "import json, sys\nprint(json.dumps({'exposed': [{'line': 3, 'topic': 'clients'}], "
                         "'ok': False}))\nsys.exit(1)\n")
    write(repo, "docs/brand/voice.md", "# Voice\nAcme Corp is our client.\n")
    r = verify(repo, level="standard")
    assert r.returncode == 1
    assert "names: FAIL docs/brand/voice.md: line 3 (clients)" in r.stdout and "Acme" not in r.stdout


def test_change_at_none_passes_and_moves(tmp_path):
    repo = gate_make_repo(tmp_path, dict(BR))
    ok = "none: brand-voice does not fit, because the request only asks a question"
    r = gate_run(repo, task_text("none", level="small", skill=ok, code=False))
    assert r.returncode == 1, r.stdout
    r = gate_run(repo, task_text("none", level="small", skill=ok, code=False))
    assert r.returncode == 0, r.stdout
    r = verify(repo, level="small")
    assert r.returncode == 0 and r.stdout.splitlines()[0] == "VERIFY: PASS", r.stdout
    assert "task: moved to .workbench-local/tasks/" in r.stdout and not (repo / ".workbench-local/task.md").exists()


def test_backlog_update_is_covered(tmp_path):
    repo = sized(tmp_path, "src/a.py:2, docs/product/backlog.md", "eng-implement", code=True)
    write(repo, "src/a.py", "def f():\n    return 2\n")
    write(repo, "docs/product/backlog.md", "# B\n- done\n")
    r = verify(repo, level="small")
    assert "skill: ok" in r.stdout and r.returncode == 0, r.stdout


def test_none_with_a_covered_path(tmp_path):
    repo = sized(tmp_path, "README.md", "none")
    write(repo, "README.md", "# Hi there\n")
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    r = verify(repo, level="small")
    assert r.returncode == 1
    assert_fix(r.stdout, "skill: FAIL docs/brand/profile.md is written by brand-profile, not none:")


def task_diff_of(repo, level="small"):
    return json.loads(verify(repo, "--json", level=level).stdout)["task_diff"]


def test_earlier_work_is_not_this_task(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md", "brand-profile", pre={"docs/brand/voice.md": "# Voice\nbefore\n"})
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    r = verify(repo, level="small")
    assert "docs/brand/voice.md" not in task_diff_of(repo)
    assert "order: WARN" not in r.stdout and "skill: ok" in r.stdout and r.returncode == 0, r.stdout


AGENTS_SKILLS = {"core-agents-md": dict(area="core", desc="Writes AGENTS.md.", outputs=["AGENTS.md"]),
                 "core-project-init": dict(area="core", desc="Starts a project.", outputs=["AGENTS.md"])}


def test_dirty_agents_md(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md", "brand-profile", files={**BR, "AGENTS.md": "# A\n"},
                 extra=AGENTS_SKILLS, pre={"AGENTS.md": "# A dirty\n"})
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    r = verify(repo, level="small")
    assert "AGENTS.md" not in task_diff_of(repo)
    assert "skill: ok" in r.stdout and "order: WARN" not in r.stdout, r.stdout
    write(repo, "AGENTS.md", "# A dirty again\n")
    r = verify(repo, level="small")
    assert "order: WARN: AGENTS.md were changed before the first gate.py run; only what changed after it is " \
        "counted as this task's" in r.stdout
    assert_fix(r.stdout, "skill: FAIL AGENTS.md is written by core-agents-md, core-project-init, not brand-profile:")


def test_capped_diff_reads_change_at_only(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md", "brand-profile")
    path = repo / ".workbench-local" / "gate.json"
    rec = json.loads(path.read_text().splitlines()[0])
    rec["files_capped"] = True
    path.write_text(json.dumps(rec) + "\n")
    write(repo, "docs/brand/voice.md", "# Voice\nnew\n")
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    assert task_diff_of(repo) == ["docs/brand/profile.md"]


def test_code_fields_in_the_task_line(tmp_path):
    repo = make_repo(tmp_path, {"src/a.py": "x = 1\n"}, task=False)
    text = ("# Task\nRequest: Fix it.\nChange at: src/a.py:1\nEffects: none\nChanges a decision: no\nLevel: standard\n"
            "Skill: none\nLines: 2\nNot the same: none\n")
    write(repo, ".workbench-local/task.md", text)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    write(repo, ".workbench-local/gate.json", json.dumps({"result": "GO", "head": head, "changed": {}}) + "\n")
    write(repo, "src/a.py", "x = 2\n")
    assert "task: FAIL: Decisions: missing" in verify(repo).stdout


def test_committed_during_the_task(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md", "brand-profile")
    write(repo, "docs/brand/voice.md", "# Voice\ncommitted\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "mid-task")
    assert "docs/brand/voice.md" in task_diff_of(repo)


def test_outside_git(tmp_path):
    install_skills(tmp_path)
    p = tmp_path / "p"
    (p / "docs" / "brand").mkdir(parents=True)
    write(p, "docs/brand/profile.md", "# Profile\n")
    write(p, "docs/brand/voice.md", "# Voice\n")
    r = gate_run(p, task_text("docs/brand/profile.md", request=REQ, level="small", skill="brand-profile", code=False))
    assert r.returncode == 0, r.stdout
    write(p, "docs/brand/profile.md", "# Profile\nnew\n")
    write(p, "docs/brand/voice.md", "# Voice\nnew\n")
    r = verify(p, level="small")
    assert r.returncode == 1, r.stdout
    assert "build: not run (not a git work tree)" in r.stdout and "security: not run (not a git work tree)" in r.stdout
    assert "skill: FAIL docs/brand/voice.md is written by brand-voice, not brand-profile" in r.stdout


def test_names_not_applicable(tmp_path):
    repo = sized(tmp_path, "docs/brand/voice.md", "brand-voice", files={"docs/brand/voice.md": "# V\n"})
    write(repo, "docs/brand/voice.md", "# V\nnew\n")
    assert "names: n/a (no docs/brand/profile.md)" in verify(repo, level="small").stdout


def test_names_script_outside_the_skills_folder(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md", "brand-profile")
    outside = tmp_path / "elsewhere.py"
    outside.write_text("print('{}')\n")
    script = tmp_path / "skills" / "brand-profile" / "scripts" / "check_profile.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(outside, script)
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    assert "names: WARN: could not run (the script is outside the skills folder)" in verify(repo, level="small").stdout


def test_names_script_missing_and_failing(tmp_path):
    repo = sized(tmp_path, "docs/brand/profile.md", "brand-profile")
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    assert "names: n/a (brand-profile is not installed)" in verify(repo, level="small").stdout
    fake_check(tmp_path, "import sys\nsys.exit(3)\n")
    assert "names: WARN: could not run (docs/brand/profile.md: exit 3)" in verify(repo, level="small").stdout
    fake_check(tmp_path, "print('{\"exposed\": [], \"ok\": true}')\n")
    assert "names: ok" in verify(repo, level="small").stdout


def test_open_logs_are_not_the_last_moved_pair(tmp_path):
    repo = make_repo(tmp_path, task=False)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    folder = repo / ".workbench-local" / "tasks"
    folder.mkdir(parents=True)
    (folder / "2026-12-04-1-open.gate.json").write_text(json.dumps({"result": "GO", "head": head, "changed": {}}) + "\n")
    (folder / "2026-12-04-1-open.md").write_text("# Task\n")
    changed(repo)
    r = verify(repo)
    assert_fix(r.stdout, "task: FAIL: no .workbench-local/task.md;", writes=True)


# ---- review C1: B1 (d) and the WARN, M1, minors 9 and 14 ----------------------------------------------------------

def test_mismatch_prints_the_task_fail_and_moves_nothing(tmp_path):
    repo = sized(tmp_path, "src/a.py:2", "eng-implement", code=True, lines=2)
    write(repo, "src/a.py", "def f():\n    return 2\n")
    write(repo, ".workbench-local/task.md", task_text("docs/brand/profile.md", request="Another request.",
                                                       level="small", skill="brand-profile", code=False))
    r = verify(repo, level="small")
    assert r.returncode == 1
    assert_fix(r.stdout, "task: FAIL: the task file is for another request than gate.json;")
    assert "skill:" not in r.stdout
    assert (repo / ".workbench-local" / "task.md").is_file() and (repo / ".workbench-local" / "gate.json").is_file()
    assert not (repo / ".workbench-local" / "tasks").exists()


def test_closed_unverified_warns_in_verify(tmp_path):
    repo = sized(tmp_path, "docs/brand/voice.md", "brand-voice")
    write(repo, "docs/brand/voice.md", "# Voice\nnew\n")
    r = gate_run(repo, task_text("docs/brand/profile.md", request="Tweak the profile intro.", level="small",
                                 skill="brand-profile", code=False, answers=["new request"]))
    assert r.returncode == 0, r.stdout
    name = next(p.name for p in (repo / ".workbench-local" / "tasks").iterdir())
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    r = verify(repo, level="small")
    assert f"task: WARN: the earlier request ({name}) was closed unverified: docs/brand/voice.md" in r.stdout
    assert r.returncode == 0 and "VERIFY: PASS" in r.stdout, r.stdout


def test_generated_files_do_not_count(tmp_path):
    repo = sized(tmp_path, "src/a.py:2", "eng-implement", code=True, lines=2)
    write(repo, "src/a.py", "def f():\n    return 2\n")
    write(repo, "src/__pycache__/a.cpython-312.pyc", "x")
    write(repo, "src/__pycache__/b.cpython-312.pyc", "y")
    write(repo, ".coverage", "z")
    write(repo, ".pytest_cache/v/cache/lastfailed", "{}")
    r = verify(repo, "--json", level="small")
    data = json.loads(r.stdout)
    assert "level: ok" in data["level"]["lines"][0] and data["order"]["lines"] == ["order: ok"], r.stdout
    assert data["task_diff"] == ["src/a.py"] and data["result"] == "PASS"


def test_generated_files_before_the_first_run(tmp_path):
    repo = gate_make_repo(tmp_path, dict(BR))
    write(repo, "src/__pycache__/a.cpython-312.pyc", "x")
    r = gate_run(repo, task_text("src/a.py:2", request=REQ, level="small", skill="eng-implement", lines=2))
    assert r.returncode == 0, r.stdout
    write(repo, "src/a.py", "def f():\n    return 2\n")
    r = verify(repo, level="small")
    assert "order: ok" in r.stdout and "level: ok" in r.stdout and r.returncode == 0, r.stdout


def test_dot_slash_path_agrees_with_verify(tmp_path):
    repo = gate_make_repo(tmp_path, dict(BR))
    r = gate_run(repo, task_text("./docs/brand/profile.md", request=REQ, level="small", skill="brand-profile",
                                 code=False))
    assert r.returncode == 0, r.stdout
    write(repo, "docs/brand/profile.md", "# Profile\nnew\n")
    r = verify(repo, level="small")
    assert "skill: ok" in r.stdout and r.returncode == 0, r.stdout


def test_last_moved_pair_is_by_number_not_by_text(tmp_path):
    repo = make_repo(tmp_path, task=False)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    folder = repo / ".workbench-local" / "tasks"
    folder.mkdir(parents=True)
    for n in (2, 10):
        (folder / f"2026-12-04-{n}.gate.json").write_text(json.dumps({"result": "GO", "head": head, "changed": {}})
                                                         + "\n")
        (folder / f"2026-12-04-{n}.md").write_text(TASK.format(request=f"Request {n}.", change_at="none",
                                                                level="small", not_same="none", rows=""))
    changed(repo)
    r = verify(repo, level="small")
    assert "2026-12-04-10.md, moved by an earlier VERIFY: PASS" in r.stdout, r.stdout


def test_a_deleted_brand_file_is_not_checked_for_names(tmp_path):
    import verify as verify_mod

    repo = tmp_path / "p"
    write(repo, "docs/brand/profile.md", "# Profile\n")
    install_skills(tmp_path)
    fake_check(tmp_path, "import sys\nsys.exit(2)\n")
    out = verify_mod.names_check(str(repo), ["docs/brand/voice.md"], str(tmp_path / "skills"))
    assert out == {"status": "ok", "lines": ["names: n/a (no brand or post file changed)"]}
