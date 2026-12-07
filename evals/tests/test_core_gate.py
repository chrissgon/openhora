"""Tests of the core skills' gate (evals/eval_status.py: skill_area, gate_rule, platform_rules, platform_holds, gate_of, the status
rows): for a skill of area core the gate's third condition is the platform-rule score (the share of assertions tagged `format` passed
with the skill, a mean of the cases' means, at least the gate file's min_platform_rules) and not the result gain; any other skill
keeps the gain. The evidence is written as test_bands.py writes it. No model is called.

Run: uv run --with pytest pytest evals/tests/test_core_gate.py
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("bands_tests_for_core_gate", Path(__file__).with_name("test_bands.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
es = b.es

MIN = {"min_platform_rules": 0.8}
GAIN = {"min_result_gain": 0.10}
# Five assertions: positions 1 to 4 are tagged format, position 5 is a result assertion.
ASSERTIONS = [{"text": f"f{i}", "tags": ["format"]} for i in range(4)] + [{"text": "r"}]
# Four format assertions then sixteen result ones: a skill can fail the platform rules and keep the means high.
WIDE = [{"text": f"f{i}", "tags": ["format"]} for i in range(4)] + [{"text": f"r{i}"} for i in range(16)]


def make(root, area="core", assertions=ASSERTIONS, ids=(1, 2)):
    folder = b.skill(root, cases=[{"id": i, "prompt": f"p{i}", "assertions": assertions} for i in ids])
    text = (folder / "SKILL.md").read_text()
    if area is not None:
        text = text.replace("metadata:\n", f"metadata:\n  area: {area}\n", 1)
    (folder / "SKILL.md").write_text(text)
    return folder


def run(folder, with_results, base_results, ids=(1, 2)):
    """A full test: three lines with the skill per case at with_results (the results list of a line, by position) and three
    without it at base_results."""
    lines = [(c, "with", sum(with_results) / len(with_results), {"results": with_results}) for c in ids for _ in range(3)]
    lines += [(c, "without", sum(base_results) / len(base_results), {"results": base_results}) for c in ids for _ in range(3)]
    b.event(folder, "full", "1.0.0", "2030-01-01", lines)


def test_the_area_is_read_from_the_front_matter(tmp_path):
    assert es.skill_area(str(make(tmp_path / "a"))) == "core"
    assert es.skill_area(str(make(tmp_path / "b", area="business"))) == "business"
    assert es.skill_area(str(make(tmp_path / "c", area=None))) is None


def test_the_rule_follows_the_area_and_the_gate_file(tmp_path):
    core, other = str(make(tmp_path / "a")), str(make(tmp_path / "b", area="engineering"))
    cfg = {**GAIN, **MIN}
    assert es.gate_rule(core, cfg) == (None, 0.8)  # a core skill ignores the gain
    assert es.gate_rule(other, cfg) == (0.10, None)  # any other keeps it
    assert es.gate_rule(core, GAIN) == (0.10, None)  # no min_platform_rules: core keeps the gain too
    assert es.gate_rule(core, {}) == (None, None)


def test_the_score_is_the_mean_of_the_cases_means_over_format_positions_with_the_skill():
    cases = {"1": {"assertions": ASSERTIONS}, "2": {"assertions": ASSERTIONS}, "3": {"assertions": [{"text": "r"}]}}
    with_by_case = {"1": [[1, 1, 1, 1, 0]] * 3, "2": [[1, 0, 0, 0, 1]], "3": [[1]]}
    score, n = es.platform_rules(cases, with_by_case)
    assert n == 2 and score == pytest.approx((1.0 + 0.25) / 2)  # case 3 has no format assertion: it does not count
    assert es.platform_rules(cases, {}) == (None, 0)  # no line with the skill
    assert es.platform_rules({"3": cases["3"]}, with_by_case) == (None, 0)  # no format assertion


def test_a_position_a_line_lacks_counts_zero():
    score, _ = es.platform_rules({"1": {"assertions": ASSERTIONS}}, {"1": [[1, 1]]})
    assert score == pytest.approx(0.5)


def test_the_condition_holds_fails_null_and_slack():
    assert es.platform_holds(0.8, 0.8) and es.platform_holds(0.9, 0.8)
    assert es.platform_holds(0.8 - 1e-12, 0.8)  # the same float slack as the gain
    assert not es.platform_holds(0.79, 0.8)
    assert not es.platform_holds(None, 0.8)  # null does not hold


def test_a_core_skill_passes_on_the_platform_rules_with_no_result_gain(tmp_path):
    folder = make(tmp_path)
    run(folder, [1, 1, 1, 1, 0], [1, 1, 1, 1, 0])  # 1.0 on format with the skill; no gain at all
    gate = es.gate_of(str(folder), {**b.CFG, **GAIN, **MIN})
    assert gate["computed"] and gate["passed"] is True
    assert gate["platform_rules"] == pytest.approx(1.0) and gate["min_platform_rules"] == 0.8 and gate["platform_cases"] == 2
    assert gate["min_result_gain"] is None and gate["result_gain"] is None  # the gain is not read
    assert gate["baseline"] is not None  # the two first conditions are as before


def test_a_core_skill_fails_under_the_minimum_and_the_status_names_the_cause(tmp_path):
    folder = make(tmp_path, assertions=WIDE)
    run(folder, [1, 1, 0, 0] + [1] * 16, [0] * 20)  # 0.5 on format, 0.9 with the skill; the gain is large
    cfg = {**b.CFG, **GAIN, **MIN}
    gate = es.gate_of(str(folder), cfg)
    assert gate["computed"] and gate["passed"] is False and gate["platform_rules"] == pytest.approx(0.5)
    row = es.skill_band(str(tmp_path), str(folder), cfg, None)
    assert (row["band"], row["kind"]) == ("needs a test", "no platform rules")
    assert "the platform-rule score is 0.500, under 0.800" in row["cause"]
    assert row["gate"]["platform_rules"] == pytest.approx(0.5) and row["gate"]["min_platform_rules"] == 0.8
    assert es._gate_cell(row["gate"]).startswith("failed (no platform rules)")


def test_a_core_skill_without_a_format_assertion_does_not_hold(tmp_path):
    folder = make(tmp_path, assertions=[{"text": "r"}] * 3)
    run(folder, [1, 1, 1], [0, 0, 0])
    gate = es.gate_of(str(folder), {**b.CFG, **GAIN, **MIN})
    assert gate["computed"] and gate["passed"] is False and gate["platform_rules"] is None and gate["platform_cases"] == 0
    assert gate["gain_note"] == es.GAIN_NO_PLATFORM


def test_a_core_skill_without_the_new_key_keeps_the_result_gain(tmp_path):
    folder = make(tmp_path)
    run(folder, [1, 1, 1, 1, 0], [1, 1, 1, 1, 0])  # format at 1.0, result gain 0
    gate = es.gate_of(str(folder), {**b.CFG, **GAIN})
    assert gate["passed"] is False and gate["min_platform_rules"] is None and gate["platform_rules"] is None


def test_a_skill_of_another_area_ignores_the_platform_score(tmp_path):
    folder = make(tmp_path, area="engineering")
    run(folder, [1, 1, 1, 1, 0], [1, 1, 1, 1, 0])  # a perfect platform score, no gain
    gate = es.gate_of(str(folder), {**b.CFG, **GAIN, **MIN})
    assert gate["computed"] and gate["passed"] is False  # the gain decides
    assert gate["min_platform_rules"] is None and gate["platform_rules"] is None and gate["min_result_gain"] == 0.10
    folder = make(tmp_path / "other", area="engineering", assertions=WIDE)
    run(folder, [0] * 4 + [1] * 16, [0] * 20)  # a zero platform score, a gain of 1.0 on the result assertions
    assert es.gate_of(str(folder), {**b.CFG, **GAIN, **MIN})["passed"] is True


def test_a_core_gate_still_needs_the_two_first_conditions(tmp_path):
    folder = make(tmp_path)
    run(folder, [1, 1, 1, 1, 0], [1, 1, 1, 1, 1])  # with 0.8 on every line, the baseline 1.0: the tolerance fails
    gate = es.gate_of(str(folder), {**b.CFG, **GAIN, **MIN, "tolerance": 0.05})
    assert gate["passed"] is False and gate["platform_rules"] == pytest.approx(1.0)
    assert es.gain_failure(gate, 0.8, 0.05) is None  # the means failed: not a platform failure


def test_the_gate_file_key_is_a_number_from_0_to_1():
    assert es.event_problems({"min_platform_rules": 0.8}) == []
    assert es.event_problems({"min_platform_rules": 0}) == [] and es.event_problems({"min_platform_rules": 1}) == []
    for bad in (-0.1, 1.5, True, "0.8", None):
        assert es.event_problems({"min_platform_rules": bad}) == ["min_platform_rules must be a number from 0 to 1"]
    assert "min_platform_rules" in es.GATE_OPTIONAL and "no platform rules" in es.CAUSE_KINDS


def test_the_committed_gate_file_sets_the_key_and_is_valid():
    cfg = json.loads((Path(es.__file__).parent / "eval-gate.json").read_text(encoding="utf-8"))
    assert cfg["min_platform_rules"] == 0.8 and es.gate_problems() == []
