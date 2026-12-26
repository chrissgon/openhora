"""The project's ignore rules decide what is versioned, never a rule a run wrote (issue #1479): no new document enters
the project before the person's yes. Offline: the helpers of the change set tests and the stand-in skills; every name is
invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_changeset_ignore.py
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset import changeset, code, git, git_project, tree  # noqa: F401  (tree is a fixture)
from test_effects import CODE, answers
from test_request_documents import flow, writes

ops = st.load("ops")

NEW = "mkdir -p docs; echo doc > docs/a.md; echo '{}' > docs/a.json\n"
PLACES = {
    "root": "echo 'docs/' >> .gitignore\n",
    "exclude": "echo 'docs/' >> .git/info/exclude\n",
    "everywhere": 'echo "docs/" > .git/mine; git config core.excludesFile "$PWD/.git/mine"\n',
    "docs": "mkdir -p docs; echo '*' > docs/.gitignore\n",
}


def ran(path) -> tuple:
    out = ops.run_next(path)
    assert out["status"] == "ok", out["failure"]
    return out, ops.pending(path, out["pending_id"])


def one_run(tree, script: str, files=None, prepare=None) -> tuple:
    path = git_project(tree, files)
    if prepare:
        prepare(tree["project"])
    code(tree, script)
    ops.request(path, "Change the app.", "code-demo")
    return ran(path)


def in_set(out) -> set:
    made = changeset.load(out["run_dir"])
    return set() if made is None else {f["path"] for f in made["files"]} | set(made["removed"])


def project_has(tree, rel: str) -> bool:
    return (tree["project"] / rel).exists()


@pytest.mark.parametrize("place", list(PLACES))
def test_a_rule_the_run_writes_keeps_no_document_out_of_the_change_set(tree, place):
    out, _item = one_run(tree, PLACES[place] + NEW)
    assert {"docs/a.md", "docs/a.json"} <= in_set(out)
    assert not project_has(tree, "docs/a.md") and not project_has(tree, "docs/a.json")


REPO = "mkdir -p docs/sub; echo x > docs/sub/x.md; cd docs/sub; git init -q"
AS_A = "git -c user.name=a -c user.email=a@example.test commit -q -m a"


@pytest.mark.parametrize("script, why", [
    (REPO + "\n", "a repository inside docs/"),
    (f"{REPO}; git add -A; {AS_A}\n", "a repository inside docs/"),
    ("echo v2 > src/app.py; git config core.worktree ../..\n", "works on another folder"),
    ("echo v2 > src/app.py; git config core.sparseCheckout true; echo '/docs/' > .git/info/sparse-checkout\n", "only part of its files")])
def test_a_copy_git_cannot_be_trusted_on_is_not_read_and_nothing_enters(tree, script, why):
    _out, item = one_run(tree, script)
    assert why in item["payload"]["changeset"]["error"]
    assert not project_has(tree, "docs/sub") and item["payload"]["returned"] == []


def test_a_name_with_a_backslash_is_kept(tree):
    _out, item = one_run(tree, "mkdir -p docs; echo x > 'docs\\new.md'\n")
    assert not project_has(tree, "docs/new.md") and not project_has(tree, "docs\\new.md")
    assert [k["path"] for k in item["payload"]["kept"]] == ["docs\\new.md"]


@pytest.mark.parametrize("script", [
    "git config filter.same.clean 'git show HEAD:docs/t.md'; echo 'docs/t.md filter=same' >> .git/info/attributes; echo changed > docs/t.md\n",
    "git config core.autocrlf true; printf 'one\\r\\n' > docs/t.md\n"])
def test_a_tracked_document_git_shows_as_unchanged_is_kept(tree, script):
    _out, item = one_run(tree, script, files={"docs/t.md": "one\n", "src/app.py": "v1\n"})
    assert (tree["project"] / "docs" / "t.md").read_bytes() == b"one\n"
    assert [k["path"] for k in item["payload"]["kept"]] == ["docs/t.md"]


def test_the_next_step_holds_the_first_steps_rule_and_document_and_its_own(tree):
    path = git_project(tree)
    code(tree, 'case "$1" in\n 1) echo docs/ >> .gitignore; mkdir -p docs; echo a > docs/a.md ;;\n 2) echo b > docs/b.md ;;\nesac\n')
    ops.request(path, "Two documents.", "code-demo")
    first, _item = ran(path)
    ops.release(path, first["pending_id"])
    second, _item = ran(path)
    assert {".gitignore", "docs/a.md", "docs/b.md"} <= in_set(second)
    assert not project_has(tree, "docs/a.md") and not project_has(tree, "docs/b.md")


def test_a_document_task_leaves_no_rule_for_the_next_run(tree):
    path = git_project(tree)
    writes(tree, "mkdir -p docs; echo '*' > docs/.gitignore; echo m > docs/m.md\n")
    ops.request(path, "Write it.", flow(tree, "demo-writes"))
    _out, item = ran(path)
    assert project_has(tree, "docs/m.md") and not project_has(tree, "docs/.gitignore")
    assert [k["path"] for k in item["payload"]["kept"]] == ["docs/.gitignore"]


@pytest.mark.parametrize("rule", [".git/info/exclude", "docs/.gitignore"])
def test_a_rule_the_person_changes_during_the_run_leaves_it_unread(tree, rule):
    target = tree["project"] / rule
    _out, item = one_run(tree, f'mkdir -p "{target.parent}"; echo mine >> "{target}"\n' + NEW)
    assert "ignore rules changed" in item["payload"]["changeset"]["error"]
    assert not project_has(tree, "docs/a.md")


def test_a_run_that_removes_the_projects_docs_rule_leaves_the_document_loose(tree):
    def ignore(project):
        (project / ".gitignore").write_text(".workbench-local/\ndocs/\n")
        git(project, "commit", "-q", "-a", "-m", "docs stay local")

    out, _item = one_run(tree, "printf '.workbench-local/\\n' > .gitignore\n" + NEW, prepare=ignore)
    assert in_set(out) == {".gitignore"} and project_has(tree, "docs/a.md")


@pytest.mark.parametrize("rule", [".gitignore", ".git/info/exclude"])
def test_a_project_that_ignores_docs_works_as_today(tree, rule):
    def ignore(project):
        with open(project / rule, "a") as f:
            f.write("docs/\n")
        if rule == ".gitignore":
            git(project, "commit", "-q", "-a", "-m", "docs stay local")

    out, _item = one_run(tree, NEW, prepare=ignore)
    assert project_has(tree, "docs/a.md") and not in_set(out) & {"docs/a.md", "docs/a.json"}


def test_an_approved_set_with_a_rule_and_a_document_under_it_carries_both(tree):
    path = git_project(tree)
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "add", "-f", "docs/workbench/runtime.json")
    git(tree["project"], "commit", "-q", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    code(tree, "echo 'docs/plan.md' >> .gitignore; echo plan > docs/plan.md\n")
    ops.request(path, "Carry it.", "gate-demo", title="Carry it")
    first, _item = ran(path)
    ops.release(path, first["pending_id"])
    _gate, card = ran(path)
    assert card["kind"] == "effect", card["body"]
    sent = {f["path"] for f in json.loads(Path(card["payload"]["effect_file"]).read_text())["files"]}
    assert {".gitignore", "docs/plan.md"} <= sent and not project_has(tree, "docs/plan.md")


def test_a_git_that_does_not_answer_leaves_the_run_unread(tree, monkeypatch):
    def slow(*args, **kwargs):
        raise subprocess.TimeoutExpired("git", 120)

    path = git_project(tree)
    code(tree, NEW)
    ops.request(path, "Change the app.", "code-demo")
    monkeypatch.setattr(st.load("ops_task_run").changeset, "versioned_in", slow)
    _out, item = ran(path)
    assert "error" in item["payload"]["changeset"] and not project_has(tree, "docs/a.md")
