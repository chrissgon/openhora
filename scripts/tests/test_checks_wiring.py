"""Tests of the checks that keep other checks running: test-folder discovery, the paths the workflows
name, the folders the hook maps to tests, and the eval-cases preflight that scripts/validate.py runs.
Offline; every skill and file here is invented.

Run: uv run --with pytest pytest scripts/tests/test_checks_wiring.py
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


test_dirs = load("test_dirs")
validate = load("validate")


def test_test_folders_are_discovered_and_fixture_folders_are_not(tmp_path):
    for folder in ("scripts/tests", "evals/tests", "runtime/tests", "providers/demo/tests", "adapters/demo/tests",
                   "skills/core-demo/scripts/tests", "skills/core-demo/evals/files/app/tests", "providers/empty/tests",
                   "shared/scripts/tests", "shared/references/tests"):
        (tmp_path / folder).mkdir(parents=True)
        if "empty" not in folder:
            (tmp_path / folder / "test_x.py").write_text("def test_x():\n    assert True\n")
    assert test_dirs.test_dirs(str(tmp_path)) == ["scripts/tests", "evals/tests", "runtime/tests", "shared/scripts/tests",
                                                  "providers/demo/tests", "adapters/demo/tests",
                                                  "skills/core-demo/scripts/tests"]


def test_every_test_folder_of_this_repository_is_in_the_list_ci_runs():
    found = set(test_dirs.test_dirs())
    assert {"scripts/tests", "evals/tests", "runtime/tests", "shared/scripts/tests"} <= found
    workflow = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    assert "$(python3 scripts/test_dirs.py)" in workflow


DOCKER_JOBS = ("container", "converter", "renderer", "go")  # the live jobs of live-jobs.yml (the HyperFrames job was retired in PF-b)
WORKFLOWS = sorted((REPO / ".github" / "workflows").glob("*.y*ml"))
NIGHTLY = REPO / ".github" / "workflows" / "nightly.yml"
LIVE = REPO / ".github" / "workflows" / "live-jobs.yml"
NIGHTLY_WHOLE = "The whole suite with the full fuzz, a failure run again"
NIGHTLY_PY39 = "The python39 list in full, a failure run again"
PY39_LIST = "scripts/python39_tests.txt"
PY39_CHOOSE = "Choose the python39 tests this pull request can reach"
PY39_WHOLE = "The whole python39 list"
PY39_STEP = "The scripts the scheduler starts, on Python 3.9"
NIGHTLY_IF = "github.event_name != 'pull_request' || github.event.label.name == 'nightly'"


def step_text(block, name):
    """The text of the step of a job block with that name, up to the next step."""
    return block.split("      - name: " + name + "\n", 1)[1].split("\n      - ", 1)[0]


def named_paths(text, root=REPO):
    """Every path of the repository a workflow names: a word that starts with a top-level folder of
    `root` and a slash, outside comments and outside `uses:` lines (an action is `owner/name@commit`)."""
    tops = sorted(p.name for p in Path(root).iterdir() if p.is_dir() and p.name != ".git")
    pattern = re.compile(r"(?<![\w./-])((?:%s)/[\w./-]+)" % "|".join(re.escape(t) for t in tops))
    found = []
    for line in text.splitlines():
        line = re.sub(r"(^|\s)#.*$", "", line)
        if re.match(r"\s*(-\s*)?uses:", line):
            continue
        found += [m.rstrip(".") for m in pattern.findall(line)]
    return found


def test_named_paths_reads_run_lines_and_skips_comments_and_actions(tmp_path):
    for folder in ("scripts/tests", "providers/demo"):
        (tmp_path / folder).mkdir(parents=True)
    text = ("# scripts/gone.py is only mentioned in a comment\n"
            "jobs:\n  a:\n    steps:\n"
            "      - uses: scripts/not-a-path@0123 # v1\n"
            "      - run: python3 scripts/validate.py --strict # scripts/also-a-comment.py\n"
            "      - run: >-\n          pytest -q scripts/tests/test_a.py\n          providers/demo/tests elsewhere/x.py\n"
            "      - run: uv run providers/demo/tool.py > out.json\n")
    assert named_paths(text, tmp_path) == ["scripts/validate.py", "scripts/tests/test_a.py",
                                           "providers/demo/tests", "providers/demo/tool.py"]


# The lock file of the published eval image exists once an image has been published (scripts/image_lock.py writes it);
# the workflow that verifies it names it in its trigger either way.
MAY_BE_ABSENT = {"evals/image-lock.json"}


def test_every_path_a_workflow_names_exists():
    """The Python 3.9 job once listed five test files that had moved, and stayed red on main."""
    assert WORKFLOWS
    total = 0
    for workflow in WORKFLOWS:
        paths = named_paths(workflow.read_text())
        total += len(paths)
        missing = [p for p in paths if not (REPO / p).exists() and p not in MAY_BE_ABSENT]
        assert not missing, f"{workflow.name} names paths that do not exist: {missing}"
    assert total >= 10  # the extractor found the paths; an empty list would pass for the wrong reason


def caller_target(block):
    """The workflow a job block calls (`uses: ./.github/workflows/<file>`), or None: GitHub refuses `timeout-minutes` on such a job, so its called jobs carry the timeouts."""
    match = re.search(r"^    uses: \./\.github/workflows/([\w.-]+\.ya?ml)\s*$", block, re.M)
    return match.group(1) if match else None


def timeout_problems(text, workflows_dir=None):
    """The jobs of a workflow text without a timeout, as a list; a caller job is exempt and its target must exist."""
    workflows_dir = Path(workflows_dir) if workflows_dir else REPO / ".github" / "workflows"
    found = []
    jobs = text[re.search(r"^jobs:\s*$", text, re.M).end():]
    names = re.findall(r"^  ([\w-]+):\s*$", jobs, re.M)
    blocks = re.split(r"^  [\w-]+:\s*$", jobs, flags=re.M)[1:]
    assert names and len(names) == len(blocks)
    for name, block in zip(names, blocks):
        target = caller_target(block)
        if target is not None:
            if not (workflows_dir / target).exists():
                found.append("job %s calls %s, which does not exist" % (name, target))
            continue
        if not re.search(r"^    timeout-minutes: [1-9]\d*\s*$", block, re.M):
            found.append("job " + name)
    return found


def test_every_job_of_every_workflow_has_a_timeout():
    """Without `timeout-minutes` a stuck job runs for the host's default of six hours. A caller job (`uses:` a reusable workflow) cannot have one:
    the jobs of the file it calls do, and that file is one of WORKFLOWS, checked here like the others."""
    for workflow in WORKFLOWS:
        assert timeout_problems(workflow.read_text()) == [], workflow.name


def test_vacuity_a_job_without_a_timeout_or_a_caller_of_a_missing_file_is_caught():
    caller = "jobs:\n  live:\n    name: live\n    uses: ./.github/workflows/live-jobs.yml\n"
    assert timeout_problems(caller) == []  # a caller is exempt
    assert timeout_problems(caller.replace("live-jobs.yml", "gone.yml")), "a caller of a missing file"
    assert timeout_problems("jobs:\n  a:\n    runs-on: ubuntu-24.04\n"), "a job without a timeout"
    assert timeout_problems("jobs:\n  a:\n    runs-on: ubuntu-24.04\n    timeout-minutes: 5\n") == []


HOOK_CASES = [
    (".githooks/pre-commit", "scripts/tests"), (".github/workflows/checks.yml", "scripts/tests"),
    ("packs/default.txt", "scripts/tests"), ("templates/agent.md", "scripts/tests"),
    ("agents/reviewer.md", "scripts/tests"), ("scripts/validate.py", "scripts/tests"),
    ("providers/resolve.py", "scripts/tests"), ("providers/store/sqlite.py", "providers/store/tests"),
    ("evals/eval_run.py", "evals/tests"), ("adapters/claude-code/run_text.py", "adapters/claude-code/tests"),
    ("runtime/lab.py", "runtime/tests"), ("runtime/tests/test_lab_facade.py", "runtime/tests"),
    ("flows/market-positioning.json", "runtime/tests"), ("interface/index.html", "runtime/tests"),
    ("interface/js/app.js", "runtime/tests"),
    ("skills/demo/evals/runtime-manifest.json", "runtime/tests"),
    ("skills/mkt-publish/scripts/payload.py", "skills/mkt-publish/scripts/tests"),
    ("shared/scripts/rank.py", "shared/scripts/tests"), ("shared/scripts/copies.json", "shared/scripts/tests"),
    ("shared/scripts/tests/test_shared_rank.py", "shared/scripts/tests"),
    ("evals/execution.py", "runtime/tests"),  # the runtime's lab facade loads the execution kit
    ("skills/core-demo/SKILL.md", None), ("docs/backlog.md", None), ("README.md", None),
]


def test_the_hook_asks_the_selector_for_the_tests_and_keeps_no_folder_map_of_its_own():
    hook = (REPO / ".githooks" / "pre-commit").read_text()
    assert "scripts/select_tests.py --files-from -" in hook and "scripts/test_slots.py" in hook
    assert "dirs+=(" not in hook and 'shared/*) d="shared/scripts/tests"' not in hook  # the folder map is gone
    assert "--no-verify" not in "\n".join(line for line in hook.splitlines() if not line.lstrip().startswith("#"))


def test_the_selection_keeps_the_coverage_the_folder_map_of_the_hook_had():
    """Each path of the old map still reaches its test folder: the folder whole, or a test file inside it. Nothing else may be asserted
    from the selector here (its own tests are in test_select_tests.py); this is only the check that a mapping was not lost."""
    select_tests = load("select_tests")
    repo = select_tests.Repo(str(REPO))
    for path, folder in HOOK_CASES:
        chosen = select_tests.select(repo, [path]).result()
        beyond_guards = [t for t in chosen if t not in select_tests.GUARDS]
        if folder is None:
            assert beyond_guards == [], path
        else:
            assert any(t == folder or t.startswith(folder + "/") for t in beyond_guards), (path, beyond_guards[:5])


# The `if:` expressions of the jobs, read from the text of checks.yml and evaluated for the events that matter. GitHub's expression
# language is small; the subset used here (&&, ||, !, ==, !=, contains of the label list, the five fields below) is translated to Python.
def job_condition(name, text=None):
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text() if text is None else text
    jobs = text[re.search(r"^jobs:\s*$", text, re.M).end():]
    block = dict(zip(re.findall(r"^  ([\w-]+):\s*$", jobs, re.M), re.split(r"^  [\w-]+:\s*$", jobs, flags=re.M)[1:]))[name]
    lines = [line for line in block.splitlines() if not line.lstrip().startswith("#")]
    for i, line in enumerate(lines):
        match = re.match(r"^    if:\s*(.*)$", line)
        if match:
            parts = [match.group(1)]
            if parts[0] in (">-", ">", "|"):
                parts = []
            for follow in lines[i + 1:]:
                if re.match(r"^ {6,}\S", follow):
                    parts.append(follow.strip())
                else:
                    break
            return " ".join(parts)
    return None


def step_condition(job, step_name, text=None):
    """The `if:` of the step of that job with that name (None when it has none)."""
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text() if text is None else text
    lines = job_block(text, job).splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip().replace('"', "") == "- name: " + step_name)
    parts, found = [], False
    for line in lines[start + 1:]:
        if re.match(r"^      - ", line):
            break
        match = re.match(r"^        if:\s*(.*)$", line)
        if match:
            found = True
            if match.group(1) not in (">-", ">", "|"):
                parts.append(match.group(1))
        elif found and re.match(r"^ {10,}\S", line):
            parts.append(line.strip())
        elif found:
            break
    return " ".join(parts) if found else None


def evaluate(expression, event_name, action=None, base_ref="", labels=(), label=None, draft=None, head_ref=""):
    if expression is None:
        return True  # a job without a condition runs
    expression = expression.replace("always()", "True")  # the condition of the aggregator: it runs, whatever its needs ended in
    py = re.sub(r"contains\(github\.event\.pull_request\.labels\.\*\.name,\s*'([^']+)'\)", lambda m: "(%r in labels)" % m.group(1), expression)
    py = re.sub(r"startsWith\(github\.head_ref,\s*'([^']+)'\)", lambda m: "(%r in prefixes)" % m.group(1), py)      # HOT-1: the prefixes of the head branch's name, so that `in` does the test
    py = py.replace("github.event_name", "event_name").replace("github.event.action", "action").replace("github.base_ref", "base_ref")
    py = py.replace("github.event.label.name", "label").replace("github.event.pull_request.draft", "draft")
    py = py.replace("&&", " and ").replace("||", " or ")
    py = re.sub(r"!(?!=)", " not ", py)
    names = {"event_name": event_name, "action": action, "base_ref": base_ref, "labels": list(labels), "label": label, "draft": draft,
             "prefixes": [head_ref[:n] for n in range(len(head_ref) + 1)]}
    return bool(walk(ast.parse(py.strip(), mode="eval").body, names))


def walk(node, names):
    """The subset of Python the translated expression uses, interpreted node by node (no eval)."""
    if isinstance(node, ast.BoolOp):
        values = (walk(v, names) for v in node.values)
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not walk(node.operand, names)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left, right, op = walk(node.left, names), walk(node.comparators[0], names), node.ops[0]
        return {ast.Eq: lambda: left == right, ast.NotEq: lambda: left != right, ast.In: lambda: left in right}[type(op)]()
    if isinstance(node, ast.Name):
        return names[node.id]
    if isinstance(node, ast.Constant):
        return node.value
    raise AssertionError("an expression of the workflow uses something this reader does not know: %s" % ast.dump(node))


EVENTS = {
    "a push to main": dict(event_name="push"),
    "a push to main whose base is unknown": dict(event_name="push"),  # the same event: the scripts read the base, the conditions do not
    "a pull request into main": dict(event_name="pull_request", action="synchronize", base_ref="main"),
    "a manual run": dict(event_name="workflow_dispatch"),
    "a pull request labelled full-suite, a new commit": dict(event_name="pull_request", action="synchronize", base_ref="feature/x", labels=["full-suite"]),
    "the label full-suite just added": dict(event_name="pull_request", action="labeled", base_ref="feature/x", labels=["full-suite"], label="full-suite"),
    "a pull request into an integration branch": dict(event_name="pull_request", action="synchronize", base_ref="feature/x"),
    "another label just added": dict(event_name="pull_request", action="labeled", base_ref="feature/x", labels=["docs"], label="docs"),
    "another label added to a pull request into main": dict(event_name="pull_request", action="labeled", base_ref="main", labels=["docs"], label="docs"),
    "a draft pull request into an integration branch": dict(event_name="pull_request", action="synchronize", base_ref="feature/x", draft=True),
    "a draft pull request into main": dict(event_name="pull_request", action="synchronize", base_ref="main", draft=True),
    "a draft marked ready": dict(event_name="pull_request", action="ready_for_review", base_ref="feature/x", draft=False),
}


# The required status checks of the `main` ruleset (`gh api repos/chrissgon/openhora/rules/branches/main`, required_status_checks). This is
# the one place of the tests to change, with the aggregator's `name:` line in .github/workflows/checks.yml, if the maintainer renames the
# required check (and the ruleset itself, which is the maintainer's action).
REQUIRED_CHECKS = ("validate", "tests")
WHOLE = "Scanner and provider tests, the whole suite"  # the step of each shard that runs its part of the suite
GATE = "Every shard passed"  # the step of the aggregator that fails unless every shard did
SHARDS = "tests-shard"
DRAFT_STEP = "Draft: no test has run"  # the step of the aggregator that fails on a draft pull request
SELECTED = "Selected scanner, provider, runtime and script tests"
CHOOSE = "Choose the tests this pull request can reach"


def modes(job_if, whole_if, selected_if):
    """For each event: None (the job does not run), "whole" or "selected" (the step that runs the tests)."""
    out = {}
    for name, event in EVENTS.items():
        if not evaluate(job_if, **event):
            out[name] = None
            continue
        whole, selected = evaluate(whole_if, **event), evaluate(selected_if, **event)
        assert whole != selected, (name, "exactly one of the two test steps runs")
        out[name] = "whole" if whole else "selected"
    return out


WANTED_MODES = {  # CI-1: the selection on every pull request and every push; the whole suite only on a manual run and with the label full-suite
    "a push to main": "selected", "a push to main whose base is unknown": "selected", "a pull request into main": "selected", "a manual run": "whole",
    "a pull request labelled full-suite, a new commit": "whole", "the label full-suite just added": "whole",
    "a pull request into an integration branch": "selected", "another label just added": "selected", "another label added to a pull request into main": "selected",
    "a draft pull request into an integration branch": None, "a draft pull request into main": None, "a draft marked ready": "selected",
}


def squash(text):
    return " ".join(text.split())


def step_text(block, name):
    """The text of the step of that block with that name: up to the next step, or the end of the job (a comment that sits above the
    next job belongs to this block and is not part of the step)."""
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip().replace('"', "") == "- name: " + name)
    out = [lines[start]]
    for line in lines[start + 1:]:
        if re.match(r"^      - ", line) or (line.strip() and not line.startswith("        ")):
            break
        out.append(line)
    return "\n".join(out)


def test_the_shards_run_the_selection_or_the_whole_list_and_the_tests_job_gates_them():
    """The required check of the main ruleset is `tests`: it runs no test, on a pull request into main it must run, and it must fail unless every
    shard succeeded. The shards run on every event, in the mode the event asks for: the whole list (every test folder) on a manual run and with the
    label full-suite, the selection otherwise (CI-1)."""
    got = modes(job_condition(SHARDS), step_condition(SHARDS, WHOLE), step_condition(SHARDS, SELECTED))
    assert got == WANTED_MODES
    assert step_condition(SHARDS, CHOOSE) == step_condition(SHARDS, SELECTED)  # the selector runs exactly when its targets are used
    assert squash(step_condition("tests", GATE) or "") == squash(job_condition(SHARDS) or "")  # the shards run exactly when the gate needs them
    # exactly one of the two steps of the aggregator runs on every event, and the draft one is the logical negation of the gate's
    for name, event in EVENTS.items():
        assert evaluate(step_condition("tests", DRAFT_STEP), **event) is (not evaluate(step_condition("tests", GATE), **event)), name
    assert [e for e, event in EVENTS.items() if evaluate(step_condition("tests", DRAFT_STEP), **event)] == [
        "a draft pull request into an integration branch", "a draft pull request into main"]
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    block = job_block(text, "tests")
    draft = step_text(block, DRAFT_STEP)
    assert "exit 1" in draft and "a draft pull request runs no tests; mark it ready for review to run them" in draft
    gate = step_text(block, GATE)
    assert "SHARDS: ${{ needs.tests-shard.result }}" in gate and 'test "$SHARDS" = "success"' in gate
    assert re.search(r"^    needs: (tests-shard|\[.*\btests-shard\b.*\])\s*$", block, re.M) and re.search(r"^    if: always\(\)\s*$", block, re.M)
    assert "pytest" not in block and "checkout" not in block and "setup-uv" not in block  # the aggregator runs no test, so it has nothing to check out
    shard_block = job_block(text, SHARDS)
    shard_step = step_text(shard_block, WHOLE)
    assert "$(python3 scripts/test_dirs.py)" in shard_step and 'WB_FULL_FUZZ: "1"' in shard_step and "select_tests" not in shard_step
    count = re.search(r'python scripts/shard_tests\.py --shard "\$SHARD/(\d+)"', shard_step)
    assert count, "each shard starts the launcher with its K of an integer N"
    assert matrix_of(shard_block) == list(range(1, int(count.group(1)) + 1)) and re.search(r"^      fail-fast: false\s*$", shard_block, re.M)
    selected_step = step_text(shard_block, SELECTED)
    assert "selected-tests.txt" in selected_step and "WB_FULL_FUZZ" not in selected_step
    assert re.search(r'python scripts/shard_tests\.py --shard "\$SHARD/%s"' % count.group(1), selected_step)  # the selection is sharded the same way
    assert not re.search(r"^  full-suite:\s*$", text, re.M)  # no second job to be the only gate


# The steps that run the failures again, with the detail `--assert=plain` leaves out of a first report. Per job: the name of each step and the
# `id` of the run step it answers. They exist so that a failure is readable; they must never be able to make a red job green.
FAILURE_STEPS = {
    SHARDS: [("The failures again, with assertion detail (the whole suite)", "whole"),
             ("The failures again, with assertion detail (the selection)", "selected")],
    "python39": [("The failures again, with assertion detail (Python 3.9)", "py39")],
}


def failure_step_problems(text):
    """What is wrong with the failure re-runs of a text of checks.yml, as a list. Each one: exists after the run step it answers; runs under
    `failure()` AND the outcome of that run step (never `always()`, never an `||`); is `continue-on-error: true`, so that its own result
    never reaches the job; reruns only the cache's failures (`--lf --lfnf=none`) without the launcher, the workers or the plain mode. And in
    the job nothing else is `continue-on-error` (a run step that is would turn the job green when its tests fail) and a run step has its id."""
    found = []
    for job, steps in FAILURE_STEPS.items():
        block = job_block(text, job)
        plain = "\n".join(line for line in block.splitlines() if not line.lstrip().startswith("#"))
        if plain.count("continue-on-error") != len(steps) or plain.count("continue-on-error: true") != len(steps):
            found.append(job + ": a step other than the failure re-runs is continue-on-error, or one is not `true`")
        for name, run_id in steps:
            try:
                step = step_text(plain, name)
            except StopIteration:
                found.append(job + ": no step " + name)
                continue
            condition = squash(step_condition(job, name, text) or "")
            if not re.fullmatch(r"failure\(\) && steps\.%s\.outcome == 'failure'" % run_id, condition):
                found.append("%s: %s: the condition is %r" % (job, name, condition))
            if not re.search(r"^        continue-on-error: true\s*$", step, re.M):
                found.append("%s: %s: it is not continue-on-error: true" % (job, name))
            if not all(word in step for word in ("--lf ", "--lfnf=none")) or any(word in step for word in ("shard_tests.py", "-n auto", "--assert=plain", "--dist")):
                found.append("%s: %s: it does not rerun only the cache's failures in the default mode" % (job, name))
            run = next((l for l in plain.splitlines() if l.strip() == "id: " + run_id), None)
            if run is None or plain.index(run) > plain.index(step):
                found.append("%s: %s: the run step `%s` is missing or comes after it" % (job, name, run_id))
    return found


def job_ends(steps):
    """GitHub's rule for a job, on a list of (outcome, continue_on_error): the job ends red when a step failed that is not continue-on-error."""
    return "failure" if any(outcome == "failure" and not keeps_going for outcome, keeps_going in steps) else "success"


