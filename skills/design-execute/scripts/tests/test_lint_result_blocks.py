"""lint_result.py and the table Blocks: round 2 of a screen built as a code prototype must say what was checked.

Run: uv run --with pytest pytest skills/design-execute/scripts/tests/test_lint_result_blocks.py -q

Offline; every name below is fictional.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "lint_result.py"
FOLDER = "docs/design/results/harbor/round-2/calm"

BRIEF = """# Brief: Harbor desk

- Type: screen

## Evaluation criteria

- CRIT-1: every region is present
"""

RESULT = f"""# Results: Harbor desk

- Brief: docs/design/briefs/harbor.md
- Tool: code prototype
- Mode: automatic, because a browser is on the machine
- Status: in progress

## Runs

| Run | Round | Direction | Status | Pack | Outputs |
|-----|-------|-----------|--------|------|---------|
| R1 | 2 | Calm | done | {FOLDER}/prompt.md | {FOLDER}/default.html |

## Critique

| Criterion | R1 |
|-----------|----|
| CRIT-1 | pass: the six regions are on the page |

Findings outside the criteria:

- F-1: the filters pass the page's edge at 390 px

## Decision

- Recommendation: Calm
- Decision: pending

## Next

- Approve the screens.
"""


def table(check: str = "ok", file: str = f"{FOLDER}/blocks/notice.html") -> str:
    return ("\n## Blocks\n\n| Block | States | Width | File | Check |\n|---|---|---|---|---|\n"
            f"| notice | default | 320 px | {file} | {check} |\n")


def report(names: list[str], failed: list[str] = (), engine: str | None = "system browser",
           blocks: bool = True, ok: bool | None = None) -> str:
    """A report as check_page.mjs writes it: the pages it was given and the blocks that have a problem."""
    arguments = {"--html": names, **({"--blocks": f"{FOLDER}/blocks"} if blocks else {})}
    return json.dumps({"script": "check_page.mjs", "arguments": arguments, "engine": engine,
                       "failed_blocks": list(failed), "ok": (engine is not None and not failed) if ok is None else ok})


REPORTS = {"blocks/check.json": report([f"{FOLDER}/blocks/notice.html"]),
           "check.json": report([f"{FOLDER}/default.html"])}
NO_ENGINE = {"blocks/check.json": report([f"{FOLDER}/blocks/notice.html"], engine=None),
             "check.json": report([f"{FOLDER}/default.html"], engine=None)}


def lint(root: Path, text: str, brief: str = BRIEF, reports: dict[str, str] = REPORTS) -> list[str]:
    (root / FOLDER / "blocks").mkdir(parents=True, exist_ok=True)
    root.mkdir(exist_ok=True)
    for name in ("prompt.md", "default.html", "blocks/notice.html"):
        (root / FOLDER / name).write_text("x\n", encoding="utf-8")
    for name, content in reports.items():
        (root / FOLDER / name).write_text(content, encoding="utf-8")
    (root / "result.md").write_text(text, encoding="utf-8")
    (root / "brief.md").write_text(brief, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SCRIPT), "--file", "result.md", "--brief", "brief.md"],
                          cwd=root, capture_output=True, text=True, timeout=60)
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(proc.stdout)["errors"]


def test_round_2_of_a_screen_without_the_table_fails(tmp_path):
    errors = lint(tmp_path, RESULT)
    assert len(errors) == 1 and "Blocks" in errors[0], errors


@pytest.mark.parametrize("check", ["ok", "`ok`", "finding F-1"])
def test_a_checked_block_or_a_named_finding_passes(tmp_path, check):
    assert lint(tmp_path, RESULT + table(check)) == []


@pytest.mark.parametrize("block, needle", [
    (table("2 problems"), "check"),
    (table("finding F-9"), "F-9"),
    (table("ok", f"{FOLDER}/blocks/filters.html"), "does not exist"),
    (table("ok", "-"), "File"),
    ("\n## Blocks\n\n| Block | Check |\n|---|---|\n| notice | ok |\n", "column"),
    ("\n## Blocks\n\nnone\n", "no rows"),
])
def test_a_table_that_does_not_hold_up_fails(tmp_path, block, needle):
    errors = lint(tmp_path, RESULT + block)
    assert any(needle in e for e in errors), errors


@pytest.mark.parametrize("old, new, brief", [
    ("| R1 | 2 |", "| R1 | 1 |", BRIEF),
    ("| done |", "| planned |", BRIEF),
    ("Tool: code prototype", "Tool: Sketchboard", BRIEF),
    ("x", "x", BRIEF.replace("Type: screen", "Type: image")),
])
def test_images_assisted_tools_and_round_1_need_no_table(tmp_path, old, new, brief):
    assert not any("Blocks" in e for e in lint(tmp_path, RESULT.replace(old, new), brief))


@pytest.mark.parametrize("missing", ["blocks/check.json", "check.json"])
def test_both_reports_must_stand(tmp_path, missing):
    errors = lint(tmp_path, RESULT + table(), reports={k: v for k, v in REPORTS.items() if k != missing})
    assert any(missing in e for e in errors), errors


@pytest.mark.parametrize("name", ["blocks/check.json", "check.json"])
def test_ok_for_a_block_that_a_report_fails_is_an_error(tmp_path, name):
    checked = "blocks/notice.html" if name == "blocks/check.json" else "default.html"  # each report checks its own
    failed = {**REPORTS, name: report([f"{FOLDER}/{checked}"], ["notice"])}
    errors = lint(tmp_path, RESULT + table(), reports=failed)
    assert any("notice" in e and name in e for e in errors), errors
    assert lint(tmp_path / "again", RESULT + table("finding F-1"), reports=failed) == []


def test_ok_for_a_block_that_the_blocks_report_never_checked_is_an_error(tmp_path):
    errors = lint(tmp_path, RESULT + table(), reports={**REPORTS, "blocks/check.json": report([])})
    assert any("did not check" in e for e in errors), errors


def not_checked(text: str) -> str:
    return text.replace("- F-1: the filters pass the page's edge at 390 px", "- F-1: not checked: no engine")


def test_not_checked_stands_only_on_a_report_that_found_no_engine(tmp_path):
    text = not_checked(RESULT) + table("finding F-1")
    assert lint(tmp_path / "none", text, reports=NO_ENGINE) == []
    assert any("no report" in e for e in lint(tmp_path / "nothing-ran", text, reports={}))
    errors = lint(tmp_path / "ran", text, reports=REPORTS)
    assert any("not checked" in e and "engine" in e for e in errors), errors
    errors = lint(tmp_path / "ok", RESULT + table(), reports=NO_ENGINE)
    assert any("no browser" in e for e in errors), errors


@pytest.mark.parametrize("screens, needle", [
    (report([f"{FOLDER}/default.html"], blocks=False), "--blocks"),
    (report([]), "default.html"),
])
def test_the_screens_report_must_have_checked_the_outputs_against_the_blocks(tmp_path, screens, needle):
    errors = lint(tmp_path, RESULT + table(), reports={**REPORTS, "check.json": screens})
    assert any(needle in e and "node check_page.mjs" in e for e in errors), errors


def test_a_screens_report_that_failed_needs_a_finding(tmp_path):
    text = RESULT.replace("- F-1: the filters pass the page's edge at 390 px", "- none") + table()
    errors = lint(tmp_path, text, reports={**REPORTS, "check.json": report([f"{FOLDER}/default.html"], ok=False)})
    assert any("check.json" in e and "finding" in e for e in errors), errors


def test_an_absolute_path_in_a_report_is_the_same_file(tmp_path):
    root = tmp_path.resolve()
    absolute = {"blocks/check.json": report([f"{root}/{FOLDER}/blocks/notice.html"]),
                "check.json": report([f"{root}/{FOLDER}/default.html"])}
    assert lint(root, RESULT + table(), reports=absolute) == []


def test_not_checked_in_a_finding_no_block_row_names_is_honest(tmp_path):
    text = RESULT.replace("## Decision", "- F-2: the focus order was not checked by hand\n\n## Decision")
    assert lint(tmp_path, text + table()) == []


def test_the_screens_report_must_cover_a_page(tmp_path):
    text = RESULT.replace(f"| {FOLDER}/default.html |", f"| {FOLDER}/default.png |") + table()

    def run(root: Path, screens: str) -> list[str]:
        (root / FOLDER).mkdir(parents=True)
        (root / FOLDER / "default.png").write_bytes(b"png")
        return lint(root, text, reports={**REPORTS, "check.json": screens})

    errors = run(tmp_path / "none", report([f"{FOLDER}/blocks/notice.html"]))
    assert len(errors) == 1 and "no screen page" in errors[0], errors
    assert run(tmp_path / "one", REPORTS["check.json"]) == []
