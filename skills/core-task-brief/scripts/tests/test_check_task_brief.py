"""Offline tests of skills/core-task-brief/scripts/check_brief.py (spec DLG, acceptance criterion 1)."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[2]
SCRIPT = SKILL / "scripts" / "check_brief.py"

SOURCE = "\n".join(
    [
        "import csv",
        "",
        "",
        "def total(rows):",
        "    return sum(r.amount for r in rows)",
        "",
        "",
        "def export(rows, path):",
        "    with open(path, 'w') as fh:",
        "        csv.writer(fh).writerows(rows)",
        "",
    ]
)

GOOD = """# Brief: totals

- Owner: core-task-brief
- Language: en
- Status: draft
- Date: 2030-01-02

## Task
Make `total` skip rows with no amount.

## Kind
code

## Skill
eng-implement

## Anchors
- `src/report.py:5` — `    return sum(r.amount for r in rows)`

## Change
In `src/report.py`, `total` ignores rows whose amount is None.

## Invariants
1. `total([])` still returns 0.
2. `export` is untouched.

## Acceptance
- `python3 -m pytest tests/test_report.py -q` → all tests pass
- `total` of two rows and one None row returns the sum of the two.

## Out of scope
- `docs/workbench/state.md`
- everything outside `src/report.py`

## Stop if
- an anchor does not match the code
- the tests need a new dependency

## Review
standard: no entry of references/review-classes.md applies

