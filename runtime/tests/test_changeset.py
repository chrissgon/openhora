"""Tests of runtime/changeset.py and of the change set in runtime/ops.py: code comes back as a change set (limit L9),
and a working document never enters a commit (limit L11). Offline: temporary repositories made with the local git,
the lab's host executor and the stand-in adapter of runtime/tests/standin_tree.py; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_changeset.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
changeset = st.load("changeset")
path_rule = st.load("path_rule")
hidden_text = st.load("hidden_text")
workcopy = st.load("workcopy")

GIT = ["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.test", "-c", "commit.gpgsign=false"]
CHECKS = {"readable": lab.readable, "scan": workcopy.scan, "settings": lab.carries_settings}


def token() -> str:
    return "AKIA" + "Q" * 16  # a text in a credential's format, built at run time


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    return built


def git(folder, *args) -> str:
    return subprocess.run(GIT + ["-C", str(folder), *args], check=True, capture_output=True, text=True).stdout


def write(folder: Path, files: dict) -> None:
    for rel, text in files.items():
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)


def copy_of(tmp_path, files: dict, name="run") -> tuple:
    """A run folder whose cwd/ is a repository with one base commit of these files: (run_dir, base commit)."""
    run_dir = tmp_path / name
    cwd = run_dir / "cwd"
    cwd.mkdir(parents=True)
    write(cwd, files)
    git(cwd, "init", "-q")
    git(cwd, "add", "-A")
    git(cwd, "commit", "-q", "--allow-empty", "-m", "fixture")
    return run_dir, git(cwd, "rev-parse", "HEAD").strip()


def compute(run_dir, base, tracked=(), facts=None):
    return changeset.compute(str(run_dir), base, list(tracked), facts or {}, CHECKS)


def test_limit_09_code_comes_back_as_a_change_set_with_created_changed_and_removed_paths_and_the_executable_bit(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {"tools/install.sh": "echo 1\n", "app/keep.py": "x = 1\n", "app/old.py": "y\n"})
    cwd = run_dir / "cwd"
    (cwd / "tools" / "install.sh").write_text("echo 2\n")
    os.chmod(cwd / "tools" / "install.sh", 0o755)
    os.chmod(cwd / "app" / "keep.py", 0o755)
    (cwd / "app" / "old.py").unlink()
    write(cwd, {"app/new.py": "z = 3\n"})
    made = compute(run_dir, base, ["tools/install.sh", "app/keep.py", "app/old.py"])
    by = {f["path"]: f for f in made["files"]}
    assert {p: (f["change"], f["executable"]) for p, f in by.items()} == {
        "app/keep.py": ("mode", True), "app/new.py": ("created", False), "tools/install.sh": ("changed", True)}
    assert by["app/new.py"]["sha256"] == __import__("hashlib").sha256(b"z = 3\n").hexdigest() and by["app/new.py"]["bytes"] == 6
    assert made["removed"] == ["app/old.py"] and made["refused"] == [] and made["blocked"] is False
    assert made["sha256"] == changeset.canonical_sha256(made["files"], made["removed"])
    stored = changeset.store(str(run_dir), made)
    assert json.loads(Path(stored).read_text())["sha256"] == made["sha256"]
    assert (run_dir / "changeset" / "files" / "tools" / "install.sh").read_text() == "echo 2\n"


def test_the_change_set_is_the_difference_from_the_base_commit_even_when_the_run_committed_or_staged(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {"a.py": "1\n", "b.py": "1\n"})
    cwd = run_dir / "cwd"
    write(cwd, {"a.py": "2\n"})
    git(cwd, "commit", "-q", "-am", "the run's own commit")
    write(cwd, {"b.py": "2\n", "c.py": "3\n"})
    git(cwd, "add", "b.py")
    made = compute(run_dir, base, ["a.py", "b.py"])
    assert [(f["path"], f["change"]) for f in made["files"]] == [("a.py", "changed"), ("b.py", "changed"), ("c.py", "created")]


def test_an_ignored_file_is_not_in_the_change_set_and_a_tracked_file_an_ignore_rule_matches_still_is(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {".gitignore": "*.log\n", "app.py": "1\n"})
    cwd = run_dir / "cwd"
    write(cwd, {"kept.log": "old\n"})
    git(cwd, "add", "-f", "kept.log")
    git(cwd, "commit", "-q", "-m", "tracked log")
    base = git(cwd, "rev-parse", "HEAD").strip()
    write(cwd, {"kept.log": "new\n", "noise.log": "x\n", "app.py": "2\n"})
    made = compute(run_dir, base, [".gitignore", "app.py", "kept.log"])
    assert [f["path"] for f in made["files"]] == ["app.py", "kept.log"]


def test_limit_11_a_working_document_never_enters_a_commit(tree, tmp_path):
    files = {".gitignore": "docs/business/\n.workbench-local/\n", "app.py": "1\n"}
    run_dir, base = copy_of(tmp_path, files)
    cwd = run_dir / "cwd"
    write(cwd, {"docs/business/market.md": "# Market\n", "app.py": "2\n"})
    git(cwd, "add", "-f", "docs/business/market.md")  # the run forces it into its own index
    made = compute(run_dir, base, list(files))
    assert [f["path"] for f in made["files"]] == ["app.py"] and "docs/business/market.md" not in made["versioned"]
    project = tmp_path / "project-repo"
    project.mkdir()
    write(project, files)
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "start")
    edited = dict(made, files=made["files"] + [{"path": "docs/business/market.md", "change": "created",
                                                 "sha256": "0" * 64, "bytes": 9, "executable": False}])
    paths = [f["path"] for f in edited["files"]]
    facts = {"versioned": changeset.versioned_in(str(project), paths)}
    assert facts["versioned"] == ["app.py"]
    with pytest.raises(changeset.ChangesetError) as refused:
        changeset.verify_for_commit(edited, facts, [])
    assert refused.value.kind == "working-document" and "docs/business/market.md" in refused.value.reason
    changeset.verify_for_commit(made, {"versioned": changeset.versioned_in(str(project), ["app.py"])}, [])


def test_a_docs_folder_the_project_versions_travels_in_the_change_set(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {".gitignore": ".workbench-local/\n", "docs/guide.md": "# Guide\n"})
    cwd = run_dir / "cwd"
    write(cwd, {"docs/engineering/plans/carry.md": "# Plan\n", "docs/guide.md": "# Guide, longer\n"})
    made = compute(run_dir, base, [".gitignore", "docs/guide.md"])
    assert [(f["path"], f["change"]) for f in made["files"]] == [("docs/engineering/plans/carry.md", "created"),
                                                                  ("docs/guide.md", "changed")]
    result = {"cwd": str(cwd), "staged": [], "changes": {"created": ["docs/engineering/plans/carry.md"],
                                                         "modified": ["docs/guide.md"], "deleted": []}}
    project = tmp_path / "elsewhere"
    (project / "docs").mkdir(parents=True)
    returned, kept, _ = workcopy.returning(str(project), result, {}, None, "demo-code", versioned=made["versioned"], cfg={})
    assert returned == [] and kept == []  # never a loose document: it travels in the change set
    assert not (project / "docs" / "engineering").exists()


def test_a_link_a_submodule_or_a_path_that_leaves_the_copy_blocks_the_change_set(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {"app.py": "1\n"})
    cwd = run_dir / "cwd"
    os.symlink("app.py", cwd / "alias.py")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("x\n")
    os.symlink(outside, cwd / "out")
    sub = cwd / "vendor"
    sub.mkdir()
    write(sub, {"lib.py": "1\n"})
    git(sub, "init", "-q")
    git(sub, "add", "-A")
    git(sub, "commit", "-q", "-m", "inner")
    write(cwd, {"app.py": "2\n"})
    made = compute(run_dir, base, ["app.py"])
    reasons = {r["path"]: r["reason"] for r in made["refused"]}
    assert reasons == {"alias.py": "not a regular file inside the copy", "out": "not a regular file inside the copy",
                       "vendor": "not a regular file inside the copy"}
    assert made["blocked"] is True and [f["path"] for f in made["files"]] == ["app.py"]


def test_a_path_the_code_provider_would_refuse_or_a_set_over_its_bounds_blocks_the_change_set(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {"app.py": "1\n"})
    cwd = run_dir / "cwd"
    write(cwd, {"notes/a=b.txt": "x\n", "-dash.txt": "x\n"})
    (cwd / "big.bin").write_bytes(b"0" * (changeset.LIMITS["file_bytes"] + 1))
    write(cwd, {".h/settings.json": "{}\n"})
    made = compute(run_dir, base, ["app.py"])
    reasons = {r["path"]: r["reason"] for r in made["refused"]}
    assert reasons == {"notes/a=b.txt": "a path the code provider does not take",
                       "-dash.txt": "a path the code provider does not take",
                       "big.bin": "over the code provider's size limit", ".h/settings.json": "a tool's settings"}
    many_dir, many_base = copy_of(tmp_path, {"app.py": "1\n"}, name="many")
    write(many_dir / "cwd", {f"gen/f{n}.py": f"{n}\n" for n in range(changeset.LIMITS["paths"] + 1)})
    many = compute(many_dir, many_base, ["app.py"])
    assert many["blocked"] and many["refused"] == [{"path": "", "reason": "more paths than one commit of the code provider takes"}]


def test_a_credential_format_in_a_changed_file_blocks_the_change_set(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {"config.py": "KEY = None\n"})
    write(run_dir / "cwd", {"config.py": f"KEY = '{token()}'\n"})
    made = compute(run_dir, base, ["config.py"])
    assert made["refused"] == [{"path": "config.py", "reason": "credential format"}] and made["blocked"]
    assert made["files"] == []


def test_a_stored_change_set_whose_file_was_edited_is_refused_as_tampered(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {"app.py": "1\n"})
    write(run_dir / "cwd", {"app.py": "2\n"})
    changeset.store(str(run_dir), compute(run_dir, base, ["app.py"]))
    assert changeset.load(str(run_dir))["files"][0]["path"] == "app.py"
    (run_dir / "changeset" / "files" / "app.py").write_text("3\n")
    with pytest.raises(changeset.ChangesetError) as refused:
        changeset.load(str(run_dir))
    assert refused.value.kind == "tampered"
    assert changeset.load(str(tmp_path / "no-such-run")) is None


def test_applying_a_change_set_to_a_fresh_copy_and_computing_again_gives_the_same_hash(tree, tmp_path):
    files = {"tools/run.sh": "echo 1\n", "app/old.py": "y\n", "app/main.py": "x\n"}
    run_dir, base = copy_of(tmp_path, files)
    cwd = run_dir / "cwd"
    write(cwd, {"tools/run.sh": "echo 2\n", "app/new.py": "z\n"})
    os.chmod(cwd / "tools" / "run.sh", 0o755)
    (cwd / "app" / "old.py").unlink()
    first = compute(run_dir, base, list(files))
    changeset.store(str(run_dir), first)
    fresh_dir, fresh_base = copy_of(tmp_path, files, name="fresh")
    changeset.apply(changeset.load(str(run_dir)), str(fresh_dir / "cwd"))
    again = compute(fresh_dir, fresh_base, list(files))
    assert again["sha256"] == first["sha256"] and again["files"] == first["files"]


def git_project(tree, files=None) -> str:
    project = tree["project"]
    write(project, files or {"src/app.py": "v1\n", "src/old.py": "old\n"})
    (project / ".gitignore").write_text(".workbench-local/\n")
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "start")
    path = str(project)
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    return path


def code(tree, script: str) -> None:
    (tree["adapter"] / "code.sh").write_text(script)


def test_after_a_blocked_run_the_same_task_goes_on_from_its_good_files(tree):
    path = git_project(tree)
    code(tree, 'case "$1" in\n 1) echo v2 > src/app.py ;;\n 2) cat src/app.py > seen-2.txt; echo "KEY=' + token()
               + '" > leak.txt ;;\n 3) cat src/app.py > seen-3.txt; [ -f leak.txt ] && echo leak >> seen-3.txt; echo v3 >> src/app.py ;;\nesac\n')
    ops.request(path, "Change the app.", "code-demo")
    first = ops.run_next(path)
    assert first["status"] == "ok" and ops.pending(path, first["pending_id"])["payload"]["changeset"]["files"] == 1
    ops.release(path, first["pending_id"])
    second = ops.run_next(path)
    made = ops.pending(path, second["pending_id"])["payload"]["changeset"]
    assert made["blocked"] is True and made["refused"] == [{"path": "leak.txt", "reason": "credential format"}]
    assert (Path(second["run_dir"]) / "cwd" / "seen-2.txt").read_text() == "v2\n"
    assert ops.pending(path, second["pending_id"])["payload"]["changeset"]["can_go_without"] is True      # or released without it
    ops.answer(path, second["pending_id"], "Do not write the key.")
    third = ops.run_next(path)
    assert (Path(third["run_dir"]) / "cwd" / "seen-3.txt").read_text() == "v2\n"  # and the refused file is not there
    final = changeset.load(third["run_dir"])
    assert {f["path"] for f in final["files"]} == {"src/app.py", "seen-2.txt", "seen-3.txt"}  # the good file, not the refused
    assert (Path(final["dir"]) / "files" / "src" / "app.py").read_text() == "v2\nv3\n"


def test_a_versioned_file_is_never_written_into_the_project_and_nothing_is_deleted_there(tree):
    path = git_project(tree)
    code(tree, "echo v2 > src/app.py\nrm src/old.py\necho new > src/new.py\n")
    ops.request(path, "Change the app.", "code-demo")
    out = ops.run_next(path)
    assert out["status"] == "ok" and not [r for r in out["returned"] if r["path"].startswith("src/")]
    project = tree["project"]
    assert (project / "src" / "app.py").read_text() == "v1\n" and (project / "src" / "old.py").is_file()
    assert not (project / "src" / "new.py").exists()
    item = ops.pending(path, out["pending_id"])
    assert item["payload"]["changeset"]["removed"] == 1 and "- removed: src/old.py" in item["body"]
    assert "- changed: src/app.py" in item["body"] and "- created: src/new.py" in item["body"]
    assert subprocess.run(["git", "-C", path, "status", "--porcelain"], capture_output=True, text=True).stdout == ""


def test_a_copy_without_a_usable_repository_gives_no_change_set_and_the_person_is_told(tree, tmp_path, monkeypatch):
    bare = tmp_path / "bare-run"
    (bare / "cwd").mkdir(parents=True)
    for base in (None, "a" * 40):
        with pytest.raises(changeset.ChangesetError) as refused:
            changeset.compute(str(bare), base, [], {}, CHECKS)
        assert refused.value.kind == "git"
    path = git_project(tree)
    real = lab.run_skill
    monkeypatch.setattr(lab, "run_skill", lambda *a, **k: {**real(*a, **k), "base_commit": None})
    ops.request(path, "Change the app.", "code-demo")
    out = ops.run_next(path)
    item = ops.pending(path, out["pending_id"])
    assert "The change set could not be computed" in item["body"]
    assert item["payload"]["changeset"]["error"].startswith("the change set could not be computed")
    assert not (Path(out["run_dir"]) / "changeset").exists()


def test_a_code_run_is_refused_while_tracked_files_of_the_project_have_uncommitted_changes(tree):
    path = git_project(tree)
    (tree["project"] / "src" / "app.py").write_text("edited by the person\n")
    ops.request(path, "Change the app.", "code-demo")
    out = ops.run_next(path)
    assert out["status"] == "failed" and out["failure"]["reason"].startswith("commit or stash the changes to tracked files")
    assert st.calls(tree["adapter"]) == [] and out["task_state"] == "failed"


def dirty_project(tree) -> str:
    """A repository whose tracked files carry an uncommitted change, as a project initialised by core-project-init
    always does (its AGENTS.md section and ignore lines are never committed by rule)."""
    path = git_project(tree, {"src/app.py": "v1\n", "notes.txt": "old\n"})
    (tree["project"] / "AGENTS.md").write_text("# Project\n\nThe workbench's section.\n")
    (tree["project"] / ".gitignore").write_text(".workbench-local/\ndocs/business/\n")
    return path


def test_a_document_task_runs_while_tracked_files_of_the_project_have_uncommitted_changes(tree):
    path = dirty_project(tree)
    ops.request(path, "Find the first market.", "demo")
    out = ops.run_next(path)
    assert out["status"] == "ok" and out["skill"] == "demo-asks" and out["ending"] == "question"
    assert out["entered"]["kind"] == "general" and st.calls(tree["adapter"]) == ["demo-asks 1"]
    assert "changeset" not in ops.pending(path, out["pending_id"])["payload"]
    assert not (Path(out["run_dir"]) / "changeset").exists()


def test_a_code_task_on_the_same_project_is_refused_with_the_clean_tree_message(tree):
    path = dirty_project(tree)
    ops.request(path, "Change the app.", "code-demo")
    out = ops.run_next(path)
    assert out["skill"] == "demo-code" and out["status"] == "failed" and out["failure"]["kind"] == "internal"
    assert out["failure"]["reason"].startswith("commit or stash the changes to tracked files first: a change set is made against a commit: ")
    assert ".gitignore" in out["failure"]["reason"]
    assert st.calls(tree["adapter"]) == [] and out["task_state"] == "failed"


def test_a_code_task_runs_when_the_only_uncommitted_tracked_change_is_the_state_file(tree):
    path = git_project(tree)
    state = tree["project"] / "docs" / "workbench" / "state.md"
    assert git(tree["project"], "ls-files", "docs/workbench/state.md").strip() == "docs/workbench/state.md"
    state.write_text(state.read_text() + "\n")  # code writes an answer or an approval row there between runs
    code(tree, "echo v2 > src/app.py\n")
    ops.request(path, "Change the app.", "code-demo")
    out = ops.run_next(path)
    assert out["status"] == "ok" and ops.pending(path, out["pending_id"])["payload"]["changeset"]["files"] == 1


def test_a_document_task_never_makes_a_change_set_and_lists_a_tracked_file_it_changed_in_kept(tree):
    path = dirty_project(tree)
    ops.request(path, "Find the first market.", "demo")
    asked = ops.run_next(path)
    ops.answer(path, asked["pending_id"], "Clinics.")
    out = ops.run_next(path)  # writes docs/business/market.md and changes the tracked notes.txt
    assert out["status"] == "ok" and {"path": "docs/business/market.md", "class": "document"} in out["returned"]
    assert {"path": "notes.txt", "class": "other", "reason": workcopy.TRACKED_KEPT} in out["kept"]
    assert (tree["project"] / "notes.txt").read_text() == "old\n"  # a versioned file never comes back loose
    assert (tree["project"] / "AGENTS.md").read_text().endswith("The workbench's section.\n")  # the person's change stays
    assert not (Path(out["run_dir"]) / "changeset").exists()
    assert "changeset" not in ops.pending(path, out["pending_id"])["payload"]


def test_the_code_change_flow_runs_only_code_tasks():
    skill_meta = st.load("skill_meta")
    meta = lambda name: skill_meta.declared(str(st.REPO / "skills" / name))
    code = json.loads((st.REPO / "flows" / "code-change.json").read_text(encoding="utf-8"))
    assert code["tasks"] and all(ops.code_task(meta(t["skill"])) for t in code["tasks"])
    brand = json.loads((st.REPO / "flows" / "brand.json").read_text(encoding="utf-8"))
    assert brand["tasks"] and not any(ops.code_task(meta(t["skill"])) for t in brand["tasks"])


def test_the_bounds_repeated_here_are_the_code_providers():
    text = (st.REPO / "providers" / "vcs" / "github.py").read_text(encoding="utf-8")
    files = int(re.search(r"^MAX_FILES = (\d+)$", text, re.M).group(1))
    size = 1
    for factor in re.search(r"^MAX_FILE_BYTES = ([\d *]+)$", text, re.M).group(1).split("*"):
        size *= int(factor)
    assert changeset.LIMITS == {"paths": files, "file_bytes": size}


# --- the names that are taken (#1456) ------------------------------------------------------------------------------------


def provider_module():
    spec = importlib.util.spec_from_file_location("names_of_provider", st.REPO / "providers" / "vcs" / "github.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def both_take(provider, path: str) -> bool:
    """What the runtime answers, after checking that the code provider answers the same."""
    try:
        provider.check_path(path)
        taken = True
    except provider.ProviderError:
        taken = False
    assert changeset.provider_takes(path) is taken, ascii(path)
    return taken


def decomposed(text: str) -> str:
    return unicodedata.normalize("NFD", text)


TAKEN = ["a b.txt", "f (1).txt", "a,b", "D'Ávila", "a+b", "P&D", "x@y.md",      # each new sign
         "relatório.txt", "\u00c7/ǅ/ˈ/日本.txt", "nº ٣.txt", "हिन्दी.txt", "ไทย.txt", "q̣́.txt",      # each category
         "отчёт v2.txt", "отчёт.txt", "αβγ-abc.txt", "straße.txt", "src/a b/\u00e7\u00e3o.py", "a.-_b",      # the last two: 'ª', 'º' and the full-width digits have a plain form and are taken
         "1ª", "資料２", "ก\u0e49.txt", "Ա.txt", "Ꭰ-a.txt"]
REFUSED = {
    "a sign that is not listed": ["a=b", "a:b", "a\\b", "a*b", "a?b", "a[b]", "a|b", "a<b", "a>b", 'a"b', "a;b", "$a", "`a`", "~a", "a!b", "a#b", "a%b", "a^b", "a{b}"],
    "another category": ["😀.txt", "a–b", "a\u00a0b", "a\u200bb", "a\u202eb", "a\nb", "a\tb", "a\u3000b", "a½", "Ⅳ", "a\udce9", "a\ue000", "．git"],
    "not in NFC": [decomposed("relatório.txt"), "a\u212a", "src/" + decomposed("a\u00e7\u00e3o") + "/x"],
    "a space or '-' at an end, two spaces": [" a", "-a", "a ", "a  b", "src/ a", "src/a /b", "-\u00e7\u00e3o"],
    "nobody sees it": ["a\u034fb", "a\u115fb", "a\u1160b", "a\u17b4b", "a\u17b5b", "a\u180bb", "a\u180db", "a\u180fb", "a\u3164b", "a\ufe00b", "a\ufe0fb",
                       "a\uffa0b", "a\U000e0100b", "a\U000e01efb"],
    "plain letters on a Mac": ["opencode.j\u017fon", "\ufb00", "\ufb01le", "\ufb06"],
    "a word of two alphabets": ["\u0430pp.py", "src/p\u0430y.py", "a\u03bf", "\u03b1\u0430", "p\u0301\u0430"],
    "ends with a space or a dot": ["a b.", "a .", "\u00e7.", ".git .", "a b./x"],
    "an alphabet that looks like Latin, beside it": ["\u0531a", "a\u13a0", "\u2c81a", "\ua4d0a", "a\u1401"],
    "a plain letter written another way": ["\uff41pp.py", "\U0001d41app.py", "\u02b0", "\u2113", "\uff21"],
    "a mark that is not on a letter": ["\u0301", "1\u0301", "a-\u0301", "a \u0301", "\u00e7/\u0301"],
    "a mark of another script on a Latin, Greek or Cyrillic letter": ["a\U00016fe4b", "a\u0e49", "\u03b1\u05b0", "\u0434\u064e", "q\u0323\u0e49"],
    "as before": ["", ".", "..", ".git", "á/.GIT", "../á", "á/../b", "á//b", "á/", "/á", "é" * 1025],
}


def test_the_names_taken_and_refused_are_the_same_in_the_runtime_and_the_provider():
    provider = provider_module()
    assert [n for n in TAKEN if not both_take(provider, n)] == []
    assert {why: [n for n in names if both_take(provider, n)] for why, names in REFUSED.items()} == {why: [] for why in REFUSED}


def test_every_code_point_gets_the_same_answer_and_none_taken_is_one_that_nobody_sees():
    provider = provider_module()
    unseen = []
    for code in range(0x110000):
        c = chr(code)
        for name in (c, f"1{c}1", f"\u0e01{c}"):      # digits make no word of two alphabets; a Thai letter takes a mark
            if name != "1/1" and both_take(provider, name) and any(a <= code <= b for a, b in hidden_text.REFUSED):
                unseen.append(f"U+{code:04X}")
    assert unseen == []


def test_the_providers_patterns_take_the_new_names_and_no_new_sign_of_a_pattern():
    provider = provider_module()
    for glob in ("src/a b (1).txt", "docs/a\u00e7\u00e3o/*", "D'Ávila, P&D + x@y.md", "src/*.py", "-x*", "\u043e\u0442\u0447*", "*\u0447?"):
        assert provider.check_glob(glob) == glob
    for glob in ("a$b", "a=b*", "a  *", "\u0430pp*", "a/**", "../\u00e7*"):
        with pytest.raises(provider.ProviderError):
            provider.check_glob(glob)


@pytest.mark.parametrize("path, entry, protected", [
    ("segredos/chave.txt", "segredos/", True),
    ("segredos/a\u00e7\u00e3o.txt", "segredos/", True),
    ("a\u00e7\u00e3o/x.txt", decomposed("a\u00e7\u00e3o/"), True),
    ("A\u00e7\u00e3o/x.txt", "a\u00e7\u00e3o/", True),
    ("a\u00e7\u00e3o2/x.txt", "a\u00e7\u00e3o/", False),
    ("strasse/x.txt", "straße/", True),      # an entry that is not ASCII covers the ASCII spelling a Mac reads as its folder
    ("strasse/x.txt", "straße/*", True),
    ("Segredos/x.txt", "segredos/", True),      # both ASCII: asked in the same form
    ("straße/x.txt", "stra?e/*", True),      # folding makes two letters of one: what was protected as written stays so
])
def test_a_protected_path_that_is_not_ascii_is_covered_in_every_spelling(path, entry, protected):
    assert changeset.matches(path, [entry]) is protected


@pytest.mark.parametrize("held, made", [
    (decomposed("relatórios") + "/velho.txt", "relatórios/novo.txt"),      # the folder is there decomposed
    ("A\u00e7\u00e3o.txt", "a\u00e7\u00e3o.txt"),                                              # the file is there in another case
    ("docs-x/\u00c7\u00e3o/a.txt", "docs-x/\u00e7\u00e3o/b.txt"),                             # a folder above it is
])
def test_a_second_spelling_of_a_name_is_refused_and_the_other_files_are_kept(tree, tmp_path, held, made):
    run_dir, base = copy_of(tmp_path, {held: "1\n"})
    write(run_dir / "cwd", {made: "2\n", "good.txt": "3\n"})
    found = compute(run_dir, base, [held])
    assert found["refused"] == [{"path": made, "reason": "another file has this name in another spelling"}]
    assert [f["path"] for f in found["files"]] == ["good.txt"]


def test_a_rename_to_another_spelling_is_taken(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, {"A\u00e7\u00e3o/a.txt": "1\n"})
    (run_dir / "cwd" / "A\u00e7\u00e3o" / "a.txt").unlink()
    (run_dir / "cwd" / "A\u00e7\u00e3o").rmdir()
    write(run_dir / "cwd", {"a\u00e7\u00e3o/a.txt": "1\n"})
    found = compute(run_dir, base, ["A\u00e7\u00e3o/a.txt"])
    assert found["blocked"] is False and found["removed"] == ["A\u00e7\u00e3o/a.txt"] and [f["path"] for f in found["files"]] == ["a\u00e7\u00e3o/a.txt"]


# --- the executable bit of a project's file (#1457) ----------------------------------------------------------------------

SCRIPTS = {"bin/changed.sh": 0o755, "bin/untouched.sh": 0o755, "bin/takes.sh": 0o755, "bin/gives.sh": 0o644,
           "bin/special.sh": 0o6755, "bin/plain.sh": 0o644, "bin/group.sh": 0o654}


def run_on_scripts(tmp_path) -> tuple:
    """One run of the stand-in over a project's scripts, filled into the copy by the lab facade. What the run does to
    them is done after the base commit: (the run's outputs, the change set)."""
    project = tmp_path / "scripts-project"
    write(project, {rel: "echo 1\n" for rel in SCRIPTS})
    for rel, mode in SCRIPTS.items():
        os.chmod(project / rel, mode)
    modes = {}

    def work(copy, root):
        cwd = Path(copy)
        modes.update({rel: (cwd / rel).stat().st_mode & 0o7777 for rel in SCRIPTS})
        (cwd / "bin" / "changed.sh").write_text("echo 2\n")
        (cwd / "bin" / "special.sh").write_text("echo 2\n")
        os.chmod(cwd / "bin" / "takes.sh", 0o644)
        os.chmod(cwd / "bin" / "gives.sh", 0o755)

    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [(str(project / rel), rel) for rel in SCRIPTS],
                            str(tmp_path / "data" / "run-scripts"), prepare=work)
    assert out["status"] == "ok", out["failure"]
    made = compute(Path(out["run_dir"]), out["base_commit"], list(SCRIPTS))
    return modes, out, made


