"""The card of a pull request names the files that changed after the last review of the request (REAL-JOB-3-REPAIRS-1). Offline: the
stand-in skills. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_pull_request_after_review.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st
from test_effects import CODE, answers
from test_send_back import FILE, IMPLEMENT, REVIEW, flow, git, go, opened, page, reviews, start, tree  # noqa: F401  (tree is a fixture)

ops = st.load("ops")

SAID = "These files changed after the last review, and no review read them as they are now. Read them before you approve:"


def carry(tree, *tasks, extra: str = "", code: str = "true", ignored: bool = False, verdicts=("approve",)) -> tuple:
    """(the document, the card) of the pull request of a flow whose first step writes v2; a last step carries it."""
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    (tree["adapter"] / f"{IMPLEMENT}.2.sh").write_text("echo repaired > src/app.py\n")
    (tree["adapter"] / "code.sh").write_text(code + "\n")
    for n, verdict in enumerate(verdicts, 1):
        reviews(tree, n, page(verdict), extra=extra)
    name = flow(tree, "carried", [("code", IMPLEMENT, []), *tasks, ("pull-request", "demo-gate", [tasks[-1][0] if tasks else "code"])])
    path, _request = start(tree, name, code=CODE, ignored_docs=ignored)
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    go(path)
    for _ in range(3):      # what no mode releases, the person does
        waiting = [i for i in opened(path) if i["kind"] == "review"]
        if not waiting:
            break
        ops.release(path, waiting[0]["id"])
        go(path)
    card = next(i for i in opened(path) if i["kind"] == "effect")
    return json.loads(Path(card["payload"]["effect_file"]).read_text()), card


REVIEWED = ("review", REVIEW, ["code"])


@pytest.mark.parametrize("ignored", [False, True])
def test_nothing_is_said_when_the_review_read_what_is_sent(tree, ignored):
    doc, card = carry(tree, REVIEWED, ignored=ignored)
    assert "not_reviewed" not in doc and SAID not in card["body"]
    assert ignored or FILE in [f["path"] for f in doc["files"]], "the review's own file is sent, and is no change after it"


@pytest.mark.parametrize("line, paths", [("echo more > guide.md", ["guide.md"]), ("echo v3 > src/app.py", ["src/app.py"]), ("rm src/app.py; echo x > z.md", ["src/app.py", "z.md"])])
def test_a_step_after_the_review_is_named(tree, line, paths):
    doc, card = carry(tree, REVIEWED, ("docs", "demo-code", ["review"]), code=line)
    assert doc["not_reviewed"] == paths and SAID + "\n" + "\n".join(f"- {p}" + (" (removed)" if line.startswith("rm") and p == "src/app.py" else "") for p in paths) + "\n" in card["body"]


def test_the_list_reaches_the_card_in_the_language_of_the_person(tree):
    _doc, card = carry(tree, REVIEWED, ("docs", "demo-code", ["review"]), code="rm src/app.py; echo x > z.md")
    shown = st.load("refusal_note").decision(card, {"language": "pt-BR"})
    said = st.load("phrases").text("PR_FILES_NOT_REVIEWED", {"language": "pt-BR"})
    assert f"\n\n{said}\n- src/app.py (removido)\n- z.md\n\n" in shown["body"] and SAID not in shown["body"]
    assert shown["payload_sha256"] == card["payload_sha256"] and f"Hash of this effect: {card['payload_sha256']}" in shown["body"]


def test_a_file_the_review_itself_changed_is_named(tree):
    doc, _card = carry(tree, REVIEWED, extra="echo v3 > src/app.py")
    assert doc["not_reviewed"] == ["src/app.py"]


def test_after_a_send_back_the_second_review_is_the_one_that_counts(tree):
    doc, card = carry(tree, REVIEWED, verdicts=("request changes", "approve"))
    assert "not_reviewed" not in doc
    assert Path(card["payload"]["changeset_dir"], "files", "src", "app.py").read_text() == "repaired\n"


def test_a_request_with_no_review_says_nothing(tree):
    doc, card = carry(tree)
    assert "not_reviewed" not in doc and SAID not in card["body"]


def test_an_older_change_that_cannot_be_read_opens_no_approval(tree, monkeypatch):
    changeset, ops_core = st.load("changeset"), st.load("ops_core")

    def gone(ctx, task, sent):
        raise changeset.ChangesetError("missing", "the run folder is gone")

    monkeypatch.setattr(st.load("ops_send_back"), "not_reviewed", gone)
    with pytest.raises((StopIteration, ops.OpsError)):      # no approval: a review opened in its place
        carry(tree, REVIEWED)
    ctx = ops_core.context(str(tree["project"]))
    every = opened(str(tree["project"])) + ops_core._stored(ctx, ctx["store"].pending_list, "resolved")
    said = [(i["payload"].get("effect") or {}).get("said") for i in every if i["kind"] == "review"]
    assert ["REFUSED_PR_CHANGES_UNREAD", {}] in said
