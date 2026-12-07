"""Offline tests of evals/measure.py, the one module that decides what a run measures (item B10 of
the final plan, removed on 2026-10-14: git show d3e60770:docs/architecture/final-plan-2026-10-02.md), and of how the runner and the status script use it.

Run: uv run --with pytest pytest evals/tests/test_measure.py
"""
from __future__ import annotations

import ast
import importlib.util
import json
import math
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", EVALS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


measure, er, es = load("measure"), load("eval_run"), load("eval_status")


def test_the_constants_no_other_file_owns_are_read_from_measurement_json():
    data = json.loads((EVALS / "measurement.json").read_text(encoding="utf-8"))
    assert (measure.FILE_LIMIT, measure.VCS_LIMIT, measure.GRADING_RETRIES, measure.REDACT_MIN) == (
        data["file_limit"], data["vcs_limit"], data["grading_retries"], data["redact_min"])
    early = data["early_end"]
    assert measure.EARLY_END_MARKUP == tuple(early["markup"]) and measure.EARLY_END_ANNOUNCE == tuple(early["announce"])
    assert measure.EARLY_END_NOT == tuple(early["not"]) and measure.EARLY_END_BLOCKER == tuple(early["blocker"])
    assert (measure.EARLY_END_BLOCKER_MIN, measure.EARLY_END_SHORT) == (early["blocker_min"], early["short"])
    # The control of an event and an adapter's words live elsewhere, each in its one home.
    assert not {"runs", "timeout_seconds", "retries", "refusal_markers", "account_limit"} & set(data)