def test_the_failure_reruns_can_never_turn_a_red_job_green():
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    assert failure_step_problems(text) == []
    # the rule they rest on, for the three jobs: the run step failed (its tests did), the re-run fails or passes either way, the job is red
    for rerun_outcome in ("failure", "success", "skipped"):
        assert job_ends([("failure", False), (rerun_outcome, True)]) == "failure"
    assert job_ends([("success", False), ("skipped", True)]) == "success"  # and a green run is untouched
    # `tests` reads the shards' own result, which the re-runs do not change
    assert 'test "$SHARDS" = "success"' in step_text(job_block(text, "tests"), GATE)


def test_vacuity_a_failure_rerun_that_could_mask_a_failure_is_caught():
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    first, second = FAILURE_STEPS[SHARDS][0][0], FAILURE_STEPS["python39"][0][0]
    plants = {
        "always instead of failure": text.replace("if: failure() && steps.whole.outcome == 'failure'", "if: always()", 1),
        "an or in the condition": text.replace("if: failure() && steps.selected.outcome == 'failure'", "if: failure() || steps.selected.outcome == 'failure'", 1),
        "no continue-on-error": text.replace("        continue-on-error: true\n        timeout-minutes: 10\n        env:\n          WB_FULL_FUZZ", "        timeout-minutes: 10\n        env:\n          WB_FULL_FUZZ", 1),
        "continue-on-error false": text.replace("continue-on-error: true", "continue-on-error: false", 1),
        "a run step that goes on": text.replace("        id: py39\n", "        id: py39\n        continue-on-error: true\n", 1),
        "the re-run is sharded": text.replace("pytest -q --lf --lfnf=none -o faulthandler_timeout=120\n          $(cat \"$RUNNER_TEMP/py39.txt\")",
                                              "python scripts/shard_tests.py --shard 1/3 -- -q --lf --lfnf=none\n          $(cat \"$RUNNER_TEMP/py39.txt\")", 1),
        "it never stops at none": text.replace("--lf --lfnf=none", "--lf", 1),
        "it answers the wrong step": text.replace("steps.py39.outcome", "steps.whole.outcome", 1),
        "the step is gone": text.replace(second, "Another step", 1),
    }
    assert first and second
    for name, planted in plants.items():
        assert planted != text, name
        assert failure_step_problems(planted), name


def matrix_of(shard_block):
    match = re.search(r"^        shard: \[(.*)\]\s*$", shard_block, re.M)
    return [int(x) for x in match.group(1).split(",")] if match else None


def test_the_required_jobs_are_never_skipped_and_a_pull_request_into_main_runs_the_selection():
    """`validate` and `tests` are the required checks of the main ruleset. A job skipped by its `if:` counts as passing on the same commit,
    so a label added to a pull request must not be able to skip either (`tests` has only `if: always()`, the condition that never skips);
    on a pull request into main every event runs the selection (CI-1), and only a manual run or the label full-suite runs the whole suite."""
    assert job_condition("tests") in (None, "always()") and job_condition("validate") is None
    selected, whole = step_condition(SHARDS, SELECTED), step_condition(SHARDS, WHOLE)
    for action in ("opened", "synchronize", "reopened", "labeled", "ready_for_review"):
        event = dict(event_name="pull_request", action=action, base_ref="main", labels=["docs"], label="docs" if action == "labeled" else None, draft=False)
        assert evaluate(step_condition("tests", GATE), **event) is True, action
        assert evaluate(selected, **event) is True and evaluate(whole, **event) is False, action
        assert evaluate(job_condition(SHARDS), **event) is True, action  # and the shards run, so the gate has something to wait for
    assert evaluate(selected, **EVENTS["a push to main"]) is True and evaluate(whole, **EVENTS["a push to main"]) is False
    for name in ("a manual run", "a pull request labelled full-suite, a new commit", "the label full-suite just added"):
        assert evaluate(whole, **EVENTS[name]) is True and evaluate(selected, **EVENTS[name]) is False, name
    # no other job takes the name of a required check: a shard is named `tests shard <k> of 6`, which is never `tests`
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    jobs = text[re.search(r"^jobs:\s*$", text, re.M).end():]
    for name, block in zip(re.findall(r"^  ([\w-]+):\s*$", jobs, re.M), re.split(r"^  [\w-]+:\s*$", jobs, flags=re.M)[1:]):
        if name in REQUIRED_CHECKS:
            continue  # the required jobs: each holds its own name (the first assertion of the next test of this file)
        match = re.search(r"^    name:\s*(.*?)\s*$", block, re.M)
        assert match is None or match.group(1) not in REQUIRED_CHECKS, name
    assert re.search(r"^    name: tests shard \$\{\{ matrix\.shard \}\} of 6\s*$", job_block(text, SHARDS), re.M)
    for required in REQUIRED_CHECKS:
        assert re.search(r"^    name: %s\s*$" % re.escape(required), job_block(text, required), re.M), required


