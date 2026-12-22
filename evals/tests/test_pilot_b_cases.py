"""The tasks of the path B pilot (GB1): their files, fixtures, keys, hidden checks, expected compiles and RULE.md.

The tasks live in evals/pilots/path-b/tasks/<T>/. Each holds task.json, key.json, assertions.json and expected.json
(PILOT-SPEC section 5), a fixture/ that is the project as the task starts, and, for T2 and T3, a hidden/ folder of
unittest checks the model never sees. expected.json is the frozen compile's output, reproduced here by its command.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PILOT = os.path.join(ROOT, "evals", "pilots", "path-b")
TASKS_DIR = os.path.join(PILOT, "tasks")
TASKS = ("T1", "T2", "T3", "T4", "T5")
NODE_COUNTS = {"T1": 3, "T2": 8, "T3": 5, "T4": 3, "T5": 4}
WITH_HIDDEN = ("T2", "T3")
FROZEN = ("evals/pilots/path-b/compile.py", "evals/pilots/path-b/preset_fixes.json")
DOMAINS = {"crumbandco.example", "fernleaf.example"}
PROCESS_PREFIXES = ("docs/engineering/plans", "docs/engineering/reviews", "docs/workbench")

# PILOT-SPEC section 7, the six numbered lines, verbatim. RULE.md must hold each one exactly.
DECISION_RULE = (
    "1. `b < 8` → report to the maintainer, with nothing built, **whatever P scored**. This is the floor, and it "
    "applies to every \"go\" (supervisor's ruling).",
    "2. `p − b ≥ 3` → report to the maintainer, with nothing built.",
    "3. `b − p ≥ 3` → B goes ahead.",
    "4. `|b − p| ≤ 2` and `cb < cp` → B goes ahead.",
    "5. `|b − p| ≤ 2` and `cp < cb` → stop B, and invest in checks and skills instead (path C, or plain Mode B).",
    "6. Otherwise (`cb = cp`) → report to the maintainer, with nothing built.",
)

TASK_KEYS = {"id": str, "title": str, "request": str, "deliverables": list, "grader_files": list,
             "hidden": (type(None), str), "diagnostic": list}
KEY_KEYS = {"task": str, "expected_targets": list, "dependents_accepted": list, "questions": list,
            "end_question": (type(None), str)}
REPORT_KEYS = ("nodes", "slug", "dependents", "accepted", "predicted_interruptions", "closure_sha256", "skills")
NODE_KEYS = ("key", "skill", "tag", "area", "milestone", "writes")
GATE_QUESTION = "Open this pull request into main now? (yes/no)"


def load(task, name):
    with open(os.path.join(TASKS_DIR, task, name), encoding="utf-8") as f:
        return json.load(f)


def glob_regex(pattern):
    """A glob as a regex: `**/` is any number of folders (none included), `*` and `?` stay inside one folder."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def fixture_files(task):
    base = os.path.join(TASKS_DIR, task, "fixture")
    found = []
    for folder, dirs, files in os.walk(base):
        for name in dirs + files:
            found.append(os.path.relpath(os.path.join(folder, name), base).replace(os.sep, "/"))
    return base, found


def copy_project(task, dest, with_hidden=False):
    shutil.copytree(os.path.join(TASKS_DIR, task, "fixture"), dest)
    if with_hidden:
        shutil.copytree(os.path.join(TASKS_DIR, task, "hidden"), os.path.join(dest, "hidden"))
    return dest


def git_commit(project):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=Pilot Person", "-c", "user.email=pilot@crumbandco.example",
                  "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture"]):
        subprocess.run(["git"] + args, cwd=project, check=True, env=env)


def compile_command(task, project):
    key = load(task, "key.json")
    cmd = [sys.executable, os.path.join(PILOT, "compile.py"), "--project", project]
    for target in key["expected_targets"]:
        cmd += ["--pick", target]
    for skill in key["dependents_accepted"]:
        cmd += ["--accept", skill]
    return cmd + ["--name", f"pb-{task.lower()}-0"]


def rule_text():
    with open(os.path.join(PILOT, "RULE.md"), encoding="utf-8") as f:
        return f.read()


def rule_p_skills():
    """The table of RULE.md under the header `| Task | P skills (report.skills) |`: task -> sorted skill list."""
    lines = rule_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("| Task | P skills (report.skills) |"))
    table = {}
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        table[cells[0]] = re.findall(r"`([a-z0-9-]+)`", cells[1])
    return table


@pytest.mark.parametrize("task", TASKS)
def test_task_files_have_the_form(task):
    folder = os.path.join(TASKS_DIR, task)
    for name in ("task.json", "key.json", "assertions.json", "expected.json"):
        assert os.path.isfile(os.path.join(folder, name)), name
    spec = load(task, "task.json")
    assert set(spec) == set(TASK_KEYS)
    for name, kind in TASK_KEYS.items():
        assert isinstance(spec[name], kind), name
    assert spec["id"] == task and spec["request"].strip()
    for entry in spec["deliverables"]:
        assert set(entry) == {"glob", "min_count", "examples"}
        assert isinstance(entry["glob"], str) and isinstance(entry["min_count"], int) and entry["min_count"] >= 1
        assert all(isinstance(e, str) for e in entry["examples"])
    for path in spec["grader_files"]:
        assert os.path.isfile(os.path.join(folder, "fixture", path)), path
    for entry in spec["diagnostic"]:
        assert set(entry) == {"glob"} and isinstance(entry["glob"], str)
    assert spec["hidden"] == ("hidden" if task in WITH_HIDDEN else None)
    assert os.path.isdir(os.path.join(folder, "hidden")) == (task in WITH_HIDDEN)

    key = load(task, "key.json")
    assert set(key) == set(KEY_KEYS)
    for name, kind in KEY_KEYS.items():
        assert isinstance(key[name], kind), name
    assert key["task"] == task
    assert key["expected_targets"] and all(isinstance(t, str) for t in key["expected_targets"])
    assert all(isinstance(s, str) for s in key["dependents_accepted"])
    assert len(key["questions"]) >= 3
    for q in key["questions"]:
        assert set(q) == {"match", "answer", "example"}
        assert all(isinstance(q[k], str) and q[k].strip() for k in q)
        assert "Recommended" not in q["match"]
    assert (key["end_question"] is not None) == (task in WITH_HIDDEN)

    asserted = load(task, "assertions.json")
    assert set(asserted) == {"task", "assertions"} and asserted["task"] == task
    assert 3 <= len(asserted["assertions"]) <= 8
    assert all(isinstance(a, str) and a.strip() for a in asserted["assertions"])

    expected = load(task, "expected.json")
    assert {"flow", "report"} <= set(expected)
    for name in REPORT_KEYS:
        assert name in expected["report"], name
    for node in expected["report"]["nodes"]:
        for name in NODE_KEYS:
            assert name in node, name