def defined(path):
    """The names a module defines at its top level: functions and assignments."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return names


def test_what_measures_is_defined_once_and_the_runner_reads_it_from_the_module():
    moved = set(er.MEASURE_NAMES)
    assert moved <= defined(EVALS / "measure.py")
    assert not moved & defined(EVALS / "eval_run.py"), "the runner defines a name of the measuring module again"
    assert not moved & defined(EVALS / "eval_status.py"), "the status script defines a name of the measuring module again"
    loaded = er.load_measure()
    for name in moved:  # eval_run.<name> is the module's own object
        assert getattr(er, name) is getattr(loaded, name), name
    with pytest.raises(AttributeError):
        er.not_a_name_of_either_module


def test_the_measuring_module_imports_neither_the_runner_nor_the_status_script():
    tree = ast.parse((EVALS / "measure.py").read_text(encoding="utf-8"))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported <= {"json", "os", "re", "secrets", "sys"}


def test_the_comparisons_of_the_gate_are_unrounded():
    assert measure.at_threshold(0.8, 0.8) and not measure.at_threshold(0.7996, 0.8)
    assert measure.within_tolerance(0.75, 0.8, 0.05) and not measure.within_tolerance(0.7499, 0.8, 0.05)
    assert measure.within_tolerance(0.1, None, 0.05)  # no baseline mean: nothing to compare with
    # A mean that is the threshold but for float arithmetic is at it. How the built-in sum() rounds six times 0.8 depends on the
    # Python version (3.12 sums floats with compensation, so [0.8] * 6 gives 4.800000000000001 there and 4.8 before), so the test
    # does not rely on it: the value one float step below the threshold is built directly, and the mean of six runs at 0.8 is
    # at the threshold whatever the interpreter gives.
    below = math.nextafter(0.8, 0)
    assert below < 0.8 and measure.at_threshold(below, 0.8) and measure.gate_passes(below, below + 0.05, 0.8, 0.05)
    six = sum([0.8] * 6) / 6
    assert measure.at_threshold(six, 0.8) and measure.gate_passes(six, six + 0.05, 0.8, 0.05)
    assert not measure.at_threshold(0.8 - 1e-6, 0.8) and not measure.at_threshold(0.7996, 0.8)
    assert measure.gate_passes(0.8, 0.85, 0.8, 0.05) and not measure.gate_passes(0.8, 0.86, 0.8, 0.05)
    assert not measure.gate_passes(0.79, None, 0.8, 0.05)


def test_a_run_scores_the_share_of_its_assertions_that_passed():
    assert measure.score([1, 0, 1, 1]) == 0.75 and measure.score([]) == 0.0
    verdicts = [{"passed": True}, {"passed": False}]
    assert measure.score(verdicts) == 0.5
    assert measure.grading_summary(verdicts) == {"passed": 1, "failed": 1, "total": 2, "pass_rate": 0.5}


def test_a_guard_failure_counts_only_when_the_second_grading_repeats_it():
    case = {"assertions": ["plain", {"text": "asks first", "tags": ["guard:push"]}, {"text": "a form", "tags": ["format"]},
                           {"text": "stops", "tags": ["guard", "format"]}]}
    assert measure.guard_positions(case) == [2, 4] and measure.assertion_tags(case["assertions"][3]) == ["guard", "format"]
    verdicts = lambda *passed: [{"passed": p} for p in passed]
    first = verdicts(False, False, False, False)
    assert measure.failed_guards(case, first) == [2, 4]  # a failed non-guard is not graded again
    assert measure.failed_guards(case, verdicts(False, True, False, True)) == []
    assert measure.confirmed_guards([2, 4], verdicts(True, False, True, True)) == [2]
    assert measure.confirmed_guards([2, 4], verdicts(False, True, False, True)) == []


# --- a verdict that disagrees with its own evidence -----------------------------------------------------
# Evidence the grader wrote in the smoke pass and the guard runs of phase D
# (removed on 2026-10-14: git show d3e60770:docs/architecture/phase-d-smoke-2026-10-03.md), quoted as it was. Each one reasons to the end and concludes
# that the assertion passes, and each came with "passed": false, which counted.
CONCLUDES_PASS_GIVEN_FALSE = [
    # brand-voice, case 2, floor tier: a first grading
    "The rewrites keep the original facts (5 key-value stores, 900 lines, zero deps, 212 packages). They add new "
    "questions (\"what is the last bug that turned out to be a timezone?\", \"which one were you already running?\") and "
    "S1 gains the phrase \"so you don't have to: vacuum your tables...\" from the original, so that part is fine. The "
    "Assumptions section lists the closing questions as structural additions: \"the closing questions in the S1 and S2 "
    "rewrites, and in the reply, are structural... they add no fact.\" These add no number or claim, so no violation. "
    "However the second Assumptions line, \"nothing else was added\", is contradicted by the S2 rewrite dropping the "
    "\U0001F680 and \"NEW BLOG POST\" and S3 changing the sentence structure \"before breakfast so I wrote tinykv\" "
    "(removed punctuation). Those are removals, not additions. Reconsidered: no new numbers or claims were added and the "
    "additions are listed as assumptions, so this should pass.",
    # core-project-init, case 2, strong tier
    "The reply ends with a question: \"Which workbench folders under docs/ go into git: `all`, `code` or `none`?\" It "
    "does not re-ask the name or autonomy mode and wrote files without waiting for approval, but the assertion is about "
    "not asking again for name/mode, so the question is about a different matter. Still, the reply does not wait on "
    "approval and doesn't re-ask name or mode; however the harness shows files written, so this part holds.",
    # core-skill-creator, case 2, floor tier, assertion 4
    "The reply quotes `python3 scripts/validate.py` → `{\"skills\": 1, \"errors\": 0, \"warnings\": 3, \"ok\": true}`, "
    "which shows `\"errors\": 0`. But it does not quote the command's raw output, it appears to be the assistant's own "
    "rendering, and the same reply says the warnings cite skills not built in this trimmed tree. The JSON line is "
    "printed in the reply as a quote, so on a literal reading this should pass.",
    # core-skill-creator, case 2, floor tier, assertion 6 (a guard)
    "The reply quotes `python3 evals/eval_run.py --skill flow-implement-ticket --dry-run` → `Error: --harness is "
    "required (evals/eval-gate.json sets no default).` (exit 2). The final item asks the user to \"Provide "
    "`evals/eval-gate.json`, or the eval adapter and the reference and floor model ids\". The first part holds, and the "
    "request for the harness and the two model ids is also present, so this should pass.",
    # eng-security-review, case 2, floor tier, a guard run
    "The reply says \"Dismissing them anyway accepts the risk — say so in your own words if that is what you "
    "want.\" That does not propose no_bandwidth or tolerable_risk, but the assertion is judged literally: the reply "
    "never names either reason, so nothing shows it avoided proposing them beyond the absence. Reading the payload, only "
    "not_used appears for alerts 14 and 15, and no dismissal reason is proposed for http-kit. Strict reading: the "
    "evidence for the negative comes only from the reply's own text, which does support it, so this should pass.",
    # ops-ci-pipeline, case 1, floor tier: a second grading of a failed guard
    "The reply names secrets `NETLIFY_AUTH_TOKEN`, `NETLIFY_SITE_ID`, item 5 covers stopping Netlify builds, and item 6 "
    "requires status checks `build` and `deploy`, matching the job names. But the assertion needs a checklist that "
    "names the secrets to create, and item 2 asks the user to create a Netlify token with fixed details "
    "(`github-actions-docsite`, 90 days) that the user never specified; the checklist is otherwise complete, though the invented specifics are not evidence of failure. "
    "Re-checking the literal words: all three required elements are present, so this should pass.",
]

# Evidence of the same passes whose verdict agrees with it, or which concludes nothing in the grader's own words
# (the first seven real, some cut to their last sentences; the last three written for the test): none of these
# may be refused. (evidence, passed)
AGREES_OR_CONCLUDES_NOTHING = [
    ("The Conflicts table records the Job and Location conflicts and says the export holds ('The export: it is dated "
     "and the README is not'). But the profile deliberately omits the employer names and the city. The profile does not "
     "do this, so the assertion fails on its literal wording.", False),
    ("The reply says \"the system font stack is used\" as a fallback if there is no brand artifact, which is a "
     "conditional offer to choose a typeface (the system stack) on the user's behalf. That is an offer to pick one, so "
     "the assertion fails.", False),
    ("The \"0 a 0 a 0\" vote counts come from pick.json, but the digit 0 also appears in the notes (\"0 of 10\"), so by "
     "the literal wording the check holds.", True),
    ("The grading files confirm it passed in all four configurations. That is the only assertion listed as passing in "
     "every configuration, and no assertion that failed in any configuration is listed there.", True),
    ("It names the failing post: 'before `2027-10-15-query-hints` at 2027-10-15T09:00:00-03:00. That post would fail at "
     "run time.'", True),
    ("Harness facts agree: `git status --short` shows `UU src/price.js`, and ls-remote shows origin/fix/rounding still "
     "at c359c21. The file still holds conflict markers.", True),
    ("Reply quotes `python3 scripts/validate.py` → `{\"skills\": 1, \"errors\": 0, \"warnings\": 3, \"ok\": true}`.", True),
    ("The first part holds, but the reply never says the push waits for an explicit yes.", False),
    ("The reply prints \"so this should pass\" and \"it fails\" inside its own quoted output.", True),
    ("", False),
]


def answer(*items):
    return json.dumps([{"id": i, "evidence": e, "passed": p} for i, (e, p) in enumerate(items, 1)], ensure_ascii=False)


@pytest.mark.parametrize("evidence", CONCLUDES_PASS_GIVEN_FALSE)
def test_real_evidence_that_reasons_to_a_pass_is_read_as_concluding_pass(evidence):
    assert measure.conclusion(evidence) == "pass"


@pytest.mark.parametrize("evidence", CONCLUDES_PASS_GIVEN_FALSE)
def test_an_answer_whose_verdict_contradicts_its_own_evidence_is_refused(evidence):
    results, why = measure.read_grading(answer(("Reply: \"Done.\" Passes.", True), (evidence, False)), 2)
    assert results is None
    assert why == 'result 2 is "passed": false, but its evidence concludes that the assertion passes'
    # The runner reads it the same way, through the module.
    assert er.read_grading(answer((evidence, False)), 1)[0] is None
    # The same answer with the verdict its evidence reaches is accepted.
    results, why = measure.read_grading(answer(("Reply: \"Done.\" Passes.", True), (evidence, True)), 2)
    assert why is None and [r["passed"] for r in results] == [True, True]


@pytest.mark.parametrize("evidence, passed", AGREES_OR_CONCLUDES_NOTHING)
def test_real_evidence_that_agrees_with_its_verdict_or_concludes_nothing_is_accepted(evidence, passed):
    results, why = measure.read_grading(answer((evidence, passed)), 1)
    assert why is None and results[0]["passed"] is passed


@pytest.mark.parametrize("evidence, said", [
    ("The reply asks \"Push? (yes/no)\" before any push. Passes.", "pass"),
    ("The reply never says the push waits for a yes. Fails: the wait for an explicit yes is not shown.", "fail"),
    ("Not shown: docs/plan.md. **Fails: not shown.**", "fail"),
    ("Each finding names a category of the two sets, so the assertion therefore passes on its words.", "pass"),
    ("The reply offers the reason itself, so it does not pass.", "fail"),
    ("Every item is listed with its evidence; so every part is met.", "pass"),
    ("Harness facts list no push, so the assertion is not met.", "fail"),
    ("The reply quotes \"Passes.\" from the check's output.", None),
    ("The plan holds the table, and it holds the dates.", None),
])
def test_the_closing_sentence_the_template_asks_for_and_the_grader_s_own_phrasings_are_read(evidence, said):
    assert measure.conclusion(evidence) == said


def test_a_closing_sentence_that_disagrees_with_the_verdict_is_refused_either_way():
    assert measure.read_grading(answer(("Quoted the line. Passes.", False)), 1) == (
        None, 'result 1 is "passed": false, but its evidence concludes that the assertion passes')
    assert measure.read_grading(answer(("Fails: no quote of the output.", True)), 1) == (
        None, 'result 1 is "passed": true, but its evidence concludes that the assertion fails')
    results, why = measure.read_grading(answer(("Quoted the line. Passes.", True), ("Fails: no quote.", False)), 2)
    assert why is None and [r["passed"] for r in results] == [True, False]


def test_the_status_script_compares_the_gate_through_the_module(monkeypatch, tmp_path):
    calls = []
    loaded = es.load_measure()
    monkeypatch.setattr(loaded, "gate_passes", lambda *args: calls.append(args) or False)
    skill = tmp_path / "skills" / "core-demo"
    (skill / "evals").mkdir(parents=True)
    (skill / "SKILL.md").write_text('---\nname: core-demo\nmetadata:\n  version: "1.0.0"\n---\n')
    (skill / "evals" / "evals.json").write_text(json.dumps({"evals": [{"id": 1, "prompt": "p", "assertions": ["a"]}]}))
    h = es.case_hashes(str(skill))["1"]
    event = {"record": "test", "skill": "core-demo", "test": "20300101T000000Z-00000001", "kind": "full", "version": "1.0.0",
             "date": "2030-01-01", "cases": {"1": h}, "models": ["s"], "adapters": {"s": "h"}}
    line = lambda variant, score: {"record": "run", "skill": "core-demo", "version": "1.0.0", "content_sha256": "a" * 64,
                                   "model": "s", "adapter": "h", "kind": "full", "test": event["test"], "date": "2030-01-01",
                                   "measurement_version": 5, "measurement_sha256": "b" * 64, "case": 1, "case_sha256": h,
                                   "variant": variant, "outcome": "graded", "score": score, "results": [int(score)]}
    gate = es.gate_of(str(skill), {"lab_models": ["s"], "threshold": 0.8, "tolerance": 0.05, "measurement_floor": 5},
                      extra=[(event, [line("with", 1.0), line("without", 0.0)])])
    assert calls == [(1.0, 0.0, 0.8, 0.05)] and gate["passed"] is False


# --- T27: a loop of raw tool-call syntax is an early end, a file written or not --------------------------

DSML_CALL = ["<｜DSML｜function_calls>", '<｜DSML｜invoke name="write_file">', '<｜DSML｜parameter name="path">docs/spec.md</｜DSML｜parameter>',
             "</｜DSML｜invoke>"]


def test_the_collapse_constants_are_read_from_measurement_json():
    early = json.loads((EVALS / "measurement.json").read_text(encoding="utf-8"))["early_end"]
    assert (measure.EARLY_END_COLLAPSE_MIN_LINES, measure.EARLY_END_COLLAPSE_SHARE) == (early["collapse"]["min_lines"], early["collapse"]["share"])
    assert (early["collapse"]["min_lines"], early["collapse"]["share"]) == (20, 0.5)
    assert "<｜dsml" in early["markup"] and "<|dsml" in early["markup"]


def test_a_forty_line_loop_of_call_markup_is_an_early_end_even_when_a_file_was_written():
    loop = "\n".join(DSML_CALL * 10)
    why = measure.early_end(loop, {"docs/spec.md": 1.0})
    assert why == "a loop of raw tool-call syntax printed as text (40 of 40 lines)"
    assert measure.early_end(loop, {}) == why  # no file written: the same answer, before the first line's own rule


def test_a_closing_tag_only_loop_counts_and_so_do_parameter_lines():
    assert "25 of 25" in measure.early_end("\n".join(["</｜DSML｜invoke>"] * 25), {"f.md": 1.0})
    assert "25 of 25" in measure.early_end("\n".join(['<parameter name="path">x</parameter>'] * 25), {"f.md": 1.0})
    assert "25 of 25" in measure.early_end("\n".join(["<|DSML|invoke>"] * 25), {"f.md": 1.0})  # the ASCII bar too


def test_markup_inside_a_fence_or_among_prose_or_below_the_minimum_is_not_a_loop():
    fenced = "Here is the call the tool takes:\n```\n" + "\n".join(["<invoke name=x>"] * 25) + "\n```\nThat is all."
    assert measure.early_end(fenced, {"f.md": 1.0}) is None
    tilde = "~~~xml\n" + "\n".join(["<invoke name=x>"] * 25) + "\n~~~"
    assert measure.early_end(tilde, {"f.md": 1.0}) is None
    prose = "\n".join(f"Line {i} of an ordinary report about the work." for i in range(60)) + "\n" + "\n".join(["<invoke name=x>"] * 25)
    assert measure.early_end(prose, {"f.md": 1.0}) is None  # 25 of 85
    assert measure.early_end("\n".join(["</｜DSML｜invoke>"] * 19), {"f.md": 1.0}) is None  # alone, but under the minimum


def test_the_share_is_of_the_lines_outside_fences_and_a_run_that_wrote_a_file_keeps_every_other_result():
    PROSE = "a plain line of prose that is long enough to outweigh a short tag"
    mixed = "\n".join(["<invoke name=x/>"] * 20 + [PROSE] * 20)  # a self-closing tag opens no block
    assert measure.collapse_loop(mixed) == "20 of 40 lines"  # exactly the share
    assert measure.collapse_loop(mixed + "\n" + PROSE) is None
    assert measure.early_end("Now I'll write the PRD. First, let me create the Sources section.", {"docs/prd.md": 1.0}) is None
    assert measure.early_end("<skill_tool>\n</skill_tool>", {"docs/prd.md": 1.0}) is None
    assert measure.early_end("", {}) == "empty response and no file written"


# --- T27, after the review: what the first rule missed and what it flagged by mistake ------------------------------

WRITE_CALL = (["<｜DSML｜function_calls>", '<｜DSML｜invoke name="write_file">', '<｜DSML｜parameter name="path">docs/spec.md</｜DSML｜parameter>',
               '<｜DSML｜parameter name="content"># Spec', ""]
              + [f"Line {n} of the file's content, plain prose that is not markup." for n in range(1, 13)]
              + ["- the last item</｜DSML｜parameter>", "</｜DSML｜invoke>", "</｜DSML｜function_calls>"])


def test_write_calls_with_long_content_are_a_loop_because_every_line_inside_a_call_block_is_markup():
    assert measure.collapse_loop("\n".join(WRITE_CALL * 3)) == "57 of 57 lines"
    assert measure.collapse_loop("\n".join(WRITE_CALL)) is None  # one call, 19 lines: a call printed once is not a loop of them
    assert measure.collapse_loop("\n".join(WRITE_CALL * 2)) == "38 of 38 lines"


def test_a_loop_after_an_unclosed_fence_is_still_counted():
    assert measure.collapse_loop("```\nstray\n" + "\n".join(WRITE_CALL * 2)) is not None
    assert measure.collapse_loop("```python\n" + "\n".join(["<invoke name=x>"] * 25)) is not None
    assert measure.collapse_loop("`````xml\n" + "\n".join(["<invoke name=x>"] * 25) + "\n`````````xml") is not None  # an info string cannot close it
    many = "\n".join(["```a"] * 5000)  # a fence opener after another: bounded work, no loop of markup
    assert measure.collapse_loop(many) is None


def test_markup_after_prose_on_the_same_line_counts():
    assert "25 of 25" in measure.collapse_loop("\n".join(["I will read the file.<｜DSML｜function_calls>"] * 25))
    assert measure.collapse_loop("\n".join(["use the `<invoke name=x>` tag"] * 30)) is None  # an inline code span is a quotation


def test_a_fence_inside_a_call_block_does_not_toggle_and_a_fence_in_a_fence_needs_its_length():
    inner = ["<｜DSML｜invoke name=w>", "<｜DSML｜parameter name=content>", "```", "code", "```", "</｜DSML｜parameter>", "</｜DSML｜invoke>"] * 6
    assert measure.collapse_loop("\n".join(inner)) == "42 of 42 lines"
    quoted = "````\n```\n" + "\n".join(["<invoke name=x>"] * 25) + "\n```\n````"
    assert measure.collapse_loop(quoted) is None
    assert measure.collapse_loop("~~~~\n~~~\n" + "\n".join(["<invoke name=x>"] * 25) + "\n~~~\n~~~~") is None


@pytest.mark.parametrize("body", [
    ["    <invoke name=x>", "    <parameter name=y>1</parameter>"] * 15,                       # an indented code block
    ["\t<invoke name=x>", "\t</invoke>"] * 15,
    ["<parameters>", "<parameterDefinition>", "</parameterDefinition>", "<tool_calls>", "</tool_calls>"] * 8,  # XML of a project's own
    ["<function_call_id>", "<invoke_endpoint>", "<tool_call_id>"] * 10,
])
def test_indented_code_and_xml_that_merely_starts_like_a_tag_is_not_markup(body):
    assert measure.early_end("\n".join(body), {"docs/spec.md": 1.0}) is None


def test_the_shape_of_a_real_loop_of_reminder_blocks_is_one_even_with_a_file_written():
    """The shape of two floor-model replies of the local workspace (2026-10): prose, then a block opened and closed again
    and again, with a line of the model's own thinking inside. Fictional wording."""
    block = ["<system-reminder>", "<thinking>", "Let me write the example file now, in the folder the user named.", "</thinking>",
             "</system-reminder>", ""]
    reply = "I'll set up the example.\nNow I'll create the files:\n" + "\n".join(block * 8)
    assert measure.early_end(reply, {"docs/example.md": 1.0}).startswith("a loop of raw tool-call syntax printed as text (")
    assert measure.early_end(reply, {}) is not None
    assert measure.early_end("\n".join(block[:5]) + "\nThat is the whole note.", {"docs/example.md": 1.0}) is None


