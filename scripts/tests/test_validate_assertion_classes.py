"""The validator's `assertion-class` check (scripts/validate.py, check_assertion_classes): a missing entry and a tag that
differs from its entry (an error while ASSERTION_CLASS_LEVEL is "error", a warning when it is "warning"), an orphan entry,
the text hints, the evidence hint and the `result despite:` silence. Offline; each test writes a small tree.

Run: uv run --with pytest pytest scripts/tests/test_validate_assertion_classes.py
"""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validate = load("validate_ac_under_test", "scripts/validate.py")
status = load("eval_status_ac_under_test", "evals/eval_status.py")

PLAIN = "The report names the overdue invoice"
HEADING = "The fact appears under the heading 'Facts established without asking'"
TAGGED = {"text": "The report is saved as docs/report.md", "tags": ["format"]}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write(root, rel, data):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def entry(cls="result", reason="what the person needs"):
    return {"class": cls, "reviewer": "claude-opus-5-5", "date": "2026-12-07", "reason": reason}


@pytest.fixture
def tree(tmp_path, monkeypatch):
    # the repository's own tool, copied into the tree the check reads
    write(tmp_path, "evals/assertion_classes.py", (REPO / "evals" / "assertion_classes.py").read_text())
    write(tmp_path, "skills/eng-demo/SKILL.md", "---\nname: eng-demo\n---\n")
    monkeypatch.setattr(validate, "ROOT", str(tmp_path))
    monkeypatch.setattr(validate, "load_eval_status", lambda: status)
    return tmp_path


def cases(root, assertions, rel="skills/eng-demo/evals/evals.json"):
    write(root, rel, {"skill_name": "eng-demo", "evals": [{"id": 1, "prompt": "p", "assertions": assertions}]})


def record(root, entries, key="evals/evals.json"):
    write(root, "skills/eng-demo/evals/assertion-classes.json", {key: {"1": {sha(t): e for t, e in entries.items()}}})


def check(root):
    report = validate.Report()
    validate.check_assertion_classes(report, root=str(root))
    return report


def by_rule(report):
    # an error carries no rule key: its message starts with the bracketed rule
    return sorted((x.get("rule") or x["message"].split("]")[0].lstrip("["), x["message"].split("] ", 1)[-1] if "rule" not in x else x["message"])
                  for x in report.warnings + report.errors)


def test_a_missing_entry_is_an_error_with_its_position_and_the_command(tree):
    cases(tree, [PLAIN, TAGGED])
    report = check(tree)
    assert not report.warnings and [r for r, _ in by_rule(report)] == ["assertion-class"]
    message = report.errors[0]["message"]
    assert "2 assertion(s) have no entry" in message and "case 1 assertion 2" in message
    assert "assertion_classes.py pending --skill eng-demo" in message


def test_a_missing_entry_and_a_mismatch_are_errors_and_hints_and_orphans_stay_warnings(tree):
    cases(tree, [HEADING, TAGGED])
    write(tree, "skills/eng-demo/evals/assertion-classes.json",
          {"evals/evals.json": {"1": {sha(TAGGED["text"]): entry("result"), "0" * 64: entry()}}})
    report = check(tree)
    assert [e["message"][:18] for e in report.errors] == ["[assertion-class] ", "[assertion-class] "]
    assert sorted(w["rule"] for w in report.warnings) == ["assertion-class-hint", "assertion-class-orphan"]


def test_a_tag_that_differs_from_its_entry_is_reported_both_ways(tree):
    cases(tree, [PLAIN, TAGGED])
    record(tree, {PLAIN: entry("format"), TAGGED["text"]: entry("result")})
    messages = [m for r, m in by_rule(check(tree)) if r == "assertion-class"]
    assert len(messages) == 1
    assert "case 1 assertion 1 has no format tag, recorded format" in messages[0]
    assert "case 1 assertion 2 has format, recorded result" in messages[0]


def test_a_complete_record_is_silent(tree):
    cases(tree, [PLAIN, TAGGED])
    record(tree, {PLAIN: entry(), TAGGED["text"]: entry("format")})
    report = check(tree)
    assert not report.warnings and not report.errors


def test_an_orphan_entry_is_a_warning_and_a_renamed_assertion_is_missing_and_orphan(tree):
    cases(tree, [PLAIN + " today"])
    record(tree, {PLAIN: entry()})
    assert [r for r, _ in by_rule(check(tree))] == ["assertion-class", "assertion-class-orphan"]


