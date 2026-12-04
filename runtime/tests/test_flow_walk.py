"""Tests of the flow walker (runtime/flow_walk.py, package DLG2), on fixture projects: the checkpoint modes, the reading of a
delegated task's brief (`Run` and `Result`), the approvals read from the decision lines of docs/workbench/state.md, the
placeholders, `--start`, the `rerun` list and the `--report` file. Every flow here is a project flow
(docs/workbench/flows/<name>.json of the fixture project) over the real skills of this repository, and every name is invented.
Offline; the walker starts no process (a test asserts it).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_flow_walk.py
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "runtime"))
import flow_walk  # noqa: E402

BRIEF = "docs/workbench/tasks/<task>-<step>.md"
REVIEW = "docs/engineering/reviews/<change>.md"
TASK = "export-csv"
DELEGATED = {"run": "delegate", "on_fail": "brief-then-person", "exit": [{"section": BRIEF + "#Result"}]}


def t(key, skill, depends=(), milestone=False, **more):
    return {"key": key, "skill": skill, "title": key, "text": f"do {key} for docs/engineering/plans/<task>.md.",
            "depends_on": list(depends), "milestone": milestone, **more}


FIXTURE = {"flow": "walk-demo", "title": "Walk demo", "tasks": [
    t("plan", "eng-root-cause", milestone=True, exit=[{"section": "docs/engineering/plans/<task>.md#Root cause"}]),
    t("tests", "eng-unit-tests", ["plan"], **DELEGATED),
    t("impl", "eng-implement", ["tests"], **{**DELEGATED, "on_fail": "retry-once"}),
    t("docs", "eng-docs", ["tests"], **{**DELEGATED, "on_fail": "person"}),
    t("review", "eng-code-review", ["impl", "docs"], milestone=True, review="standard",
      exit=[{"exists": REVIEW}, {"verdict": REVIEW}]),
    t("ship", "ops-pull-request", ["review"], milestone=True)]}

PLAIN = {"flow": "walk-plain", "title": "No keys", "tasks": [
    t("one", "eng-root-cause"), t("two", "eng-unit-tests", ["one"], milestone=True), t("three", "eng-implement", ["two"]),
    t("four", "eng-docs", ["three"])]}


def state_text(checkpoints="milestones", decisions=(), comment=""):
    lines = ["# Workbench state", "", "- Project: demo", "", "## Autonomy", ""]
    if checkpoints:
        lines.append(f"- Checkpoints: {checkpoints}{comment}")
    lines += ["", "## Artifacts", "", "| Artifact | Owner skill | Status | Updated |", "|---|---|---|---|", "",
              "## Decisions", "", "- 2026-12-01: No brand phase. (user)", *decisions, "", "## Open questions", ""]
    return "\n".join(lines) + "\n"


def line(key, verb="approved", by=None, flow="walk-demo", task=TASK):
    by = by or ("approved by user" if verb == "approved" else "confirmed by user")
    return f"- 2026-12-02: flow {flow} task {task} step {key} {verb} ({by})"


def brief_text(kind="code", attempt=None, model=None, rerun=None, changes=None, result=None, review="standard"):
    out = ["# Brief", "", "## Task", "", "Deliver the export.", "", "## Kind", "", kind, "", "## Review", "", f"{review}, because nothing risky.", ""]
    run = []
    if attempt is not None:
        run.append(f"- Attempt: {attempt}")
    if model:
        run.append(f"- Model: {model}")
    if rerun:
        run.append(f"- Rerun: {rerun}")
    if changes is not None:
        run.append(f"- Changes requested: attempt {changes}")
    if run:
        out += ["## Run", "", *run, ""]
    if result is not None:
        out += ["## Result", "", *result, ""]
    return "\n".join(out) + "\n"


CHECK = "- Check: `pytest -q tests/test_export.py` → before: `1 failed`; after: `1 passed`"


class Project:
    def __init__(self, path, flow=FIXTURE):
        self.path = path
        self.flow = flow["flow"]
        self.clock = 1_700_000_000
        if flow["flow"].startswith("walk-"):
            self.write(f"docs/workbench/flows/{flow['flow']}.json", json.dumps(flow))
        self.state()

    def write(self, rel, text):
        p = self.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        self.clock += 10                    # a logical clock: a file written later is strictly newer, whatever the disk's resolution
        os.utime(p, (self.clock, self.clock))

    def state(self, *decisions, checkpoints="milestones", comment=""):
        self.write("docs/workbench/state.md", state_text(checkpoints, decisions, comment))

    def brief(self, key, **kw):
        self.write(f"docs/workbench/tasks/{TASK}-{key}.md", brief_text(**kw))

    def plan(self, body="The cause is a missing header."):
        self.write(f"docs/engineering/plans/{TASK}.md", f"# Plan: {TASK}\n\n## Root cause\n\n{body}\n")

    def review(self, verdict="approve"):
        self.write(f"docs/engineering/reviews/{TASK}.md", f"# Review\n\n## Findings\n\nnone\n\n## Verdict\n{verdict}\nConditions: none\n")

    def walk(self, *args, flow=None, task=TASK, code=0):
        argv = ["--flow", flow or self.flow, "--project", str(self.path)]
        if task:
            argv += ["--task", task]
        return run(argv + list(args), code)


def run(argv, code=0, capsys=None):
    import io
    import contextlib
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        got = flow_walk.main(argv)
    assert got == code, (got, out.getvalue(), err.getvalue())
    if code in (0,):
        return json.loads(out.getvalue())
    return err.getvalue()


@pytest.fixture
def proj(tmp_path):
    return Project(tmp_path)


def keys(entries):
    return [e["key"] if isinstance(e, dict) else e for e in entries]


# --- the output, the next entry and the first task ---------------------------------------------------------------------

def test_a_fresh_project_lists_the_first_task_with_every_field_of_a_next_entry(proj):
    out = proj.walk()
    assert out["flow"] == "walk-demo" and out["task"] == TASK and out["checkpoints"] == "milestones"
    assert out["done"] == [] and out["waiting_for_person"] == [] and out["rerun"] == []
    (entry,) = out["next"]
    assert entry["key"] == "plan" and entry["skill"] == "eng-root-cause" and entry["run"] == "session"
    assert entry["review"] is None and entry["on_fail"] == "person" and entry["attempt"] == 0 and entry["brief"] is None
    assert entry["text"] == "do plan for docs/engineering/plans/export-csv.md."
    assert entry["exit"] == [{"kind": "section", "target": "docs/engineering/plans/export-csv.md#Root cause", "passed": False}]
    assert entry["reviewer_model_rule"] is None and "this session" in entry["instruction"]


def test_a_delegated_entry_carries_its_brief_its_attempt_and_the_instruction_for_its_run(proj):
    proj.plan()
    proj.state(line("plan"))
    out = proj.walk()
    assert out["done"] == ["plan"]
    (entry,) = out["next"]
    assert entry["key"] == "tests" and entry["run"] == "delegate" and entry["on_fail"] == "brief-then-person"
    assert entry["brief"] == f"docs/workbench/tasks/{TASK}-tests.md" and entry["attempt"] == 0
    assert entry["exit"] == [{"kind": "section", "target": f"docs/workbench/tasks/{TASK}-tests.md#Result", "passed": False}]
    assert "brief" in entry["instruction"] and "implementer" in entry["instruction"] and "Run" in entry["instruction"]


def test_the_checkpoint_default_is_every_phase_and_a_trailing_comment_is_ignored(proj):
    proj.state(checkpoints=None)
    assert proj.walk()["checkpoints"] == "every-phase"
    proj.state(checkpoints="end", comment="   # every-phase | milestones | end")
    assert proj.walk()["checkpoints"] == "end"
    proj.state(checkpoints="every-phase#none")
    assert proj.walk()["checkpoints"] == "every-phase"


def test_a_project_without_a_state_file_walks_with_the_default(tmp_path):
    p = Project(tmp_path)
    (tmp_path / "docs" / "workbench" / "state.md").unlink()
    out = p.walk()
    assert out["checkpoints"] == "every-phase" and keys(out["next"]) == ["plan"]


# --- approvals: the decision lines, by checkpoint mode -------------------------------------------------------------------

def test_a_milestone_that_is_done_waits_for_its_approved_line_and_withholds_its_dependents(proj):
    proj.plan()
    out = proj.walk()
    assert out["done"] == [] and out["next"] == []
    (wait,) = out["waiting_for_person"]
    assert wait["key"] == "plan" and wait["reason"] == "approval"
    assert wait["line"] == "- <YYYY-MM-DD>: flow walk-demo task export-csv step plan approved (approved by user)"
    proj.state(line("plan"))
    out = proj.walk()
    assert out["done"] == ["plan"] and out["waiting_for_person"] == [] and keys(out["next"]) == ["tests"]


def test_a_line_of_another_flow_task_or_step_or_of_another_form_approves_nothing(proj):
    proj.plan()
    for bad in (line("plan", flow="other"), line("plan", task="another"), line("tests"), line("plan", by="confirmed by user"),
                "- 2026-12-02: flow walk-demo task export-csv step plan approved", "flow walk-demo task export-csv step plan approved (approved by user)"):
        proj.state(bad)
        assert proj.walk()["done"] == [], bad
    # a line outside the Decisions section approves nothing either
    proj.write("docs/workbench/state.md", state_text("milestones") + "\n## Notes\n\n" + line("plan") + "\n")
    assert proj.walk()["done"] == []


def test_every_phase_makes_every_task_wait_but_a_delegated_one(proj):
    proj.state(checkpoints="every-phase")
    proj.plan()
    assert keys(proj.walk()["waiting_for_person"]) == ["plan"]
    proj.state(line("plan"), checkpoints="every-phase")
    proj.brief("tests", attempt=1, model="model-a", rerun="passed", result=[CHECK])
    out = proj.walk()
    assert out["done"] == ["plan", "tests"] and out["waiting_for_person"] == []     # the delegated task never waits
    assert keys(out["next"]) == ["impl", "docs"]


def test_milestones_makes_only_the_milestones_wait(tmp_path):
    p = Project(tmp_path, PLAIN)
    p.state(line("one", flow="walk-plain", verb="done", by="confirmed by session"), checkpoints="milestones")
    out = p.walk()
    assert out["done"] == ["one"] and keys(out["next"]) == ["two"]
    p.state(line("one", flow="walk-plain", verb="done", by="confirmed by session"),
            line("two", flow="walk-plain", verb="done", by="confirmed by user"), checkpoints="milestones")
    assert p.walk()["done"] == ["one", "two"]


def test_end_makes_only_the_last_task_wait(tmp_path):
    p = Project(tmp_path, PLAIN)
    done = [line(k, flow="walk-plain", verb="done", by="confirmed by session") for k in ("one", "two", "three")]
    p.state(*done, checkpoints="end")
    out = p.walk()
    assert out["done"] == ["one", "two", "three"] and keys(out["next"]) == ["four"]
    p.state(*done, line("four", flow="walk-plain", verb="done", by="confirmed by session"), checkpoints="end")
    assert p.walk()["done"] == ["one", "two", "three"], "the last task waits, so the session's own line does not finish it"
    p.state(*done, line("four", flow="walk-plain", verb="approved"), checkpoints="end")
    assert p.walk()["done"] == ["one", "two", "three", "four"]


def test_the_session_form_is_refused_for_a_task_that_waits_in_the_mode(tmp_path):
    p = Project(tmp_path, PLAIN)
    for mode in ("every-phase", "milestones"):
        p.state(line("two", flow="walk-plain", verb="done", by="confirmed by session"), checkpoints=mode)
        assert "two" not in p.walk()["done"], mode
    p.state(line("one", flow="walk-plain", verb="done", by="confirmed by session"), checkpoints="every-phase")
    assert p.walk()["done"] == [], "every task waits in every-phase, so the session cannot confirm one"
    p.state(line("one", flow="walk-plain", verb="done", by="confirmed by user"), checkpoints="every-phase")
    assert p.walk()["done"] == ["one"]
    p.state(line("one", flow="walk-plain", verb="approved"), checkpoints="every-phase")
    assert p.walk()["done"] == ["one"], "for a task that waits, its approved line also counts as done"


def test_a_flow_without_the_new_keys_is_done_task_by_task_only_by_a_done_line(tmp_path):
    p = Project(tmp_path, PLAIN)
    p.write("docs/engineering/plans/export-csv.md", "# plan\n\n## Root cause\n\ntext\n")   # a file is no evidence for a task with no exit
    out = p.walk()
    assert keys(out["next"]) == ["one"] and out["next"][0]["exit"] == [] and out["done"] == []
    p.state(line("one", flow="walk-plain", verb="approved"), checkpoints="every-phase")
    assert p.walk()["done"] == ["one"] and keys(p.walk()["next"]) == ["two"]


def test_a_review_after_delegated_work_waits_in_every_mode(proj):
    proj.plan()
    for mode in ("every-phase", "milestones", "end"):
        decisions = [line("plan")]
        proj.state(*decisions, checkpoints=mode)
        proj.brief("tests", attempt=1, rerun="passed", result=[CHECK])
        proj.brief("impl", attempt=1, rerun="passed", result=[CHECK])
        proj.brief("docs", attempt=1, rerun="passed", result=[CHECK])
        proj.review("approve")
        out = proj.walk("--change", TASK)
        assert keys(out["waiting_for_person"]) == ["review"], mode
        assert "ship" not in keys(out["next"]) and "review" not in out["done"], mode
        proj.state(*decisions, line("review"), checkpoints=mode)
        assert keys(proj.walk("--change", TASK)["next"]) == ["ship"], mode


def test_a_confirmation_gate_waits_in_every_mode(tmp_path):
    flow = {"flow": "walk-gate", "title": "Gate", "tasks": [t("write", "eng-implement"), t("ship", "ops-pull-request", ["write"]),
                                                              t("after", "eng-docs", ["ship"])]}
    p = Project(tmp_path, flow)
    p.state(line("write", flow="walk-gate", verb="done", by="confirmed by session"),
            line("ship", flow="walk-gate", verb="done", by="confirmed by session"), checkpoints="end")
    out = p.walk()
    assert out["done"] == ["write"] and keys(out["next"]) == ["ship"], "the session cannot confirm a task with a side effect"


# --- exits: the six kinds ------------------------------------------------------------------------------------------------------

FIXTURE_KINDS = {"flow": "walk-kinds", "title": "Kinds", "tasks": [
    t("a", "eng-implement", exit=[{"exists": "docs/a/<task>.txt"}]),
    t("b", "eng-implement", ["a"], exit=[{"section": "docs/b/<task>.md#Notes"}]),
    t("c", "eng-implement", ["b"], exit=[{"readiness": {"file": "docs/c/<feature>.md", "label": "Ready for architecture"}}]),
    t("d", "eng-implement", ["c"], exit=[{"no_open": "docs/c/<feature>.md"}]),
    t("e", "eng-implement", ["d"], exit=[{"check_line": "docs/e/<task>.md#Change"}]),
    t("f", "eng-implement", ["e"])]}


def kinds_project(tmp_path):
    return Project(tmp_path, FIXTURE_KINDS)


def test_exists_checks_the_path_only(tmp_path):
    p = kinds_project(tmp_path)
    p.state(checkpoints="end")
    assert p.walk()["next"][0]["exit"] == [{"kind": "exists", "target": "docs/a/export-csv.txt", "passed": False}]
    p.write("docs/a/export-csv.txt", "")
    out = p.walk()
    assert out["done"] == ["a"] and keys(out["next"]) == ["b"]


@pytest.mark.parametrize("body, passed", [("text", True), ("", False), ("\n\n", False), ("<!-- -->", True)])
def test_section_needs_the_heading_and_a_non_empty_body(tmp_path, body, passed):
    p = kinds_project(tmp_path)
    p.state(checkpoints="end")
    p.write("docs/a/export-csv.txt", "")
    p.write("docs/b/export-csv.md", f"# Top\n\n## Notes\n{body}\n\n## Next\n\nother\n")
    assert ("b" in p.walk("--feature", "csv")["done"]) is passed


def test_section_does_not_read_a_heading_inside_a_code_fence_or_another_section_body(tmp_path):
    p = kinds_project(tmp_path)
    p.state(checkpoints="end")
    p.write("docs/a/export-csv.txt", "")
    p.write("docs/b/export-csv.md", "# Top\n\n```\n## Notes\nfenced\n```\n\n## Other\n\ntext\n")
    assert "b" not in p.walk()["done"]
    p.write("docs/b/export-csv.md", "# Top\n\n## Notes\n\n### Deeper\n\ntext under a deeper heading\n")
    assert "b" in p.walk("--feature", "csv")["done"]
    p.write("docs/b/export-csv.md", "# Top\n\n## Notes\n\n## Next\n\ntext of the next section\n")
    assert "b" not in p.walk()["done"]


@pytest.mark.parametrize("text, passed", [("- Ready for architecture: yes\n", True), ("- Ready for architecture: no\n", False),
                                           ("Ready for architecture: yes\n", False), ("- Ready for design: yes\n", False),
                                           ("- Ready for architecture: yes (assumed)\n", False)])
def test_readiness_needs_the_exact_label_with_yes(tmp_path, text, passed):
    p = kinds_project(tmp_path)
    p.state(checkpoints="end")
    p.write("docs/a/export-csv.txt", "")
    p.write("docs/b/export-csv.md", "## Notes\n\nx\n")
    p.write("docs/c/csv.md", "# Spec\n\n" + text)
    assert ("c" in p.walk("--feature", "csv")["done"]) is passed


def test_no_open_fails_while_an_open_question_is_left(tmp_path):
    p = kinds_project(tmp_path)
    p.state(checkpoints="end")
    p.write("docs/a/export-csv.txt", "")
    p.write("docs/b/export-csv.md", "## Notes\n\nx\n")
    p.write("docs/c/csv.md", "- Ready for architecture: yes\n\nOPEN-2 what is the limit?\n")
    out = p.walk("--feature", "csv")
    assert out["done"] == ["a", "b", "c"] and out["next"][0]["key"] == "d"
    p.write("docs/c/csv.md", "- Ready for architecture: yes\n\nall decided\n")
    assert "d" in p.walk("--feature", "csv")["done"]


@pytest.mark.parametrize("text, passed", [
    ("- Check: `pytest -q` → before: `1 failed`; after: `1 passed`", True),
    ("- Check: `pytest -q` → before: `1 failed`; after: ``", False),
    ("- Check: `pytest -q` → before: `1 failed`", False),
    ("- Check: pytest -q → before: `1 failed`; after: `1 passed`", False),
    ("Check: `pytest -q` → before: `1 failed`; after: `1 passed`", False),
    ("- Check: `` → before: `1 failed`; after: `1 passed`", False)])
def test_check_line_needs_a_command_span_and_a_non_empty_after(tmp_path, text, passed):
    p = kinds_project(tmp_path)
    p.state(checkpoints="end")
    p.write("docs/a/export-csv.txt", "")
    p.write("docs/b/export-csv.md", "## Notes\n\nx\n")
    p.write("docs/c/csv.md", "- Ready for architecture: yes\n")
    p.write("docs/e/export-csv.md", f"# Plan\n\n## Change\n\n- Owner: eng-implement\n{text}\n")
    assert ("e" in p.walk("--feature", "csv")["done"]) is passed


def test_a_check_line_that_passes_lists_no_rerun_and_a_task_not_reached_lists_none(tmp_path):
    p = kinds_project(tmp_path)
    p.state(checkpoints="end")
    p.write("docs/a/export-csv.txt", "")
    p.write("docs/b/export-csv.md", "## Notes\n\nx\n")
    p.write("docs/c/csv.md", "- Ready for architecture: yes\n")
    p.write("docs/e/export-csv.md", "## Change\n\n" + CHECK + "\n")
    out = p.walk("--feature", "csv")
    assert out["done"] == ["a", "b", "c", "d", "e"]     # no rerun for a task that is done
    p.write("docs/e/export-csv.md", "## Change\n\nnothing\n")
    assert p.walk("--feature", "csv")["rerun"] == []
    p.write("docs/e/export-csv.md", "## Change\n\n" + CHECK + "\n")
    p.write("docs/c/csv.md", "- Ready for architecture: no\n")
    assert p.walk("--feature", "csv")["rerun"] == []    # a task not reached lists none


# --- the placeholders ------------------------------------------------------------------------------------------------------------

def test_a_placeholder_argument_is_required_only_for_the_targets_evaluated_in_the_call(tmp_path):
    p = kinds_project(tmp_path)
    p.state(checkpoints="end")
    out = p.walk()                                    # a is evaluated: it needs only <task>
    assert keys(out["next"]) == ["a"]
    p.write("docs/a/export-csv.txt", "")
    p.write("docs/b/export-csv.md", "## Notes\n\nx\n")
    err = p.walk(code=2)                              # c is evaluated now: it needs <feature>
    assert "<feature>" in err and "--feature" in err and "'c'" in err


def test_change_replaces_every_slash_of_a_branch_name_and_reads_the_review_file_of_that_name(proj):
    proj.plan()
    proj.state(line("plan"))
    for k in ("tests", "impl", "docs"):
        proj.brief(k, attempt=1, rerun="passed", result=[CHECK])
    proj.write("docs/engineering/reviews/feature-export-csv.md", "## Verdict\napprove\n")
    err = proj.walk(code=2)
    assert "<change>" in err and "--change" in err
    out = proj.walk("--change", "feature/export-csv")
    assert keys(out["waiting_for_person"]) == ["review"]
    assert out["done"] == ["plan", "tests", "impl", "docs"]


def test_step_is_the_tasks_own_key_and_the_text_is_resolved_with_the_other_values(tmp_path):
    flow = {"flow": "walk-step", "title": "Step", "tasks": [
        {**t("alpha", "eng-implement", exit=[{"exists": "docs/<step>/<task>-<step>.md"}]),
         "text": "write docs/<step>/<task>-<step>.md for <feature> on <change>, not <other>."}]}
    p = Project(tmp_path, flow)
    p.state(checkpoints="end")
    entry = p.walk("--feature", "csv", "--change", "feat/x")["next"][0]
    assert entry["exit"][0]["target"] == "docs/alpha/export-csv-alpha.md"
    assert entry["text"] == "write docs/alpha/export-csv-alpha.md for csv on feat-x, not <other>."
    entry = p.walk()["next"][0]          # the text needs no argument: a placeholder left unresolved stays as written
    assert "<feature>" in entry["text"]


@pytest.mark.parametrize("flag, value", [("--task", "../up"), ("--task", "a/b"), ("--feature", ".."), ("--change", "x\\y"), ("--task", ""),
                                         ("--change", "..")])
def test_an_argument_that_could_leave_the_project_is_refused(proj, flag, value):
    argv = ["--flow", "walk-demo", "--project", str(proj.path), "--task", TASK]
    if flag == "--task":
        argv[argv.index("--task") + 1] = value
    else:
        argv += [flag, value]
    assert flag in run(argv, code=2)


def test_a_missing_flow_a_missing_project_and_a_missing_task_are_usage_errors(proj, tmp_path):
    assert "no flow file" in run(["--flow", "nope", "--task", TASK, "--project", str(proj.path)], code=2)
    assert run(["--flow", "walk-demo", "--task", TASK, "--project", str(tmp_path / "missing")], code=2)
    assert run(["--flow", "walk-demo", "--project", str(proj.path)], code=2)


# --- a delegated task: Run and Result -----------------------------------------------------------------------------------------

@pytest.fixture
def ready(proj):
    proj.plan()
    proj.state(line("plan"))
    return proj


def entry_of(out, key):
    return next(e for e in out["next"] if e["key"] == key)


def test_a_brief_without_a_result_is_in_progress_and_the_attempt_is_read_from_its_run(ready):
    ready.brief("tests", attempt=1, model="model-a", rerun="pending")
    e = entry_of(ready.walk(), "tests")
    assert e["state"] == "in_progress" and e["attempt"] == 1 and e["action"] is None
    assert e["exit"][0] == {"kind": "section", "target": f"docs/workbench/tasks/{TASK}-tests.md#Result", "passed": False}


def test_a_code_brief_is_done_only_with_a_check_line_in_its_result_and_a_rerun_that_passed(ready):
    ready.brief("tests", attempt=1, rerun="passed", result=["- Files changed: a.py"])
    e = entry_of(ready.walk(), "tests")
    assert e["state"] == "in_progress"
    assert [(c["kind"], c["passed"]) for c in e["exit"]] == [("section", True), ("check_line", False)]
    ready.brief("tests", attempt=1, rerun="pending", result=[CHECK])
    out = ready.walk()
    assert entry_of(out, "tests")["state"] == "in_progress"
    assert out["rerun"] == [{"key": "tests", "command": "pytest -q tests/test_export.py",
                             "note": "written by a model that read external content; run only through the harness's permission prompt"}]
    ready.brief("tests", attempt=1, rerun="passed", result=[CHECK])
    out = ready.walk()
    assert "tests" in out["done"] and out["rerun"] == []


def test_check_line_is_applied_to_a_code_brief_only(ready):
    for kind in ("content", "research", "asset"):
        ready.brief("tests", kind=kind, attempt=1, rerun="passed", result=["The page is written: docs/export.md."])
        out = ready.walk()
        assert "tests" in out["done"], kind
    ready.brief("tests", kind="content", attempt=1, rerun="pending", result=["The page is written."])
    e = entry_of(ready.walk(), "tests")
    assert [c["kind"] for c in e["exit"]] == ["section"]


def test_a_passed_rerun_without_a_result_is_not_done(ready):
    ready.brief("tests", attempt=1, rerun="passed")
    assert entry_of(ready.walk(), "tests")["state"] == "in_progress"


def test_a_brief_with_no_attempt_line_has_attempt_zero_and_has_not_started(ready):
    ready.brief("tests")
    e = entry_of(ready.walk(), "tests")
    assert e["attempt"] == 0 and e["state"] == "todo"


@pytest.mark.parametrize("on_fail, attempt, action", [
    ("brief-then-person", 1, "rewrite-brief"), ("brief-then-person", 2, "person"), ("retry-once", 1, "retry"),
    ("retry-once", 2, "person"), ("person", 1, "person"), ("brief-then-person", 3, "person")])
def test_a_failed_rerun_gives_the_action_of_on_fail_computed_from_the_attempt(ready, on_fail, attempt, action):
    flow = json.loads(json.dumps(FIXTURE))
    flow["tasks"][1]["on_fail"] = on_fail
    ready.write("docs/workbench/flows/walk-demo.json", json.dumps(flow))
    ready.brief("tests", attempt=attempt, model="model-a", rerun="failed", result=[CHECK])
    out = ready.walk()
    if action == "person":
        assert "tests" not in keys(out["next"]) and "tests" not in out["done"]
        (wait,) = [w for w in out["waiting_for_person"] if w["key"] == "tests"]
        assert wait["reason"] == "failed" and f"attempt {attempt}" in wait["detail"]
    else:
        e = entry_of(out, "tests")
        assert e["state"] == "failed" and e["action"] == action and e["attempt"] == attempt
    assert "impl" not in keys(out["next"]) and "docs" not in keys(out["next"])    # nothing after a task that is not done


def test_two_independent_tasks_appear_together_and_the_delegated_ones_are_marked_one_at_a_time(ready):
    ready.brief("tests", attempt=1, rerun="passed", result=[CHECK])
    out = ready.walk()
    assert keys(out["next"]) == ["impl", "docs"]
    assert any("one at a time" in n for n in out["notes"]) and "impl" in out["notes"][0] and "docs" in out["notes"][0]


def test_the_exits_of_a_task_are_evaluated_only_when_its_dependencies_are_done(ready):
    ready.write(f"docs/workbench/tasks/{TASK}-impl.md", brief_text(attempt=1, rerun="passed", result=[CHECK]))   # impl would pass, tests has not
    ready.review("approve")
    out = ready.walk()
    assert keys(out["next"]) == ["tests"] and out["done"] == ["plan"]
    assert out["waiting_for_person"] == []


def test_a_walk_with_no_change_argument_does_not_evaluate_the_review_before_its_dependencies_are_done(ready):
    assert keys(ready.walk()["next"]) == ["tests"]       # no --change needed yet


# --- review ---------------------------------------------------------------------------------------------------------------------------

@pytest.fixture
def built(ready):
    for k in ("tests", "impl", "docs"):
        ready.brief(k, attempt=1, model=f"model-{k}", rerun="passed", result=[CHECK])
    return ready


def test_a_review_task_entry_carries_its_class_and_the_reviewer_rule(built):
    e = entry_of(built.walk("--change", TASK), "review")
    assert e["run"] == "session" and e["review"] == "standard" and e["reviewer_model_rule"] == "stronger-than <author>"
    assert e["authors"] == [{"key": "tests", "model": "model-tests"}, {"key": "impl", "model": "model-impl"},
                            {"key": "docs", "model": "model-docs"}]
    assert [c["kind"] for c in e["exit"]] == ["exists", "verdict"] and not any(c["passed"] for c in e["exit"])


def test_a_brief_raises_the_class_of_the_review_and_the_person_chooses_the_model(built):
    built.brief("impl", attempt=1, rerun="passed", result=[CHECK], review="hard-limit")
    e = entry_of(built.walk("--change", TASK), "review")
    assert e["review"] == "hard-limit" and e["reviewer_model_rule"] == "person-choice"


def test_a_brief_never_lowers_the_class_a_flow_sets(built):
    flow = json.loads(json.dumps(FIXTURE))
    flow["tasks"][4]["review"] = "hard-limit"
    built.write("docs/workbench/flows/walk-demo.json", json.dumps(flow))
    e = entry_of(built.walk("--change", TASK), "review")
    assert e["review"] == "hard-limit"


@pytest.mark.parametrize("verdict", ["approve", "approve with changes", "Approve with changes.", "`approve`"])
def test_an_approving_verdict_finishes_the_review_which_then_waits_for_the_person(built, verdict):
    built.review(verdict)
    out = built.walk("--change", TASK)
    assert keys(out["waiting_for_person"]) == ["review"] and out["waiting_for_person"][0]["reason"] == "approval"
    assert out["next"] == []


@pytest.mark.parametrize("verdict", ["<approve | approve with changes | request changes>", "looks fine to me", "", "approved"])
def test_an_unreadable_verdict_goes_to_the_person(built, verdict):
    built.review(verdict)
    out = built.walk("--change", TASK)
    (wait,) = out["waiting_for_person"]
    assert wait["key"] == "review" and wait["reason"] == "verdict unreadable" and out["next"] == []


def test_a_verdict_of_request_changes_without_the_lines_asks_the_session_to_write_them(built):
    built.review("request changes")
    out = built.walk("--change", TASK)
    e = entry_of(out, "review")
    assert e["state"] == "changes-requested"
    for k in ("tests", "impl", "docs"):
        assert f"{k}: `- Changes requested: attempt 1`" in e["note"]
    assert out["waiting_for_person"] == []


def test_request_changes_reopens_the_covered_tasks_while_their_attempt_equals_the_requested_one(built):
    built.review("request changes")
    built.brief("impl", attempt=1, model="model-impl", rerun="passed", changes=1, result=[CHECK])
    built.brief("docs", attempt=1, rerun="passed", changes=1, result=[CHECK])
    out = built.walk("--change", TASK)
    assert out["done"] == ["plan", "tests"] and keys(out["next"]) == ["impl", "docs"]
    assert {e["state"] for e in out["next"]} == {"changes-requested"}
    built.brief("impl", attempt=2, model="model-impl", rerun="pending", changes=1, result=[CHECK])   # the session raised the attempt
    out = built.walk("--change", TASK)
    assert entry_of(out, "impl")["state"] == "in_progress" and entry_of(out, "impl")["attempt"] == 2
    built.brief("impl", attempt=2, rerun="passed", changes=1, result=[CHECK])
    built.brief("docs", attempt=2, rerun="passed", changes=1, result=[CHECK])
    out = built.walk("--change", TASK)
    assert out["done"] == ["plan", "tests", "impl", "docs"] and keys(out["next"]) == ["review"]   # the review file is rewritten next


# --- exit-less tasks, `--start`, the report -----------------------------------------------------------------------------------------

def test_a_waiting_exit_less_task_is_done_by_its_approved_line_and_ship_by_a_done_line(built):
    built.review("approve")
    built.state(line("plan"), line("review"))
    out = built.walk("--change", TASK)
    assert keys(out["next"]) == ["ship"] and out["next"][0]["exit"] == []
    built.state(line("plan"), line("review"), line("ship", verb="done"))
    out = built.walk("--change", TASK)
    assert out["done"] == ["plan", "tests", "impl", "docs", "review", "ship"] and out["next"] == []


def test_start_refuses_when_the_first_tasks_exit_already_passes(proj):
    proj.plan()
    err = proj.walk("--start", code=1)
    assert "plan" in err and "Root cause" in err
    assert keys(proj.walk()["waiting_for_person"]) == ["plan"]       # without --start, the walk resumes


def test_start_walks_when_the_first_tasks_exit_does_not_pass(proj):
    out = proj.walk("--start", "--change", TASK)
    assert keys(out["next"]) == ["plan"]


def test_start_refuses_when_a_decision_line_already_names_the_first_task_without_an_exit(tmp_path):
    p = Project(tmp_path, PLAIN)
    p.state(line("one", flow="walk-plain", verb="done"))
    assert "one" in p.walk("--start", code=1)
    assert p.walk(flow="walk-plain")["done"] == ["one"]


def test_the_report_file_holds_the_script_and_ok_for_the_key_given(built, tmp_path):
    report = tmp_path / "report.json"
    out = built.walk("--report", str(report), "--key", "impl", "--change", TASK)
    data = json.loads(report.read_text())
    assert data["script"] == "flow_walk" and data["ok"] is True and out["done"][:2] == ["plan", "tests"]
    built.brief("impl", attempt=1, rerun="failed", result=[CHECK])
    built.walk("--report", str(report), "--key", "impl", "--change", TASK)
    assert json.loads(report.read_text())["ok"] is False
    built.brief("impl", attempt=1, rerun="pending", result=[CHECK])
    built.walk("--report", str(report), "--key", "impl", "--change", TASK)
    assert json.loads(report.read_text())["ok"] is False
    built.brief("impl", kind="code", attempt=1, rerun="passed", result=["- Files changed: a.py"])
    built.walk("--report", str(report), "--key", "impl", "--change", TASK)
    assert json.loads(report.read_text())["ok"] is False, "a code brief with no check line is not ok"


def test_the_report_needs_a_key_of_the_flow_and_the_key_needs_the_report(built, tmp_path):
    report = tmp_path / "report.json"
    assert "--key" in built.walk("--report", str(report), code=2)
    assert "--report" in built.walk("--key", "impl", code=2)
    assert "nope" in built.walk("--report", str(report), "--key", "nope", code=2)
    assert not report.exists()


def test_the_report_is_accepted_by_the_evidence_recorder_with_the_use_id_record_start_printed(built, tmp_path):
    """Criterion 9: the walker's report is accepted by `evidence.py record --check-report`, and scores 1 or 0; with no model flag
    the line records `unknown`."""
    evidence = REPO / "scripts" / "evidence.py"
    skill_dir = REPO / "skills" / "eng-implement"
    project = tmp_path
    use = subprocess.run([sys.executable, str(evidence), "record", "--start", "--skill-dir", str(skill_dir), "--project", str(project)],
                         capture_output=True, text=True, timeout=60, check=True).stdout.strip()
    assert re.fullmatch(r"[0-9a-f]{8}", use)
    report = tmp_path / "walk-report.json"
    for rerun, score in (("passed", 1), ("failed", 0)):
        built.brief("impl", attempt=1, rerun=rerun, result=[CHECK])
        subprocess.run([sys.executable, str(REPO / "runtime" / "flow_walk.py"), "--flow", "walk-demo", "--task", TASK,
                        "--project", str(built.path), "--change", TASK, "--report", str(report), "--key", "impl"],
                       capture_output=True, text=True, timeout=60, check=True)
        got = subprocess.run([sys.executable, str(evidence), "record", "--check-report", str(report), "--use", use, "--project", str(project)],
                             capture_output=True, text=True, timeout=60)
        assert got.returncode == 0, got.stderr
        assert json.loads(got.stdout) == {"recorded": "verdict", "use": use, "score": score, "judge": "check"}
    lines = [json.loads(x) for x in (project / ".workbench-local" / "evidence" / "eng-implement.jsonl").read_text().splitlines()]
    assert lines[0]["model"] == "unknown" and [(l["record"], l.get("score")) for l in lines] == [("use", None), ("verdict", 1), ("verdict", 0)]


# --- the module: standalone, no process, no model, Python 3.9 -----------------------------------------------------------------

WALKER = REPO / "runtime" / "flow_walk.py"


def test_the_walker_runs_as_a_script_from_another_folder(proj, tmp_path):
    got = subprocess.run([sys.executable, "-I", str(WALKER), "--flow", "walk-demo", "--task", TASK, "--project", str(proj.path)],
                         capture_output=True, text=True, timeout=60, cwd=str(tmp_path))
    assert got.returncode == 0, got.stderr
    assert json.loads(got.stdout)["next"][0]["key"] == "plan"
    assert subprocess.run([sys.executable, "-I", str(WALKER), "--help"], capture_output=True, text=True, timeout=60).returncode == 0


def test_the_walker_never_starts_a_process_by_its_code():
    tree = ast.parse(WALKER.read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not imported & {"subprocess", "multiprocessing", "pty", "pexpect", "asyncio", "threading", "concurrent", "shlex", "ctypes"}, imported
    calls = {f"{n.func.value.id}.{n.func.attr}" for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name)}
    assert not [c for c in calls if re.fullmatch(r"os\.(system|popen|exec\w*|spawn\w*|fork\w*|posix_spawn\w*|startfile)", c)], calls
    assert not {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} & {"eval", "exec", "__import__"}


def test_a_walk_starts_no_process_even_where_the_modules_it_loads_could(proj, monkeypatch):
    proj.plan()

    def refuse(*a, **k):
        raise AssertionError("the walker started a process")
    for name in ("Popen", "run", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, name, refuse)
    for name in ("system", "popen", "fork", "execv", "execvp", "posix_spawn", "spawnv"):
        if hasattr(os, name):
            monkeypatch.setattr(os, name, refuse)
    out = proj.walk()
    assert keys(out["waiting_for_person"]) == ["plan"]


def test_a_command_found_in_a_brief_is_listed_and_never_run(ready, tmp_path):
    marker = tmp_path / "ran"
    ready.brief("tests", attempt=1, rerun="pending", result=[f"- Check: `touch {marker}` → before: `no file`; after: `file`"])
    out = ready.walk()
    assert out["rerun"][0]["command"] == f"touch {marker}" and not marker.exists()


def test_the_walker_keeps_to_python_39_and_names_no_model_or_tool():
    text = WALKER.read_text(encoding="utf-8")
    assert text.count("from __future__ import annotations") == 1
    assert not re.search(r"^\s*match\s+\S+:\s*$", text, re.M) and "removeprefix" not in text and "removesuffix" not in text
    assert not re.search(r"\b(claude|anthropic|opus|sonnet|haiku|gpt|gemini|codex|cursor|deepseek)\b", text, re.I)
    assert "requires-python = \">=3.9\"" in text


# --- the four code flows, end to end: build-feature through its states ------------------------------------------------------------

def test_build_feature_is_walked_through_its_states_on_a_fixture_project(tmp_path):
    """The walker end to end on a fixture project: the real flow file, every state from the first task to the pull request."""
    name, task = "build-feature", "csv-export"
    p = Project(tmp_path, {"flow": name, "title": ""})
    args = ("--feature", "csv-export", "--change", "feature/csv-export")

    def walk(*decisions):
        p.state(*decisions, checkpoints="milestones")
        return p.walk(*args, flow=name, task=task)

    def decided(key, verb="approved"):
        return line(key, verb, flow=name, task=task)

    out = walk()
    assert keys(out["next"]) == ["spec"] and out["next"][0]["text"].count("docs/product/specs/csv-export.md") == 1
    p.write("docs/product/specs/csv-export.md", "# Spec\n\n- Ready for architecture: yes\n\nOPEN-1 a non-blocking question\n")
    assert keys(walk()["waiting_for_person"]) == ["spec"]
    out = walk(decided("spec"))
    assert out["done"] == ["spec"] and keys(out["next"]) == ["design"]
    p.write("docs/engineering/designs/csv-export.md", "# Design\n")
    assert keys(walk(decided("spec"))["waiting_for_person"]) == ["design"]
    approved = [decided("spec"), decided("design")]
    out = walk(*approved)
    assert out["done"] == ["spec", "design"] and keys(out["next"]) == ["tests"]
    assert out["next"][0]["brief"] == "docs/workbench/tasks/csv-export-tests.md" and out["next"][0]["run"] == "delegate"
    for step, following in (("tests", "implement"), ("implement", "integration"), ("integration", "docs"), ("docs", "review")):
        p.write(f"docs/workbench/tasks/{task}-{step}.md", brief_text(attempt=1, model="model-x", rerun="passed", result=[CHECK]))
        out = walk(*approved)
        assert keys(out["next"]) == [following], step
    assert out["done"] == ["spec", "design", "tests", "implement", "integration", "docs"]
    e = out["next"][0]
    assert e["run"] == "session" and e["review"] == "standard" and e["reviewer_model_rule"] == "stronger-than <author>"
    assert [a["key"] for a in e["authors"]] == ["tests", "implement", "integration", "docs"]
    p.write("docs/engineering/reviews/feature-csv-export.md", "## Verdict\nrequest changes\n")
    e = entry_of(walk(*approved), "review")
    assert e["state"] == "changes-requested" and "implement" in e["note"]
    p.write(f"docs/workbench/tasks/{task}-implement.md", brief_text(attempt=1, rerun="passed", changes=1, result=[CHECK]))
    out = walk(*approved)
    assert keys(out["next"]) == ["implement"] and out["next"][0]["state"] == "changes-requested"
    p.write(f"docs/workbench/tasks/{task}-implement.md", brief_text(attempt=2, rerun="passed", changes=1, result=[CHECK]))
    assert keys(walk(*approved)["next"]) == ["review"]
    p.write("docs/engineering/reviews/feature-csv-export.md", "## Verdict\napprove with changes\n")
    out = walk(*approved)
    assert out["next"] == [] and keys(out["waiting_for_person"]) == ["review"]
    approved.append(decided("review"))
    (ship,) = walk(*approved)["next"]
    assert ship["key"] == "pull-request" and ship["exit"] == [] and "`approved` line" in ship["text"]
    out = walk(*approved, decided("pull-request", "done"))
    assert out["next"] == [] and out["waiting_for_person"] == [] and len(out["done"]) == 8 and out["done"][-1] == "pull-request"


@pytest.mark.parametrize("name, first", [("fix-bug", "root-cause"), ("code-change", "implement"), ("improve-code", "impact")])
def test_the_other_code_flows_start_at_their_first_task_and_name_their_brief(tmp_path, name, first):
    p = Project(tmp_path, {"flow": name, "title": ""})
    p.state(checkpoints="milestones")
    out = p.walk(flow=name)
    assert keys(out["next"]) == [first] and out["checkpoints"] == "milestones"
    if first == "implement":
        e = out["next"][0]
        assert e["run"] == "delegate" and e["brief"] == f"docs/workbench/tasks/{TASK}-implement.md"


# --- review fixes (PR #1094): --start, a stale review, the Rerun reset, the gates and the readings ----------------------------------

def fresh(tmp_path, flow=FIXTURE):
    return Project(tmp_path, flow)


def test_start_refuses_on_a_decision_line_of_any_step_of_this_flow_and_task(tmp_path):
    p = fresh(tmp_path)
    p.state(line("review"))
    err = p.walk("--start", "--change", TASK, code=1)
    assert "review" in err and "approved" in err
    p.state(line("review", flow="walk-other"), line("review", task="other-task"))          # another flow or another task: no trace
    assert keys(p.walk("--start", "--change", TASK)["next"]) == ["plan"]


def test_start_refuses_when_a_brief_of_the_task_exists_and_names_it(tmp_path):
    p = fresh(tmp_path)
    p.brief("impl", attempt=1)
    err = p.walk("--start", "--change", TASK, code=1)
    assert f"docs/workbench/tasks/{TASK}-impl.md" in err
    p.write("docs/workbench/tasks/other-task-impl.md", "x")                                  # a brief of another task is not a trace
    (tmp_path / "docs/workbench/tasks" / f"{TASK}-impl.md").unlink()
    assert keys(p.walk("--start", "--change", TASK)["next"]) == ["plan"]


def test_start_refuses_when_the_review_file_of_the_change_exists_and_when_the_change_is_missing(tmp_path):
    p = fresh(tmp_path)
    err = p.walk("--start", code=1)
    assert "--change" in err and "review" in err
    p.review("approve")
    err = p.walk("--start", "--change", TASK, code=1)
    assert f"docs/engineering/reviews/{TASK}.md" in err
    assert keys(p.walk("--start", "--change", "another")["next"]) == ["plan"]            # the review file of another change is not a trace


@pytest.mark.parametrize("age", ["older", "equal"])
def test_a_review_file_not_newer_than_a_brief_of_the_work_it_covers_counts_as_not_run(built, age):
    built.review("approve")
    stamp = (built.path / f"docs/engineering/reviews/{TASK}.md").stat().st_mtime
    newest = built.path / f"docs/workbench/tasks/{TASK}-impl.md"
    os.utime(newest, (stamp + (5 if age == "older" else 0),) * 2)
    out = built.walk("--change", TASK)
    assert out["waiting_for_person"] == [] and "review" not in out["done"] and keys(out["next"]) == ["review"]
    e = entry_of(out, "review")
    assert [x["passed"] for x in e["exit"]] == [False, False] and "rewrite the review file" in e["note"]
    os.utime(newest, (stamp - 5,) * 2)                                                   # the review is strictly newer again
    assert keys(built.walk("--change", TASK)["waiting_for_person"]) == ["review"]


def test_a_stale_request_changes_review_says_rewrite_it_and_never_asks_for_the_lines_again(built):
    built.review("request changes")
    for k in ("tests", "impl", "docs"):
        built.brief(k, attempt=2, rerun="passed", changes=1, result=[CHECK])           # the tasks ran again after the review
    out = built.walk("--change", TASK)
    e = entry_of(out, "review")
    assert e["state"] != "changes-requested" and "rewrite the review file" in e["note"] and "Changes requested" not in e["note"]
    assert out["done"] == ["plan", "tests", "impl", "docs"]


def test_a_task_is_rerun_when_its_attempt_passes_its_highest_changes_requested(built):
    built.brief("impl", attempt=2, rerun="passed", changes=1, result=[CHECK])
    assert "impl" in built.walk("--change", TASK)["done"]
    built.brief("impl", attempt=2, rerun="passed", changes=2, result=[CHECK])
    assert entry_of(built.walk("--change", TASK), "impl")["state"] == "changes-requested"


def test_every_instruction_that_raises_attempt_names_the_rerun_reset(built, ready):
    built.review("request changes")
    review = entry_of(built.walk("--change", TASK), "review")
    assert "`- Rerun: pending`" in review["note"]
    built.brief("impl", attempt=1, rerun="passed", changes=1, result=[CHECK])
    assert "`- Rerun: pending`" in entry_of(built.walk("--change", TASK), "impl")["instruction"]
    for on_fail in ("brief-then-person", "retry-once"):
        flow = json.loads(json.dumps(FIXTURE))
        flow["tasks"][1]["on_fail"] = on_fail
        built.write("docs/workbench/flows/walk-demo.json", json.dumps(flow))
        built.brief("tests", attempt=1, rerun="failed", result=[CHECK])
        e = entry_of(built.walk("--change", TASK), "tests")
        assert e["state"] == "failed" and "`- Rerun: pending`" in e["instruction"] and "raise Attempt" in e["instruction"]


def test_an_unreadable_kind_in_an_existing_brief_is_code_and_a_missing_brief_has_no_kind(ready):
    ready.write(f"docs/workbench/tasks/{TASK}-tests.md", "# Brief\n\n## Kind\n\nsomething odd\n\n## Run\n\n- Attempt: 1\n- Rerun: passed\n\n"
                                                         "## Result\n\ndone, no check line\n")
    out = ready.walk()
    e = entry_of(out, "tests")
    assert e["state"] == "in_progress" and [x["kind"] for x in e["exit"]] == ["section", "check_line"]
    assert [x["passed"] for x in e["exit"]] == [True, False]
    ready.write(f"docs/workbench/tasks/{TASK}-tests.md", "# Brief\n\n## Run\n\n- Attempt: 1\n- Rerun: passed\n")
    assert entry_of(ready.walk(), "tests")["exit"][0]["target"].endswith("-tests.md#Result")    # no Kind line, no Result: no kind to guess
    (ready.path / f"docs/workbench/tasks/{TASK}-tests.md").unlink()
    e = entry_of(ready.walk(), "tests")                                                      # no brief at all: todo, only the Result check
    assert e["state"] == "todo" and [x["kind"] for x in e["exit"]] == ["section"]


def test_a_delegated_task_without_an_exit_key_still_needs_a_result_and_a_passed_rerun(tmp_path):
    flow = json.loads(json.dumps(FIXTURE))
    for task in flow["tasks"]:
        if task.get("run") == "delegate":
            task.pop("exit")
    p = Project(tmp_path, flow)
    p.plan()
    p.state(line("plan"))
    p.brief("tests", attempt=1, rerun="passed", result=None)
    e = entry_of(p.walk(), "tests")
    assert [(x["kind"], x["passed"]) for x in e["exit"]] == [("section", False), ("check_line", False)] and e["state"] == "in_progress"
    p.brief("tests", attempt=1, rerun="pending", result=[CHECK])
    assert "tests" not in p.walk()["done"]
    p.brief("tests", attempt=1, rerun="passed", result=[CHECK])
    assert "tests" in p.walk()["done"]


def test_a_decision_line_inside_a_code_fence_or_an_html_comment_is_ignored(tmp_path):
    p = fresh(tmp_path)
    p.plan()
    fenced = ["", "```", line("plan"), "```", "<!--", line("plan", verb="done"), "-->", "<!-- " + line("plan") + " -->"]
    p.state(*fenced)
    assert keys(p.walk("--change", TASK)["waiting_for_person"]) == ["plan"]
    p.state(*fenced, line("plan"))
    assert p.walk("--change", TASK)["done"] == ["plan"]
    text = state_text("milestones", ()).replace("- Checkpoints: milestones", "```\n- Checkpoints: end\n```\n<!-- - Checkpoints: end -->")
    p.write("docs/workbench/state.md", text)
    assert p.walk("--change", TASK)["checkpoints"] == "every-phase"


@pytest.mark.parametrize("changes, attempt, action", [
    ([1], 2, "rewrite-brief"), ([1, 1, 1], 2, "rewrite-brief"), ([1, 2], 3, "rewrite-brief"), ([], 2, "person"), ([5], 2, "person"),
    ([1], 3, "person"), ([1, 1], 3, "person")])
def test_the_failures_are_the_attempts_minus_the_distinct_rounds_a_review_asked_for(ready, changes, attempt, action):
    runs = "".join(f"- Changes requested: attempt {n}\n" for n in changes)
    ready.write(f"docs/workbench/tasks/{TASK}-tests.md", f"# B\n\n## Kind\n\ncode\n\n## Run\n\n- Attempt: {attempt}\n- Rerun: failed\n{runs}\n"
                                                         f"## Result\n\n{CHECK}\n")
    flow = json.loads(json.dumps(FIXTURE))
    flow["tasks"][1]["on_fail"] = "brief-then-person"
    ready.write("docs/workbench/flows/walk-demo.json", json.dumps(flow))
    out = ready.walk()
    if action == "person":
        assert [w["reason"] for w in out["waiting_for_person"]] == ["failed"]
    else:
        assert entry_of(out, "tests")["action"] == action


def test_a_digit_that_is_not_ascii_is_no_attempt_and_no_round(ready):
    ready.write(f"docs/workbench/tasks/{TASK}-tests.md", "# B\n\n## Kind\n\ncode\n\n## Run\n\n- Attempt: ٣\n- Changes requested: attempt ١\n"
                                                         f"- Rerun: passed\n\n## Result\n\n{CHECK}\n")
    brief = flow_walk.parse_brief((ready.path / f"docs/workbench/tasks/{TASK}-tests.md").read_text(encoding="utf-8"))
    assert brief["attempt"] == 0 and brief["changes"] == []


# the gates ---------------------------------------------------------------------------------------------------------------------

GATED = {"flow": "walk-gated", "title": "Gated", "tasks": [
    t("write", "brand-guidelines", run="delegate", on_fail="person", exit=[{"section": BRIEF + "#Result"}]),
    t("sign", "eng-docs", ["write"], milestone=True),
    t("after", "eng-docs", ["sign"])]}


@pytest.mark.parametrize("mode", ["every-phase", "milestones", "end"])
def test_the_milestone_after_work_whose_area_has_no_review_skill_waits_in_every_mode(tmp_path, mode):
    p = Project(tmp_path, GATED)
    p.brief("write", attempt=1, rerun="passed", result=["Wrote the guidelines.", "Files: docs/brand/guidelines.md"], kind="research")
    p.state(line("write", flow="walk-gated", verb="done", by="confirmed by session"), checkpoints=mode)
    out = p.walk(flow="walk-gated")
    assert out["done"] == ["write"] and keys(out["next"]) == ["sign"]                    # a session's own line does not close it
    p.state(line("sign", flow="walk-gated", verb="done", by="confirmed by session"), checkpoints=mode)
    out = p.walk(flow="walk-gated")
    assert keys(out["next"]) == ["sign"] and "after" not in keys(out["next"])
    p.state(line("sign", flow="walk-gated", verb="done"), checkpoints=mode)
    assert keys(p.walk(flow="walk-gated")["next"]) == ["after"]
    p.state(line("sign", flow="walk-gated", verb="approved"), checkpoints=mode)
    assert keys(p.walk(flow="walk-gated")["next"]) == ["after"]


def test_a_milestone_after_work_with_a_review_skill_is_not_made_to_wait_by_this_rule(tmp_path):
    flow = json.loads(json.dumps(GATED))
    flow["tasks"][0]["skill"] = "eng-unit-tests"
    flow["tasks"][1] = t("sign", "eng-docs", ["write"], milestone=False)
    flow["tasks"].insert(1, t("rev", "eng-code-review", ["write"], review="standard", exit=[{"exists": REVIEW}, {"verdict": REVIEW}]))
    flow["tasks"][2]["depends_on"] = ["rev"]
    p = Project(tmp_path, flow)
    assert flow_walk.Walk(flow_walk.flow_files.load("walk-gated", str(REPO), str(tmp_path)), str(tmp_path), TASK, None, TASK).gates == set()


def test_a_task_with_a_side_effect_waits_before_it_is_taken_for_delegated(tmp_path):
    flow = {"flow": "walk-fx", "title": "Fx", "tasks": [t("ship", "ops-pull-request", milestone=True)]}
    walk = flow_walk.Walk(flow, str(tmp_path), TASK, None, None)
    assert walk.waits({**flow["tasks"][0], "run": "delegate"}) is True


def test_a_delegated_task_whose_skill_cannot_be_read_is_refused_by_the_walker_and_by_the_checks(tmp_path):
    flow = {"flow": "walk-imp", "title": "Imp", "tasks": [t("go", "ops-unknown-skill-x", milestone=True, **DELEGATED)]}
    with pytest.raises(flow_walk.Usage):
        flow_walk.Walk(flow, str(tmp_path), TASK, None, None)
    found = flow_walk.flow_files.problems(flow, "walk-imp", str(REPO))
    assert any("side effects cannot be read" in p for p in found)