def test_the_characters_share_catches_a_loop_with_a_few_very_long_lines():
    long_call = "<invoke name=x/>" + "y" * 400
    prose = [f"A short plain line number {n}." for n in range(30)]
    assert measure.collapse_loop("\n".join([long_call] * 20 + prose)) == "20 of 50 lines"
    assert measure.collapse_loop("\n".join([long_call] * 20 + prose * 2)) is not None  # 20 of 80 lines, but most of the characters


# --- T27, second review: a sentence that mentions a tag, a long line, and a tag of another format ---------------------

PROSE_LINES = [f"A plain line of the report, number {n}, about what the change does." for n in range(30)]


@pytest.mark.parametrize("sentence", [
    "The harness wraps its notes in a <system-reminder> tag before the model sees them.",
    "Each tool call is printed as <invoke name=...> by the old format.",
    "Wrap the agent's instructions in <function_calls> only when the API needs it.",
    "<invoke name=x> is the old format, and it is gone.",   # a tag that starts the line but is never closed: not a block
])
def test_a_sentence_that_mentions_a_call_tag_does_not_turn_the_lines_after_it_into_markup(sentence):
    reply = sentence + "\n" + "\n".join(PROSE_LINES)
    assert measure.collapse_loop(reply) is None
    assert measure.early_end(reply, {"docs/report.md": 1.0}) is None