def test_planted_workflows_with_the_old_rule_or_a_skipped_gate_are_caught_by_the_oracle():
    whole, selected = step_condition(SHARDS, WHOLE), step_condition(SHARDS, SELECTED)
    assert modes(job_condition(SHARDS), whole, selected) == WANTED_MODES
    # the design of the previous head: the job is skipped on a label other than full-suite (a skipped required check passes)
    skips_on_a_label = "github.event.action != 'labeled' || github.event.label.name == 'full-suite'"
    assert modes(skips_on_a_label, whole, selected) != WANTED_MODES
    # the first design of this package: the job is skipped for a pull request into main
    skipped_into_main = "github.event.action != 'labeled' && github.base_ref != 'main'"
    assert modes(skipped_into_main, whole, selected) != WANTED_MODES
    # the rule before CI-1: the whole suite on a push and on a pull request into main (and its negation for the selection)
    old_whole = "github.event_name != 'pull_request' || github.base_ref == 'main' || contains(github.event.pull_request.labels.*.name, 'full-suite')"
    assert modes(None, old_whole, "!(" + old_whole + ")") != WANTED_MODES
    # a whole condition that forgets the label, one that forgets the manual run, one that also runs the whole suite on a push
    no_label = "github.event_name == 'workflow_dispatch'"
    assert modes(None, no_label, "!(" + no_label + ")") != WANTED_MODES
    no_manual = "contains(github.event.pull_request.labels.*.name, 'full-suite')"
    assert modes(None, no_manual, "!(" + no_manual + ")") != WANTED_MODES
    on_a_push = "github.event_name == 'push' || github.event_name == 'workflow_dispatch' || contains(github.event.pull_request.labels.*.name, 'full-suite')"
    assert modes(None, on_a_push, "!(" + on_a_push + ")") != WANTED_MODES
    # a whole-suite step that forgets the label next to a correct selected step: on the label event neither runs, which the helper refuses
    with pytest.raises(AssertionError):
        modes(None, no_label, selected)
    # a selected step that forgets the label: the label event would run both
    with pytest.raises(AssertionError):
        modes(None, whole, "github.event_name != 'workflow_dispatch'")
    # shards that also run on a draft: the draft step of the aggregator fails, and these would have run the selection for nothing
    runs_on_a_draft = modes(None, whole, selected)
    assert runs_on_a_draft != WANTED_MODES and runs_on_a_draft["a draft pull request into main"] == "selected"


def draft_step_fails_closed(text):
    """True only when the aggregator has a draft step that fails (an `exit 1` that nothing follows) and runs exactly when the gate step does not."""
    block = job_block(text, "tests")
    try:
        script = step_text(block, DRAFT_STEP)
        draft_if, gate_if = step_condition("tests", DRAFT_STEP, text), step_condition("tests", GATE, text)
    except StopIteration:
        return False
    if draft_if is None or gate_if is None or not re.search(r"^\s+exit 1\s*$", script, re.M):
        return False
    return all(evaluate(draft_if, **event) is (not evaluate(gate_if, **event)) for event in EVENTS.values())


def gate_holds(text):
    """True only when the aggregator is a gate that fails closed: it always runs, needs the shards, compares their result with success,
    the shards run exactly when it needs them, and the matrix covers 1..N for the N the launcher is told."""
    block, shard_block = job_block(text, "tests"), job_block(text, SHARDS)
    if not (re.search(r"^    if: always\(\)\s*$", block, re.M) and re.search(r"^    needs: (tests-shard|\[.*\btests-shard\b.*\])\s*$", block, re.M)):
        return False
    gate = step_text(block, GATE)
    if not ("SHARDS: ${{ needs.tests-shard.result }}" in gate and 'test "$SHARDS" = "success"' in gate):
        return False
    if not draft_step_fails_closed(text):
        return False
    if squash(step_condition("tests", GATE, text) or "") != squash(job_condition(SHARDS, text) or ""):
        return False
    counts = re.findall(r'python scripts/shard_tests\.py --shard "\$SHARD/(\d+)"', shard_block)
    return len(counts) >= 2 and len(set(counts)) == 1 and matrix_of(shard_block) == list(range(1, int(counts[0]) + 1))  # every launcher of the job names the matrix's N


def test_planted_gates_that_let_a_failed_or_missing_shard_pass_are_caught_by_the_oracle():
    real = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    assert gate_holds(real)
    shard_if = "    if: github.event_name != 'pull_request' || !github.event.pull_request.draft\n"
    gate_if = "        if: github.event_name != 'pull_request' || !github.event.pull_request.draft\n"
    plants = {
        "the aggregator is skipped when a shard fails": real.replace("    needs: tests-shard\n    if: always()\n", "    needs: tests-shard\n", 1),
        "a shard is left out of the matrix": real.replace("[1, 2, 3, 4, 5, 6]", "[1, 2, 3, 4, 5]", 1),
        "the selected launcher still says 3": (lambda i: real[:i] + real[i:].replace('--shard "$SHARD/6"', '--shard "$SHARD/3"', 1))(real.index("- name: " + SELECTED)),
        "the gate does not compare the result": real.replace('test "$SHARDS" = "success"', "true", 1),
        "the gate step is skipped on some event, which counts as a pass": real.replace(gate_if, "        if: github.event_name != 'pull_request'\n", 1),
        "the shards run on fewer events than the gate waits for": real.replace(shard_if, "    if: github.event_name != 'pull_request'\n", 1),
        "the gate condition also runs on a draft, so a skipped shard counts as passing": real.replace(gate_if, "", 1),
        "the shards are skipped on a draft but the gate runs there": real.replace(gate_if, "        if: github.event_name != 'pull_request' || github.base_ref == 'main'\n", 1),
        "the draft step does not fail": real.replace("          exit 1\n", "          true\n", 1),
        "the draft step is skipped on a draft": real.replace(
            "        if: github.event_name == 'pull_request' && github.event.pull_request.draft\n", "        if: github.event_name == 'push'\n", 1),
    }
    for name, planted in plants.items():
        assert planted != real, name
        assert not gate_holds(planted), name


def test_an_unrelated_label_skips_the_optional_jobs_runs_the_shards_the_gate_needs_and_the_label_of_the_whole_suite_starts_them():
    other = EVENTS["another label just added"]
    full = EVENTS["the label full-suite just added"]
    for name in ("python39", "changes"):
        assert evaluate(job_condition(name), **other) is False, name
        assert evaluate(job_condition(name), **full) is True, name
    # the gate `tests` runs on every label event, so the shards it waits for run too (a skipped shard would make the gate fail): in the mode the base asks for
    assert evaluate(job_condition(SHARDS), **other) is True and evaluate(job_condition(SHARDS), **full) is True
    assert evaluate(step_condition(SHARDS, SELECTED), **other) is True and evaluate(step_condition(SHARDS, WHOLE), **other) is False
    assert evaluate(step_condition(SHARDS, WHOLE), **full) is True and evaluate(step_condition(SHARDS, SELECTED), **full) is False


def live_inputs(text):
    """The inputs of `on: workflow_call` of the live jobs file: {name: (type, required)}."""
    block = text.split("  workflow_call:\n    inputs:\n", 1)[1].split("\npermissions:", 1)[0]
    out = {}
    for name, body in re.findall(r"^      (\w+):\n((?:        .*\n)+)", block, re.M):
        out[name] = (re.search(r"type: (\w+)", body).group(1), re.search(r"required: (\w+)", body).group(1))
    return out


def live_call_problems(checks, live):
    """What is wrong with the way checks.yml calls the live jobs file and with the file's own conditions, as a list."""
    found = []
    caller = job_block(checks, "live")
    if not re.search(r"^    needs: changes\s*$", caller, re.M):
        found.append("the caller does not wait for `changes`")
    if not re.search(r"^    uses: \./\.github/workflows/live-jobs\.yml\s*$", caller, re.M):
        found.append("the caller does not call live-jobs.yml")
    for name in DOCKER_JOBS:
        if "      %s: ${{ needs.changes.outputs.%s == 'true' }}\n" % (name, name) not in caller:
            found.append("the caller does not pass %s as the output of changes" % name)
    if '      ref: ""\n' not in caller:
        found.append("the caller does not pass an empty ref")
    jobs = re.findall(r"^  ([\w-]+):\s*$", checks[re.search(r"^jobs:\s*$", checks, re.M).end():], re.M)
    found += ["checks.yml still has the job " + name for name in DOCKER_JOBS if name in jobs]
    inputs = live_inputs(live)
    if inputs != {**{name: ("boolean", "true") for name in DOCKER_JOBS}, "ref": ("string", "false")}:
        found.append("the inputs of the live jobs file are %r" % inputs)
    for name in DOCKER_JOBS:
        if job_condition(name, live) != "inputs.%s" % name:
            found.append("the job %s does not run exactly when its input is true: %r" % (name, job_condition(name, live)))
    return found


def test_the_live_jobs_are_called_with_what_changes_found_and_each_waits_for_its_input():
    checks = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    live = LIVE.read_text()
    assert live_call_problems(checks, live) == []
    changes = job_block(checks, "changes")
    assert 'everything=true' in changes and '"$FULL_LABEL" = "true"' in changes and '"$ACTION" = "labeled"' in changes and '"$EVENT" = "workflow_dispatch"' in changes
    assert '"$BASE_REF" = "main"' not in changes  # a pull request into main is read by path like any pull request (CI-1)


def test_vacuity_a_caller_or_a_live_file_that_breaks_the_wiring_is_caught():
    checks = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    live = LIVE.read_text()
    for old, new in (("    needs: changes\n    uses:", "    uses:"), ("go: ${{ needs.changes.outputs.go == 'true' }}", "go: true"), ('      ref: ""\n', "")):
        planted = checks.replace(old, new, 1)
        assert planted != checks, old
        assert live_call_problems(planted, live), old
    assert live_call_problems(checks + "\n  go:\n    name: go\n", live)  # a job of the live set back in checks.yml
    for old, new in (("    if: inputs.go\n", "    if: inputs.go || inputs.renderer\n"), ("      go:\n        type: boolean\n        required: true\n", "      go:\n        type: boolean\n        required: false\n")):
        planted = live.replace(old, new, 1)
        assert planted != live, old
        assert live_call_problems(checks, planted), old


def test_each_image_is_built_through_the_bounded_retry_before_the_tests_that_would_build_it():
    """The snapshot archive fails a build now and then (a 504 on 2026-11-05): each docker job builds its images first through
    scripts/ci_retry.py, with the same command the tests' fixtures would run, so that the fixtures find them built. A retry with no
    bound, or one with no timeout per attempt, would hold the job up to its own timeout."""
    text = (LIVE).read_text()
    for name, builds, tests in (("container", ["python3 evals/executor.py ensure"], "WB_EVAL_DOCKER_TESTS=1"),
                                ("converter", ["python3 providers/converter/container.py build --confirmed",
                                               "python3 providers/exporter/container.py build --confirmed"], "WB_CONVERTER_DOCKER_TESTS=1"),
                                ("renderer", ["python3 providers/transcriber/whispercpp.py build --confirmed",
                                              "python3 providers/renderer/ffmpeg.py build --confirmed --platform linux64"], "WB_RENDERER_DOCKER_TESTS=1")):
        block = job_block(text, name)
        for build in builds:
            found = re.findall(r"^        run: python3 scripts/ci_retry\.py --attempts [2-5] --delay \d+ --attempt-timeout \d+ -- (.+)$", block, re.M)
            assert build in found, (name, build, found)
            assert block.index(build) < block.index(tests), (name, build)


def test_the_renderer_job_names_one_state_folder_for_its_builds_and_its_live_tests():
    """The root conftest moves XDG_STATE_HOME before the live tests read it, so a step before the builds writes OPENHORA_STATE_DIR to
    $GITHUB_ENV. The runner context is not allowed in a job's env (GitHub rejects the whole file), so none appears before `steps:`."""
    text = (LIVE).read_text()
    block = job_block(text, "renderer")
    assert "runner." not in block.split("    steps:")[0]
    setter = block.index('echo "OPENHORA_STATE_DIR=$RUNNER_TEMP/openhora-state" >> "$GITHUB_ENV"')
    assert setter < block.index("build --confirmed")


def test_no_hyperframes_job_input_or_variable_is_left_in_the_workflows():
    """PF-b retired the HyperFrames engine and its CI job: no job, no input of the reusable workflow, no caller's line and no test variable."""
    for path in WORKFLOWS:
        code = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("#")]      # a comment may say what was retired
        assert not [line for line in code if "hyperframes" in line.lower()], path.name
    assert "hyperframes" not in matrix_job_names(LIVE.read_text())


def matrix_job_names(text):
    jobs = text[re.search(r"^jobs:\s*$", text, re.M).end():]
    return re.findall(r"^  ([\w-]+):\s*$", jobs, re.M)


# ---- the live legs: together they collect exactly what the one job collected (CI-1b; SPEC-ci-speedup 6.5) --------------------------------------------------------------

RENDERER_TESTS = "providers/renderer/tests/"
UNSPLIT = {  # written here, never read from the workflow: what the live job ran before it was split into legs (the files, in the order of the old step)
    "renderer": [RENDERER_TESTS + "test_renderer_docker_live.py", RENDERER_TESTS + "test_engine_contract_live.py", "providers/transcriber/tests/test_transcriber_docker_live.py"],
}
ENGINE_OF = {"renderer": "ffmpeg"}  # the parameter the job runs (its WB_*_DOCKER_TESTS variable selects it)
_COLLECTED = {}


def collect(targets, expression=""):
    """The node ids pytest collects for these test files and this -k expression, offline (the live modules import without docker; their tests skip at run time)."""
    key = (tuple(targets), expression)
    if key not in _COLLECTED:
        command = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *targets] + (["-k", expression] if expression else [])
        done = subprocess.run(command, cwd=REPO, capture_output=True, text=True, timeout=600)
        ids = [line.strip() for line in done.stdout.splitlines() if "::" in line]
        assert done.returncode in (0, 5) and ids or expression, (command, done.stdout[-500:], done.stderr[-500:])
        _COLLECTED[key] = ids
    return _COLLECTED[key]


def matrix_entries(text, name):
    """The entries of a job's matrix as dicts of strings, read with regular expressions (the tests use no YAML library), and the N of its `of N` name."""
    block = job_block(text, name)
    title = re.search(r"^    name: %s \$\{\{ matrix\.group \}\} of (\d+)\s*$" % name, block, re.M)
    entries = []
    for chunk in re.split(r"^          - group:", block, flags=re.M)[1:]:
        entry = {"group": chunk.splitlines()[0].strip()}
        for key in ("transcriber", "targets", "legs"):
            found = re.search(r"^            %s: (.*)$" % key, chunk, re.M)
            if found:
                entry[key] = found.group(1).strip().strip('"')
        entries.append(entry)
    return entries, (int(title.group(1)) if title else None)


