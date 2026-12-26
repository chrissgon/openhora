"""A document this request wrote does not stop its code step (issue #1452). Offline: the helpers of test_changeset.py
and test_effects.py and the stand-in skills; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_request_documents.py
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset import code, git, git_project, tree  # noqa: F401  (tree is a fixture)
from test_effects import CODE, answers

ops = st.load("ops")
workcopy = st.load("workcopy")
phrases = st.load("phrases")

SPEC = "docs/business/icp.md"
MARKET = "docs/business/market.md"
# What the document step writes at its n-th run: one more line each time.
WRITES = 'printf "# Spec\\n\\nstep %s\\n" "$1" > docs/business/icp.md\n'


def writes(tree, script: str = WRITES) -> None:
    """The document step runs `script` in the copy, with the number of its run as $1, in place of the stand-in's own."""
    adapter = tree["adapter"] / "run-prompt.sh"
    text, mark = adapter.read_text(), "  demo-writes)\n"
    assert text.count(mark) == 1
    adapter.write_text(text.replace(mark, mark + '    (cd "$cwd" && sh "$here/writes.sh" "$n"); echo "Wrote the documents." > "$out/response.md" ;;\n'
                                              '  demo-writes-as-built)\n'))
    (tree["adapter"] / "writes.sh").write_text(script)


def flow(tree, *skills, name="doc-code") -> str:
    """A flow of one task for each skill, each depending on the one before."""
    tasks = [{"key": f"t{i}", "skill": s, "title": f"Step {i}", "text": "do it.", **({"depends_on": [f"t{i - 1}"]} if i else {})}
             for i, s in enumerate(skills)]
    (tree["tree"] / "flows" / f"{name}.json").write_text(json.dumps({"flow": name, "title": "Doc and code", "tasks": tasks}))
    return name


def project(tree, *skills, files=None) -> str:
    """A repository with a committed specification, a document step that rewrites it, and a request for `skills`."""
    path = git_project(tree, files or {"src/app.py": "v1\n", SPEC: "# Spec\n\ncommitted\n", MARKET: "# Market\n"})
    writes(tree)
    code(tree, "echo v2 > src/app.py\n")
    ops.request(path, "Update the spec, then change the app.", flow(tree, *skills))
    return path


def step(path, release=True) -> dict:
    out = ops.run_next(path)
    assert out["status"] == "ok", out["failure"]
    if release:
        ops.release(path, out["pending_id"])
    return out


def refused(path) -> str:
    out = ops.run_next(path)
    assert out["status"] == "failed" and out["task_state"] == "failed", out
    reason = out["failure"]["reason"]
    assert reason.startswith("commit or stash the changes to tracked files first: a change set is made against a commit"), reason
    return reason


def test_a_committed_document_updated_by_this_request_does_not_stop_its_code_step(tree):
    path = project(tree, "demo-writes", "demo-code")
    first = step(path)
    record = json.loads((Path(first["run_dir"]) / "returned.json").read_text())
    assert [f["path"] for f in record["files"]] == [SPEC] and record["run"] == first["run_id"] and record["task"] == first["ran"]
    assert set(ops.pending(path, first["pending_id"])["payload"]["returned"][0]) == {"path", "class"}
    out = step(path, release=False)
    assert (tree["project"] / SPEC).read_text() == "# Spec\n\nstep 1\n"
    assert ops.pending(path, out["pending_id"])["payload"]["changeset"]["files"] == 1
    assert json.loads((Path(out["run_dir"]) / "returned.json").read_text())["files"] == []      # written also when empty


def test_two_document_steps_on_one_file_are_followed_back_to_the_commit(tree):
    path = project(tree, "demo-writes", "demo-writes", "demo-code")
    step(path)
    step(path)
    assert (tree["project"] / SPEC).read_text() == "# Spec\n\nstep 2\n"
    step(path, release=False)


@pytest.mark.parametrize("how", ["edited-after", "edited-before-the-run", "staged", "mode"])
def test_a_document_the_person_touched_stops_the_code_step(tree, how):
    path = project(tree, "demo-writes", "demo-code")
    spec = tree["project"] / SPEC
    if how == "edited-before-the-run":
        spec.write_text("# Spec\n\nthe person's unsaved line\n")
    step(path)
    if how == "edited-after":
        spec.write_text(spec.read_text() + "the person's line\n")
    elif how == "staged":
        git(tree["project"], "add", SPEC)
    elif how == "mode":
        os.chmod(spec, 0o755)
    refused(path)