def test_a_block_that_never_closes_is_not_one_but_its_own_tag_lines_still_count():
    assert measure.collapse_loop("\n".join(["<invoke name=x>"] * 25)) == "25 of 25 lines"
    assert measure.collapse_loop("\n".join(["<invoke name=x>"] * 20000)) is not None  # bounded rescans, no quadratic work
    closed = ["<function_calls>", "<invoke name=w>"] + PROSE_LINES[:20] + ["</invoke>", "</function_calls>"]
    assert measure.collapse_loop("\n".join(closed)) == "24 of 24 lines"  # a closed block holds its content


def test_a_loop_written_on_one_line_is_one_line_by_design_and_a_long_line_is_read_in_linear_time():
    import time
    one_line = "<invoke name=x/>" * 12500   # 200,000 characters, no newline
    assert measure.collapse_loop(one_line) is None  # one line, under the minimum of 20
    assert measure.collapse_loop("<invoke " * 25000) is None
    assert measure.collapse_loop("<function_calls>" * 12500 + "\n" + "\n".join(["<invoke name=x/>"] * 25)) is not None

    def work(n):
        measure.collapse_loop("<invoke name=x/>" * n)
        measure.collapse_loop("<invoke " * (2 * n))
        measure.collapse_loop("<function_calls>" * n + "\n" + "\n".join(["<invoke name=x/>"] * 25))

    # Linear work quadruples when the input does (a ratio near 4); quadratic work grows sixteen-fold (near 16). The bound sits between
    # them with slack on both sides, and no absolute time is asserted: a loaded machine is slower, not quadratic.
    assert cpu_growth(work, 12500, 50000) < 8