def test_an_executable_file_enters_the_copy_executable_and_no_other_mode_bit_does(tree, tmp_path):
    modes, _out, _made = run_on_scripts(tmp_path)
    assert {rel: bool(mode & 0o100) for rel, mode in modes.items()} == {rel: bool(mode & 0o100) for rel, mode in SCRIPTS.items()}
    assert not modes["bin/group.sh"] & 0o111      # the owner's bit decides, as for git
    assert not [rel for rel, mode in modes.items() if mode & 0o7000]


def test_a_script_a_run_changes_stays_executable_and_one_it_leaves_alone_is_not_changed(tree, tmp_path):
    _modes, _out, made = run_on_scripts(tmp_path)
    found = {f["path"]: (f["change"], f["executable"]) for f in made["files"] if f["path"].startswith("bin/")}
    assert found == {"bin/changed.sh": ("changed", True), "bin/special.sh": ("changed", True),
                     "bin/takes.sh": ("mode", False), "bin/gives.sh": ("mode", True)}


def test_the_pull_request_step_sends_a_changed_script_with_mode_755(tree, tmp_path):
    _modes, out, made = run_on_scripts(tmp_path)
    changeset.store(out["run_dir"], made)
    stored = dict(changeset.load(out["run_dir"]), project_commit="a" * 40)
    pull_request = st.load("effect_pull_request")
    doc = pull_request.document("pull_request", {"code": {"provider": "github", "repo": "demo/demo", "base": "main",
                                                          "branch_prefix": "run/"}},
                                {}, {"title": "Change the scripts", "body": "Invented."}, stored, {"parent_id": "r1"}, "0" * 64)
    script, sent = tmp_path / "provider.py", []
    script.write_text("# never started: the calls are taken below\n")

    def provider(argv):
        sent.append(argv)
        return subprocess.CompletedProcess(argv, 0, json.dumps({"base_commit": "a" * 40, "branch_exists": False, "on_base": True, "moved_paths": []}), "")

    pull_request.execute(doc, stored["dir"], str(tmp_path / "work"), str(script), "key", provider)
    given = [argv for argv in sent if "commit-files" in argv][-1]
    modes = [given[i + 1] for i, word in enumerate(given) if word == "--mode"]
    assert "bin/changed.sh=755" in modes and "bin/takes.sh=644" in modes