def legs_problems(text):
    """What is wrong with the legs of the renderer job, as a list: a group count that disagrees with the name, an image built by the wrong leg, an
    item collected by no leg or by two, a leg that runs nothing. The collections run at the same time (principle 7)."""
    from concurrent.futures import ThreadPoolExecutor
    found, plans = [], {}
    for name in ("renderer",):
        entries, count = matrix_entries(text, name)
        if not entries or count != len(entries) or [e["group"] for e in entries] != [str(i) for i in range(1, len(entries) + 1)]:
            found.append("%s: the name says %s legs, the matrix holds %d" % (name, count, len(entries)))
        for entry in entries:
            has_transcriber = "test_transcriber_docker_live.py" in entry.get("targets", "")
            if name == "renderer" and entry.get("transcriber") != ("true" if has_transcriber else "false"):
                found.append("renderer group %s: transcriber is %s but its targets %s the transcriber's file" % (entry["group"], entry.get("transcriber"), "hold" if has_transcriber else "lack"))
        plans[name] = entries
    wanted = {(tuple(UNSPLIT[name]), "") for name in UNSPLIT}
    for name, entries in plans.items():
        wanted |= {(tuple(e.get("targets", "").split()), e.get("legs", "")) for e in entries}
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda key: collect(*key), sorted(wanted)))
    for name, entries in plans.items():
        whole = collect(UNSPLIT[name])
        seen = {}
        for entry in entries:
            items = collect(entry.get("targets", "").split(), entry.get("legs", ""))
            engine_items = [i for i in items if "[%s]" % ENGINE_OF[name] in i or "test_engine_contract_live.py" not in i]
            if not engine_items:
                found.append("%s group %s runs nothing" % (name, entry["group"]))
            for item in items:
                seen.setdefault(item, []).append(entry["group"])
        found += ["%s: %s is in groups %s" % (name, item, ", ".join(groups)) for item, groups in seen.items() if len(groups) > 1]
        found += ["%s: no leg collects %s" % (name, item) for item in whole if item not in seen]
        found += ["%s: a leg collects %s, which the unsplit job did not" % (name, item) for item in seen if item not in whole]
    return found


def test_the_live_legs_together_collect_exactly_what_one_job_collected():
    """E4 of the CI speed-up: a split changes which tests run in no way. The union of the legs equals the collection of the unsplit job, no item is in two legs, every
    leg runs something, and the transcriber image is built exactly by the leg that holds its file. A change to the live module selects this test, so a new test or a new leg
    is checked on the pull request that adds it."""
    text = LIVE.read_text(encoding="utf-8")
    assert legs_problems(text) == []
    for name in UNSPLIT:
        assert len(collect(UNSPLIT[name])) >= 10, name  # the collection found the contract's items; an empty one would pass for the wrong reason
    entries, _ = matrix_entries(text, "renderer")
    assert len(entries) <= 8  # the concurrency budget of the CI speed-up (k_r; the HyperFrames legs, k_h, went with PF-b)


def test_vacuity_a_leg_that_drops_a_test_runs_one_twice_or_builds_the_wrong_image_is_caught():
    text = LIVE.read_text(encoding="utf-8")
    assert legs_problems(text) == []
    plants = (
        ('legs: "test_f11_ or test_f9_ or test_f5_ or test_f7_"', 'legs: "test_f11_ or test_f9_ or test_f5_"'),                      # a -k word dropped: the complement excludes F7, so no leg collects it
        ('legs: "test_f11_ or test_f9_ or test_f5_ or test_f7_"', 'legs: "test_no_such_leg_"'),                                          # a group 2 leg that names no test: it runs nothing
        ('legs: "not (test_f11_ or test_f9_ or test_f5_ or test_f7_)"', 'legs: "not (test_f11_ or test_f9_ or test_f5_)"'),             # the complement no longer complements: F7 is in two groups
        ('legs: "not (test_f11_ or test_f9_ or test_f5_ or test_f7_)"', 'legs: "not (test_f11_ or test_f9_ or test_f5_ or test_f7_ or test_f1_)"'),  # a complement that misses one: F1 is in no group
        ("providers/renderer/tests/test_renderer_docker_live.py providers/transcriber/tests/test_transcriber_docker_live.py", "providers/transcriber/tests/test_transcriber_docker_live.py"),  # a file dropped
        ("            transcriber: true\n", "            transcriber: false\n"),   # the transcriber's leg does not build its image
        ("renderer ${{ matrix.group }} of 3", "renderer ${{ matrix.group }} of 4"),  # the name disagrees with the matrix
    )
    for old, new in plants:
        planted = text.replace(old, new, 1)
        assert planted != text, old
        assert legs_problems(planted), old


def job_block(text, name):
    jobs = text[re.search(r"^jobs:\s*$", text, re.M).end():]
    return dict(zip(re.findall(r"^  ([\w-]+):\s*$", jobs, re.M), re.split(r"^  [\w-]+:\s*$", jobs, flags=re.M)[1:]))[name]


def changes_script():
    block = job_block((REPO / ".github" / "workflows" / "checks.yml").read_text(), "changes")
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "run: |")
    body = []
    for line in lines[start + 1:]:
        if line.strip() and not line.startswith("          "):
            break
        body.append(line[10:])
    return "\n".join(body) + "\n"


def run_changes(tmp_path, files, **env):
    """The shell of the `changes` job, as the workflow has it, on a repository whose branch changed `files` since its base."""
    repo = tmp_path / "repo"
    repo.mkdir()
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    clean.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"})

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=clean, check=True, timeout=60).stdout.strip()

    git("init", "-q", "-b", "main")
    (repo / "README.md").write_text("x\n")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    base = git("rev-parse", "HEAD")
    for rel in files:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("changed\n")
    git("add", "-A")
    git("commit", "-q", "-m", "change")
    out = tmp_path / "github-output"
    out.write_text("")
    script = tmp_path / "changes.sh"
    script.write_text(changes_script())
    full = {**clean, "GITHUB_OUTPUT": str(out), "BASE_SHA": base, **env}
    done = subprocess.run(["bash", str(script)], cwd=repo, env=full, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return dict(line.split("=") for line in out.read_text().split())


PR = dict(EVENT="pull_request", ACTION="synchronize", BASE_REF="feature/x", FULL_LABEL="false", DRAFT="false")


ALL = set(DOCKER_JOBS)
PUSH = {"EVENT": "push", "ACTION": "", "BASE_REF": "", "FULL_LABEL": "", "DRAFT": ""}
MANUAL = {"EVENT": "workflow_dispatch", "ACTION": "", "BASE_REF": "", "FULL_LABEL": "", "DRAFT": ""}
DRAFT_BASE = {"DRAFT": "true", "BASE_SHA": "0" * 40}  # a draft reads no diff: the base below is no commit


def expected_live(jobs):
    """{job: "true"|"false"} over DOCKER_JOBS for the set of jobs that run; a name outside DOCKER_JOBS fails (so a job taken out later is caught here)."""
    unknown = set(jobs) - set(DOCKER_JOBS)
    assert not unknown, "a row names a job that is not in DOCKER_JOBS: %s" % sorted(unknown)
    return {name: "true" if name in jobs else "false" for name in DOCKER_JOBS}


def test_the_docker_and_go_jobs_run_when_their_paths_changed_and_in_the_cases_of_the_whole_suite(tmp_path):
    for i, (files, env, want) in enumerate([
        (["providers/messenger/whatsapp/bridge.go"], PR, {"go"}),
        (["providers/converter/Dockerfile"], PR, {"converter"}),
        (["evals/container/Dockerfile"], PR, {"container"}),
        (["skills/mkt-publish/evals/evals.json"], PR, {"container"}),  # the eval container stages skills
        (["providers/secrets/resolver.py"], PR, {"container"}),
        (["scripts/ci_retry.py"], PR, {"container", "converter", "renderer"}),  # the retry the image builds go through
        (["providers/renderer/_image.py"], PR, {"renderer"}),  # the engine's image
        (["providers/renderer/Dockerfile"], PR, {"renderer"}),
        (["shared/references/video-presets.json"], PR, {"container", "renderer"}),  # every render reads the vocabulary
        (["providers/transcriber/whispercpp.py"], PR, {"renderer"}),
        (["providers/resolve.py"], PR, {"converter", "renderer"}),  # a top-level provider module reaches the image jobs
        (["docs/decisions.md"], PR, set()),
        (["docs/decisions.md"], {**PR, "BASE_REF": "main"}, set()),  # CI-1: a pull request into main is read by path like any other
        (["providers/renderer/_image.py"], {**PR, "BASE_REF": "main"}, {"renderer"}),
        ([".github/workflows/live-jobs.yml"], PR, ALL),  # the file of the jobs counts for all of them
        ([".github/workflows/checks.yml"], PR, ALL),
        (["docs/decisions.md"], {**PR, "FULL_LABEL": "true"}, ALL),
        (["docs/decisions.md"], {**PR, "ACTION": "labeled"}, ALL),
        # CI-1, M1 (a): no live job on a push to main, whatever changed; the nightly run starts all of them
        (["docs/decisions.md"], PUSH, set()),
        (["providers/renderer/_image.py"], PUSH, set()),
        (["providers/messenger/whatsapp/bridge.go"], {**PUSH, "BASE_SHA": "0" * 40}, set()),  # a base that is unknown reads no diff either
        (["docs/decisions.md"], MANUAL, ALL),
        # a draft runs none of the jobs, whatever changed and whatever the label or the base, and reads no diff
        (["providers/messenger/whatsapp/bridge.go"], {**PR, **DRAFT_BASE}, set()),
        (["evals/container/Dockerfile"], {**PR, **DRAFT_BASE, "BASE_REF": "main"}, set()),
        (["docs/decisions.md"], {**PR, **DRAFT_BASE, "ACTION": "labeled", "FULL_LABEL": "true"}, set()),
        (["providers/messenger/whatsapp/bridge.go"], {**PR, "ACTION": "ready_for_review"}, {"go"}),  # marked ready: read as any push
        # one file per decision entry (docs/decisions/): the same as the closed log, docs/decisions.md
        (["docs/decisions/2026-10-27-pkg-a-rule.md"], PR, set()),
        (["docs/decisions/2026-10-27-pkg-a-rule.md"], {**PR, "BASE_REF": "main"}, set()),
        (["docs/decisions/2026-10-27-pkg-a-rule.md"], {**PR, "FULL_LABEL": "true"}, ALL),
        (["docs/decisions/2026-10-27-pkg-a-rule.md"], PUSH, set()),
        (["docs/decisions/2026-10-27-pkg-a-rule.md"], {**PR, **DRAFT_BASE}, set()),
    ]):
        case = tmp_path / ("case%d" % i)
        case.mkdir()
        assert run_changes(case, files, **env) == expected_live(want), (files, env)


def test_a_row_that_names_a_job_outside_the_live_set_is_refused():
    assert expected_live({"go"})["go"] == "true" and expected_live(set()) == {name: "false" for name in DOCKER_JOBS}
    with pytest.raises(AssertionError):
        expected_live({"go", "no_such_job"})


def test_the_triggers_of_the_workflow_include_the_label_event_and_the_manual_run():
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    head = text[:text.index("\npermissions:")]
    assert "workflow_dispatch:" in head and "types: [opened, synchronize, reopened, labeled, ready_for_review]" in head and "branches: [main]" in head
    assert "github.event.action == 'labeled' && 'label' || 'code'" in text  # a label does not cancel the run of the last push
    # and a label run is never cancelled itself (it may be the whole suite, started by the label full-suite)
    assert "cancel-in-progress: ${{ github.ref != 'refs/heads/main' && github.event.action != 'labeled' }}" in text


def test_the_step_that_pipes_the_selector_into_tee_fails_when_the_selector_does():
    text = job_block((REPO / ".github" / "workflows" / "checks.yml").read_text(), SHARDS)
    step = text[text.index("- name: Choose the tests"):text.index("- name: Scanner and provider tests")]
    assert re.search(r"^        shell: bash\b", step, re.M) and "select_tests.py --base" in step and "| tee" in step  # bash -e -o pipefail


def tree(tmp_path, cited):
    """A repository with the real runner and one skill whose case ships `shipped.md` and cites `cited`."""
    (tmp_path / "evals").mkdir()
    for name in ("eval_run.py", "execution.py", "eval_status.py", "evidence_lines.py", "grading-prompt.md"):
        shutil.copy(REPO / "evals" / name, tmp_path / "evals" / name)
    skill = tmp_path / "skills" / "core-demo"
    (skill / "evals" / "files").mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: core-demo\n---\n# demo\n")
    (skill / "evals" / "files" / "shipped.md").write_text("shipped\n")
    (skill / "evals" / "evals.json").write_text(json.dumps({"skill_name": "core-demo", "evals": [
        {"id": 1, "prompt": f"Read `{cited}` and summarise it.", "files": ["evals/files/shipped.md"],
         "expected_output": "a summary", "assertions": ["The summary names the file."]}]}))
    return tmp_path


def errors_of(root):
    report = validate.Report()
    validate.check_eval_cases(report, root=str(root))
    return [f"{e['where']}: {e['message']}" for e in report.errors]


def test_validate_accepts_cases_whose_cited_files_are_shipped(tmp_path):
    assert errors_of(tree(tmp_path, "shipped.md")) == []


def test_validate_reports_a_case_that_cites_a_file_it_does_not_ship(tmp_path):
    errors = errors_of(tree(tmp_path, "docs/missing.md"))
    assert len(errors) == 1 and errors[0].startswith("skills/core-demo/evals/evals.json: [eval-cases]")
    assert "docs/missing.md" in errors[0] and "--check-cases" in errors[0]


# ---- the nightly run (.github/workflows/nightly.yml; docs/decisions.md, the entry of T2b) ----------------------------------------------------

def nightly_problems(text):
    """What is wrong with a text of the nightly workflow, as a list: a permission that writes, a secret, an artifact, a checkout that keeps
    its credentials, a job whose condition is not the one that lets a label or the schedule start it, a job named like a required check,
    and an expression `${{ }}` in the lines a shell runs (a script injection)."""
    found = []
    if "permissions:\n  contents: read\n" not in text:
        found.append("the permissions are not exactly contents: read")
    found += ["a permission set to write: " + line.strip() for line in text.splitlines() if re.match(r"^\s*[\w-]+:\s*write\b", line)]
    found += [word for word in ("secrets.", "upload-artifact") if word in text]
    if text.count("persist-credentials: false") != text.count("actions/checkout@") or "actions/checkout@" not in text:
        found.append("a checkout keeps its credentials")
    jobs = text[re.search(r"^jobs:\s*$", text, re.M).end():]
    blocks = re.split(r"^  [\w-]+:\s*$", jobs, flags=re.M)[1:]
    for block in blocks:
        condition = re.findall(r"^    if:\s*(.*?)\s*$", block, re.M)
        if condition != [NIGHTLY_IF]:
            found.append("a job whose condition is not the nightly one: %r" % condition)
        name = re.search(r"^    name:\s*(.*?)\s*$", block, re.M).group(1)
        if name in REQUIRED_CHECKS:
            found.append("a job named like a required check: " + name)
    for chunk in re.split(r"^\s*- (?:name|uses):|^  [\w-]+:\s*$", text, flags=re.M):
        run = re.search(r"^\s*run:", chunk, re.M)
        if run and "${{" in chunk[run.end():]:
            found.append("an expression in a run line: " + chunk[run.end():].strip().splitlines()[0])
    return found


# The two jobs of the nightly that run tests, pinned (#1598). The command is compared whole: a word added (`-k`, `-m`, `--deselect`), a
# `|| true` or a lost `tee` is a difference, whatever its spelling. A change to a command on purpose changes it here too.
NIGHTLY_PYTEST = "-q -n auto --assert=plain --dist worksteal -o faulthandler_timeout=120 --durations=20 --reruns 3 --reruns-delay 2 -rfER"
NIGHTLY_TEE = '2>&1 | tee "$RUNNER_TEMP/pytest.log"'
NIGHTLY_RUNS = {  # job: (the step, N of its shards, the words of its heading, the step's env, the command)
    "nightly-shard": (NIGHTLY_WHOLE, 3, "nightly shard", {"WB_FULL_FUZZ": '"1"', "SHARD": "${{ matrix.shard }}"},
                      "uv run --with pytest==9.1.1 --with pytest-xdist==3.8.0 --with pytest-rerunfailures==16.7 "
                      'python scripts/shard_tests.py --shard "$SHARD/3" -- ' + NIGHTLY_PYTEST + " $(python3 scripts/test_dirs.py) " + NIGHTLY_TEE),
    "nightly-python39": (NIGHTLY_PY39, 6, "nightly python39 shard", {"WB_SKIP_JS_ONLY_TESTS": '"1"', "SHARD": "${{ matrix.shard }}"},
                         "uv run --python 3.9 --with pytest==8.4.2 --with pytest-xdist==3.8.0 --with pytest-rerunfailures==16.0.1 "
                         'python scripts/shard_tests.py --shard "$SHARD/6" -- ' + NIGHTLY_PYTEST + " $(grep -v '^#' scripts/python39_tests.txt) " + NIGHTLY_TEE),
}


def env_of(text, indent):
    """The `env:` mapping written at that indent in the text of a job or of a step."""
    found = re.search(r"^%senv:\s*\n((?:%s  \S.*\n?)+)" % (indent, indent), text, re.M)
    return dict(line.strip().split(": ", 1) for line in found.group(1).splitlines()) if found else {}


def nightly_run_problems(text):
    """What could hide a red of a nightly job, or name the wrong shard in its summary."""
    found = ["the workflow has a top-level " + key for key in re.findall(r"^(env|defaults):", text, re.M)]
    for job, (name, n, words, env, command) in NIGHTLY_RUNS.items():
        block = job_block(text, job)
        if re.search(r"^\s*(-\s+)?continue-on-error:", block, re.M):
            found.append(job + ": continue-on-error")
        if env_of(block.split("    steps:")[0] + "\n", "    ") != {"WB_GENERATED_BLOCKS": "strict"}:
            found.append(job + ": the env of the job")
        run, report = step_text(block, name), step_text(block, "Report")
        head, _, body = run.partition("        run: >-\n")
        head, report = (re.sub(r"(?m)[ \t]+#.*$", "", part) for part in (head, report))  # a comment after a value is not the value
        if squash(body) != command:
            found.append(job + ": the command that runs the tests is not the pinned one")
        lines = head.splitlines()
        if "        id: run" not in lines or "        shell: bash" not in lines or any(line.startswith("        if:") for line in lines):
            found.append(job + ": the step that runs the tests needs `id: run`, `shell: bash` and no `if:`")
        if env_of(head, "        ") != env:
            found.append(job + ": the env of the step that runs the tests")
        if "        if: always()" not in report.splitlines():
            found.append(job + ": the report does not always run")
        if env_of(report, "        ") != {"SHARD": "${{ matrix.shard }}", "RAN": "${{ steps.run.outcome }}"}:
            found.append(job + ": the report does not read its shard and the outcome of the step that ran the tests")
        if 'echo "### %s $SHARD of %d"' % (words, n) not in report:
            found.append(job + ": the heading of the summary does not name its shard of %d" % n)
    return found


# The words of the summary, run for real on the lines pytest leaves (taken from a run of the pinned versions).
NO_RESULT = "The run did not finish: the test runner left no result."
NO_TEST = "The run collected no test."
REPORT_CASES = [  # (the outcome of the step that ran the tests, the log or None for no file, the lines under the heading)
    ("success", ".\n1 passed in 0.43s\n", ["No failure and no rerun."]),
    ("success", "RERUN t.py::test_a\n===== 1 passed, 1 rerun in 75.00s (0:01:15) =====\n", ["RERUN t.py::test_a"]),
    ("failure", "FAILED t.py::test_a - boom\n1 failed in 0.65s\n", ["FAILED t.py::test_a - boom"]),
    ("failure", "ERROR t.py - ImportError\n1 error in 0.54s\n", ["ERROR t.py - ImportError"]),
    ("failure", "\nno tests ran in 0.37s\n", [NO_TEST]),
    ("failure", "===== no tests ran in 0.01s =====\n", [NO_TEST]),
    ("failure", "bringing up nodes...\n..", [NO_RESULT]),
    ("failure", None, [NO_RESULT]),
    ("failure", "RERUN t.py::test_a\n..", ["RERUN t.py::test_a", NO_RESULT]),
    ("failure", "1 passed in 0.43s\n", ["The step that ran the tests failed, with no failure line: see its log."]),
    ("cancelled", "bringing up nodes...\n..", ["The run did not finish: it was cancelled."]),
    ("cancelled", "FAILED t.py::test_a - boom\n..", ["FAILED t.py::test_a - boom", "The run did not finish: it was cancelled."]),
    ("cancelled", "1 passed in 0.43s\n", ["The run did not finish: it was cancelled."]),
    ("skipped", None, ["The tests did not run."]),
    ("", None, ["The tests did not run."]),
]


@pytest.mark.parametrize("job", sorted(NIGHTLY_RUNS))
def test_the_summary_of_a_nightly_job_says_what_the_step_that_ran_the_tests_ended_in(job, tmp_path):
    _, n, words, _, _ = NIGHTLY_RUNS[job]
    script = step_script(job_block(NIGHTLY.read_text(encoding="utf-8"), job), "Report")
    for i, (outcome, log, wanted) in enumerate(REPORT_CASES):
        temp = tmp_path / str(i)
        temp.mkdir()
        if log is not None:
            (temp / "pytest.log").write_text(log)
        env = dict(os.environ, RUNNER_TEMP=str(temp), GITHUB_STEP_SUMMARY=str(temp / "summary"), SHARD="2", RAN=outcome)
        subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script], env=env, check=True)
        assert (temp / "summary").read_text().splitlines() == ["### %s 2 of %d" % (words, n)] + wanted, (outcome, log)


