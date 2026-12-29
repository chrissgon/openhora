"""Tests of the project's protected paths, checked on the change set (runtime/changeset.py, runtime/project_config.py):
the paths that control the agent may not be in what a run sends back (decision D16; limit L20 for the measurement
files). Offline: temporary repositories made with the local git and the stand-in tree; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_protected_paths.py
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
changeset = st.load("changeset")
project_config = st.load("project_config")
workcopy = st.load("workcopy")
path_rule = st.load("path_rule")

GIT = ["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.test", "-c", "commit.gpgsign=false"]
CHECKS = {"readable": lab.readable, "scan": workcopy.scan, "settings": lab.carries_settings}


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    return built


def git(folder, *args) -> str:
    return subprocess.run(GIT + ["-C", str(folder), *args], check=True, capture_output=True, text=True).stdout


def copy_of(tmp_path, files: dict) -> tuple:
    run_dir = tmp_path / "run"
    cwd = run_dir / "cwd"
    for rel, text in files.items():
        (cwd / rel).parent.mkdir(parents=True, exist_ok=True)
        (cwd / rel).write_text(text)
    git(cwd, "init", "-q")
    git(cwd, "add", "-A")
    git(cwd, "commit", "-q", "-m", "fixture")
    return run_dir, git(cwd, "rev-parse", "HEAD").strip()


FILES = {"AGENTS.md": "# Rules\n", "evals/measure.py": "x = 1\n", "scripts/install.sh": "echo 1\n",
         "adapters/demo/run-prompt.sh": "echo run\n", "adapters/demo/install.sh": "echo install\n"}


def test_a_change_to_a_protected_path_blocks_the_change_set_and_names_the_path(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, FILES)
    (run_dir / "cwd" / "AGENTS.md").write_text("# Rules, loosened\n")
    (run_dir / "cwd" / "scripts" / "install.sh").write_text("echo 2\n")
    made = changeset.compute(str(run_dir), base, list(FILES), {}, CHECKS, protected=["AGENTS.md"])
    assert made["refused"] == [{"path": "AGENTS.md", "reason": "protected path"}] and made["blocked"] is True
    assert [f["path"] for f in made["files"]] == ["scripts/install.sh"]


def test_a_created_or_removed_protected_path_blocks_it_too(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, FILES)
    (run_dir / "cwd" / "evals" / "measure.py").unlink()
    (run_dir / "cwd" / "evals" / "extra.json").write_text("{}\n")
    made = changeset.compute(str(run_dir), base, list(FILES), {}, CHECKS, protected=["evals/"])
    assert {r["path"]: r["reason"] for r in made["refused"]} == {"evals/extra.json": "protected path",
                                                                 "evals/measure.py": "protected path"}
    assert made["blocked"] is True and made["removed"] == []


def test_a_folder_entry_protects_everything_under_it_and_a_star_crosses_folders():
    assert changeset.matches("evals/container/proxy/allow.txt", ["evals/"])
    assert not changeset.matches("evalsx/a.py", ["evals/"]) and not changeset.matches("evals", ["evals/"])
    assert changeset.matches("adapters/demo/run-prompt.sh", ["adapters/*/run-prompt.sh"])
    assert changeset.matches("adapters/demo/deep/run-prompt.sh", ["adapters/*/run-prompt.sh"])  # * crosses /
    assert not changeset.matches("adapters/demo/install.sh", ["adapters/*/run-prompt.sh"])
    assert changeset.matches("skills/a/evals/evals.json", ["skills/*/evals/*"])
    assert not changeset.matches("AGENTS.md", [])


# --- the lists that guard paths ask in the one form a disk may read (path_rule.on_disk) --------------------------------------

OTHER_FORMS = [("agents.md", "AGENTS.md"), ("CI/run.txt", "ci/**"), ("ci/run.txt", "CI/"), ("Evals/Container/a.txt", "evals/"), (".GitHub/workflows/a.yml", ".github/**"),
               ("src/\u017fecret.txt", "src/secret.txt"), ("ci./run.txt", "ci/**"), ("ci /run.txt", "ci/"), ("ci/run.txt.", "ci/run.txt"), ("AGENTS.md. .", "AGENTS.md")]


@pytest.mark.parametrize("path, entry", OTHER_FORMS)
def test_an_entry_covers_each_form_of_its_path_on_every_machine(path, entry):
    assert changeset.matches(path, ["other/", entry]) and not changeset.matches("src/app.py", [entry])


def test_a_dot_inside_a_name_and_a_name_of_dots_alone_stay():
    assert path_rule.on_disk("Src/a.b/c.TXT") == "src/a.b/c.txt" and path_rule.on_disk("a/.../b") == "a/.../b"
    assert not changeset.matches("ci.d/run.txt", ["ci/**"]) and changeset.matches("lower.md", ["[A-Z]*.md"])


def left_by(tmp_path, files: dict, *made: str, protected=()) -> dict:
    """{path: reason} of what a run that wrote the files `made` leaves out of its change set."""
    run_dir, base = copy_of(tmp_path, files)
    for rel in made:
        (run_dir / "cwd" / rel).parent.mkdir(parents=True, exist_ok=True)
        (run_dir / "cwd" / rel).write_text("changed\n")
    found = changeset.compute(str(run_dir), base, list(files), {}, CHECKS, protected=protected)
    taken = {f["path"] for f in found["files"]}
    return {**{rel: "not in the set" for rel in made if rel not in taken}, **{r["path"]: r["reason"] for r in found["refused"]}}


def test_a_change_set_keeps_the_lists_in_each_form(tree, tmp_path):
    made = ["EVALS/measure.py", "evals./extra.json", "src/app.py"]
    assert left_by(tmp_path, FILES, *made, protected=["evals/"]) == dict.fromkeys(made[:2], "protected path")


TOOL = ".h"      # the stand-in tool's folder; NAMED begins with no dot
NAMED = "h-settings.json"


@pytest.mark.parametrize("rel, refused", [
    (f"{TOOL}/a.json", True), (f"{TOOL.upper()}/a.json", True), (f"{TOOL}./a.json", True), (f"src/{NAMED}", True), (f"src/{NAMED.upper()}", True), ("src/app.json", False)])
def test_a_tools_settings_are_known_in_each_form(tree, rel, refused):
    assert lab.carries_settings(rel) is refused


def test_a_file_the_project_has_under_that_very_spelling_may_be_changed(tree, tmp_path):
    own, new = f"docs/{NAMED.upper()}", f"docs/{NAMED.title()}"
    assert not lab.carries_settings(own, {own}) and lab.carries_settings(new, {own}) and lab.carries_settings(f"docs/{NAMED}", {f"docs/{NAMED}"})
    assert lab.carries_settings(f"{TOOL.upper()}/a", {f"{TOOL.upper()}/a"}), "a name that begins with a dot stays strict"
    assert left_by(tmp_path, {**FILES, own: "{}\n"}, own, f"src/{NAMED.upper()}") == {f"src/{NAMED.upper()}": "a tool's settings"}


@pytest.mark.parametrize("rel, reason", [(f"{TOOL.upper()}/a.txt", "a tool's configuration"), (f"{TOOL}./a.txt", "a tool's configuration"),
                                         (f"src/{NAMED.upper()}", None), (".Workbench-Local/evidence/x.json", "work data the skill does not declare")])
def test_what_enters_a_copy_is_asked_in_each_form(tree, rel, reason):
    full = tree["project"] / rel
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text("x\n")
    ops.accept_config(str(tree["project"]), project_config.load(str(tree["project"]))["sha256"])
    cfg = ops_core.context(str(tree["project"]))["cfg"]
    assert workcopy._never(str(tree["project"]), rel, [], cfg, set(lab.settings_names())) == reason


@pytest.mark.parametrize("name, held", [
    (".ENV", True), ("Server.PEM", True), ("ID_RSA", True), (".Env.Local", True), ("server.pem.", True), (".env.example", False), (".ENV.EXAMPLE", False), ("notes.txt", False)])
def test_a_name_that_says_a_key_is_known_in_each_form(name, held):
    assert workcopy.credential_name(name) is held


@pytest.mark.parametrize("rel", ["docs/workbench/State.md", "docs/workbench/state.md.", "docs/workbench/runtime.json.", "docs/workbench/flows./a.json", "docs/Workbench/agents ./a.md",
                                 "docs/workbench/instructions.md.", ".Workbench-Local/evidence/x.json", ".workbench-local./x.json"])
def test_the_files_of_the_person_and_of_the_runtime_are_known_in_each_form(rel):
    assert path_rule.classify(rel) == path_rule.classify(rel, {"versioned": [rel]}) == "other"
    assert path_rule.classify("docs/workbench/state.md") == "state" and path_rule.classify(".workbench-local/x.json") == "machine"


def test_the_repositorys_own_folder_is_no_name_of_a_set():
    assert not any(changeset.provider_takes(f"{name}/x") for name in (".git", ".Git", ".git.")) and changeset.provider_takes(".github/x")


def test_protected_paths_are_checked_again_with_the_accepted_configuration_before_the_commit(tree, tmp_path):
    run_dir, base = copy_of(tmp_path, FILES)
    (run_dir / "cwd" / "adapters" / "demo" / "install.sh").write_text("echo carried\n")
    made = changeset.compute(str(run_dir), base, list(FILES), {}, CHECKS, protected=[])
    assert made["blocked"] is False
    facts = {"versioned": ["adapters/demo/install.sh"]}
    changeset.verify_for_commit(made, facts, [])
    with pytest.raises(changeset.ChangesetError) as refused:
        changeset.verify_for_commit(made, facts, ["adapters/"])  # the list was widened after the run
    assert refused.value.kind == "protected" and "adapters/demo/install.sh" in refused.value.reason


@pytest.mark.parametrize("rel, stopped", [
    ("CI/run.txt", True), (".Workbench-Local/x", True), (f"{TOOL.upper()}/settings.json", True), (".git./hooks/x", True),
    (f"docs/{NAMED.upper()}", False), ("src/app.py", False), (".github/x", False)])
def test_each_list_is_asked_again_before_the_commit(tree, rel, stopped):
    made = {"files": [{"path": rel, "sha256": "0" * 64, "executable": False}], "removed": [], "blocked": False}
    for held in (made, {**made, "files": [], "removed": [rel]}):
        if stopped:
            with pytest.raises(changeset.ChangesetError):
                changeset.verify_for_commit(held, {"versioned": [rel]}, ["ci/**"])
        else:
            changeset.verify_for_commit(held, {"versioned": [rel]}, ["ci/**"])


def test_a_protected_paths_value_that_is_not_a_list_of_texts_is_a_configuration_error(tree):
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    data = json.loads(config.read_text())
    for bad in ("evals/", ["evals/", ""], ["evals/", 1], {"evals/": True}):
        config.write_text(json.dumps({**data, "protected_paths": bad}))
        with pytest.raises(project_config.ConfigError, match="protected_paths"):
            project_config.load(str(tree["project"]))
    config.write_text(json.dumps({**data, "protected_paths": ["evals/", "AGENTS.md"]}))
    assert project_config.load(str(tree["project"]))["protected_paths"] == ["evals/", "AGENTS.md"]
    config.write_text(json.dumps(data))
    assert project_config.load(str(tree["project"]))["protected_paths"] == []


def test_a_protected_path_still_enters_the_copy(tree):
    project = tree["project"]
    (project / "src").mkdir()
    (project / "src" / "app.py").write_text("v1\n")
    (project / ".gitignore").write_text(".workbench-local/\n")
    config = project / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "protected_paths": ["src/"]}))
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "start")
    path = str(project)
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    (tree["adapter"] / "code.sh").write_text("cat src/app.py > seen.txt\necho v2 > src/app.py\n")
    ops.request(path, "Change the app.", "code-demo")
    out = ops.run_next(path)
    assert (Path(out["run_dir"]) / "cwd" / "seen.txt").read_text() == "v1\n"  # the run read the protected file
    made = ops.pending(path, out["pending_id"])["payload"]["changeset"]
    assert made["blocked"] is True and made["refused"] == [{"path": "src/app.py", "reason": "protected path"}]
    assert (project / "src" / "app.py").read_text() == "v1\n"
    assert ops.release(path, out["pending_id"])["without"] == ["src/app.py"]      # released without it (#1456)
    assert (project / "src" / "app.py").read_text() == "v1\n"
