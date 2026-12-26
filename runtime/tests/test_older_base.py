"""A commit that touches none of a change's files does not lose the work (issue #1455). Offline: the helpers of
test_changeset.py and test_effects.py and the stand-in code provider; every name is invented. The real provider's
half is providers/vcs/tests/test_github_older_base.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_older_base.py
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

import standin_tree as st
from older_base_table import PAIRS, ROWS, commit
from test_changeset import changeset, code, git, git_project, tree  # noqa: F401  (tree is a fixture)
from test_effects import CODE, answers, provider_calls, shown_gate

ops = st.load("ops")
ops_core = st.load("ops_core")
refusal_note = st.load("refusal_note")
workcopy = st.load("workcopy")
phrases = st.load("phrases")

CHANGE = "echo v2 > src/app.py\nrm src/old.py\necho ours > src/new.py\n"
TWO = f'case "$1" in\n 1) {CHANGE.strip().replace(chr(10), "; ")} ;;\n 2) echo seen > src/seen.txt ;;\nesac\n'


def head(folder) -> str:
    return git(folder, "rev-parse", "HEAD").strip()


def after_one_task(tree) -> tuple:
    path = git_project(tree)
    code(tree, TWO)
    ops.request(path, "Change the app.", "code-demo")
    first = ops.run_next(path)
    ops.release(path, first["pending_id"])
    return path, head(tree["project"])


@pytest.mark.parametrize("row", ROWS)
def test_the_next_task_goes_on_unless_a_later_commit_touched_the_change(tree, row):
    commits, stops = ROWS[row]
    path, base = after_one_task(tree)
    for operations in commits:
        commit(git, tree["project"], operations)
    out = ops.run_next(path)
    if stops:
        assert out["status"] == "failed" and out["task_state"] == "failed"
        reason = out["failure"]["reason"]
        assert base in reason and head(tree["project"]) in reason and all(p in reason for p in stops), reason
        return
    assert out["status"] == "ok", out["failure"]
    item = ops.pending(path, out["pending_id"])
    assert item["payload"]["notes"] == [["RUN_PROJECT_MOVED", {}]]
    assert item["body"].startswith(phrases.en("RUN_PROJECT_MOVED") + "\n\n")
    stored = changeset.load(out["run_dir"])
    assert stored["project_commit"] == head(tree["project"])      # the new set is made against the project as it is
    assert {f["path"] for f in stored["files"]} == {"src/app.py", "src/new.py", "src/seen.txt"} and stored["removed"] == ["src/old.py"]


def test_a_new_ignore_rule_never_drops_a_file_of_the_change(tree):
    path, _base = after_one_task(tree)
    commit(git, tree["project"], [("write", ".gitignore", ".workbench-local/\nsrc/new.py\n")])
    out = ops.run_next(path)
    assert out["status"] == "failed" and "src/new.py" in out["failure"]["reason"]


@pytest.mark.parametrize("how", ["branch", "rewritten"])
def test_another_branch_or_a_rewritten_history_stops_the_next_task(tree, how):
    path, base = after_one_task(tree)
    project = tree["project"]
    if how == "branch":
        git(project, "checkout", "-q", "--orphan", "other")
        git(project, "commit", "-q", "-m", "another history")
    else:
        git(project, "commit", "-q", "--amend", "-m", "written again")
    out = ops.run_next(path)
    assert out["status"] == "failed" and f"made against the commit {base}" in out["failure"]["reason"]


def test_a_task_on_the_same_commit_says_nothing_of_it(tree):
    path, _base = after_one_task(tree)
    out = ops.run_next(path)
    assert out["status"] == "ok" and "notes" not in ops.pending(path, out["pending_id"])["payload"]


def gate_after(tree, operations=None, gate=None) -> dict:
    """A pull request's card, with one later commit of `operations` between the code task and the gate's task."""
    project = tree["project"]
    (project / "src").mkdir()
    (project / "src" / "app.py").write_text("v1\n")
    (project / ".gitignore").write_text(".workbench-local/\n")
    config = project / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "start")
    path = str(project)
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    base = head(project)
    answers(tree, base_commit=base, branch_exists=False)
    code(tree, "echo v2 > src/app.py\n")
    ops.request(path, "Carry the providers a skill needs.", "gate-demo", title="Carry the providers")
    ops.release(path, ops.run_next(path)["pending_id"])
    if operations:
        commit(git, project, operations)
    if gate is not None:
        (tree["adapter"] / "gate.sh").write_text(gate(tree))
    out = ops.run_next(path)
    return {"path": path, "base": base, "item": ops.pending(path, out["pending_id"])}


def test_the_card_of_a_pull_request_on_an_older_commit_says_the_project_moved(tree):
    case = gate_after(tree, [("write", "other.txt", "unrelated\n")])
    item = case["item"]
    document = json.loads(Path(item["payload"]["effect_file"]).read_text())
    assert item["kind"] == "effect" and "notes" not in item["payload"]
    assert document["project_moved"] is True and document["project_commit"] == case["base"]
    assert phrases.en("RUN_PROJECT_MOVED") in item["body"]


def test_the_card_of_a_pull_request_on_the_same_commit_holds_no_new_key(tree):
    item = gate_after(tree)["item"]
    assert "project_moved" not in json.loads(Path(item["payload"]["effect_file"]).read_text())
    assert phrases.en("RUN_PROJECT_MOVED") not in item["body"]


def test_an_approval_after_an_unrelated_commit_sends_the_approved_hashes_from_the_approved_commit(tree):
    case = gate_after(tree)
    item = case["item"]
    commit(git, tree["project"], [("write", "other.txt", "unrelated\n")])
    answers(tree, base_commit=case["base"], base_tip=head(tree["project"]), on_base=True, moved_paths=[], branch_exists=False)
    ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
    document = json.loads(Path(item["payload"]["effect_file"]).read_text())
    commits = [c for c in provider_calls(tree) if c["argv"][0] == "commit-files"]
    assert ["--dry-run" in c["argv"] for c in commits] == [True, False]
    for call in commits:
        argv = call["argv"]
        assert argv[argv.index("--from-commit") + 1] == case["base"]
        assert call["files"] == {f["path"]: f["sha256"] for f in document["files"]}


@pytest.mark.parametrize("answered, said", [
    ({"moved_paths": ["src/app.py"]}, "src/app.py"),
    ({"on_base": False}, "the base branch moved"),
    ({"drop": ["on_base"]}, "the base branch moved"),
    ({"drop": ["moved_paths"]}, "the base branch moved"),
    ({"drop": ["base_commit"]}, "the base branch moved")])
def test_an_approval_stops_when_the_base_touched_a_path_and_names_it(tree, answered, said):
    case = gate_after(tree)
    item = case["item"]
    answers(tree, **{"base_commit": case["base"], "on_base": True, "moved_paths": [], **answered})
    with pytest.raises(ops.OpsError, match=said):
        ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
    assert all("--dry-run" in c["argv"] for c in provider_calls(tree))
    assert ops.pending(case["path"], item["id"])["status"] == "open"


def test_a_new_ignore_rule_over_a_file_of_the_change_stops_the_approval(tree):
    case = gate_after(tree)
    project = tree["project"]
    item = case["item"]
    git(project, "rm", "-q", "--cached", "src/app.py")
    commit(git, project, [("write", ".gitignore", ".workbench-local/\nsrc/app.py\n")])
    answers(tree, base_commit=case["base"], on_base=True, moved_paths=[], branch_exists=False)
    with pytest.raises(ops.OpsError, match="src/app.py"):
        ops.approve(case["path"], item["id"], item["payload_sha256"], channel="terminal")
    assert provider_calls(tree) == []


def test_a_review_opened_in_place_of_the_card_says_the_project_moved_too(tree):
    case = gate_after(tree, [("write", "other.txt", "unrelated\n")], gate=lambda t: shown_gate(t, "T\u200bitle"))
    item = case["item"]
    assert item["kind"] == "review" and item["payload"]["effect"]["opened"] is False
    assert item["payload"]["notes"] == [["RUN_PROJECT_MOVED", {}]]
    assert phrases.en("RUN_PROJECT_MOVED") in item["body"]
    said = refusal_note.decision(item, {}, "pt-BR")["body"]
    assert phrases.text("RUN_PROJECT_MOVED", {"language": "pt-BR"}) in said and phrases.en("RUN_PROJECT_MOVED") not in said


def a_new_file_an_ignore_rule_matches(tree, script: str) -> tuple:
    path = git_project(tree)
    commit(git, tree["project"], [("write", ".gitignore", ".workbench-local/\ndist/*\n")])
    code(tree, script)
    ops.request(path, "Change the app.", "code-demo")
    ops.release(path, ops.run_next(path)["pending_id"])
    return path, ops.run_next(path)


def test_a_file_the_change_itself_stops_ignoring_does_not_stop_the_next_task(tree):
    _path, out = a_new_file_an_ignore_rule_matches(tree, 'case "$1" in\n 1) echo "!dist/keep.txt" >> .gitignore; mkdir -p dist; echo k > dist/keep.txt ;;\n'
                                                        ' 2) echo seen > seen.txt ;;\nesac\n')
    assert out["status"] == "ok", out["failure"]
    assert "dist/keep.txt" in {f["path"] for f in changeset.load(out["run_dir"])["files"]}


def test_a_later_commit_with_no_gitignore_does_not_ask_that_every_path_is_still_versioned(tree):
    path = git_project(tree)
    commit(git, tree["project"], [("write", ".gitignore", ".workbench-local/\ndist/*\n")])
    code(tree, 'case "$1" in\n 1) echo "!dist/keep.txt" >> .gitignore; mkdir -p dist; echo k > dist/keep.txt ;;\n'
               ' 2) echo seen > seen.txt ;;\nesac\n')
    ops.request(path, "Change the app.", "code-demo")
    ops.release(path, ops.run_next(path)["pending_id"])
    commit(git, tree["project"], [("write", "other.txt", "unrelated\n")])
    out = ops.run_next(path)
    assert out["status"] == "ok", out["failure"]
    assert "dist/keep.txt" in {f["path"] for f in changeset.load(out["run_dir"])["files"]}


def test_an_ignore_line_of_the_persons_own_with_no_commit_does_not_stop_the_next_task(tree):
    path = git_project(tree)
    code(tree, TWO)
    ops.request(path, "Change the app.", "code-demo")
    ops.release(path, ops.run_next(path)["pending_id"])
    with open(tree["project"] / ".git" / "info" / "exclude", "a", encoding="utf-8") as f:
        f.write("src/new.py\n")
    out = ops.run_next(path)
    assert out["status"] == "ok", out["failure"]
    assert "src/new.py" in {f["path"] for f in changeset.load(out["run_dir"])["files"]}


@pytest.mark.parametrize("tasks_before", [0, 1])
def test_a_commit_made_while_the_run_is_prepared_refuses_it(tree, monkeypatch, tasks_before):
    path = git_project(tree)
    code(tree, TWO)
    ops.request(path, "Change the app.", "code-demo")
    if tasks_before:
        ops.release(path, ops.run_next(path)["pending_id"])
    entering = workcopy.entering

    def then_the_person_commits(*args, **kwargs):
        entered = entering(*args, **kwargs)
        commit(git, tree["project"], [("write", "src/seen.txt", "the person's file\n")])
        return entered

    monkeypatch.setattr(workcopy, "entering", then_the_person_commits)
    calls = len(st.calls(tree["adapter"]))
    out = ops.run_next(path)
    assert out["status"] == "failed" and "moved to another commit while the run was being prepared" in out["failure"]["reason"]
    assert len(st.calls(tree["adapter"])) == calls
    monkeypatch.setattr(workcopy, "entering", entering)


def test_a_submodule_added_where_the_change_has_a_file_stops_it_whatever_git_is_set_to_show(tree):
    path, base = after_one_task(tree)
    project = tree["project"]
    git(project, "config", "diff.ignoreSubmodules", "all")
    (project / "src" / "new.py").mkdir()
    git(project, "update-index", "--add", "--cacheinfo", f"160000,{base},src/new.py")
    git(project, "commit", "-q", "-m", "a submodule")
    out = ops.run_next(path)
    assert out["status"] == "failed" and "src/new.py" in out["failure"]["reason"], out["failure"]


@pytest.mark.parametrize("replaced", ["parents", "tree"])
def test_a_replaced_object_never_makes_an_older_commit_look_good(tree, replaced):
    path, base = after_one_task(tree)
    project = tree["project"]
    if replaced == "parents":      # another history, which a graft says comes from the change's commit
        git(project, "commit", "-q", "--amend", "-m", "written again")
        git(project, "replace", "--graft", "HEAD", base)
    else:      # a later commit over a file of the change, and the change's commit read as if it already held it
        commit(git, project, [("write", "src/app.py", "theirs\n")])
        standing_in = git(project, "commit-tree", "HEAD^{tree}", "-m", "stands in").strip()
        git(project, "replace", base, standing_in)
    out = ops.run_next(path)
    assert out["status"] == "failed" and f"made against the commit {base}" in out["failure"]["reason"], out["failure"]


def provider_rule():
    spec = importlib.util.spec_from_file_location("older_base_github", st.REPO / "providers" / "vcs" / "github.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("one, other, same", PAIRS)
def test_the_runtime_and_the_provider_give_the_same_answer_about_two_paths(one, other, same):
    provider = provider_rule()
    for a, b in ((one, other), (other, one)):
        assert changeset.touches(a, b) is same and provider.touches(a, b) is same