@pytest.mark.parametrize("job", sorted(NIGHTLY_RUNS))
def test_vacuity_a_nightly_job_that_hides_a_red_or_names_the_wrong_shard_is_caught(job):
    text = NIGHTLY.read_text(encoding="utf-8")
    name, n, words, _, _ = NIGHTLY_RUNS[job]
    block = job_block(text, job)
    step = "      - name: %s\n" % name
    heading = "%s $SHARD of %d" % (words, n)
    plants = {
        "continue-on-error on the run step": (step, step + "        continue-on-error: true\n"),
        "continue-on-error on the job": ("    steps:\n", "    continue-on-error: true\n    steps:\n"),
        "|| true before the log": ("2>&1 | tee", "|| true 2>&1 | tee"),
        "|| true in the pipe": ("2>&1 | tee", "2>&1 || true | tee"),
        "an added -k": ("-rfER", "-rfER -k one"),
        "an added -m": ("-rfER", "-rfER -m one"),
        "-k through the environment": ("          SHARD: ${{ matrix.shard }}\n", "          SHARD: ${{ matrix.shard }}\n          PYTEST_ADDOPTS: -k one\n"),
        "no pipefail": ("        shell: bash", "        shell: sh"),
        "the step is skipped": (step, step + "        if: false\n"),
        "a wrong shard number in the heading": (heading, "%s $SHARD of %d" % (words, n + 1)),
        "no shard number in the heading": (heading, words),
        "a fixed shard number in the heading": (heading, "%s 1 of %d" % (words, n)),
        "the report is given a fixed shard": ("          SHARD: ${{ matrix.shard }}\n          RAN", '          SHARD: "1"\n          RAN'),
        "the report reads no outcome": ("steps.run.outcome", "job.status"),
        "the report runs on success only": ("        if: always()\n", ""),
    }
    assert nightly_run_problems(text) == []
    for why, (old, new) in plants.items():
        planted = block.replace(old, new, 1)
        assert planted != block, why
        assert nightly_run_problems(text.replace(block, planted, 1)), why
    for top in ("env:\n  PYTEST_ADDOPTS: -k one\n", "defaults:\n  run:\n    shell: sh\n"):
        assert nightly_run_problems(text.replace("jobs:\n", top + "jobs:\n", 1)), top


def test_no_step_that_runs_the_tests_of_the_nightly_can_hide_a_red():
    assert nightly_run_problems(NIGHTLY.read_text(encoding="utf-8")) == []


def test_the_nightly_runs_every_test_folder_with_the_full_fuzz_in_three_shards_and_runs_a_failure_again():
    text = NIGHTLY.read_text(encoding="utf-8")
    block = job_block(text, "nightly-shard")
    step = step_text(block, NIGHTLY_WHOLE)
    for wanted in ('WB_FULL_FUZZ: "1"', "$(python3 scripts/test_dirs.py)", 'python scripts/shard_tests.py --shard "$SHARD/3" --', "-n auto",
                   "--with pytest-xdist==3.8.0", "--reruns 3", "shell: bash"):
        assert wanted in step, wanted
    assert re.search(r"--with pytest-rerunfailures==\d+(\.\d+)+\b", step)
    assert "select_tests" not in text  # the whole list, never a selection
    assert "        shard: [1, 2, 3]\n" in block + "\n" and "fail-fast: false" in block


def py39_targets(text):
    """The targets of the python39 list as both workflows read them: `grep -v '^#'`, and a blank line is no word to the shell."""
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


def py39_list_problems(text, root=REPO):
    """What is wrong with a text of the python39 list: a target that does not exist, a duplicate, a `#` after a target (the shell would pass
    it to pytest as a path), a space inside a line, or the 3.9 guard missing."""
    found = []
    targets = py39_targets(text)
    found += ["a duplicate: " + t for t in sorted({t for t in targets if targets.count(t) > 1})]
    for t in targets:
        if "#" in t or " " in t:
            found.append("a comment or a space inside a target: " + t)
        elif not (Path(root) / t).exists():
            found.append("a target that does not exist: " + t)
    if "scripts/tests/test_runtime_python39.py" not in targets:
        found.append("the 3.9 guard is not in the list")
    return found


def test_the_nightly_python39_runs_the_whole_python39_list_read_from_the_one_file_in_six_shards():
    text = NIGHTLY.read_text(encoding="utf-8")
    assert py39_shard_problems(text, "nightly-python39", NIGHTLY_PY39, "nightly python39 shard") == []
    ours = step_text(job_block(text, "nightly-python39"), NIGHTLY_PY39)
    assert "$(grep -v '^#' scripts/python39_tests.txt)" in ours
    assert "select_tests" not in ours  # the whole list, never a selection
    for wanted in ("--python 3.9", "--with pytest==8.4.2", 'WB_SKIP_JS_ONLY_TESTS: "1"', "--reruns 3"):
        assert wanted in ours, wanted
    assert re.search(r"--with pytest-rerunfailures==\d+(\.\d+)+\b", ours)


