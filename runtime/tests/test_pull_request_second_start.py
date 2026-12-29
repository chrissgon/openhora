"""The step of a pull request that leaves nothing to approve starts once more by itself; then its card says what is missing, and nobody
releases it, so its request is never done without its pull request (REAL-JOB-3-REPAIRS-2). Offline: the stand-in skills. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_pull_request_second_start.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset_resumed import keep_prompts
from test_effects import answers
from test_gate_payload import gate_project, git, to_the_gate, tree  # noqa: F401  (tree is a fixture)

autonomy = st.load("autonomy")
effects = st.load("effects")
lab = st.load("lab")
ops = st.load("ops")
ops_cancel = st.load("ops_cancel")
ops_core = st.load("ops_core")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")

EN = {"language": "en"}
FORM = "Base ← head: main ← wb/request-1\\nTitle: T\\nBody:\\nB\\n"


def payload(text: str = FORM, line: str = "Payload file: ") -> str:
    return ('d=$(mktemp -d "$TMPDIR/tmp.XXXXXXXX")\n'
            f"printf '{text}' > \"$d/payload.md\"\n"
            'sha=$( (sha256sum "$d/payload.md" 2>/dev/null || shasum -a 256 "$d/payload.md") | cut -d" " -f1)\n'
            f"printf 'Nothing was pushed or created yet.\\n\\n{line}`%s/payload.md`, sha256 `%s`\\n\\nProceed? (yes/no)\\n' \"$d\" \"$sha\" > \"$1/response.md\"\n")


SAYS = "printf '%s\\n' \"{}\" > \"$1/response.md\"\n"
WORDS = SAYS.format("Do you approve pushing this and opening the pull request? (yes/no)")
DECISION = SAYS.format("1. Which folder is versioned? Recommended: docs, because it is.")


def starts(tree, *scripts: str, change: str = "echo v2 > src/app.py\n") -> tuple:
    """A request at its pull request step, whose starts do each script in turn, the last one again and again."""
    path = gate_project(tree)
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    then(tree, *scripts)
    out = to_the_gate(tree, path, change)
    return path, out, ops.pending(path, out["pending_id"])


def then(tree, *scripts: str) -> None:
    here = tree["adapter"]
    before = calls(tree)
    for n, script in enumerate(scripts, before + 1):
        (here / f"gate-{n}.sh").write_text(script)
    (here / "gate.sh").write_text(f'n=$(grep -c demo-gate "{here}/calls.txt"); [ -f "{here}/gate-$n.sh" ] || n={before + len(scripts)}\nsh "{here}/gate-$n.sh" "$1"\n')


def calls(tree) -> int:
    file = tree["adapter"] / "calls.txt"
    return file.read_text().count("demo-gate") if file.is_file() else 0


def state(path, task_id: int) -> str:
    ctx = ops_core.context(path)
    return ops_core._stored(ctx, ctx["store"].task_get, task_id)["state"]


@pytest.mark.parametrize("first, why", [
    (WORDS, "did not end at the confirmation gate"),
    (SAYS.format("Ready."), "did not end at the confirmation gate"),
    (payload(line="Payload (folder "), "names no payload file"),
    (payload("The end-to-end tests.\\n"), 'no line begins with "Base ← head:"'),
    (payload(FORM.replace("wb/request-1", "mine")), "are not the configuration's"),
    ("echo v3 > src/app.py\n" + payload(), "it changed files of the work"),
], ids=["a-yes-in-words", "no-question", "no-file-line", "no-form", "another-branch", "changed-the-work"])
def test_a_step_with_nothing_to_approve_starts_once_more_and_reaches_its_card(tree, first, why):
    keep_prompts(tree)
    path, out, item = starts(tree, first, payload())
    assert item["kind"] == "effect" and calls(tree) == 2, item["body"]
    said = [p.read_text() for p in tree["adapter"].glob("prompt-*")]
    more = [text for text in said if "you already tried this task once" in text]
    assert len(more) == 1 and why in more[0] and "open the skill `demo-gate`" in more[0]
    doc = json.loads(Path(item["payload"]["effect_file"]).read_text())
    assert [f["path"] for f in doc["files"]] == ["src/app.py"]
    assert Path(item["payload"]["changeset_dir"], "files", "src", "app.py").read_text() == "v2\n"
    ctx = ops_core.context(path)
    row = next(r for r in ops_core._stored(ctx, ctx["store"].task_runs_list, item["task_id"]) if r["id"] == out["run_id"])
    assert row["attempts"] == 2 and row["tokens"] == 200, "one run, that holds what both starts spent"


@pytest.mark.parametrize("script, kind, key", [(SAYS.format("Ready."), "review", "STEP_PR_NOT_READY"), (WORDS, "question", "STEP_PR_ASKS"),
                                               (payload("The tests.\\n"), "review", None)])
def test_after_the_second_start_the_card_says_what_to_do_and_an_answer_goes_on(tree, script, kind, key):
    path, _out, item = starts(tree, script)
    assert (calls(tree), item["kind"]) == (2, kind)
    shown = refusal_note.decision(item, EN)["body"]
    assert shown.startswith(phrases.en(key) if key else phrases.en("REFUSED_PR_NOT_OPENED"))
    if kind == "review":
        assert item["title"] == phrases.en("TITLE_PR_NOT_OPENED") and "Answer here" in shown and refusal_note.asks(item)
    then(tree, payload())
    ops.answer(path, item["id"], "Try again.")
    assert ops.pending(path, ops.run_next(path)["pending_id"])["kind"] == "effect"


@pytest.mark.parametrize("script", [SAYS.format("Ready."), payload("The tests.\\n"), "echo n > n.txt\n" + SAYS.format("Ready.")])
def test_the_request_is_never_done_without_its_pull_request(tree, script):
    path, _out, item = starts(tree, script)
    assert "released" not in item["actions"] and "answered" in item["actions"]
    with pytest.raises(ops.OpsError, match="its pull request was not opened"):
        ops.release(path, item["id"])
    facts = autonomy.facts("a", autonomy.agents({"a": {"pack": "code", "mode": "autonomous"}}), [], "2026-01-01T00:00:00Z")
    done = {**item, "payload": {**item["payload"], "ending": "done", "why": "files changed"}}
    assert autonomy.review_action({"milestone": 0}, done, facts, True, False) == "hold"
    assert state(path, 1) != "done" and ops.pending(path, item["id"])["status"] == "open"


def test_a_question_only_the_person_can_answer_is_asked_at_once(tree):
    _path, _out, item = starts(tree, DECISION, payload())
    assert (calls(tree), item["kind"]) == (1, "question") and item["body"].startswith(phrases.en("STEP_PR_ASKS"))


@pytest.mark.parametrize("reply", [payload(), WORDS])
def test_a_change_of_the_work_after_an_answer_is_never_thrown_away_in_silence(tree, reply):
    path, _out, item = starts(tree, payload())
    then(tree, "echo asked > src/app.py\n" + reply, payload())
    ops.answer(path, item["id"], "Also change the app.")
    before = calls(tree)
    ops.run_next(path)
    assert calls(tree) == before + 1


def test_a_step_that_reaches_its_card_starts_once(tree):
    _path, _out, item = starts(tree, payload())
    assert (calls(tree), item["kind"]) == (1, "effect")


@pytest.mark.parametrize("second", ["failed", "raised"])
def test_a_new_start_that_fails_leaves_the_card_of_the_first(tree, monkeypatch, second):
    real, seen = lab.run_skill, []

    def one(skill, *args, **more):
        if skill == "demo-gate" and seen.append(1) is None and len(seen) == 2:
            if second == "raised":
                raise lab.LabError("container", "no container")
            Path(args[2], "outputs").mkdir()
            return {"status": "failed", "failure": {"kind": "adapter", "reason": "x", "detail": None}, "counts": {"attempts": 1}}
        return real(skill, *args, **more)

    monkeypatch.setattr(lab, "run_skill", one)
    _path, out, item = starts(tree, SAYS.format("The first said this."))
    assert len(seen) == 2 and item["kind"] == "review" and "The first said this." in item["body"]
    left = sorted(p.name for p in Path(out["run_dir"]).iterdir() if p.name.startswith("failed-"))
    assert left == ["failed-2"] and Path(item["payload"]["response_file"]).read_text().startswith("The first said this.")


def test_the_new_start_stays_inside_the_limit_of_the_run(tree, monkeypatch):
    monkeypatch.setattr(st.load("plan"), "resolve_pack", lambda pack, root: ["demo-code", "demo-gate"])
    file = tree["tree"] / "flows" / "gate-demo.json"
    flow = json.loads(file.read_text())
    next(t for t in flow["tasks"] if t["skill"] == "demo-gate")["max_cost_usd"] = 0.01      # what one stand-in start spends
    file.write_text(json.dumps(flow))
    path = gate_project(tree)
    then(tree, SAYS.format("Ready."), payload())
    (tree["adapter"] / "code.sh").write_text("echo v2 > src/app.py\n")
    plan = ops.route(path, ops.request(path, "Carry it.", title="Carry it")["request"], "gate-demo")["pending_id"]
    ops.approve(path, plan, ops.pending(path, plan)["payload"]["plan_sha256"])
    ops.release(path, ops.run_next(path)["pending_id"])
    out = ops.run_next(path)
    item = ops.pending(path, out["pending_id"])
    assert (calls(tree), item["kind"], out["status"]) == (1, "review", "ok") and item["body"].startswith(phrases.en("STEP_PR_NOT_READY"))


def test_a_task_the_person_stopped_does_not_start_again(tree, monkeypatch):
    monkeypatch.setattr(ops_cancel, "stop_requested", lambda ctx, task_id: calls(tree) == 1)
    path = gate_project(tree)
    then(tree, SAYS.format("Ready."))
    to_the_gate(tree, path)
    assert calls(tree) == 1


def test_a_card_stored_before_this_is_released_as_it_was():
    assert st.load("changeset").held_back({"blocked": False, "files": 1}) is None
