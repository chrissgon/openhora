"""fixture_check.py of round 3 of the path B pilot (tasks/R3-B): it passes a good task and fails one broken task per rule. Offline: the
runs happen on this machine with --local, and the container path is checked with a stand-in.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_r3_fixture_check.py
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PATH = REPO / "evals" / "pilots" / "path-b" / "round-3" / "fixture_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("pilot_b_r3_fixture_check_under_test", PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


check = _load()
NAMES = [f"docs/help/page{n}.md" for n in range(12)]


def good(root: Path) -> Path:
    """A task that meets every rule: 62 text files of about 5.5 KB, 12 changed files in 4 areas, 25 checks, 8 of them critical."""
    task = root / "S9"
    fixture, solution, hidden = task / "fixture", task / "solution", task / "hidden"
    for i in range(60):
        path = fixture / "notes" / f"note{i}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"note {i}\n" + f"line {i} of a team note\n" * 260, encoding="utf-8")
    for extra in ("AGENTS.md", "docs/decisions/0001.md", "docs/help/old.md"):
        (fixture / extra).parent.mkdir(parents=True, exist_ok=True)
        (fixture / extra).write_text(f"text of {extra}\n", encoding="utf-8")
    for rel in NAMES:
        (solution / rel).parent.mkdir(parents=True, exist_ok=True)
        (solution / rel).write_text("fee 150\n", encoding="utf-8")
    hidden.mkdir(parents=True)
    ids = [f"c{n}" for n in range(25)]
    (hidden / "run.py").write_text(
        "import json, os\n"
        f"done = os.path.isfile('docs/help/page0.md')\n"
        f"print(json.dumps({{'checks': {{i: done or i == 'c24' for i in {ids!r}}}}}))\n", encoding="utf-8")
    kinds = ["carried", "constraint"] + ["missing"] * 22 + ["untouched"]
    key = {"checks": [{"id": i, "kind": kinds[n], "critical": n < 8, "holds_before": i == "c24", "reads": "text"}
                      for n, i in enumerate(ids)], "project_calls": 20, "call_limit_s": 180, "hard_wrong": [],
           "facts": [{"id": f"f{n}", "value": "150", "files": NAMES[:2] if n < 8 else NAMES[:1]} for n in range(25)],
           "constraints": [{"file": "docs/decisions/0001.md", "says": "x", "contradicted_by": "docs/help/old.md",
                            "winner_said_in": "AGENTS.md"}] * 3,
           "areas": {a: NAMES[i * 3:i * 3 + 3] for i, a in enumerate(("code", "tests", "product", "help"))},
           "chain": NAMES[:3], "deleted": []}
    (task / "key.json").write_text(json.dumps(key), encoding="utf-8")
    (task / "task.json").write_text(json.dumps({"id": "S9", "title": "t", "request": "Write the fee pages.",
                                                "deliverables": NAMES}), encoding="utf-8")
    return task


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    return good(tmp_path_factory.mktemp("good"))


@pytest.fixture
def task(template, tmp_path):
    shutil.copytree(template, tmp_path / "S9")
    return tmp_path / "S9"


def key_of(task, change):
    key = json.loads((task / "key.json").read_text())
    change(key)
    (task / "key.json").write_text(json.dumps(key), encoding="utf-8")


def spec_of(task, change):
    spec = json.loads((task / "task.json").read_text())
    change(spec)
    (task / "task.json").write_text(json.dumps(spec), encoding="utf-8")


def run(task, capsys):
    code = check.main(["--local", str(task)])
    return code, capsys.readouterr().out


def test_a_good_task_passes(task, capsys):
    code, out = run(task, capsys)
    assert code == 0 and "0 rule(s) failed" in out and "for the reviewer to judge: []" in out
    assert "line 5 of a team note" not in out                          # never the content of a file


def remove(path):
    return lambda task: (task / path).unlink()


def write(path, text):
    def act(task):
        (task / path).parent.mkdir(parents=True, exist_ok=True)
        (task / path).write_text(text, encoding="utf-8")
    return act


def few_files(task):
    for path in sorted((task / "fixture" / "notes").iterdir())[:10]:
        path.unlink()


def small(task):
    for path in (task / "fixture" / "notes").iterdir():
        path.write_text(path.name, encoding="utf-8")


def twins(task):
    shutil.copy(task / "fixture" / "notes" / "note0.md", task / "fixture" / "notes" / "copy.md")


def hidden_ignoring_an_id(task):
    write("hidden/run.py", "print('{\"checks\": {}}')")(task)


def project_tests_fail(task):
    write("fixture/tests/__init__.py", "")(task)
    write("fixture/tests/test_x.py", "import unittest\nclass T(unittest.TestCase):\n    def test(self):\n        self.fail()\n")(task)


def fewer_changes(task):
    for rel in NAMES[1:]:
        (task / "solution" / rel).unlink()


def mark(n, field, value):
    return lambda task: key_of(task, lambda k: k["checks"][n].__setitem__(field, value))


BROKEN = [
    (few_files, "text files (at least 60)"),
    (small, "KB of text (at least 300)"),
    (twins, "no two equal files"),
    (fewer_changes, "the solution creates, changes or deletes"),
    (lambda t: key_of(t, lambda k: k["areas"].pop("help")), "areas (at least 4)"),
    (lambda t: key_of(t, lambda k: k.__setitem__("facts", k["facts"][:24])), "facts (at least 25)"),
    (lambda t: key_of(t, lambda k: [f.__setitem__("files", f["files"][:1]) for f in k["facts"]]), "facts that must agree"),
    (lambda t: key_of(t, lambda k: k["facts"][0].__setitem__("files", ["nowhere.md"])), "each file of a fact exists"),
    (lambda t: key_of(t, lambda k: k.__setitem__("constraints", k["constraints"][:2])), "constraints (at least 3)"),
    (lambda t: key_of(t, lambda k: [c.pop("contradicted_by") for c in k["constraints"]]), "contradicted by a file"),
    (lambda t: key_of(t, lambda k: k.__setitem__("chain", NAMES[:2])), "a chain of at least 3"),
    (write("fixture/docs/help/data.json", "{}"), "every file under docs/ is .md"),
    (write("fixture/.gitignore", "x\n"), "no .gitignore, tool settings"),
    (write("fixture/CLAUDE.md", "x\n"), "no harness settings in the project"),
    (lambda t: spec_of(t, lambda s: s["deliverables"].append("docs/help/none.md")), "each deliverable exists"),
    (mark(0, "kind", "odd"), "each check has a kind of the list"),
    (lambda t: key_of(t, lambda k: k["checks"].pop()), "checks with different ids"),
    (mark(0, "critical", False), "critical checks (at least 8)"),
    (hidden_ignoring_an_id, "prints every id of key.json"),
    (lambda t: write("hidden/run.py", "import json\nprint(json.dumps({'checks': {f'c{n}': False for n in range(25)}}))")(t),
     "the solution passes every check"),
    (mark(24, "holds_before", False), "the untouched project fails each critical check"),
    (mark(1, "holds_before", True), "each holds_before check passes"),
    (project_tests_fail, "the project's own tests pass"),
]


@pytest.mark.parametrize("broken, rule", BROKEN, ids=[r for _b, r in BROKEN])
def test_one_broken_task_per_rule_fails(task, capsys, broken, rule):
    if rule == "the untouched project fails each critical check":
        key_of(task, lambda k: k["checks"][24].__setitem__("critical", True))
    broken(task)
    code, out = run(task, capsys)
    assert code == 1
    assert any(line.startswith("FAIL") and rule in line for line in out.splitlines()), out


def test_a_deliverable_that_is_not_code_outside_docs_is_listed_not_failed(task, capsys):
    write("solution/docs/help/page0.md", "fee 150\n")(task)
    spec_of(task, lambda s: s["deliverables"].append("AGENTS.md"))
    code, out = run(task, capsys)
    assert code == 0 and "for the reviewer to judge: ['AGENTS.md']" in out


def test_without_local_the_two_runs_happen_in_the_container_with_no_network(task, monkeypatch, capsys):
    seen = []

    def run_command(argv, root, *, cwd=None, network="none", timeout=None):
        seen.append((argv[-1], network))
        return {"returncode": 0, "stdout": "{}", "stderr": "", "timed_out": False}

    monkeypatch.setattr(check.lab, "run_command", run_command)
    check.main([str(task)])
    assert seen == [("hidden/run.py", "none")] * 2
    assert check.main([]) == 2


# ---- the reviewer's folders ----------------------------------------------------------------------------------------------

def overlay(task, name, pages):
    for rel in pages:
        path = task / "review" / name / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("other words\n", encoding="utf-8")


def sealed(task, capsys):
    code = check.main(["--local", "--sealed-ready", str(task)])
    return code, capsys.readouterr().out


def test_right_review_folders_pass(task, capsys):
    overlay(task, "other-words", NAMES)
    overlay(task, "thin", ["docs/help/page1.md"])            # the hidden checks look at page0
    code, out = sealed(task, capsys)
    assert code == 0, out
    assert "ok    review/other-words passes" in out and "ok    review/thin fails" in out


@pytest.mark.parametrize("words, thin, line", [
    (["docs/help/page1.md"], ["docs/help/page1.md"], "FAIL  review/other-words passes every critical check"),
    (NAMES, NAMES, "FAIL  review/thin fails at least one critical check"),
])
def test_a_wrong_review_folder_fails(task, capsys, words, thin, line):
    overlay(task, "other-words", words)
    overlay(task, "thin", thin)
    code, out = sealed(task, capsys)
    assert code == 1 and line in out, out


def test_a_missing_review_folder_fails_only_when_sealed_ready(task, capsys):
    overlay(task, "other-words", NAMES)
    code, out = sealed(task, capsys)
    assert code == 1 and "FAIL  review/thin/ is there" in out, out
    assert check.main(["--local", str(task)]) == 0


# ---- the marks of the reading and the times (tasks/R3-D, test 11) ----------------------------------------------------------

@pytest.mark.parametrize("change, line", [
    (lambda key: key["checks"][0].pop("reads"), "FAIL  each critical check says"),
    (lambda key: key["checks"][0].update(reads="code"), "FAIL  each critical check says"),
    (lambda key: key.update(project_calls=21), "FAIL  project_calls 21"),                   # 21 * 180 = 3780
    (lambda key: key.update(call_limit_s=181, project_calls=1), "FAIL  project_calls 1"),
    (lambda key: key.update(call_limit_s=59), "FAIL  project_calls 20"),
    (lambda key: key.pop("project_calls"), "FAIL  project_calls None"),
    (lambda key: key.pop("hard_wrong"), "FAIL  hard_wrong is a list"),
    (lambda key: key.update(hard_wrong=["c20"]), "FAIL  hard_wrong is a list"),              # not a critical check
    (lambda key: key.update(hard_wrong=["c0"]), "FAIL  hard_wrong needs review/thin/"),
])
def test_the_marks_and_the_times(task, capsys, change, line):
    key = json.loads((task / "key.json").read_text(encoding="utf-8"))
    change(key)
    (task / "key.json").write_text(json.dumps(key), encoding="utf-8")
    code, out = run(task, capsys)
    assert code == 1 and line in out, out


@pytest.mark.parametrize("pages, ok", [(["docs/help/page1.md"], True), (NAMES, False)])
def test_a_hard_wrong_check_fails_on_the_thin_folder(task, capsys, pages, ok):
    key = json.loads((task / "key.json").read_text(encoding="utf-8"))
    key["hard_wrong"] = ["c0"]
    (task / "key.json").write_text(json.dumps(key), encoding="utf-8")
    overlay(task, "thin", pages)
    code, out = run(task, capsys)
    assert ("ok    each hard_wrong check fails on review/thin" in out) is ok and (code == 0) is ok, out