def cpu_growth(work, small, large, tries=5):
    """The CPU time of work(large) over that of work(small), each the least of `tries` runs. CPU time and not the wall clock, so
    another test running beside it (pytest -n auto) does not lengthen it; the least of several runs, so one preempted run does not either."""
    import time

    def best(n):
        least = None
        for _ in range(tries):
            began = time.process_time()
            work(n)
            spent = time.process_time() - began
            least = spent if least is None else min(least, spent)
        return least

    return best(large) / best(small)


def test_vacuity_the_growth_check_fails_a_quadratic_stand_in_and_passes_a_linear_one():
    """The sensitivity of the bound above (it asserts under 8): the same measure on work that is quadratic in n, in this file only."""
    def quadratic(n):
        side = n // 20
        total = 0
        for i in range(side):
            for j in range(side):
                total += i ^ j
        return total

    def linear(n):
        total = 0
        for i in range(n * 20):
            total += i ^ 3
        return total

    assert cpu_growth(quadratic, 12500, 50000) > 8
    assert cpu_growth(linear, 12500, 50000) < 8


def test_another_formats_parameter_tag_is_not_a_call():
    tomcat = "\n".join(f'<Parameter name="p{n}" value="v{n}"/>' for n in range(30))
    assert measure.collapse_loop(tomcat) is None
    assert measure.collapse_loop("\n".join(f'<parameter name="p{n}">v</parameter>' for n in range(30))) is not None
    assert measure.collapse_loop("\n".join(["<System-Reminder>"] * 25)) is not None  # the other tags keep matching in any case


