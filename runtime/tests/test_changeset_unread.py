"""When the changes of a code run cannot be read, none of its files enters the project (issue #1454). Offline: the helpers of
test_changeset.py, the lab's host executor and the stand-in adapter of runtime/tests/standin_tree.py; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_changeset_unread.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset import changeset, code, git, git_project, tree  # noqa: F401  (tree is a fixture)

lab = st.load("lab")
ops = st.load("ops")
autonomy = st.load("autonomy")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")

STATE = "docs/workbench/state.md"
FILES = {"src/app.py": "v1\n", "docs/product/rules.md": "old\n"}
RUN = ("echo new > docs/product/rules.md\necho added > docs/product/new.md\necho v2 > src/app.py\n"
       f"echo '- a line of the run' >> {STATE}\n")
FAULTS = ("timeout", "no-base", "container")


def break_difference(patch, fault: str) -> None:
    """Make the next difference fail; every other command and run goes through."""
    command, skill = lab.run_command, lab.run_skill
    if fault == "no-base":
        patch.setattr(lab, "run_skill", lambda *a, **k: {**skill(*a, **k), "base_commit": None})
        return

    def run_command(argv, *a, **k):
        if "changeset" not in argv:
            return command(argv, *a, **k)
        if fault == "container":
            raise lab.LabError("container", "the image is gone")
        return {"returncode": None, "stdout": "", "stderr": "", "timed_out": True}

    patch.setattr(lab, "run_command", run_command)


def unread(tree, patch, fault: str) -> tuple:
    path = git_project(tree, FILES)
    code(tree, RUN)
    ops.request(path, "Change the app.", "code-demo")
    break_difference(patch, fault)
    out = ops.run_next(path)
    return path, out


@pytest.mark.parametrize("fault", FAULTS)
def test_nothing_enters_the_project_when_the_difference_fails(tree, monkeypatch, fault):
    path, out = unread(tree, monkeypatch, fault)
    assert out["status"] == "ok" and out["task_state"] == "waiting" and out["returned"] == []
    assert git(tree["project"], "status", "--porcelain", "--untracked-files=all") == ""
    kept = {k["path"] for k in out["kept"]}
    assert {"docs/product/rules.md", "docs/product/new.md", "src/app.py", STATE} <= kept
    item = ops.pending(path, out["pending_id"])
    assert item["payload"]["changeset"]["error"].startswith("the change set could not be computed")
    assert "The change set could not be computed" in item["body"]
    assert item["payload"]["notes"] == [["RUN_WORK_NOT_READ", {}]]
    assert item["body"].startswith(phrases.en("RUN_WORK_NOT_READ") + "\n\n")
    assert not (Path(out["run_dir"]) / "changeset").exists()


def test_a_change_set_that_cannot_be_stored_leaves_no_half_folder(tree, monkeypatch):
    def store(run_dir, made):
        (Path(run_dir) / "changeset").mkdir()
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(changeset, "store", store)
    path = git_project(tree, FILES)
    code(tree, RUN)
    ops.request(path, "Change the app.", "code-demo")
    out = ops.run_next(path)
    assert out["task_state"] == "waiting" and out["returned"] == []
    assert git(tree["project"], "status", "--porcelain", "--untracked-files=all") == ""
    assert not (Path(out["run_dir"]) / "changeset").exists()


def test_unread_work_with_a_declared_document_is_said_once_by_its_own_note(tree, monkeypatch):
    declared = tree["tree"] / "skills" / "demo-code" / "SKILL.md"
    text = declared.read_text()
    assert "outputs: []" in text
    declared.write_text(text.replace("outputs: []", "outputs: [docs/product/new.md]"))
    path, out = unread(tree, monkeypatch, "timeout")
    item = ops.pending(path, out["pending_id"])
    assert "not_placed" not in item["payload"] and item["payload"]["notes"] == [["RUN_WORK_NOT_READ", {}]]


@pytest.mark.parametrize("cause", ["changed", "another-reason", "not-read"])
def test_a_blocked_set_offers_no_release_beside_the_files_left_out(tree, monkeypatch, cause):
    declared = tree["tree"] / "skills" / "demo-code" / "SKILL.md"
    declared.write_text(declared.read_text().replace("outputs: []", "outputs: [docs/business/new.md]"))
    path = git_project(tree, FILES)
    (tree["project"] / ".gitignore").write_text(".workbench-local/\ndocs/business/\n")
    git(tree["project"], "commit", "-q", "-a", "-m", "the person's documents stay out of git")
    text = "AKIA" + "Q" * 16 if cause == "another-reason" else "added"
    if cause == "not-read":      # too large to enter the copy: the run cannot read what is there
        (tree["project"] / "docs" / "business").mkdir(parents=True)
        (tree["project"] / "docs" / "business" / "new.md").write_bytes(b"x" * (st.load("workcopy").SCAN_MAX + 1))
    code(tree, f"mkdir -p docs/business; echo {text} > docs/business/new.md\necho v2 > src/app.py\nrm docs/product/rules.md\necho KEY={'AKIA' + 'Q' * 16} > leak.txt\n")      # a removal beside a refused file: never released
    ops.request(path, "Change the app.", "code-demo")
    real = lab.run_skill

    def meanwhile(*args, **kwargs):
        result = real(*args, **kwargs)
        if cause == "changed":
            (tree["project"] / "docs" / "business").mkdir(parents=True, exist_ok=True)
            (tree["project"] / "docs" / "business" / "new.md").write_text("the person's\n")
        return result

    monkeypatch.setattr(lab, "run_skill", meanwhile)
    item = ops.pending(path, ops.run_next(path)["pending_id"])
    assert item["payload"]["changeset"]["blocked"] is True and item["payload"]["not_placed"] == ["docs/business/new.md"]
    assert item["payload"]["notes"] == [["RUN_FILES_REFUSED", {}]]
    word = "not read" if cause == "not-read" else "not placed"
    assert item["body"].rstrip().splitlines()[-1].startswith(f"- {word}: docs/business/new.md")


@pytest.mark.parametrize("line", ["head -c 6000000 /dev/zero > src/big", "for i in $(seq 1 51); do echo x > src/f$i.txt; done"], ids=["size", "paths"])
def test_a_blocked_set_with_no_note_of_its_own_still_takes_a_reply_as_the_answer(tree, monkeypatch, line):
    declared = tree["tree"] / "skills" / "demo-code" / "SKILL.md"
    declared.write_text(declared.read_text().replace("outputs: []", "outputs: [docs/business/new.md]"))
    path = git_project(tree, FILES)
    (tree["project"] / ".gitignore").write_text(".workbench-local/\ndocs/business/\n")
    git(tree["project"], "commit", "-q", "-a", "-m", "the person's documents stay out of git")
    code(tree, f"mkdir -p docs/business; echo added > docs/business/new.md\n{line}\n")
    ops.request(path, "Change the app.", "code-demo")
    real = lab.run_skill

    def meanwhile(*args, **kwargs):
        result = real(*args, **kwargs)
        (tree["project"] / "docs" / "business").mkdir(parents=True, exist_ok=True)
        (tree["project"] / "docs" / "business" / "new.md").write_text("the person's\n")
        return result

    monkeypatch.setattr(lab, "run_skill", meanwhile)
    item = ops.pending(path, ops.run_next(path)["pending_id"])
    assert item["payload"]["changeset"]["blocked"] is True
    assert refusal_note.asks(item)      # what the messaging bridge asks of a card a reply names
    assert item["payload"]["notes"] == [["RUN_FILES_REFUSED_AGAIN", {}]]
    assert item["body"].startswith(phrases.en("RUN_FILES_REFUSED_AGAIN") + "\n\n")


def test_unread_work_is_released_by_nobody(tree, monkeypatch):
    path, out = unread(tree, monkeypatch, "timeout")
    with pytest.raises(ops.OpsError, match="could not be computed"):
        ops.release(path, out["pending_id"])
    item = ops.pending(path, out["pending_id"])
    assert item["payload"]["ending"] == "done"
    mode = {"enabled": True, "checkpoints": "end"}
    assert autonomy.review_action({"skill": "demo-code"}, item, mode, proven=True, mandatory=False) == "hold"


def test_an_answer_runs_it_again_and_its_change_set_is_then_whole(tree, monkeypatch):
    with monkeypatch.context() as broken:
        path, first = unread(tree, broken, "timeout")
    ops.answer(path, first["pending_id"], "Do it again.")
    second = ops.run_next(path)
    made = ops.pending(path, second["pending_id"])["payload"]["changeset"]
    assert "error" not in made and made["blocked"] is False
    stored = changeset.load(second["run_dir"])
    assert {f["path"] for f in stored["files"]} == {"src/app.py", "docs/product/rules.md", "docs/product/new.md"}


def test_a_file_name_that_is_not_utf8_leaves_no_task_running(tree):
    path = git_project(tree, FILES)
    code(tree, RUN + 'echo x > "src/caf$(printf \'\\351\').txt"\n')
    ops.request(path, "Change the app.", "code-demo")
    out = ops.run_next(path)
    assert out["status"] == "ok" and out["task_state"] == "waiting" and out["returned"] == []
    assert "error" in ops.pending(path, out["pending_id"])["payload"]["changeset"]
    assert git(tree["project"], "status", "--porcelain", "--untracked-files=all") == ""


@pytest.mark.parametrize("state", ["unread", "blocked"])
def test_the_task_board_does_not_release_what_nobody_may_release(tree, tmp_path, monkeypatch, state):
    provider = tree["tree"] / "providers" / "issue-tracker"
    provider.mkdir(parents=True)
    shutil.copyfile(st.REPO / "providers" / "issue-tracker" / "local.py", provider / "local.py")
    board = tmp_path / "board"
    board.mkdir()
    config = tree["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text(encoding="utf-8")), "task_board": {"provider": "local", "dir": str(board)}}), encoding="utf-8")
    path = git_project(tree, FILES)
    code(tree, RUN if state == "unread" else "echo 'KEY=AKIA" + "Q" * 16 + "' > leak.txt\n")
    ops.request(path, "Change the app.", "code-demo")
    if state == "unread":
        break_difference(monkeypatch, "timeout")
    out = ops.run_next(path)
    ops.sync(path)
    item = board / (ops.task(path, out["ran"])["task"]["remote_id"] + ".md")
    item.write_text(item.read_text(encoding="utf-8").replace("State: waiting", "State: done", 1), encoding="utf-8")
    [refused] = ops.sync(path)["board"]["refused"]
    assert refused["task"] == out["ran"] and ("could not be computed" if state == "unread" else "blocked") in refused["reason"]
    assert ops.task(path, out["ran"])["task"]["state"] == "waiting" and ops.pending(path, out["pending_id"])["status"] == "open"
    assert "State: waiting" in item.read_text(encoding="utf-8")


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_a_refused_pull_request_review_with_the_note_is_still_said_in_the_persons_language(language):
    notes = [["RUN_WORK_NOT_READ", {}]]
    said = ["REFUSED_PR_CHANGES_UNREAD", {}]
    opening = refusal_note.opening("the change set could not be computed", said)
    item = {"kind": "review", "body": opening + "\n\n" + refusal_note.noted(notes, "The reply."),
            "payload": {"notes": notes, "effect": {"opened": False, "why": "the change set could not be computed", "said": said}}}
    shown = refusal_note.decision(item, {}, language)["body"]
    assert shown.endswith(phrases.text("RUN_WORK_NOT_READ", {"language": language}) + "\n\nThe reply.")
    assert phrases.text("REFUSED_PR_CHANGES_UNREAD", {"language": language}) in shown and opening not in shown
    assert refusal_note.unnoted(item) == opening + "\n\nThe reply."