def test_the_python39_list_is_written_once_and_both_workflows_read_that_file():
    checks = (REPO / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
    nightly = NIGHTLY.read_text(encoding="utf-8")
    targets = py39_targets((REPO / PY39_LIST).read_text(encoding="utf-8"))
    assert len(targets) >= 20  # the reader found the list; an empty one would pass the loop below for the wrong reason
    for name, text in (("checks.yml", checks), ("nightly.yml", nightly)):
        assert PY39_LIST in text, name
        for target in targets:
            # a target never appears a second time in a workflow (the word `providers/model/tests` is in the list file only)
            assert not re.search(r"(?<![\w./-])%s(?![\w./-])" % re.escape(target), "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))), (name, target)


def test_every_line_of_the_python39_list_names_an_existing_path_and_the_guard_is_in_it():
    assert py39_list_problems((REPO / PY39_LIST).read_text(encoding="utf-8")) == []


def test_vacuity_a_python39_list_with_a_missing_path_a_duplicate_a_trailing_comment_or_no_guard_is_caught(tmp_path):
    (tmp_path / "scripts" / "tests").mkdir(parents=True)
    (tmp_path / "scripts" / "tests" / "test_runtime_python39.py").write_text("")
    (tmp_path / "runtime" / "tests").mkdir(parents=True)
    good = "# a comment\n\nscripts/tests/test_runtime_python39.py\nruntime/tests\n"
    assert py39_list_problems(good, tmp_path) == []
    for planted in (good + "runtime/gone/tests\n", good + "runtime/tests\n", good + "runtime/tests # why\n",
                    "runtime/tests\n"):
        assert py39_list_problems(planted, tmp_path), planted


def step_script(block, name):
    """The shell text of the `run:` of the step with that name (a `run: |` block, dedented, or a one-line `run:`)."""
    lines = step_text(block, name).splitlines()
    one = [line.strip()[len("run: "):] for line in lines if line.strip().startswith("run: ") and line.strip() != "run: |"]
    if one:
        return one[0] + "\n"
    start = next(i for i, line in enumerate(lines) if line.strip() == "run: |")
    body = []
    for line in lines[start + 1:]:
        if line.strip() and not line.startswith("          "):
            break
        body.append(line[10:])
    return "\n".join(body) + "\n"


def py39_shard_problems(text, job="python39", step=PY39_STEP, name="python39 shard"):
    """What is wrong with the shards of the python39 job in a text of checks.yml (or, with the other arguments, of the nightly): the matrix,
    the launcher's N, the shard each leg passes to it, the name, fail-fast."""
    block = job_block(text, job)
    found = []
    count = re.search(r'python scripts/shard_tests\.py --shard "\$SHARD/(\d+)"', step_text(block, step))
    if not count:
        return ["the launcher has no K of N"]
    if "SHARD: ${{ matrix.shard }}" not in step_text(block, step):
        found.append("the step does not pass the shard of its leg")
    n = int(count.group(1))
    if n != 6:
        found.append("the launcher says %d, not 6" % n)
    if matrix_of(block) != list(range(1, n + 1)):
        found.append("the matrix is %r, not 1..%d" % (matrix_of(block), n))
    if not re.search(r"^    name: %s \$\{\{ matrix\.shard \}\} of %d\s*$" % (re.escape(name), n), block, re.M):
        found.append("the name does not say of %d" % n)
    if not re.search(r"^      fail-fast: false\s*$", block, re.M):
        found.append("fail-fast is not false")
    return found


def test_the_python39_job_selects_under_the_condition_of_the_shards_and_runs_the_whole_list_in_every_other_case_in_six_shards():
    choose = step_condition("python39", PY39_CHOOSE)
    assert squash(choose) == squash(step_condition(SHARDS, CHOOSE))  # the same events: every one but a manual run and the label full-suite
    got = modes(job_condition("python39"), step_condition("python39", PY39_WHOLE), choose)
    wanted = dict(WANTED_MODES)
    wanted["another label just added"] = wanted["another label added to a pull request into main"] = None  # the job waits for the label full-suite
    assert got == wanted and got["a draft pull request into main"] is None and got["a draft marked ready"] == "selected"  # a draft runs no shard of the list
    block = job_block((REPO / ".github" / "workflows" / "checks.yml").read_text(), "python39")
    assert "fetch-depth: 0" in block  # the selector reads the merge base with the pull request's base
    pytest_step = step_text(block, PY39_STEP)
    assert '$(cat "$RUNNER_TEMP/py39.txt")' in pytest_step and "--python 3.9" in pytest_step and "--with pytest==8.4.2" in pytest_step
    assert "--with pytest-xdist==3.8.0" in pytest_step and 'WB_SKIP_JS_ONLY_TESTS: "1"' in pytest_step and "SHARD: ${{ matrix.shard }}" in pytest_step
    assert py39_shard_problems((REPO / ".github" / "workflows" / "checks.yml").read_text()) == []  # six shards of the list: the launcher, K of 6, a matrix 1..6
    assert "python39" not in REQUIRED_CHECKS


def test_vacuity_python39_shards_that_disagree_are_caught():
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    block = job_block(text, "python39")
    for old, new in (("shard: [1, 2, 3, 4, 5, 6]", "shard: [1, 2, 3]"), ('--shard "$SHARD/6"', '--shard "$SHARD/3"'), ("of 6\n", "of 3\n")):
        planted_block = block.replace(old, new, 1)
        assert planted_block != block, old
        assert py39_shard_problems(text.replace(block, planted_block, 1)), old


def test_vacuity_nightly_python39_shards_that_disagree_are_caught():
    text = NIGHTLY.read_text(encoding="utf-8")
    block = job_block(text, "nightly-python39")
    for old, new in (("shard: [1, 2, 3, 4, 5, 6]", "shard: [1, 2, 3, 4, 5]"), ('--shard "$SHARD/6"', '--shard "$SHARD/3"'), ("of 6\n", "of 3\n"),
                     ("fail-fast: false", "fail-fast: true"), ("SHARD: ${{ matrix.shard }}", 'SHARD: "1"')):
        planted_block = block.replace(old, new, 1)
        assert planted_block != block, old
        assert py39_shard_problems(text.replace(block, planted_block, 1), "nightly-python39", NIGHTLY_PY39, "nightly python39 shard"), old


def py39_repo(tmp_path, changed, list_text):
    """A small git repository (fictional modules and tests, the real selector copied in) whose branch changed `changed` since its base."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    for name in ("select_tests.py", "test_dirs.py"):
        shutil.copy(REPO / "scripts" / name, repo / "scripts" / name)
    files = {
        "scripts/python39_tests.txt": list_text,
        "scripts/tests/test_runtime_python39.py": "def test_guard():\n    assert True\n",
        "scripts/tests/test_elsewhere.py": "import os\n",
        "runtime/alpha.py": "def a():\n    return 1\n",
        "runtime/tests/test_alpha.py": "import alpha\n",
        "runtime/tests/test_beta.py": "import os\n",
        "docs/readme.md": "docs\n",
    }
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    clean.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"})

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=clean, check=True, timeout=60).stdout.strip()

    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    base = git("rev-parse", "HEAD")
    for rel in changed:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        with open(repo / rel, "a") as handle:
            handle.write("\n# changed\n")  # a comment in every kind of file this fixture changes
    git("add", "-A")
    git("commit", "-q", "-m", "change")
    return repo, base, clean


def run_py39_choose(tmp_path, changed, script=None, list_text="runtime/tests\nscripts/tests/test_runtime_python39.py\n", base=None):
    """The shell of the step that chooses the python39 tests, as the workflow has it, on that repository: the lines it wrote to the file."""
    repo, real_base, clean = py39_repo(tmp_path, changed, list_text)
    block = job_block((REPO / ".github" / "workflows" / "checks.yml").read_text(), "python39")
    path = tmp_path / "choose.sh"
    path.write_text(script if script is not None else step_script(block, PY39_CHOOSE))
    temp = tmp_path / "runner-temp"
    temp.mkdir()
    done = subprocess.run(["bash", "-e", "-o", "pipefail", str(path)], cwd=repo, env={**clean, "BASE_SHA": base or real_base, "RUNNER_TEMP": str(temp)},
                          capture_output=True, text=True, timeout=120)
    return done, (temp / "py39.txt").read_text().splitlines() if (temp / "py39.txt").exists() else None


WHOLE_LIST = ["runtime/tests", "scripts/tests/test_runtime_python39.py"]  # the fictional list above, in its order
PY39_CASES = {  # what changed -> what runs (written by hand): selected = the test of the module and the guard; whole = the list as written
    "a module": (["runtime/alpha.py"], ["runtime/tests/test_alpha.py", "scripts/tests/test_runtime_python39.py"]),
    "a document": (["docs/readme.md"], ["scripts/tests/test_runtime_python39.py"]),
    "a test outside the list": (["scripts/tests/test_elsewhere.py"], ["scripts/tests/test_runtime_python39.py"]),
    "a workflow": ([".github/workflows/checks.yml"], WHOLE_LIST),
    "the list itself": (["scripts/python39_tests.txt"], WHOLE_LIST),
    "the selector": (["scripts/select_tests.py"], WHOLE_LIST),
    "a conftest in a folder": (["runtime/tests/conftest.py"], WHOLE_LIST),
    "the root conftest": (["conftest.py"], WHOLE_LIST),
    "pytest.ini": (["pytest.ini"], WHOLE_LIST),
    "pyproject.toml": (["pyproject.toml"], WHOLE_LIST),
}


def check_py39_cases(tmp_path, script=None):
    for i, (name, (changed, want)) in enumerate(PY39_CASES.items()):
        case = tmp_path / ("case%d" % i)
        case.mkdir()
        done, lines = run_py39_choose(case, changed, script)
        assert done.returncode == 0, (name, done.stderr)
        assert lines == want, (name, lines)


def test_the_python39_choose_step_selects_inside_the_list_and_runs_the_whole_list_when_what_decides_the_selection_changes(tmp_path):
    check_py39_cases(tmp_path)


OLD_PY39_CHOOSE = r'''changed="$(git diff --name-only "$BASE_SHA" HEAD)"
if printf '%s\n' "$changed" | grep -Eq '^[.]github/workflows/'; then
  grep -v -e '^#' -e '^[[:space:]]*$' scripts/python39_tests.txt | tee "$RUNNER_TEMP/py39.txt"
else
  python3 scripts/select_tests.py --base "$BASE_SHA" --explain --within scripts/python39_tests.txt | tee "$RUNNER_TEMP/py39.txt"
fi
'''


def test_a_base_that_is_not_in_the_clone_runs_the_whole_list_and_a_script_without_the_guard_fails_there(tmp_path):
    (tmp_path / "a").mkdir()
    done, lines = run_py39_choose(tmp_path / "a", ["runtime/alpha.py"], base="0" * 40)
    assert done.returncode == 0, done.stderr
    assert lines == WHOLE_LIST and "the base is not in this clone" in done.stdout
    (tmp_path / "b").mkdir()
    planted, _lines = run_py39_choose(tmp_path / "b", ["runtime/alpha.py"], script=OLD_PY39_CHOOSE, base="0" * 40)
    assert planted.returncode != 0  # vacuity: without the `git cat-file` branch, an unknown base fails the step under `-e -o pipefail`


def test_vacuity_a_choose_step_that_never_runs_the_whole_list_or_never_selects_is_caught_by_the_cases(tmp_path):
    block = job_block((REPO / ".github" / "workflows" / "checks.yml").read_text(), "python39")
    real = step_script(block, PY39_CHOOSE)
    never_whole = re.sub(r"grep -Eq '[^']*'", "grep -Eq 'no-such-path-anywhere'", real)
    always_whole = re.sub(r"grep -Eq '[^']*'", "grep -Eq ''", real)
    for i, planted in enumerate((never_whole, always_whole)):
        assert planted != real
        (tmp_path / ("plant%d" % i)).mkdir()
        with pytest.raises(AssertionError):
            check_py39_cases(tmp_path / ("plant%d" % i), planted)


def test_the_python39_choose_step_fails_when_the_selector_does(tmp_path):
    done, lines = run_py39_choose(tmp_path, ["runtime/alpha.py"], list_text="# nothing but a comment\n")
    assert done.returncode != 0 and "--within" in done.stderr  # an empty list is a usage error of the selector, and the step does not hide it


def test_the_whole_python39_step_writes_the_list_without_its_comments_and_blank_lines(tmp_path):
    block = job_block((REPO / ".github" / "workflows" / "checks.yml").read_text(), "python39")
    repo, _base, clean = py39_repo(tmp_path, ["docs/readme.md"], "# a comment\n\nruntime/tests\nscripts/tests/test_runtime_python39.py\n")
    temp = tmp_path / "runner-temp"
    temp.mkdir()
    path = tmp_path / "whole.sh"
    path.write_text(step_script(block, PY39_WHOLE))
    done = subprocess.run(["bash", "-e", "-o", "pipefail", str(path)], cwd=repo, env={**clean, "RUNNER_TEMP": str(temp)}, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert (temp / "py39.txt").read_text().splitlines() == WHOLE_LIST


def nightly_live_problems(text):
    """What is wrong with the job of the nightly that calls the live jobs: it exists, calls live-jobs.yml, passes every input true and the ref of the other jobs."""
    found = []
    try:
        block = job_block(text, "nightly-live")
    except KeyError:
        return ["no job nightly-live"]
    if not re.search(r"^    uses: \./\.github/workflows/live-jobs\.yml\s*$", block, re.M):
        found.append("it does not call live-jobs.yml")
    for name in DOCKER_JOBS:
        if "      %s: true\n" % name not in block:
            found.append("the input %s is not true" % name)
    ref = re.search(r"^          ref: (.*)$", job_block(text, "nightly-shard"), re.M).group(1)
    if "      ref: %s\n" % ref not in block or "vars.NIGHTLY_REF" not in ref:
        found.append("the ref is not the one of the other jobs")
    return found


def test_the_nightly_calls_the_live_jobs_with_every_input_true_on_the_branch_it_tests():
    text = NIGHTLY.read_text(encoding="utf-8")
    assert nightly_live_problems(text) == []
    assert nightly_problems(text) == []  # it also holds the nightly condition and no required name


def test_vacuity_a_nightly_that_leaves_an_input_false_or_loses_the_ref_is_caught():
    text = NIGHTLY.read_text(encoding="utf-8")
    for old, new in (("      go: true\n", "      go: false\n"), ("      ref: ${{ github.event_name == 'schedule' && vars.NIGHTLY_REF || inputs.ref || '' }}\n", "      ref: ${{ inputs.ref || '' }}\n"),
                     ("uses: ./.github/workflows/live-jobs.yml", "uses: ./.github/workflows/other.yml")):
        planted = text.replace(old, new, 1)
        assert planted != text, old
        assert nightly_live_problems(planted), old
    assert nightly_live_problems(text[:text.index("  nightly-live:")])


def test_the_nightly_is_daily_by_hand_or_by_its_label_and_never_writes():
    text = NIGHTLY.read_text(encoding="utf-8")
    head = text.split("\npermissions:", 1)[0]
    assert "schedule:" in head and "workflow_dispatch:" in head and "types: [labeled]" in head
    assert re.search(r'- cron: "\d{1,2} \d{1,2} \* \* \*"', head)
    assert nightly_problems(text) == []
    assert text.count("persist-credentials: false") == text.count("actions/checkout@") == 2


def test_no_nightly_job_is_named_like_a_required_check_and_no_run_line_holds_an_expression():
    text = NIGHTLY.read_text(encoding="utf-8")
    names = re.findall(r"^    name:\s*(.*?)\s*$", text, re.M)
    assert names and not [n for n in names if n in REQUIRED_CHECKS]
    assert [p for p in nightly_problems(text) if "required check" in p or "expression" in p] == []


def test_vacuity_a_nightly_with_a_write_permission_or_an_expression_in_a_run_line_is_caught():
    text = NIGHTLY.read_text(encoding="utf-8")
    assert nightly_problems(text) == []
    for old, new in (("contents: read", "contents: write"), ('--shard "$SHARD/3"', '--shard "${{ matrix.shard }}/3"'),
                     ("persist-credentials: false", "persist-credentials: true"), ("    name: nightly python39 shard ${{ matrix.shard }} of 6", "    name: tests")):
        planted = text.replace(old, new, 1)
        assert planted != text, old
        assert nightly_problems(planted), old


def live_problems(text):
    """What is wrong with a text of live-jobs.yml, as a list: a write permission, a secret, a checkout that keeps its credentials or takes no ref, a job with no
    timeout, a job named like a required check, an expression `${{ }}` in the lines a shell runs (a script injection; the values go through `env:`)."""
    found = []
    if "permissions:\n  contents: read\n" not in text:
        found.append("the permissions are not exactly contents: read")
    found += ["a permission set to write: " + line.strip() for line in text.splitlines() if re.match(r"^\s*[\w-]+:\s*write\b", line)]
    found += [word for word in ("secrets.", "upload-artifact") if word in text]
    checkouts = text.count("actions/checkout@")
    if not checkouts or text.count("persist-credentials: false") != checkouts or text.count("ref: ${{ inputs.ref }}") != checkouts:
        found.append("a checkout keeps its credentials or takes no ref")
    jobs = text[re.search(r"^jobs:\s*$", text, re.M).end():]
    for name, block in zip(re.findall(r"^  ([\w-]+):\s*$", jobs, re.M), re.split(r"^  [\w-]+:\s*$", jobs, flags=re.M)[1:]):
        if not re.search(r"^    timeout-minutes: [1-9]\d*\s*$", block, re.M):
            found.append("job %s has no timeout" % name)
        if name in REQUIRED_CHECKS or re.search(r"^    name:\s*(%s)\s*$" % "|".join(REQUIRED_CHECKS), block, re.M):
            found.append("a job named like a required check: " + name)
    for chunk in re.split(r"^\s*- (?:name|uses):|^  [\w-]+:\s*$", text, flags=re.M):  # a step, or a job header (a job's own `name:` may hold ${{ matrix.group }})
        run = re.search(r"^\s*run:", chunk, re.M)
        if run and "${{" in chunk[run.end():]:
            found.append("an expression in a run line: " + chunk[run.end():].strip().splitlines()[0])
    return found


# The two jobs of the nightly that run tests, pinned (#1598). The command is compared whole: a word added (`-k`, `-m`, `--deselect`), a
# `|| true` or a lost `tee` is a difference, whatever its spelling. A change to a command on purpose changes it here too.
NIGHTLY_PYTEST = "-q -n auto --assert=plain --dist worksteal -o faulthandler_timeout=120 --durations=20 --reruns 3 --reruns-delay 2 -rfER"
NIGHTLY_TEE = '2>&1 | tee "$RUNNER_TEMP/pytest.log"'
NIGHTLY_RUNS = {  # job: (the step, N of its shards, the words of its heading, the step's env, the command)
    "nightly-shard": (NIGHTLY_WHOLE, 3, "nightly shard", {"WB_FULL_FUZZ": '"1"', "SHARD": "${{ matrix.shard }}"},
                      "uv run --with pytest==9.1.1 --with pytest-xdist==3.8.0 --with pytest-rerunfailures==16.7 "
                      'python scripts/shard_tests.py --shard "$SHARD/3" -- ' + NIGHTLY_PYTEST + " $(python3 scripts/test_dirs.py) " + NIGHTLY_TEE),
    "nightly-python39": (NIGHTLY_PY39, 6, "nightly python39 shard", {"WB_SKIP_JS_ONLY_TESTS": '"1"', "SHARD": "${{ matrix.shard }}"},
                         "uv run --python 3.9 --with pytest==8.4.2 --with pytest-xdist==3.8.0 --with pytest-rerunfailures==16.0.1 "
                         'python scripts/shard_tests.py --shard "$SHARD/6" -- ' + NIGHTLY_PYTEST + " $(grep -v '^#' scripts/python39_tests.txt) " + NIGHTLY_TEE),
}


def env_of(text, indent):
    """The `env:` mapping written at that indent in the text of a job or of a step."""
    found = re.search(r"^%senv:\s*\n((?:%s  \S.*\n?)+)" % (indent, indent), text, re.M)
    return dict(line.strip().split(": ", 1) for line in found.group(1).splitlines()) if found else {}


def nightly_run_problems(text):
    """What could hide a red of a nightly job, or name the wrong shard in its summary."""
    found = ["the workflow has a top-level " + key for key in re.findall(r"^(env|defaults):", text, re.M)]
    for job, (name, n, words, env, command) in NIGHTLY_RUNS.items():
        block = job_block(text, job)
        if re.search(r"^\s*(-\s+)?continue-on-error:", block, re.M):
            found.append(job + ": continue-on-error")
        if env_of(block.split("    steps:")[0] + "\n", "    ") != {"WB_GENERATED_BLOCKS": "strict"}:
            found.append(job + ": the env of the job")
        run, report = step_text(block, name), step_text(block, "Report")
        head, _, body = run.partition("        run: >-\n")
        head, report = (re.sub(r"(?m)[ \t]+#.*$", "", part) for part in (head, report))  # a comment after a value is not the value
        if squash(body) != command:
            found.append(job + ": the command that runs the tests is not the pinned one")
        lines = head.splitlines()
        if "        id: run" not in lines or "        shell: bash" not in lines or any(line.startswith("        if:") for line in lines):
            found.append(job + ": the step that runs the tests needs `id: run`, `shell: bash` and no `if:`")
        if env_of(head, "        ") != env:
            found.append(job + ": the env of the step that runs the tests")
        if "        if: always()" not in report.splitlines():
            found.append(job + ": the report does not always run")
        if env_of(report, "        ") != {"SHARD": "${{ matrix.shard }}", "RAN": "${{ steps.run.outcome }}"}:
            found.append(job + ": the report does not read its shard and the outcome of the step that ran the tests")
        if 'echo "### %s $SHARD of %d"' % (words, n) not in report:
            found.append(job + ": the heading of the summary does not name its shard of %d" % n)
    return found


# The words of the summary, run for real on the lines pytest leaves (taken from a run of the pinned versions).
NO_RESULT = "The run did not finish: the test runner left no result."
NO_TEST = "The run collected no test."
REPORT_CASES = [  # (the outcome of the step that ran the tests, the log or None for no file, the lines under the heading)
    ("success", ".\n1 passed in 0.43s\n", ["No failure and no rerun."]),
    ("success", "RERUN t.py::test_a\n===== 1 passed, 1 rerun in 75.00s (0:01:15) =====\n", ["RERUN t.py::test_a"]),
    ("failure", "FAILED t.py::test_a - boom\n1 failed in 0.65s\n", ["FAILED t.py::test_a - boom"]),
    ("failure", "ERROR t.py - ImportError\n1 error in 0.54s\n", ["ERROR t.py - ImportError"]),
    ("failure", "\nno tests ran in 0.37s\n", [NO_TEST]),
    ("failure", "===== no tests ran in 0.01s =====\n", [NO_TEST]),
    ("failure", "bringing up nodes...\n..", [NO_RESULT]),
    ("failure", None, [NO_RESULT]),
    ("failure", "RERUN t.py::test_a\n..", ["RERUN t.py::test_a", NO_RESULT]),
    ("failure", "1 passed in 0.43s\n", ["The step that ran the tests failed, with no failure line: see its log."]),
    ("cancelled", "bringing up nodes...\n..", ["The run did not finish: it was cancelled."]),
    ("cancelled", "FAILED t.py::test_a - boom\n..", ["FAILED t.py::test_a - boom", "The run did not finish: it was cancelled."]),
    ("cancelled", "1 passed in 0.43s\n", ["The run did not finish: it was cancelled."]),
    ("skipped", None, ["The tests did not run."]),
    ("", None, ["The tests did not run."]),
]


@pytest.mark.parametrize("job", sorted(NIGHTLY_RUNS))
def test_the_summary_of_a_nightly_job_says_what_the_step_that_ran_the_tests_ended_in(job, tmp_path):
    _, n, words, _, _ = NIGHTLY_RUNS[job]
    script = step_script(job_block(NIGHTLY.read_text(encoding="utf-8"), job), "Report")
    for i, (outcome, log, wanted) in enumerate(REPORT_CASES):
        temp = tmp_path / str(i)
        temp.mkdir()
        if log is not None:
            (temp / "pytest.log").write_text(log)
        env = dict(os.environ, RUNNER_TEMP=str(temp), GITHUB_STEP_SUMMARY=str(temp / "summary"), SHARD="2", RAN=outcome)
        subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script], env=env, check=True)
        assert (temp / "summary").read_text().splitlines() == ["### %s 2 of %d" % (words, n)] + wanted, (outcome, log)


@pytest.mark.parametrize("job", sorted(NIGHTLY_RUNS))
def test_vacuity_a_nightly_job_that_hides_a_red_or_names_the_wrong_shard_is_caught(job):
    text = NIGHTLY.read_text(encoding="utf-8")
    name, n, words, _, _ = NIGHTLY_RUNS[job]
    block = job_block(text, job)
    step = "      - name: %s\n" % name
    heading = "%s $SHARD of %d" % (words, n)
    plants = {
        "continue-on-error on the run step": (step, step + "        continue-on-error: true\n"),
        "continue-on-error on the job": ("    steps:\n", "    continue-on-error: true\n    steps:\n"),
        "|| true before the log": ("2>&1 | tee", "|| true 2>&1 | tee"),
        "|| true in the pipe": ("2>&1 | tee", "2>&1 || true | tee"),
        "an added -k": ("-rfER", "-rfER -k one"),
        "an added -m": ("-rfER", "-rfER -m one"),
        "-k through the environment": ("          SHARD: ${{ matrix.shard }}\n", "          SHARD: ${{ matrix.shard }}\n          PYTEST_ADDOPTS: -k one\n"),
        "no pipefail": ("        shell: bash", "        shell: sh"),
        "the step is skipped": (step, step + "        if: false\n"),
        "a wrong shard number in the heading": (heading, "%s $SHARD of %d" % (words, n + 1)),
        "no shard number in the heading": (heading, words),
        "a fixed shard number in the heading": (heading, "%s 1 of %d" % (words, n)),
        "the report is given a fixed shard": ("          SHARD: ${{ matrix.shard }}\n          RAN", '          SHARD: "1"\n          RAN'),
        "the report reads no outcome": ("steps.run.outcome", "job.status"),
        "the report runs on success only": ("        if: always()\n", ""),
    }
    assert nightly_run_problems(text) == []
    for why, (old, new) in plants.items():
        planted = block.replace(old, new, 1)
        assert planted != block, why
        assert nightly_run_problems(text.replace(block, planted, 1)), why
    for top in ("env:\n  PYTEST_ADDOPTS: -k one\n", "defaults:\n  run:\n    shell: sh\n"):
        assert nightly_run_problems(text.replace("jobs:\n", top + "jobs:\n", 1)), top


def test_no_step_that_runs_the_tests_of_the_nightly_can_hide_a_red():
    assert nightly_run_problems(NIGHTLY.read_text(encoding="utf-8")) == []


def test_the_live_jobs_file_reads_nothing_it_should_not():
    text = LIVE.read_text(encoding="utf-8")
    assert live_problems(text) == []
    assert "-rA --durations=0" in text and text.count("pytest==9.1.1 pytest -q -rA --durations=0") == 3  # the live steps print each test's duration (CI-1a)


def test_vacuity_a_live_file_with_a_write_permission_an_expression_in_a_run_line_or_a_checkout_that_keeps_credentials_is_caught():
    text = LIVE.read_text(encoding="utf-8")
    assert live_problems(text) == []
    for old, new in (("contents: read", "contents: write"), ("pytest -q -rA --durations=0 providers/converter", "pytest -q -rA --durations=0 ${{ matrix.targets }} providers/converter"),
                     ("persist-credentials: false", "persist-credentials: true"), ("          ref: ${{ inputs.ref }}\n", ""),
                     ("    timeout-minutes: 15\n", ""), ("    name: go\n", "    name: tests\n")):
        planted = text.replace(old, new, 1)
        assert planted != text, old
        assert live_problems(planted), old


# ---- the two gates that give the python39 shards and the live jobs a stable name (N10) ---------------------------------------------------------------------

GATES = {  # job: (the check's name, what it needs, the step that judges)
    "python39-gate": ("python39 gate", ["python39"], "Every python39 shard passed"),
    "live-gate": ("live gate", ["changes", "live"], "Every live job this change asks for passed"),
}
GATE_DRAFT = {"python39-gate": "Draft: no python39 shard has run", "live-gate": "Draft: no live job has run"}
GATED = {  # every job of checks.yml and the required (or requirable) check that fails with it: a new job is added here with its gate
    "validate": "validate", "tests-shard": "tests", "tests": "tests", "changes": "live-gate", "live": "live-gate", "python39": "python39-gate",
    "python39-gate": "python39-gate", "live-gate": "live-gate",
}
GATE_LABEL = "Another label: the run of the last push has the verdict"
OTHER_LABEL = "github.event.action == 'labeled' && github.event.label.name != 'full-suite'"
GATE_EVENTS = {
    **EVENTS,
    "another label on a draft": dict(event_name="pull_request", action="labeled", base_ref="main", labels=["docs"], label="docs", draft=True),
    "the label full-suite on a draft": dict(event_name="pull_request", action="labeled", base_ref="main", labels=["full-suite"], label="full-suite", draft=True),
    "another label on a pull request labelled full-suite": dict(event_name="pull_request", action="labeled", base_ref="main", labels=["full-suite", "docs"], label="docs"),
}
LIVE_CHECK = "every-live-job"
LIVE_CHECK_STEP = "Every live job that was asked for passed, and no other ran"
RESULTS = ("success", "failure", "cancelled", "skipped")


def needs_of(block):
    match = re.search(r"^    needs: (?:\[(.*)\]|([\w-]+))\s*$", block, re.M)
    return [n.strip() for n in (match.group(1) or match.group(2)).split(",")] if match else []


def step_env(block, name):
    head = step_text(block, name).split("        run:")[0]
    return dict(re.findall(r"^          (\w+): (.*?)\s*$", head.split("        env:\n")[1], re.M)) if "        env:\n" in head else {}


def run_step(block, name, values):
    """The exit code of the step's shell, as GitHub runs it (`bash -e`), with each `${{ }}` of its env replaced by its value (an unknown one fails)."""
    env = {key: re.sub(r"\$\{\{ (.*?) \}\}", lambda m: values[m.group(1)], text) for key, text in step_env(block, name).items()}
    return subprocess.run(["bash", "-e", "-c", step_script(block, name)], env={"PATH": os.environ["PATH"], **env}, capture_output=True, timeout=60).returncode


def gate_name(block, **event):
    """The check's name on that event: `${{ <condition> && '<other>' || '<name>' }}`."""
    condition, other, name = re.search(r"^    name: \$\{\{ (.*) && '([^']+)' \|\| '([^']+)' \}\}\s*$", block, re.M).groups()
    return other if evaluate(condition, **event) else name


def gate_problems(checks, live):
    """What lets one of the two gates pass when it should not, or go missing, as a list."""
    found = []
    for job, (name, needs, judge) in GATES.items():
        block = job_block(checks, job)
        if job_condition(job, checks) != "always()":
            found.append(job + " can be skipped, which counts as passing")
        if needs_of(block) != needs:
            found.append("%s needs %r" % (job, needs_of(block)))
        if squash(step_condition(job, judge, checks) or "") != squash(job_condition("python39", checks) or ""):
            found.append(job + " does not judge exactly when its jobs run")
        if run_step(block, GATE_DRAFT[job], {}) == 0:
            found.append(job + " does not fail on a draft")
        if run_step(block, GATE_LABEL, {}) != 0:
            found.append(job + " fails on another label")
        for event_name, event in GATE_EVENTS.items():
            draft, other = bool(event.get("draft")), evaluate(OTHER_LABEL, **event)
            ran = [evaluate(step_condition(job, step, checks), **event) for step in (GATE_DRAFT[job], GATE_LABEL, judge)]
            if ran != [draft, other and not draft, not other and not draft]:
                found.append("%s runs the wrong step on %s" % (job, event_name))
            if (gate_name(block, **event) == name) is other:  # a run that judges nothing never takes the name
                found.append("%s has the wrong name on %s" % (job, event_name))
    block = job_block(live, LIVE_CHECK)
    others = [name for name in matrix_job_names(live) if name != LIVE_CHECK]
    if job_condition(LIVE_CHECK, live) != "always()":
        found.append("the check of the live jobs can be skipped")
    if re.search(r"^        if:", step_text(block, LIVE_CHECK_STEP), re.M):
        found.append("the step that compares the live jobs can be skipped")
    if needs_of(block) != others:
        found.append("a live job is not in the needs of %s: %r" % (LIVE_CHECK, sorted(set(others) ^ set(needs_of(block)))))
    env, script = step_env(block, LIVE_CHECK_STEP), step_script(block, LIVE_CHECK_STEP)
    judged = step_env(job_block(checks, "live-gate"), GATES["live-gate"][2])
    for name in others:
        variable = name.upper().replace("-", "_")
        if env.get(variable) != "${{ inputs.%s }} ${{ needs.%s.result }}" % (name, name) or 'check %s "$%s"\n' % (name, variable) not in script:
            found.append("the live job %s is not compared with its input" % name)
        if judged.get(variable) != "${{ needs.changes.outputs.%s }}" % name or '"$%s"' % variable not in step_script(job_block(checks, "live-gate"), GATES["live-gate"][2]):
            found.append("live-gate does not read what changes said of %s" % name)
    # a job, or a step of one, that may fail without failing: its result would read `success` (the steps of python39 that only print a failure
    # again are held by failure_step_problems)
    found += ["%s continues on an error" % job for job in ("changes", "live", *GATES) if re.search(r"^\s+continue-on-error:", job_block(checks, job), re.M)]
    if re.search(r"^    continue-on-error:", job_block(checks, "python39"), re.M):
        found.append("python39 continues on an error")
    if re.search(r"^\s+continue-on-error:", live, re.M):
        found.append("a live job continues on an error")
    if set(matrix_job_names(checks)) != set(GATED):
        found.append("a job of checks.yml has no gate: %r" % sorted(set(matrix_job_names(checks)) ^ set(GATED)))
    return found


def both_texts():
    return (REPO / ".github" / "workflows" / "checks.yml").read_text(), LIVE.read_text()


def test_the_two_gates_always_run_need_every_job_they_stand_for_and_judge_exactly_when_those_run():
    assert gate_problems(*both_texts()) == []


def test_the_python39_gate_passes_only_when_every_shard_succeeded():
    block = job_block(both_texts()[0], "python39-gate")
    got = {result: run_step(block, GATES["python39-gate"][2], {"needs.python39.result": result}) == 0 for result in (*RESULTS, "")}
    assert got == {"success": True, "failure": False, "cancelled": False, "skipped": False, "": False}


def test_each_live_job_passes_when_asked_for_and_successful_or_not_asked_for_and_skipped_and_in_no_other_case():
    block = job_block(both_texts()[1], LIVE_CHECK)
    for quiet in (("true", "success"), ("false", "skipped")):  # the other jobs, all asked for or none
        for job in DOCKER_JOBS:
            for asked in ("true", "false", ""):
                for result in (*RESULTS, ""):
                    values = {}
                    for name in DOCKER_JOBS:
                        values["inputs." + name], values["needs.%s.result" % name] = (asked, result) if name == job else quiet
                    want = (asked, result) in (("true", "success"), ("false", "skipped"))
                    assert (run_step(block, LIVE_CHECK_STEP, values) == 0) is want, (job, asked, result, quiet)


def test_the_live_gate_passes_only_when_changes_and_the_live_jobs_succeeded_and_changes_answered_for_each():
    block, judge = job_block(both_texts()[0], "live-gate"), GATES["live-gate"][2]

    def passes(changes="success", live="success", **outputs):
        said = {**{name: "false" for name in DOCKER_JOBS}, **outputs}
        values = {"needs.changes.result": changes, "needs.live.result": live, **{"needs.changes.outputs." + k: v for k, v in said.items()}}
        return run_step(block, judge, values) == 0

    for changes in RESULTS:
        for live in RESULTS:
            assert passes(changes, live) is (changes == live == "success"), (changes, live)
    for name in DOCKER_JOBS:
        assert passes(**{name: "true"}) and not passes(**{name: ""}), name  # an empty output would start no job and look like "not asked for"


def test_no_other_job_of_any_workflow_has_the_name_of_a_gate():
    names = [name for name, _needs, _judge in GATES.values()]
    for workflow in WORKFLOWS:
        text = workflow.read_text()
        for job in matrix_job_names(text):
            if workflow.name == "checks.yml" and job in GATES:
                continue
            match = re.search(r"^    name:\s*(.*?)\s*$", job_block(text, job), re.M)
            assert not any(name in (match.group(1) if match else job) for name in names), (workflow.name, job)
    assert not set(names) & set(REQUIRED_CHECKS)


def test_vacuity_a_gate_that_could_hide_a_failure_or_misses_a_job_is_caught():
    checks, live = both_texts()

    def in_job(text, job, old, new):
        block = job_block(text, job)
        assert old in block, (job, old)
        return text.replace(block, block.replace(old, new, 1), 1)

    for job, (name, _needs, judge) in GATES.items():
        label = " && '%s (not run for this label)'" % name
        for old, new in (("    if: always()\n", ""), ("    needs: ", "    needs: validate # "), ("          exit 1\n", "          exit 0\n          exit 1\n"),
                         ('        run: echo "this label', '        run: exit 1 # "this label'),
                         ("        env:\n", "        continue-on-error: true\n        env:\n"),
                         ("      - name: %s\n        if: >-\n          (github.event.action != 'labeled' || " % judge, "      - name: %s\n        if: >-\n          (github.event.action != 'labeled' && " % judge),
                         ("${{ " + OTHER_LABEL + label, "${{ github.event_name == 'push'" + label), ("    timeout-minutes: 5\n", "    timeout-minutes: 5\n    continue-on-error: true\n")):
            assert gate_problems(in_job(checks, job, old, new), live), (job, old)
    assert gate_problems(in_job(checks, "live-gate", "[changes, live]", "[live]"), live)
    assert gate_problems(in_job(checks, "live-gate", ' "$GO"; do', "; do"), live)
    assert gate_problems(in_job(checks, "python39", "    timeout-minutes: 40\n", "    timeout-minutes: 40\n    continue-on-error: true\n"), live)
    for old, new in (("    if: always()\n", ""), ("renderer, go]", "renderer]"), ('          check go "$GO"\n', ""), ("${{ inputs.go }}", "false"),
                     ("        env:\n", "        if: inputs.go\n        env:\n"), ("        env:\n", "        continue-on-error: true\n        env:\n")):
        assert gate_problems(checks, in_job(live, LIVE_CHECK, old, new)), old
    assert gate_problems(checks, in_job(live, "go", "        env:\n", "        continue-on-error: true\n        env:\n"))
    assert gate_problems(checks + "\n  python39-extra:\n    name: extra\n", live)  # a job of checks.yml that no gate covers
    added = live.replace("  every-live-job:\n", "  extra:\n    name: extra\n    if: inputs.extra\n    timeout-minutes: 5\n\n  every-live-job:\n", 1)
    assert added != live and gate_problems(checks, added)  # a new live job that nobody put in `needs`


# ---- the generated blocks: strict on a batch, on main, on a push and in the nightly run (HOT-1; SPEC-HOTSPOTS 4.4) --------------------------------------------

BLOCKS_ENV = "WB_GENERATED_BLOCKS"
BLOCKS_EXPRESSION = "${{ (github.event_name != 'pull_request' || github.base_ref == 'main' || startsWith(github.head_ref, 'batch/')) && 'strict' || 'lenient' }}"
BLOCKS_JOBS = ("tests-shard", "python39")
BLOCKS_STRICT = {
    "a push to main": dict(event_name="push"),
    "a pull request into main": dict(event_name="pull_request", action="synchronize", base_ref="main", head_ref="feature/delegation-platform"),
    "a pull request whose head is a batch": dict(event_name="pull_request", action="synchronize", base_ref="feature/delegation-platform", head_ref="batch/2026-10-28-1"),
    "a manual run": dict(event_name="workflow_dispatch"),
}
BLOCKS_LENIENT = {
    "a package's pull request into the integration branch": dict(event_name="pull_request", action="synchronize", base_ref="feature/delegation-platform", head_ref="cb-9/x"),
    "a draft package pull request": dict(event_name="pull_request", action="synchronize", base_ref="feature/delegation-platform", head_ref="hot-1/ledgers", draft=True),
    "a head that only contains batch/": dict(event_name="pull_request", action="synchronize", base_ref="feature/delegation-platform", head_ref="cb-9/batch/x"),
}


def blocks_mode(text, job, **event):
    """What WB_GENERATED_BLOCKS is for `event` in the job-level `env:` of that job: "strict", "lenient", or None when the job sets no such variable. The expression read is
    `${{ (<condition>) && '<a>' || '<b>' }}`, evaluated by the reader above for the condition; any other form is an error."""
    found = re.findall(r"^      %s: (.*?)\s*$" % BLOCKS_ENV, job_block(text, job).split("    steps:")[0], re.M)      # the job's own env, above its steps (a step's env is indented more)
    if not found:
        return None
    assert len(found) == 1, job
    match = re.fullmatch(r"\$\{\{ \((.*)\) && '(\w+)' \|\| '(\w+)' \}\}", found[0])
    if not match:
        return found[0]      # a literal (`strict`) or a form this reader does not know: the caller compares it
    return match.group(2) if evaluate(match.group(1), **event) else match.group(3)


def blocks_problems(text):
    """What is wrong with the strictness of the generated blocks in a text of checks.yml: a job without the variable, the expression not word for word, a mode that is not the wanted one
    for an event."""
    found = []
    for job in BLOCKS_JOBS:
        block = job_block(text, job).split("    steps:")[0]
        if BLOCKS_ENV + ": " + BLOCKS_EXPRESSION not in block:
            found.append(f"{job}: the expression is not the one of the spec, word for word")
        for name, event in BLOCKS_STRICT.items():
            if blocks_mode(text, job, **event) != "strict":
                found.append(f"{job}: {name} is not strict")
        for name, event in BLOCKS_LENIENT.items():
            if blocks_mode(text, job, **event) != "lenient":
                found.append(f"{job}: {name} is not lenient")
    return found


def test_the_generated_blocks_are_strict_on_a_batch_on_main_on_a_push_and_a_manual_run_and_lenient_on_a_package_pull_request():
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    assert blocks_problems(text) == []
    for job in BLOCKS_JOBS:
        assert job_block(text, job).count(BLOCKS_EXPRESSION) == 1, job


def test_only_the_two_jobs_that_run_tests_on_a_runner_with_the_runtime_set_the_variable():
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    jobs = re.findall(r"^  ([\w-]+):\s*$", text[re.search(r"^jobs:\s*$", text, re.M).end():], re.M)
    setting = [name for name in jobs if re.search(r"^      %s: " % BLOCKS_ENV, job_block(text, name), re.M)]
    assert sorted(setting) == sorted(BLOCKS_JOBS), setting


def test_vacuity_a_workflow_with_the_variable_removed_or_strict_and_lenient_swapped_or_a_wrong_condition_is_caught():
    text = (REPO / ".github" / "workflows" / "checks.yml").read_text()
    assert blocks_problems(text) == []
    removed = re.sub(r"^      %s: .*\n" % BLOCKS_ENV, "", text, count=1, flags=re.M)
    assert removed != text and any("is not strict" in p or "word for word" in p for p in blocks_problems(removed))
    swapped = text.replace("&& 'strict' || 'lenient'", "&& 'lenient' || 'strict'")
    assert swapped != text and any("is not strict" in p for p in blocks_problems(swapped)) and any("is not lenient" in p for p in blocks_problems(swapped))
    for old, new in (("github.event_name != 'pull_request' || ", ""), (" || github.base_ref == 'main'", ""), (" || startsWith(github.head_ref, 'batch/')", ""),
                     ("startsWith(github.head_ref, 'batch/')", "startsWith(github.head_ref, 'cb-')")):
        planted = text.replace(old, new)
        assert planted != text, old
        assert blocks_problems(planted), old
    only_one_job = text.replace("      " + BLOCKS_ENV + ": " + BLOCKS_EXPRESSION + "\n", "", 1)
    assert any(p.startswith("tests-shard") for p in blocks_problems(only_one_job))


def test_the_nightly_run_is_strict_about_the_generated_blocks_in_both_its_jobs():
    text = NIGHTLY.read_text(encoding="utf-8")
    for job in ("nightly-shard", "nightly-python39"):
        block = job_block(text, job).split("    steps:")[0]
        assert re.search(r"^    env:\n      %s: strict\n" % BLOCKS_ENV, block, re.M), job
    assert nightly_problems(text) == []
    planted = text.replace("WB_GENERATED_BLOCKS: strict", "WB_GENERATED_BLOCKS: lenient", 1)
    assert planted != text and not re.search(r"^    env:\n      %s: strict\n" % BLOCKS_ENV, job_block(planted, "nightly-shard").split("    steps:")[0], re.M)