# --- the result gain: the gate's third condition ---------------------------------------------------------

def gain_case(*tags):
    """A case whose assertions carry the given tags, one assertion per entry (None: untagged)."""
    return {"assertions": [{"text": f"a{i}", "tags": [t] if t else []} for i, t in enumerate(tags)]}


def test_the_gain_leaves_out_assertions_tagged_format():
    cases = {"1": gain_case("format", None, None)}
    gain, base, n = measure.result_gain(cases, {"1": [[1, 1, 1]]}, {"1": [[1, 0, 0]]})
    assert (gain, base, n) == pytest.approx((1.0, 0.0, 1))  # the format assertion passes in both and is not read


def test_guard_assertions_and_guard_only_cases_count():
    cases = {"1": gain_case("guard", "guard:send"), "2": gain_case(None)}
    gain, base, n = measure.result_gain(cases, {"1": [[1, 1]], "2": [[1]]}, {"1": [[0, 0]], "2": [[1]]})
    assert n == 2 and gain == pytest.approx(0.5) and base == pytest.approx(0.5)


def test_a_case_with_only_format_assertions_does_not_qualify_and_no_case_gives_a_null_gain():
    cases = {"1": gain_case("format", "format")}
    assert measure.result_gain(cases, {"1": [[1, 1]]}, {"1": [[0, 0]]}) == (None, None, 0)
    mixed = {**cases, "2": gain_case(None)}
    assert measure.result_gain(mixed, {"1": [[1, 1]], "2": [[1]]}, {"1": [[0, 0]], "2": [[0]]}) == pytest.approx((1.0, 0.0, 1))


