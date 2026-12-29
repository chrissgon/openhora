"""The step that prepares a pull request cannot change the work it was given: what it changes is left out, the card says so, and the pull
request holds what the steps before it left (REAL-JOB-3-REPAIRS-0). Offline: the stand-in skills. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_pull_request_closed_change.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st
import test_send_back as sb
from test_changeset import changeset, token
from test_changeset_resumed import keep_prompts
from test_effects import CODE, answers
from test_gate_payload import gate_project, git, to_the_gate, tree  # noqa: F401  (tree is a fixture)

ops = st.load("ops")
ops_core = st.load("ops_core")
autonomy = st.load("autonomy")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")

EN = {"language": "en"}
KEY = "REFUSED_PR_STEP_CHANGED"
PAYLOAD = ('d=$(mktemp -d "$TMPDIR/tmp.XXXXXXXX")\n'
           "printf 'Base ← head: main ← wb/request-1\\nTitle: T\\nBody:\\nB\\n' > \"$d/payload.md\"\n"
           'sha=$( (sha256sum "$d/payload.md" 2>/dev/null || shasum -a 256 "$d/payload.md") | cut -d" " -f1)\n'
           "printf 'Nothing was pushed or created yet.\\n\\nPayload file: `%s/payload.md`, sha256 `%s`\\n\\nProceed? (yes/no)\\n' \"$d\" \"$sha\" > \"$1/response.md\"\n")
PROSE = "printf 'I fixed what the review named. Do you approve?\\n' > \"$1/response.md\"\n"


def at_the_gate(tree, script: str, change: str = "echo v2 > src/app.py\n") -> tuple:
    path = gate_project(tree)
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    (tree["adapter"] / "gate.sh").write_text(script)
    out = to_the_gate(tree, path, change)
    return path, out, ops.pending(path, out["pending_id"])


@pytest.mark.parametrize("line, paths", [
    ("echo v3 > src/app.py", ["src/app.py"]),
    ("echo new > src/more.py", ["src/more.py"]),
    ("rm src/app.py", ["src/app.py"]),
    ("chmod +x src/app.py", ["src/app.py"]),
    ("git checkout -q main -- src/app.py", ["src/app.py"]),
    ("git add -A; echo v3 > src/app.py; git -c user.name=a -c user.email=a@example.test commit -q -a --amend -m x", ["src/app.py"]),
    ('echo x > "a=b.txt"; echo v3 > src/app.py', ["a=b.txt", "src/app.py"]),
])
@pytest.mark.parametrize("reply", [PAYLOAD, PROSE], ids=["at-the-gate", "in-words"])
def test_what_the_step_changes_is_left_out_and_the_card_says_it(tree, line, paths, reply):
    path, out, item = at_the_gate(tree, line + "\n" + reply)
    kept = item["payload"]["changeset"]
    assert item["kind"] == ("question" if line.startswith("chmod") and reply == PROSE else "review"), item["body"]      # a change of mode alone is no written file
    assert kept["set_aside"] == paths and kept["blocked"] is False
    shown = refusal_note.decision(item, EN)["body"]
    assert shown.startswith((phrases.en("REFUSED_PR_NOT_OPENED") + " " if reply == PAYLOAD else "") + phrases.en(KEY)) and all(f"- left out, changed by this step: {p}" in item["body"] for p in paths)
    assert changeset.load(out["run_dir"]) is None and (refusal_note.asks(item) or item["kind"] == "question")
    assert not (tree["project"] / "src" / "more.py").exists() and (tree["project"] / "src" / "app.py").read_text() == "v1\n"
    with pytest.raises(ops.OpsError):      # its task is not done: nothing was opened
        ops.release(path, item["id"])
    (tree["adapter"] / "gate.sh").write_text('cat src/app.py > "$1/seen.txt"\n' + PAYLOAD)
    ops.answer(path, item["id"], "Write it again.")
    again = ops.run_next(path)
    card = ops.pending(path, again["pending_id"])
    assert (Path(again["run_dir"]) / "outputs" / "seen.txt").read_text() == "v2\n" and card["kind"] == "effect"
    doc = json.loads(Path(card["payload"]["effect_file"]).read_text())
    assert [f["path"] for f in doc["files"]] == ["src/app.py"] and doc["removed"] == []
    assert Path(card["payload"]["changeset_dir"], "files", "src", "app.py").read_text() == "v2\n"


def test_the_step_may_write_its_own_line_of_the_state_file(tree):
    _path, _out, item = at_the_gate(tree, 'echo "- 2026-10-05: prepared. (demo-gate)" >> docs/workbench/state.md\n' + PAYLOAD)
    assert item["kind"] == "effect" and "set_aside" not in item["payload"]["changeset"]


def test_no_mode_releases_a_card_that_leaves_something_out(tree):
    _path, _out, item = at_the_gate(tree, "echo v3 > src/app.py\necho Done. > \"$1/response.md\"\n")
    facts = autonomy.facts("a", autonomy.agents({"a": {"pack": "code", "mode": "autonomous"}}), [], "2026-01-01T00:00:00Z")
    assert autonomy.review_action({"milestone": 0}, {**item, "payload": {**item["payload"], "ending": "done", "why": "files changed"}}, facts, True, False) == "hold"


def test_the_prompt_says_that_the_work_is_closed_before_the_step_begins(tree):
    keep_prompts(tree)
    at_the_gate(tree, PAYLOAD)
    said = (tree["adapter"] / "prompt-1").read_text() + "".join(p.read_text() for p in tree["adapter"].glob("prompt-*"))
    assert "change, add and remove no file of the project" in said


def test_a_path_that_looks_like_a_key_is_never_printed(tree):
    _path, _out, item = at_the_gate(tree, f'echo x > "src/{token()}.txt"\n' + PROSE)
    assert token() not in item["body"] and token() not in json.dumps(item["payload"])


def test_after_a_send_back_the_pull_request_takes_what_the_second_review_read(tmp_path, monkeypatch):
    tree = sb.tree.__wrapped__(tmp_path, monkeypatch)
    sb.reviews(tree, 1, sb.page("request changes"))
    sb.reviews(tree, 2, sb.page("approve with changes"))
    (tree["adapter"] / f"{sb.IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    (tree["adapter"] / f"{sb.IMPLEMENT}.2.sh").write_text("echo repaired > src/app.py\n")
    (tree["adapter"] / "gate.sh").write_text("echo late > src/app.py\n" + PAYLOAD)
    path, _request = sb.start(tree, sb.flow_of(tree, "build-feature", gate=True), code=CODE)
    answers(tree, base_commit=sb.git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    sb.go(path)
    card = next(i for i in sb.opened(path) if (i["payload"].get("changeset") or {}).get("set_aside"))
    assert card["kind"] == "review" and card["payload"]["changeset"]["set_aside"] == ["src/app.py"]
    (tree["adapter"] / "gate.sh").write_text(PAYLOAD)
    ops.answer(path, card["id"], "Write it again.")
    sb.go(path)
    effect = next(i for i in sb.opened(path) if i["kind"] == "effect")
    assert Path(effect["payload"]["changeset_dir"], "files", "src", "app.py").read_text() == "repaired\n"


COVER = 'echo "$1" > coverage.xml\n'      # what a check of the project writes, new each time


def test_a_check_that_always_leaves_a_file_reaches_the_approval_after_one_answer(tree):
    path, _out, item = at_the_gate(tree, COVER + PAYLOAD)
    assert item["kind"] == "review" and item["payload"]["changeset"]["set_aside"] == ["coverage.xml"]
    ops.answer(path, item["id"], "Write it again.")
    card = ops.pending(path, ops.run_next(path)["pending_id"])
    doc = json.loads(Path(card["payload"]["effect_file"]).read_text())
    assert card["kind"] == "effect" and doc["set_aside"] == ["coverage.xml"] and [f["path"] for f in doc["files"]] == ["src/app.py"]
    for language in ("en", "pt-BR"):
        shown = refusal_note.decision(card, {"language": language})["body"]
        assert f"\n\n{phrases.text('PR_FILES_SET_ASIDE', {'language': language})}\n- coverage.xml\n" in shown
        assert f"Hash of this effect: {card['payload_sha256']}" in shown
    done = ops.approve(path, card["id"], card["payload_sha256"], channel="terminal")
    ctx = ops_core.context(path)
    assert ops_core._stored(ctx, ctx["store"].task_get, card["task_id"])["state"] == "done", done


def test_the_first_answer_of_another_card_is_no_word_about_what_was_left_out(tree):
    path, _out, item = at_the_gate(tree, PAYLOAD)
    (tree["adapter"] / "gate.sh").write_text(COVER + PAYLOAD)
    ops.answer(path, item["id"], "Another title.")
    assert ops.pending(path, ops.run_next(path)["pending_id"])["kind"] == "review"


def test_the_sentence_inside_the_text_of_the_pull_request_is_never_translated():
    said = phrases.en("PR_FILES_SET_ASIDE")
    card = {"kind": "effect", "payload": {"lists": ["PR_FILES_SET_ASIDE"]}, "body": f"Body:\n\n{said}\n- a\n\nFiles:\n\n{said}\n- b\n"}
    shown = refusal_note.decision(card, {"language": "pt-BR"})["body"]
    assert shown.count(said) == 1 and shown.index(said) < shown.index("Files:") and shown.endswith("\n- b\n")
    assert refusal_note.decision({**card, "payload": {}}, {"language": "pt-BR"})["body"] == card["body"]


def test_a_request_that_was_in_the_middle_does_not_start_from_what_the_step_once_stored(tree, monkeypatch):
    with monkeypatch.context() as before:      # as it was before the work was closed
        before.setattr(st.load("ops_send_back"), "set_aside", lambda own, made, start: [])
        path, out, item = at_the_gate(tree, "echo v3 > src/app.py\n" + PAYLOAD)
        assert [f["path"] for f in changeset.load(out["run_dir"])["files"]] == ["src/app.py"]
    (tree["adapter"] / "gate.sh").write_text(PAYLOAD)
    ops.answer(path, item["id"], "Write it again.")
    card = ops.pending(path, ops.run_next(path)["pending_id"])
    assert Path(card["payload"]["changeset_dir"], "files", "src", "app.py").read_text() == "v2\n"