@pytest.mark.parametrize("filemode, indexed, on_disk, expected", [
    ("false", False, 0o777, False),      # a mount where every file looks executable: git's index says it is not
    ("false", True, 0o644, True),        # a file system without modes: git's index says it is
    ("true", True, 0o755, True),
])
def test_a_file_git_tracks_enters_the_copy_with_the_mode_of_the_index(tree, tmp_path, filemode, indexed, on_disk, expected):
    project = tmp_path / "indexed-project"
    write(project, {"tool.sh": "echo 1\n", "loose.sh": "echo 1\n"})
    git(project, "init", "-q")
    git(project, "config", "core.filemode", filemode)
    git(project, "add", "tool.sh")
    git(project, "update-index", "--chmod=" + ("+x" if indexed else "-x"), "tool.sh")
    os.chmod(project / "tool.sh", on_disk)
    os.chmod(project / "loose.sh", 0o755)
    modes = {}

    def work(copy, root):
        cwd = Path(copy)
        modes.update({rel: bool((cwd / rel).stat().st_mode & 0o100) for rel in ("tool.sh", "loose.sh")})
        (cwd / "tool.sh").write_text("echo 2\n")

    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [(str(project / rel), rel) for rel in ("tool.sh", "loose.sh")],
                            str(tmp_path / "data" / "run-indexed"), prepare=work)
    assert out["status"] == "ok", out["failure"]
    assert modes == {"tool.sh": expected, "loose.sh": True}      # a file git does not track: the disk's
    made = compute(Path(out["run_dir"]), out["base_commit"], ["tool.sh"])
    assert {f["path"]: f["executable"] for f in made["files"] if f["path"].endswith(".sh")} == {"tool.sh": expected}


def test_a_project_whose_index_git_cannot_read_still_fills_the_copy_with_the_disks_modes(tree, tmp_path):
    project = tmp_path / "broken-project"
    write(project, {"tool.sh": "echo 1\n"})
    git(project, "init", "-q")
    (project / ".git" / "index").write_bytes(b"not an index")
    os.chmod(project / "tool.sh", 0o755)
    modes = []

    def work(copy, root):
        modes.append(bool((Path(copy) / "tool.sh").stat().st_mode & 0o100))

    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [(str(project / "tool.sh"), "tool.sh")],
                            str(tmp_path / "data" / "run-broken"), prepare=work, web=True)
    assert out["status"] == "ok", out["failure"]
    assert modes == [True]