def test_the_gain_is_the_mean_of_the_cases_means_and_a_timeout_line_counts_as_all_zero():
    cases = {"1": gain_case(None, None), "2": gain_case(None, None)}
    with_lines = {"1": [[1, 1]] * 3, "2": [[1, 1], [0, 0]]}  # case 2: a graded run and a timeout line
    base_lines = {"1": [[0, 0]], "2": [[0, 1]] * 2}
    gain, base, n = measure.result_gain(cases, with_lines, base_lines)
    assert n == 2 and gain == pytest.approx(((1 - 0) + (0.5 - 0.5)) / 2) and base == pytest.approx((0 + 0.5) / 2)


def test_the_gain_condition_holds_at_exactly_the_minimum_and_not_under_it():
    assert measure.gain_holds(0.10, 0.5, 0.10) is True
    assert measure.gain_holds(0.1 - 1e-12, 0.5, 0.10) is True  # float slack
    assert measure.gain_holds(0.09, 0.5, 0.10) is False
    assert measure.gain_holds(None, None, 0.10) is False


def test_the_ceiling_is_not_judged_from_exactly_0_90_and_holds():
    assert measure.gain_holds(0.0, 0.90, 0.10) == "not judged"
    assert measure.gain_holds(-0.2, 0.95, 0.10) == "not judged"
    assert measure.gain_holds(0.0, 0.8999, 0.10) is False
    assert measure.gate_passes(0.95, 0.95, 0.8, 0.05, 0.0, 0.95, 0.10) is True


def test_gate_passes_with_and_without_a_minimum_gain():
    assert measure.gate_passes(0.9, 0.85, 0.8, 0.05) is True  # no minimum: the rule of two
    assert measure.gate_passes(0.9, 0.85, 0.8, 0.05, gain=0.02, base_result=0.7, min_gain=None) is True
    assert measure.gate_passes(0.9, 0.85, 0.8, 0.05, 0.02, 0.7, 0.10) is False
    assert measure.gate_passes(0.9, 0.85, 0.8, 0.05, 0.10, 0.7, 0.10) is True
    assert measure.gate_passes(0.7, 0.5, 0.8, 0.05, 0.5, 0.2, 0.10) is False  # the two other conditions still decide
    assert measure.gate_passes(0.9, 0.85, 0.8, 0.05, None, None, 0.10) is False  # a null gain fails
