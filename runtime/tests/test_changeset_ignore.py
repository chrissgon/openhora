"""The project's ignore rules decide what is versioned, never a rule a run wrote (issue #1479): no new document enters
the project before the person's yes. Offline: the helpers of the change set tests and the stand-in skills; every name is
invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_changeset_ignore.py
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset import changeset, CHECKS, code, copy_of, git, git_project, tree  # noqa: F401  (tree is a fixture)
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


def test_a_submodule_under_docs_does_not_stop_a_run(tree, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "-q")
    (other / "s.md").write_text("s\n")
    git(other, "add", "-A")
    git(other, "commit", "-q", "-m", "s")

    def submodule(project):
        git(project, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(other), "docs/sub")
        git(project, "commit", "-q", "-m", "a submodule")

    out, _item = one_run(tree, "echo v2 > src/app.py\n", prepare=submodule)
    assert in_set(out) == {"src/app.py"}


def test_a_tracked_document_under_an_ignored_docs_can_be_edited(tree):
    def ignore(project):
        (project / ".gitignore").write_text(".workbench-local/\ndocs/\n")
        git(project, "add", "-f", ".gitignore", "docs/t.md")
        git(project, "commit", "-q", "-m", "docs stay local but one")

    out, _item = one_run(tree, "echo two > docs/t.md\n", files={"docs/t.md": "one\n", "src/app.py": "v1\n"}, prepare=ignore)
    made = changeset.load(out["run_dir"])
    assert [(f["path"], f["change"]) for f in made["files"]] == [("docs/t.md", "changed")]
    assert (tree["project"] / "docs" / "t.md").read_text() == "one\n"


def computed(tmp_path, files: dict, project_files: dict, after: str, **kwargs):
    """compute() on a copy made of `files`, after the script `after`, with a project that holds `project_files`."""
    run_dir, base = copy_of(tmp_path, files)
    project = tmp_path / "theirs"
    project.mkdir()
    for rel, text in project_files.items():
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        (project / rel).write_text(text)
    git(project, "init", "-q")
    # security-scan: allow shell-string -- after is a constant of this test file
    subprocess.run(["sh", "-c", after], cwd=run_dir / "cwd", check=True)
    copied = {rel: hashlib.sha256(text.encode()).hexdigest() for rel, text in files.items()}
    return changeset.compute(str(run_dir), base, kwargs.pop("tracked", []), kwargs.pop("facts", {}), CHECKS, project=str(project), copied=copied, **kwargs)


def test_a_tracked_bound_file_comes_back_as_before(tree, tmp_path):
    made = computed(tmp_path, {"docs/x.check.json": "{}\n"}, {}, "echo '{\"a\": 1}' > docs/x.check.json",
                    facts={"staged": [], "bound": ["docs/x.check.json"]}, tracked=["docs/x.check.json"])
    assert "docs/x.check.json" not in made["held"]


def test_a_start_file_the_base_holds_is_never_brought_back(tree, tmp_path):
    made = computed(tmp_path, {"docs/t.md": "one\n"}, {}, "true", start={"files": [{"path": "docs/t.md"}]})
    assert made["held"] == ["docs/t.md"] and made["files"] == []


def test_docs_made_a_link_is_not_walked(tree, tmp_path):
    (tmp_path / "far" / "deep" / ".git").mkdir(parents=True)
    _out, item = one_run(tree, f"echo v2 > src/app.py; mv docs ../was; ln -s {tmp_path / 'far'} docs\n")
    assert "repository inside docs/" not in json.dumps(item["payload"])


def test_a_start_file_replaced_by_a_folder_is_not_added_by_force(tree, tmp_path):
    made = computed(tmp_path, {"docs/a.md": "one\n"}, {}, "rm docs/a.md; mkdir docs/a.md; echo x > docs/a.md/x.log",
                    start={"files": [{"path": "docs/a.md"}]})
    assert "docs/a.md" not in made["held"]


def test_the_rules_of_a_dependency_folder_are_not_the_projects(tree):
    rules = tree["project"] / "docs" / "node_modules" / ".gitignore"

    def dependency(project):
        rules.parent.mkdir(parents=True)
        rules.write_text("a\n")

    out, _item = one_run(tree, f'echo b >> "{rules}"\n' + NEW, prepare=dependency)
    assert {"docs/a.md", "docs/a.json"} <= in_set(out)


def test_a_new_file_beyond_a_link_of_the_project_stops_only_itself(tree, tmp_path):
    (tmp_path / "shared").mkdir()

    def link(project):
        (project / "docs").mkdir(exist_ok=True)
        (project / "docs" / "shared").symlink_to(tmp_path / "shared")

    out, item = one_run(tree, "mkdir -p docs/shared; echo x > docs/shared/x.md; echo v2 > src/app.py\n", prepare=link)
    assert in_set(out) == {"src/app.py"} and not (tmp_path / "shared" / "x.md").exists()


def test_an_odd_name_under_an_ignored_docs_stops_only_itself(tree):
    def ignore(project):
        with open(project / ".git" / "info" / "exclude", "a") as f:
            f.write("docs/\n")

    out, _item = one_run(tree, "mkdir -p docs; printf x > \"docs/$(printf 'b\\377').md\"; echo v2 > src/app.py\n", prepare=ignore)
    assert in_set(out) == {"src/app.py"}


@pytest.mark.parametrize("changes", [False, True])
def test_the_persons_global_excludes_file_counts(tree, tmp_path, monkeypatch, changes):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    everywhere = tmp_path / "config" / "git" / "ignore"
    everywhere.parent.mkdir(parents=True)
    everywhere.write_text("docs/\n")
    out, item = one_run(tree, (f'echo other >> "{everywhere}"\n' if changes else "") + NEW)
    if changes:
        assert "ignore rules changed" in item["payload"]["changeset"]["error"]
    else:
        assert project_has(tree, "docs/a.md") and "docs/a.md" not in in_set(out)


def test_a_changed_document_git_does_not_track_comes_back_at_the_release(tree):
    def untracked(project):
        (project / "docs").mkdir(exist_ok=True)
        (project / "docs" / "mine.md").write_text("one\n")

    out, item = one_run(tree, "echo two > docs/mine.md\n", prepare=untracked)
    assert (tree["project"] / "docs" / "mine.md").read_text() == "one\n" and "docs/mine.md" not in in_set(out)
    ops.release(str(tree["project"]), item["id"])
    assert (tree["project"] / "docs" / "mine.md").read_text() == "two\n"


def test_a_name_with_brackets_is_read_as_itself(tree):
    def ignore(project):
        with open(project / ".git" / "info" / "exclude", "a") as f:
            f.write("docs/\\[a\\].md\n")

    out, _item = one_run(tree, "mkdir -p docs; echo x > 'docs/[a].md'; echo y > docs/a.md\n", prepare=ignore)
    assert "docs/a.md" in in_set(out) and not project_has(tree, "docs/a.md")


@pytest.mark.parametrize("made_by_the_run", [False, True])
def test_a_new_file_beyond_a_link_into_the_project_is_kept_and_said_so(tree, made_by_the_run):
    shared = tree["project"] / "shared"

    def prepare(project):
        shared.mkdir()
        (project / "docs").mkdir(exist_ok=True)
        if not made_by_the_run:
            (project / "docs" / "ext").symlink_to("../shared")

    link = f'ln -s ../shared "{tree["project"]}/docs/ext"; ' if made_by_the_run else ""
    out, item = one_run(tree, link + "mkdir -p docs/ext; echo n > docs/ext/n.md; echo v2 > src/app.py\n", prepare=prepare)
    assert in_set(out) == {"src/app.py"} and not (shared / "n.md").exists()
    assert [(k["path"], k["reason"]) for k in item["payload"]["kept"]] == [("docs/ext/n.md", st.load("workcopy").LINKED_KEPT)]


def test_a_start_file_behind_a_link_of_the_copy_is_let_go(tree, tmp_path):
    made = computed(tmp_path, {"docs/s/a.md": "one\n"}, {}, "mv docs/s ../moved; ln -s ../../moved docs/s",
                    start={"files": [{"path": "docs/s/a.md"}]})
    assert "docs/s/a.md" not in made["held"]


def test_a_link_that_appears_after_the_change_set_is_made_is_not_written_through(tree, monkeypatch):
    def ignore(project):
        with open(project / ".git" / "info" / "exclude", "a") as f:
            f.write("docs/\n")
        (project / "src").mkdir(exist_ok=True)

    workcopy = st.load("ops_task_run").workcopy
    returning = workcopy.returning

    def linked_first(*args, **kwargs):
        (tree["project"] / "docs").mkdir(exist_ok=True)
        (tree["project"] / "docs" / "ext").symlink_to("../src")
        return returning(*args, **kwargs)

    monkeypatch.setattr(workcopy, "returning", linked_first)
    _out, item = one_run(tree, "mkdir -p docs/ext; echo n > docs/ext/n.md\n", prepare=ignore)
    assert not (tree["project"] / "src" / "n.md").exists()
    assert [(k["path"], k["reason"]) for k in item["payload"]["kept"]] == [("docs/ext/n.md", workcopy.LINKED_KEPT)]


def test_a_link_in_the_local_folder_is_not_written_through(tree):
    def link(project):
        (project / "src").mkdir(exist_ok=True)
        (project / ".workbench-local").mkdir(exist_ok=True)
        (project / ".workbench-local" / "x").symlink_to("../src")

    _out, item = one_run(tree, "mkdir -p .workbench-local/x; echo n > .workbench-local/x/n.py\n", prepare=link)
    assert not (tree["project"] / "src" / "n.py").exists()
    assert [(k["path"], k["reason"]) for k in item["payload"]["kept"]] == [(".workbench-local/x/n.py", st.load("workcopy").LINKED_KEPT)]