## Assumptions
none
"""


def section(text, name):
    """Return the text without the `## name` section (heading and body)."""
    return re.sub(r"(?ms)^## %s\n.*?(?=^## |\Z)" % re.escape(name), "", text)


def replace_section(text, name, body):
    return re.sub(
        r"(?ms)^## %s\n.*?(?=^## |\Z)" % re.escape(name),
        "## %s\n%s\n\n" % (name, body) if body else "## %s\n\n" % name,
        text,
    )


@pytest.fixture()
def world(tmp_path):
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    (project / "src" / "report.py").write_text(SOURCE)
    skills = tmp_path / "workbench" / "skills"
    for name, effects in (
        ("eng-implement", "[]"),
        ("content-writer", "[]"),
        ("ops-pull-request", "[push, create]"),
        ("ops-block-effects", "\n    - publish"),
    ):
        folder = skills / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(
            "---\nname: %s\ndescription: stub\nmetadata:\n  side_effects: %s\n---\n\n# stub\n" % (name, effects)
        )
    flows = tmp_path / "workbench" / "flows"
    flows.mkdir()
    (flows / "demo.json").write_text(
        json.dumps(
            {
                "flow": "demo",
                "tasks": [
                    {"key": "build", "skill": "eng-implement", "depends_on": []},
                    {"key": "review", "skill": "eng-code-review", "depends_on": ["build"], "review": "hard-limit"},
                    {"key": "other", "skill": "eng-implement", "depends_on": []},
                    {"key": "plain-review", "skill": "core-critique", "depends_on": ["other"]},
                ],
            }
        )
    )
    brief = tmp_path / "brief.md"
    brief.write_text(GOOD)
    return {
        "root": tmp_path / "workbench",
        "skills": skills,
        "project": project,
        "brief": brief,
        "tmp": tmp_path,
    }


def run(world, *extra, text=None, skills=True, env=None, brief=None):
    if text is not None:
        world["brief"].write_text(text)
    cmd = [
        sys.executable,
        str(SCRIPT),
        "--brief",
        str(brief or world["brief"]),
        "--project",
        str(world["project"]),
    ]
    if skills:
        cmd += ["--skills-dir", str(world["skills"])]
    cmd += list(extra)
    full_env = {k: v for k, v in os.environ.items() if k != "WORKBENCH_ROOT"}
    full_env.update(env or {})
    proc = subprocess.run(cmd, capture_output=True, text=True, env=full_env, timeout=60)
    return proc


def problems_of(proc):
    assert proc.returncode in (0, 1), proc.stderr
    data = json.loads(proc.stdout)
    assert set(data) == {"ok", "problems"}
    assert data["ok"] == (proc.returncode == 0)
    return data["problems"]


def assert_one_problem(proc, *words):
    assert proc.returncode == 1, proc.stdout + proc.stderr
    problems = problems_of(proc)
    assert len(problems) == 1, problems
    for word in words:
        assert word.lower() in problems[0].lower(), problems[0]


def test_complete_brief_passes(world):
    proc = run(world)
    assert proc.returncode == 0, proc.stdout
    assert json.loads(proc.stdout) == {"ok": True, "problems": []}


def test_template_asset_has_every_section_and_fails_until_filled(world):
    text = (SKILL / "assets" / "brief.md").read_text()
    for name in (
        "Task", "Kind", "Skill", "Anchors", "Change", "Invariants", "Acceptance",
        "Out of scope", "Stop if", "Review", "Assumptions", "Run", "Result",
    ):
        assert "\n## %s\n" % name in text
    assert "docs/workbench/state.md" in section_body(text, "Out of scope")
    assert run(world, text=text).returncode == 1


def section_body(text, name):
    m = re.search(r"(?ms)^## %s\n(.*?)(?=^## |\Z)" % re.escape(name), text)
    return m.group(1) if m else ""


@pytest.mark.parametrize(
    "name",
    ["Task", "Kind", "Skill", "Anchors", "Change", "Invariants", "Acceptance", "Out of scope", "Stop if", "Review", "Assumptions"],
)
def test_missing_section_is_named(world, name):
    proc = run(world, text=section(GOOD, name))
    assert proc.returncode == 1
    problems = problems_of(proc)
    assert any(name in p and "missing" in p.lower() for p in problems), problems


@pytest.mark.parametrize("name", ["Run", "Result"])
@pytest.mark.parametrize("mode", ["absent", "empty"])
def test_run_and_result_absent_or_empty_are_accepted(world, name, mode):
    text = GOOD + "\n## %s\n\n" % name if mode == "empty" else GOOD
    assert run(world, text=text).returncode == 0


def test_run_well_formed_is_accepted(world):
    run_body = "- Attempt: 2\n- Model: model-a\n- Rerun: failed\n- Changes requested: attempt 1"
    assert run(world, text=GOOD + "\n## Run\n" + run_body + "\n").returncode == 0
    run_body = "- Attempt: 1\n- Model: unknown\n- Rerun: pending"
    assert run(world, text=GOOD + "\n## Run\n" + run_body + "\n").returncode == 0


@pytest.mark.parametrize(
    "line",
    ["- Attempt: many", "- Rerun: maybe", "- Changes requested: 1", "- Model:", "- Rerun passed", "free text"],
)
def test_run_malformed_is_one_problem(world, line):
    proc = run(world, text=GOOD + "\n## Run\n" + line + "\n")
    assert_one_problem(proc, "run")


def test_result_code_well_formed_is_accepted(world):
    result = (
        "- Check: `python3 -m pytest tests/test_report.py -q` → before: `1 failed`; after: `3 passed`\n"
        "- Files changed: src/report.py"
    )
    assert run(world, text=GOOD + "\n## Result\n" + result + "\n").returncode == 0


@pytest.mark.parametrize(
    "result",
    [
        "I changed src/report.py and the tests pass.",
        "- Check: python3 -m pytest → before: `1 failed`; after: `3 passed`",
        "- Check: `python3 -m pytest` → before: `1 failed`; after: ``",
        "- Check: `python3 -m pytest` → before: `1 failed`",
    ],
)
def test_result_code_malformed_is_one_problem(world, result):
    proc = run(world, text=GOOD + "\n## Result\n" + result + "\n")
    assert_one_problem(proc, "result")


def test_result_other_kind_is_free_text(world):
    text = GOOD.replace("code\n", "content\n", 1)
    text = replace_section(text, "Anchors", "- `docs/notes.md` — the approved outline")
    text = replace_section(text, "Skill", "content-writer")
    assert run(world, text=text + "\n## Result\nThe page was written.\n").returncode == 0


def test_anchor_text_not_within_three_lines_fails(world):
    # line 5 holds the return; the quoted text sits on line 9, four lines away
    text = GOOD.replace("`src/report.py:5`", "`src/report.py:1`")
    proc = run(world, text=text)
    assert_one_problem(proc, "anchor", "src/report.py")


def test_anchor_text_within_three_lines_passes(world):
    text = GOOD.replace("`src/report.py:5`", "`src/report.py:2`")
    assert run(world, text=text).returncode == 0
    text = GOOD.replace("`src/report.py:5`", "`src/report.py:8`")
    assert run(world, text=text).returncode == 0


def test_anchor_text_exactly_four_lines_away_fails(world):
    text = GOOD.replace("`src/report.py:5`", "`src/report.py:9`")
    assert_one_problem(run(world, text=text), "anchor")


def test_anchor_path_missing_fails(world):
    text = GOOD.replace("src/report.py:5", "src/gone.py:5")
    assert_one_problem(run(world, text=text), "anchor", "gone.py")


def test_anchor_path_outside_project_fails(world):
    (world["tmp"] / "secret.txt").write_text("return sum(r.amount for r in rows)\n")
    text = GOOD.replace("src/report.py:5", "../secret.txt:1")
    assert_one_problem(run(world, text=text), "anchor")


def test_anchor_without_quoted_text_fails(world):
    text = GOOD.replace("— `    return sum(r.amount for r in rows)`", "")
    assert_one_problem(run(world, text=text), "anchor")


def test_anchor_without_line_number_fails(world):
    text = GOOD.replace("`src/report.py:5`", "`src/report.py`")
    assert_one_problem(run(world, text=text), "anchor")


def test_anchors_empty_fails(world):
    assert_one_problem(run(world, text=replace_section(GOOD, "Anchors", "")), "anchor")


@pytest.mark.parametrize("kind", ["content", "research", "asset"])
def test_other_kinds_need_one_anchor_and_no_code_check(world, kind):
    text = GOOD.replace("code\n", kind + "\n", 1)
    text = replace_section(text, "Anchors", "- `docs/product/backlog.md` — the approved example")
    text = replace_section(text, "Acceptance", "- The page lists the three plans.")
    text = replace_section(text, "Skill", "content-writer")
    assert run(world, text=text).returncode == 0


@pytest.mark.parametrize("kind", ["Code", "software", "", "code content"])
def test_kind_outside_list_fails(world, kind):
    text = replace_section(GOOD, "Kind", kind)
    proc = run(world, text=text)
    assert proc.returncode == 1
    assert any("Kind" in p for p in problems_of(proc))


def test_review_outside_list_fails(world):
    text = replace_section(GOOD, "Review", "strict: because")
    proc = run(world, text=text)
    assert_one_problem(proc, "review")


def test_review_hard_limit_passes(world):
    text = replace_section(GOOD, "Review", "hard-limit: it changes a migration")
    assert run(world, text=text).returncode == 0


def test_code_brief_without_command_fails(world):
    text = replace_section(GOOD, "Acceptance", "- The total of two rows and one None row is the sum of the two.")
    assert_one_problem(run(world, text=text), "acceptance", "command")


def test_acceptance_empty_fails(world):
    assert_one_problem(run(world, text=replace_section(GOOD, "Acceptance", "")), "acceptance")


def test_skill_not_a_folder_fails(world):
    text = replace_section(GOOD, "Skill", "eng-nothing")
    assert_one_problem(run(world, text=text), "skill", "eng-nothing")


def test_skill_path_traversal_fails(world):
    text = replace_section(GOOD, "Skill", "../../project")
    assert_one_problem(run(world, text=text), "skill")


@pytest.mark.parametrize("skill", ["ops-pull-request", "ops-block-effects"])
def test_skill_with_side_effect_fails(world, skill):
    text = replace_section(GOOD, "Skill", skill)
    assert_one_problem(run(world, text=text), "side effect", skill)


def test_out_of_scope_without_state_file_fails(world):
    text = replace_section(GOOD, "Out of scope", "- everything outside `src/report.py`")
    assert_one_problem(run(world, text=text), "docs/workbench/state.md")


def test_out_of_scope_empty_fails(world):
    assert_one_problem(run(world, text=replace_section(GOOD, "Out of scope", "")), "out of scope")


def test_stop_if_first_line_must_be_the_anchor_line(world):
    text = replace_section(GOOD, "Stop if", "- the tests need a new dependency\n- an anchor does not match the code")
    assert_one_problem(run(world, text=text), "stop if")


def test_invariants_must_have_one_numbered_item(world):
    text = replace_section(GOOD, "Invariants", "- `total([])` still returns 0.")
    assert_one_problem(run(world, text=text), "invariant")
    assert_one_problem(run(world, text=replace_section(GOOD, "Invariants", "")), "invariant")


@pytest.mark.parametrize("name", ["Task", "Change", "Assumptions"])
def test_non_empty_sections(world, name):
    proc = run(world, text=replace_section(GOOD, name, ""))
    assert_one_problem(proc, name)


def test_task_must_be_one_line(world):
    text = replace_section(GOOD, "Task", "Make total skip rows.\nAnd also export.")
    assert_one_problem(run(world, text=text), "task")


def test_heading_inside_code_fence_is_not_a_section(world):
    text = GOOD.replace("## Change\n", "## Change\n```\n## Run\n- Attempt: x\n```\n")
    assert run(world, text=text).returncode == 0


def test_duplicate_section_fails(world):
    assert_one_problem(run(world, text=GOOD + "\n## Review\nstandard\n"), "review")


# --flow-task


def test_flow_task_hard_limit_review_downstream_requires_hard_limit(world):
    proc = run(world, "--flow-task", "demo:build", env={"WORKBENCH_ROOT": str(world["root"])})
    assert_one_problem(proc, "review", "hard-limit")


def test_flow_task_hard_limit_brief_passes(world):
    text = replace_section(GOOD, "Review", "hard-limit: it changes a migration")
    proc = run(world, "--flow-task", "demo:build", text=text, env={"WORKBENCH_ROOT": str(world["root"])})
    assert proc.returncode == 0, proc.stdout


def test_flow_task_standard_review_accepts_standard(world):
    proc = run(world, "--flow-task", "demo:other", env={"WORKBENCH_ROOT": str(world["root"])})
    assert proc.returncode == 0, proc.stdout


def test_flow_task_without_review_downstream_is_no_constraint(world):
    proc = run(world, "--flow-task", "demo:review", env={"WORKBENCH_ROOT": str(world["root"])})
    assert proc.returncode == 0, proc.stdout


@pytest.mark.parametrize("target", ["demo:nope", "nothing:build", "demo", ":", "demo:"])
def test_flow_task_unknown_or_malformed_is_exit_2(world, target):
    proc = run(world, "--flow-task", target, env={"WORKBENCH_ROOT": str(world["root"])})
    assert proc.returncode == 2
    assert proc.stdout == ""
    assert proc.stderr.strip()


def test_flow_task_without_workbench_root_is_exit_2(world):
    proc = run(world, "--flow-task", "demo:build")
    assert proc.returncode == 2
    assert "WORKBENCH_ROOT" in proc.stderr


def test_flow_name_cannot_leave_the_flows_folder(world):
    proc = run(world, "--flow-task", "../skills/x:build", env={"WORKBENCH_ROOT": str(world["root"])})
    assert proc.returncode == 2


# Skills directory resolution and bad input


def test_no_skills_dir_and_no_workbench_root_is_exit_2(world):
    proc = run(world, skills=False)
    assert proc.returncode == 2
    assert proc.stdout == ""
    assert "--skills-dir" in proc.stderr and "WORKBENCH_ROOT" in proc.stderr


def test_skills_dir_defaults_to_workbench_root(world):
    proc = run(world, skills=False, env={"WORKBENCH_ROOT": str(world["root"])})
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_given_skills_dir_wins_over_workbench_root(world):
    empty = world["tmp"] / "other-root"
    (empty / "skills").mkdir(parents=True)
    proc = run(world, env={"WORKBENCH_ROOT": str(empty)})
    assert proc.returncode == 0, proc.stdout


def test_skills_dir_that_is_not_a_folder_is_exit_2(world):
    world["skills"] = world["tmp"] / "no-such-folder"
    assert run(world).returncode == 2


def test_missing_brief_is_exit_2(world):
    proc = run(world, brief=world["tmp"] / "none.md")
    assert proc.returncode == 2
    assert proc.stdout == ""


def test_missing_project_is_exit_2(world):
    world["project"] = world["tmp"] / "none"
    assert run(world).returncode == 2


def test_help_and_usage_errors():
    proc = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0 and "--brief" in proc.stdout
    proc = subprocess.run([sys.executable, str(SCRIPT), "--nope"], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 2 and proc.stdout == "" and "Traceback" not in proc.stderr
    proc = subprocess.run([sys.executable, str(SCRIPT), "--brief"], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 2 and proc.stdout == "" and "Traceback" not in proc.stderr


def test_imports_nothing_from_runtime():
    text = SCRIPT.read_text()
    assert not re.search(r"^\s*(from|import)\s+runtime\b", text, re.M)


# Review round: stricter checks


def test_out_of_scope_state_file_must_be_a_list_item_not_a_substring(world):
    text = replace_section(GOOD, "Out of scope", "- `docs/workbench/state.md.bak`\n- everything outside `src/report.py`")
    assert_one_problem(run(world, text=text), "docs/workbench/state.md")
    text = replace_section(GOOD, "Out of scope", "- the file docs/workbench/state.md is fine\n- more")
    assert_one_problem(run(world, text=text), "docs/workbench/state.md")


@pytest.mark.parametrize("item", ["- docs/workbench/state.md", "- `docs/workbench/state.md`", "* `docs/workbench/state.md`"])
def test_out_of_scope_state_file_forms_accepted(world, item):
    assert run(world, text=replace_section(GOOD, "Out of scope", item + "\n- other")).returncode == 0


@pytest.mark.parametrize("quoted", ["x", "  ;  ", "ab"])
def test_anchor_quoted_text_needs_three_characters(world, quoted):
    text = GOOD.replace("`    return sum(r.amount for r in rows)`", "`%s`" % quoted)
    assert_one_problem(run(world, text=text), "anchor")


@pytest.mark.parametrize("key,line", [("Attempt", "- Attempt: 1\n- Attempt: 2"), ("Model", "- Model: a\n- Model: b"), ("Rerun", "- Rerun: pending\n- Rerun: passed")])
def test_repeated_run_key_is_one_problem(world, key, line):
    assert_one_problem(run(world, text=GOOD + "\n## Run\n" + line + "\n"), "run", key.lower())


def _flow(world, tasks):
    (world["root"] / "flows" / "near.json").write_text(json.dumps({"flow": "near", "tasks": tasks}))


def test_flow_task_uses_nearest_review_task(world):
    _flow(world, [
        {"key": "build", "skill": "eng-implement", "depends_on": []},
        {"key": "r-near", "skill": "eng-code-review", "depends_on": ["build"]},
        {"key": "mid", "skill": "eng-implement", "depends_on": ["r-near"]},
        {"key": "r-far", "skill": "eng-code-review", "depends_on": ["mid"], "review": "hard-limit"},
    ])
    proc = run(world, "--flow-task", "near:build", env={"WORKBENCH_ROOT": str(world["root"])})
    assert proc.returncode == 0, proc.stdout


def test_flow_task_tie_takes_the_higher_class(world):
    _flow(world, [
        {"key": "build", "skill": "eng-implement", "depends_on": []},
        {"key": "r-a", "skill": "eng-code-review", "depends_on": ["build"]},
        {"key": "r-b", "skill": "core-critique", "depends_on": ["build"], "review": "hard-limit"},
        {"key": "mid", "skill": "eng-implement", "depends_on": ["r-a"]},
        {"key": "r-far", "skill": "eng-code-review", "depends_on": ["mid"]},
    ])
    proc = run(world, "--flow-task", "near:build", env={"WORKBENCH_ROOT": str(world["root"])})
    assert_one_problem(proc, "hard-limit", "r-b")


REFERENCES = ["code", "content", "research", "asset"]


@pytest.mark.parametrize("name", REFERENCES)
def test_worked_example_of_each_reference_passes(world, name):
    text = (SKILL / "references" / (name + ".md")).read_text()
    brief = re.search(r"```markdown\n(# Brief:.*?)\n```", text, re.S).group(1) + "\n"
    store = ["x"] * 45
    store[40] = "    def get(self, key):"
    store[41] = "        return self._data.get(key)"
    (world["project"] / "src" / "tinykv").mkdir(parents=True, exist_ok=True)
    (world["project"] / "src" / "tinykv" / "store.py").write_text("\n".join(store) + "\n")
    (world["project"] / "tests").mkdir(exist_ok=True)
    tests = ["x"] * 20
    tests[17] = "def test_get_missing_key():"
    (world["project"] / "tests" / "test_store.py").write_text("\n".join(tests) + "\n")
    for skill in ("mkt-social-copy", "core-research", "brand-identity"):
        folder = world["skills"] / skill
        folder.mkdir(exist_ok=True)
        (folder / "SKILL.md").write_text("---\nname: %s\nmetadata:\n  side_effects: []\n---\n" % skill)
    proc = run(world, text=brief)
    assert proc.returncode == 0, proc.stdout