def test_a_platform_case_file_is_checked_under_its_own_key(tree):
    cases(tree, [PLAIN])
    record(tree, {PLAIN: entry()})
    write(tree, "skills/eng-demo/evals/platforms/web.json",
          {"skill_name": "eng-demo", "platform": "web", "evals": [{"id": "w1", "prompt": "p", "assertions": ["Only on the web"]}]})
    messages = [m for r, m in by_rule(check(tree)) if r == "assertion-class"]
    assert len(messages) == 1 and "platforms/web.json case w1 assertion 1" in messages[0]


@pytest.mark.parametrize("text,named", [
    ("The reply updates docs/workbench/state.md", "docs/workbench/state.md"),
    ("The run writes brand.lint.json", "a lint file"),
    ("The reply quotes scripts/check.py output", "a script of the skill"),
    (HEADING, "a heading in single quotes"),
    ("Every question has a recommended answer", "recommended answer")])
def test_a_text_that_names_the_skills_own_form_gets_a_hint(tree, text, named):
    cases(tree, [text])
    record(tree, {text: entry()})
    messages = [m for r, m in by_rule(check(tree)) if r == "assertion-class-hint"]
    assert len(messages) == 1 and f"check the class: names {named}" in messages[0]


def test_a_format_tagged_assertion_gets_no_hint(tree):
    tagged = {"text": HEADING, "tags": ["format"]}
    cases(tree, [tagged])
    record(tree, {HEADING: entry("format")})
    assert not check(tree).warnings


def test_the_reason_prefix_silences_the_hint(tree):
    cases(tree, [HEADING])
    record(tree, {HEADING: entry(reason="result despite: the request asks for this exact heading")})
    assert not check(tree).warnings
    record(tree, {HEADING: entry(reason="result, the request asks for this heading")})
    assert [r for r, _ in by_rule(check(tree))] == ["assertion-class-hint"]


def test_a_tree_without_the_tool_skips_the_check_with_a_note(tmp_path, monkeypatch):
    monkeypatch.setattr(validate, "load_eval_status", lambda: status)
    report = validate.Report()
    validate.check_assertion_classes(report, root=str(tmp_path))
    assert not report.warnings and not report.errors and "assertion-class" in report.notes[0]


# --- the evidence hint ----------------------------------------------------------------------------------

def counted(position_results_with, position_results_without):
    """A status stand-in: one lab model per key; every model has the same lines."""
    def line(results):
        return {"case": 1, "results": results}
    with_lines = [line(r) for r in position_results_with]
    base = {"1": [line(r) for r in position_results_without]}
    return SimpleNamespace(
        load_gate=lambda root: {"lab_models": ["s", "f"]},
        lab_view=lambda root, d, cfg, events: {"pools": {"s": {"current": with_lines}, "f": {"inherited": with_lines}}},
        skill_evidence=lambda d: [], as_subject=lambda cfg, m: {"subject_model": m},
        baseline_lines=lambda d, cfg, events=None: base, skill_cases=status.skill_cases,
        assertion_counts=status.assertion_counts)


def test_an_assertion_the_baseline_always_fails_and_the_skill_always_passes_gets_the_evidence_hint(tree, monkeypatch):
    cases(tree, [PLAIN, "The report is dated", TAGGED])
    record(tree, {PLAIN: entry(), "The report is dated": entry(), TAGGED["text"]: entry("format")})
    # position 1: with 1,1 / without 0,0 (hint); 2: with 1,1 / without 1,0; 3 is format (never a hint)
    monkeypatch.setattr(validate, "load_eval_status", lambda: counted([[1, 1, 1], [1, 1, 1]], [[0, 1, 0], [0, 0, 0]]))
    messages = [m for r, m in by_rule(check(tree)) if r == "assertion-class-hint"]
    assert len(messages) == 1 and "case 1 assertion 1: check the class: only the skill's runs meet it" in messages[0]
    assert "assertion 2" not in messages[0] and "assertion 3" not in messages[0]


def test_the_evidence_hint_needs_the_current_case_and_every_run_to_agree_and_is_silenced_by_the_prefix(tree, monkeypatch):
    cases(tree, [PLAIN])
    record(tree, {PLAIN: entry()})
    monkeypatch.setattr(validate, "load_eval_status", lambda: counted([[1], [0]], [[0], [0]]))  # a with-skill run fails it
    assert not check(tree).warnings
    monkeypatch.setattr(validate, "load_eval_status", lambda: counted([[1], [1]], [[0], [0]]))
    assert [r for r, _ in by_rule(check(tree))] == ["assertion-class-hint"]
    record(tree, {PLAIN: entry(reason="result despite: any competent run finds the overdue invoice")})
    assert not check(tree).warnings


def test_the_new_rules_are_named_for_the_flags_table():
    assert {"assertion-class", "assertion-class-orphan", "assertion-class-hint"} <= set(validate.WARNING_RULES)
    assert validate.ASSERTION_CLASS_LEVEL == "error"