def test_a_document_of_another_request_or_of_an_unreleased_task_stops_it(tree):
    path = project(tree, "demo-writes")
    step(path)      # released: its task is done
    ops.request(path, "Change the app.", "code-demo")
    refused(path)


def test_a_document_of_a_task_of_this_request_that_is_not_released_stops_it(tree):
    path = git_project(tree, {"src/app.py": "v1\n", SPEC: "# Spec\n\ncommitted\n"})
    writes(tree)
    (tree["tree"] / "flows" / "apart.json").write_text(json.dumps({"flow": "apart", "title": "Apart", "tasks": [
        {"key": "doc", "skill": "demo-writes", "title": "Doc", "text": "do it."},
        {"key": "code", "skill": "demo-code", "title": "Code", "text": "do it."}]}))
    ops.request(path, "Update the spec and change the app.", "apart")
    step(path, release=False)      # waiting: not done
    refused(path)


def test_the_record_of_a_run_that_failed_is_not_read(tree):
    path = project(tree, "demo-writes", "demo-code", "demo-code")
    step(path)
    st.fail(tree["adapter"], "adapter", 99)
    failed = ops.run_next(path)
    assert failed["status"] == "failed"
    (tree["adapter"] / "fail-times").unlink()
    ops.retry(path, failed["ran"])
    code(tree, "echo v3 > src/app.py\n")
    step(path)      # the failed run's task is done now
    spec = tree["project"] / SPEC
    had = hashlib.sha256(spec.read_bytes()).hexdigest()
    spec.write_text("the person's line\n")
    planted = {"run": failed["run_id"], "task": failed["ran"], "files": [{"path": SPEC, "before": had,
               "after": hashlib.sha256(spec.read_bytes()).hexdigest()}]}
    (Path(failed["run_dir"]) / "returned.json").write_text(json.dumps(planted))
    refused(path)


def test_a_document_written_after_a_later_run_made_the_set_stops_it(tree):
    """A document run can start first and write last: the order of the runs says nothing of the order of the writes."""
    path = git_project(tree, {"src/app.py": "v1\n", SPEC: "# Spec\n\ncommitted\n"})
    code(tree, 'echo "by code $1" >> docs/business/icp.md\n')
    (tree["tree"] / "flows" / "apart.json").write_text(json.dumps({"flow": "apart", "title": "Apart", "tasks": [
        {"key": "doc", "skill": "demo-writes", "title": "Doc", "text": "do it."},
        {"key": "first", "skill": "demo-code", "title": "Code", "text": "do it."},
        {"key": "next", "skill": "demo-code", "title": "Again", "text": "do it.", "depends_on": ["doc", "first"]}]}))
    asked = ops.request(path, "Update the spec and change the app.", "apart")
    # While the document step runs, the code step of the same request runs and ends: it saw the committed text.
    doc, first = [{"id": row["id"]} for row in asked["tasks"][:2]]
    returning = workcopy.returning
    inner = {}

    def after_the_code_step(*args, **kwargs):
        if args[4] == "demo-writes" and not inner:
            inner["run"] = ops.run_task(path, first["id"])
        return returning(*args, **kwargs)

    writes(tree)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(workcopy, "returning", after_the_code_step)
        written = ops.run_task(path, doc["id"])
    assert inner["run"]["status"] == "ok" and written["status"] == "ok" and written["run_id"] < inner["run"]["run_id"]
    ops.release(path, written["pending_id"])
    ops.release(path, inner["run"]["pending_id"])
    refused(path)


def test_a_clean_project_with_a_stash_is_not_refused(tree):
    path = git_project(tree)
    git(tree["project"], "config", "status.showStash", "true")
    (tree["project"] / "src" / "app.py").write_text("put aside\n")
    git(tree["project"], "stash", "-q")
    code(tree, "echo v2 > src/app.py\n")
    ops.request(path, "Change the app.", "code-demo")
    assert ops.run_next(path)["status"] == "ok"


def test_a_changed_file_whose_name_is_not_utf8_is_named(tree):
    name = os.fsdecode(b"src/caf\xe9.py")
    path = git_project(tree, {"src/app.py": "v1\n"})
    try:
        (tree["project"] / name).write_text("v1\n")
    except OSError:
        pytest.skip("this file system takes UTF-8 names only")
    git(tree["project"], "add", "-A")
    git(tree["project"], "commit", "-q", "-m", "a latin-1 name")
    (tree["project"] / name).write_text("edited\n")
    ops.request(path, "Change the app.", "code-demo")
    assert "src/caf" in refused(path)