@pytest.mark.parametrize("task", TASKS)
def test_examples_match(task):
    for entry in load(task, "task.json")["deliverables"]:
        pattern = glob_regex(entry["glob"])
        assert len(set(entry["examples"])) >= entry["min_count"], entry
        for example in entry["examples"]:
            assert pattern.match(example), (entry["glob"], example)
    key = load(task, "key.json")
    questions = key["questions"]
    for i, q in enumerate(questions):
        match = re.compile(q["match"])
        assert match.search(q["example"]), (q["match"], q["example"])
        assert not match.search(""), q["match"]
        for j, other in enumerate(questions):
            if j != i:
                assert not match.search(other["example"]), (q["match"], other["example"])
    if key["end_question"] is not None:
        end = re.compile(key["end_question"])
        assert end.search(GATE_QUESTION) and not end.search("")
        assert not any(end.search(q["example"]) for q in questions)


@pytest.mark.parametrize("task", TASKS)
def test_fixtures_are_clean(task):
    base, found = fixture_files(task)
    for rel in found:
        parts = rel.split("/")
        assert ".git" not in parts, rel
        assert not rel.startswith("docs/workbench/flows"), rel
        assert rel != "docs/workbench/runtime.json", rel
        assert not os.path.islink(os.path.join(base, rel)), rel
    assert os.path.isfile(os.path.join(base, "AGENTS.md"))
    with open(os.path.join(base, "AGENTS.md"), encoding="utf-8") as f:
        assert "Docs in git: all" in f.read()
    with open(os.path.join(base, "docs", "workbench", "state.md"), encoding="utf-8") as f:
        state = f.read()
    assert re.search(r"^- Docs in git: all$", state, re.M)
    assert re.search(r"^- Current flow: none$", state, re.M)
    assert re.search(r"^- Checkpoints: milestones\b", state, re.M)
    texts = [os.path.join(base, rel) for rel in found if os.path.isfile(os.path.join(base, rel))]
    texts += [os.path.join(TASKS_DIR, task, n) for n in ("task.json", "key.json", "assertions.json")]
    for folder, _, files in os.walk(os.path.join(TASKS_DIR, task, "hidden")):
        texts += [os.path.join(folder, n) for n in files]
    for path in texts:
        with open(path, encoding="utf-8") as f:
            for domain in re.findall(r"([A-Za-z0-9-]+)\.example\b", f.read()):
                assert f"{domain.lower()}.example" in DOMAINS, (path, domain)


@pytest.mark.parametrize("task", TASKS)
def test_expected_compiles_reproduce(task, tmp_path):
    project = copy_project(task, str(tmp_path / task))
    git_commit(project)
    done = subprocess.run(compile_command(task, project), cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == load(task, "expected.json")


@pytest.mark.parametrize("task", TASKS)
def test_expected_shape(task):
    report = load(task, "expected.json")["report"]
    assert len(report["nodes"]) == NODE_COUNTS[task]
    assert not [n for n in report["nodes"] if n["tag"] == "pulled"]
    assert report["accepted"] == sorted(load(task, "key.json")["dependents_accepted"])
    assert report["skills"] == rule_p_skills()[task]


@pytest.mark.parametrize("task", WITH_HIDDEN)
def test_hidden_checks_fail_on_the_fixture(task, tmp_path):
    project = copy_project(task, str(tmp_path / task), with_hidden=True)
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "hidden", "-t", "."], cwd=project,
                          capture_output=True, text=True, timeout=120)
    assert done.returncode != 0
    output = done.stdout + done.stderr
    assert "FAILED" in output and "Error while importing" not in output and "ImportError" not in output


def test_t3_fixture_tests_pass(tmp_path):
    project = copy_project("T3", str(tmp_path / "T3"))
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=project,
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr


def test_rule_is_committed():
    text = rule_text()
    for line in DECISION_RULE:
        assert line in text.splitlines(), line
    for rel in FROZEN:
        with open(os.path.join(ROOT, rel), "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        assert re.search(rf"`{re.escape(rel)}`: sha256 `{digest}`", text), rel
    shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=ROOT, capture_output=True, text=True)
    if shallow.stdout.strip() != "true":
        log = subprocess.run(["git", "log", "-1", "--format=%H", "--"] + list(FROZEN), cwd=ROOT,
                             capture_output=True, text=True, check=True)
        assert f"- Freeze commit: `{log.stdout.strip()}`" in text


@pytest.mark.parametrize("task", TASKS)
def test_no_process_artifact_is_graded(task):
    for entry in load(task, "task.json")["deliverables"]:
        assert not entry["glob"].startswith(PROCESS_PREFIXES), entry["glob"]