def test_a_record_that_is_gone_or_unreadable_stops_it(tree):
    path = project(tree, "demo-writes", "demo-code")
    first = step(path)
    (Path(first["run_dir"]) / "returned.json").write_text("{")
    refused(path)


def test_a_document_of_the_change_set_that_the_code_step_wrote_goes_on(tree):
    path = project(tree, "demo-writes", "demo-code", "demo-code")
    code(tree, 'echo "by code $1" >> docs/business/icp.md\n')
    step(path)
    step(path)
    step(path, release=False)


def test_a_document_rewritten_after_the_change_set_stops_the_next_code_step(tree):
    path = project(tree, "demo-code", "demo-writes", "demo-code")
    code(tree, 'echo "by code $1" >> docs/business/icp.md\n')
    for _ in range(2):
        step(path)
    refused(path)


def test_the_refusal_names_the_files(tree):
    files = {f"src/f{i}.py": "v1\n" for i in range(7)}
    path = git_project(tree, files)
    for rel in files:
        (tree["project"] / rel).write_text("edited\n")
    ops.request(path, "Change the app.", "code-demo")
    reason = refused(path)
    assert reason.endswith(": " + ", ".join(f"src/f{i}.py" for i in range(5)) + " and 2 more"), reason


def test_a_name_with_a_line_break_adds_no_line_to_the_refusal(tree):
    path = git_project(tree, {"src/a\nb.py": "v1\n"})
    (tree["project"] / "src" / "a\nb.py").write_text("edited\n")
    ops.request(path, "Change the app.", "code-demo")
    reason = refused(path)
    assert "\n" not in reason and "src/a\\nb.py" in reason, reason


@pytest.mark.parametrize("code_edits_it", [False, True])
def test_the_pull_request_says_which_documents_stay_in_the_project(tree, code_edits_it):
    path = git_project(tree, {"src/app.py": "v1\n", SPEC: "# Spec\n\ncommitted\n"})
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    writes(tree, WRITES + 'echo new > docs/business/new.md\necho odd > "docs/business/a\nb.md"\n')
    code(tree, "echo v2 > src/app.py\n" + (f"echo by-code >> {SPEC}\n" if code_edits_it else ""))
    ops.request(path, "Update the spec and carry it.", flow(tree, "demo-writes", "demo-code", "demo-gate"), title="Carry it")
    step(path)
    step(path)
    item = ops.pending(path, step(path, release=False)["pending_id"])
    document = json.loads(Path(item["payload"]["effect_file"]).read_text())
    assert item["kind"] == "effect"
    stay = sorted(["docs/business/a\nb.md", "docs/business/new.md"] + ([] if code_edits_it else [SPEC]))
    assert document["left_in_project"] == stay
    assert (SPEC in {f["path"] for f in document["files"]}) is code_edits_it
    lines = "".join(f"- {name}\n" for name in stay).replace("a\nb.md", "a\\nb.md")
    assert f"{phrases.en('PR_DOCUMENTS_STAY')}\n{lines}" in item["body"]


def test_the_card_names_a_tracked_file_that_is_no_document_and_nothing_that_is_as_committed(tree):
    tokens, lint, market = "docs/design/tokens.json", "docs/business/new.lint.json", MARKET
    path = git_project(tree, {"src/app.py": "v1\n", tokens: "{}\n", market: "# Market\n"})
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "code": CODE}))
    git(tree["project"], "commit", "-q", "-a", "-m", "configure the code provider")
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    # The first run changes the market document, the second puts the committed text back.
    writes(tree, '''if [ "$1" = 1 ]; then printf "# Changed\\n" > docs/business/market.md
  mkdir -p docs/design; printf '{"a": 1}\\n' > docs/design/tokens.json; echo '{}' > docs/business/new.lint.json
else printf "# Market\\n" > docs/business/market.md; fi
''')
    code(tree, "echo v2 > src/app.py\n")
    ops.request(path, "Update the tokens and carry it.", flow(tree, "demo-writes", "demo-writes", "demo-code", "demo-gate"), title="Carry it")
    for _ in range(3):
        step(path)
    assert (tree["project"] / lint).is_file() and (tree["project"] / market).read_text() == "# Market\n"
    item = ops.pending(path, step(path, release=False)["pending_id"])
    assert json.loads(Path(item["payload"]["effect_file"]).read_text())["left_in_project"] == [tokens]
