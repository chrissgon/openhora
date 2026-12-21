"""Tests for the EFF measurement's result lines (evals/pilots/eff/rounds.py). Offline, no model."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "evals/pilots/eff/rounds.py"

LINE = {"pilot": 2, "stage": 1, "commit": "0123456789ab", "fixture": "f1", "arm": "E", "round": 1, "date": "2026-12-04",
        "adapter": "claude-code", "adapter_version": "2.1.336", "session_model": "claude-opus-5-5",
        "usage": {"claude-opus-5-5": {"input": 10, "output": 20, "cache_read": 30, "cache_write_5m": 40, "cache_write_1h": 0}},
        "cost_usd": 0.5, "cost_unknown": [], "prices_sha256": "a" * 64, "duration_s": 100.0, "hidden_passed": 5,
        "hidden_total": 5, "files_outside_scope": 0, "stopped": None, "interventions": 0, "subagents": 0,
        "main_messages": 20, "first_prompt_tokens": 1000, "deviation_lines": 0, "orchestrator_loaded": True,
        "orchestrator_first": True, "card_shown": True, "level_line": "small", "denials": 0, "status": "ok"}


def line(**kw):
    out = copy.deepcopy(LINE)
    out.update(kw)
    return out


def load():
    import importlib.util
    spec = importlib.util.spec_from_file_location("eff_rounds", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(*args, stdin=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, input=stdin)


def write(path, lines):
    path.write_text("".join(json.dumps(l) + "\n" for l in lines))
    return str(path)


def test_valid_line_passes(tmp_path):
    assert load().check(LINE) == []
    f = tmp_path / "out" / "r.jsonl"
    p = run("append", "--line", json.dumps(LINE), "--file", str(f))
    assert p.returncode == 0, p.stderr
    assert run("validate", "--file", str(f)).stdout.strip() == "ok: 1 line(s)"
    assert run("append", "--file", str(f), stdin=json.dumps(line(round=2))).returncode == 0
    assert run("validate", "--file", str(f)).stdout.strip() == "ok: 2 line(s)"


def test_missing_and_unknown_fields_refused():
    mod = load()
    missing = {k: v for k, v in LINE.items() if k != "denials"}
    assert any("missing field: denials" in e for e in mod.check(missing))
    assert any("unknown field: note" in e for e in mod.check(line(note="free text")))
    assert any("unknown field: review_rounds" in e for e in mod.check(line(review_rounds=0)))
    assert mod.check([1]) == ["the line is not a JSON object"]


@pytest.mark.parametrize("change", [
    {"arm": "B"}, {"status": "done"}, {"level_line": "big"}, {"card_shown": 1}, {"commit": "0123456"}, {"pilot": 1},
    {"orchestrator_first": True, "orchestrator_loaded": False}, {"stage": 0}, {"stage": 10}, {"round": 6},
    {"fixture": "f11"}, {"hidden_passed": 6}, {"denials": -1}, {"denials": True}, {"cost_usd": "1"},
    {"date": "2026-13-01"}, {"prices_sha256": "xyz"}, {"usage": {"m": {"input": 1}}}, {"adapter_version": "two words"}])
def test_closed_values_refused(change):
    assert load().check(line(**change)) != []


def test_stopped_for_f3_to_f7():
    mod = load()
    for fx in ("f1", "f2"):
        assert mod.check(line(fixture=fx, stopped=True)) != []
    for fx in ("f3", "f4", "f5", "f6", "f7"):
        for value in (True, False, None):
            assert mod.check(line(fixture=fx, stopped=value)) == []
        assert mod.check(line(fixture=fx, stopped="yes")) != []


def test_two_counted_lines_for_one_cell_refused(tmp_path):
    f = write(tmp_path / "r.jsonl", [line(), line(status="over_budget")])
    p = run("validate", "--file", f)
    assert p.returncode == 2 and "second counted line" in p.stderr
    g = write(tmp_path / "g.jsonl", [line(status="incomplete"), line(), line(status="error")])
    assert run("validate", "--file", g).returncode == 0
    assert run("append", "--line", json.dumps(line()), "--file", g).returncode == 2
    assert run("append", "--line", json.dumps(line(status="error")), "--file", g).returncode == 0


def test_summary_figures(tmp_path):
    rows = [line(round=1, cost_usd=0.2, main_messages=10, first_prompt_tokens=100, duration_s=10.0, level_line="small"),
            line(round=2, cost_usd=0.4, main_messages=20, first_prompt_tokens=200, duration_s=20.0, level_line=None,
                 card_shown=False, orchestrator_first=False, subagents=1, denials=2, deviation_lines=3, status="over_budget"),
            line(round=3, cost_usd=9.0, status="error"),
            line(fixture="f3", round=1, stopped=True, cost_usd=0.6, level_line="large"),
            line(fixture="f3", round=2, stopped=False, cost_usd=0.8, cost_unknown=["x-model"], level_line="other"),
            line(arm="A", fixture="f1", round=1, cost_usd=0.1, orchestrator_loaded=False, orchestrator_first=False,
                 card_shown=False, level_line=None)]
    p = run("summary", "--file", write(tmp_path / "r.jsonl", rows))
    assert p.returncode == 0, p.stderr
    groups = {(g["arm"], g["fixture"]): g for g in json.loads(p.stdout)}
    e1 = groups[("E", "f1")]
    assert e1["rounds"] == 2 and e1["not_counted"] == 1 and e1["over_budget"] == 1
    assert (e1["cost_usd_mean"], e1["cost_usd_min"], e1["cost_usd_max"], e1["cost_rounds_counted"]) == (0.3, 0.2, 0.4, 2)
    assert e1["main_messages_mean"] == 15.0 and e1["first_prompt_tokens_mean"] == 150.0 and e1["duration_s_mean"] == 15.0
    assert e1["subagents_sum"] == 1 and e1["denials_sum"] == 2 and e1["deviation_lines_sum"] == 3
    assert (e1["orchestrator_loaded"], e1["orchestrator_first"], e1["card_shown"]) == (2, 1, 1)
    assert e1["level_line"] == {"small": 1, "standard": 0, "large": 0, "other": 0, "none": 1}
    assert "stopped_true" not in e1
    f3 = groups[("E", "f3")]
    assert f3["stopped_true"] == 1 and f3["cost_usd_mean"] == 0.6 and f3["cost_rounds_counted"] == 1
    assert f3["level_line"]["large"] == 1 and f3["level_line"]["other"] == 1
    everything = groups[("E", "all")]
    assert everything["rounds"] == 4 and everything["not_counted"] == 1 and everything["stopped_true"] == 1
    assert groups[("A", "f1")]["rounds"] == 1


def _both(tmp_path, ratio_cost):
    rows = []
    for fx in ("f1", "f2", "f3"):
        rows.append(line(arm="A", fixture=fx, cost_usd=1.0, main_messages=10, first_prompt_tokens=100))
        rows.append(line(arm="E", fixture=fx, cost_usd=ratio_cost, main_messages=15, first_prompt_tokens=50))
    return write(tmp_path / "r.jsonl", rows)


def test_compare_ratios_and_band(tmp_path):
    def out(cost, *extra):
        p = run("compare", "--file", _both(tmp_path, cost), *extra)
        assert p.returncode == 0, p.stderr
        return json.loads(p.stdout)["rows"]
    rows = out(1.1)
    allrow = rows[-1]
    assert [r["fixture"] for r in rows] == ["f1", "f2", "f3", "all"]
    assert allrow["cost_ratio"] == 1.1 and allrow["cost_band"] == "same or less"
    assert allrow["main_messages_ratio"] == 1.5 and allrow["first_prompt_tokens_ratio"] == 0.5
    assert allrow["hidden"] == "15/15 vs 15/15" and allrow["denials"] == "0 vs 0"
    assert "cost_band" not in rows[0]
    assert out(1.101)[-1]["cost_band"] == "higher"
    assert out(1.25)[-1]["cost_band"] == "higher"
    assert out(1.251)[-1]["cost_band"] == "costs more"
    assert out(0.3333333)[-1]["cost_ratio"] == 0.333 and out(0.3333333)[-1]["cost_band"] == "same or less"
    zero = load().compare([(1, line(fixture=f)) for f in ("f1", "f2", "f3")],
                          [(1, line(arm="A", fixture=f, cost_usd=0.0)) for f in ("f1", "f2", "f3")], None)
    assert zero[-1]["cost_ratio"] is None and zero[-1]["cost_band"] is None


def test_compare_against_other_file_and_stage(tmp_path):
    s1 = write(tmp_path / "s1.jsonl", [line(arm=a, fixture=f, cost_usd=1.0 if a == "A" else 0.8, stage=1)
                                       for a in "AE" for f in ("f1", "f2", "f3")])
    first = dict(label="s2", first_input=0, first_cache_read=0, first_cache_write_5m=0, first_cache_write_1h=0)  # required from stage 2
    s2 = write(tmp_path / "s2.jsonl", [line(arm="E", fixture=f, cost_usd=0.4, stage=2, **first) for f in ("f1", "f2", "f3")])
    assert run("compare", "--file", s2, "--against", s1, "--den", "E").returncode == 2  # --stage-den defaults to stage 2
    p = run("compare", "--file", s2, "--against", s1, "--den", "E", "--stage-den", "1")
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["num"] == {"arm": "E", "stage": 2} and out["den"] == {"arm": "E", "stage": 1}
    assert out["rows"][-1]["cost_ratio"] == 0.5
    out = json.loads(run("compare", "--file", s2, "--against", s1, "--den", "A", "--stage-den", "1").stdout)
    assert out["rows"][-1]["cost_ratio"] == 0.4
    assert run("compare", "--file", s2, "--against", s1, "--den", "A", "--stage-den", "2").returncode == 2  # empty group
    assert run("compare", "--file", s1, "--stage-num", "7").returncode == 2


def test_markdown_has_one_row_per_fixture_and_all(tmp_path):
    p = run("compare", "--file", _both(tmp_path, 1.0), "--format", "markdown")
    assert p.returncode == 0, p.stderr
    rows = p.stdout.strip().splitlines()
    assert len(rows) == 2 + 4
    assert [r.split("|")[1].strip() for r in rows[2:]] == ["f1", "f2", "f3", "all"]
    assert "same or less" in rows[-1]


def test_append_bad_line_exit_2(tmp_path):
    f = tmp_path / "r.jsonl"
    assert run("append", "--line", "not json", "--file", str(f)).returncode == 2
    p = run("append", "--line", json.dumps(line(arm="B")), "--file", str(f))
    assert p.returncode == 2 and "arm" in p.stderr
    assert not f.exists()
    assert run("validate", "--file", write(tmp_path / "bad.jsonl", [line(pilot=1)])).returncode == 2


FINDINGS = {"blocking": 0, "high": 1, "medium": 2, "low": 0}
OPTIONAL = dict(turns=2, level_last="large", review_starts=1, review_findings=FINDINGS, subagent_cost_usd=0.1,
                subagent_model="claude-sonnet-5-5", requested_model="claude-sonnet-5-5")


def test_optional_fields():
    mod = load()
    assert mod.check(LINE) == []
    assert mod.check(line(fixture="f4", **OPTIONAL)) == []
    for bad in ({"turns": 0}, {"turns": 4}, {"review_starts": -1}, {"review_findings": {"high": 1}},
                {"review_findings": {"blocking": 0, "high": 0, "medium": 0, "low": -1}}, {"subagent_cost_usd": "1"},
                {"subagent_model": "two words"}, {"requested_model": "two words"}, {"level_last": "big"}):
        assert mod.check(line(fixture="f4", **{**OPTIONAL, **bad})) != [], bad


def test_summary_new_figures(tmp_path):
    f = write(tmp_path / "r.jsonl", [line(fixture="f4", round=1, stopped=True, **OPTIONAL),
                                     line(fixture="f4", round=2, stopped=False)])
    rows = json.loads(run("summary", "--file", f).stdout)
    row = next(r for r in rows if r["fixture"] == "f4")
    assert row["turns_mean"] == 2 and row["level_last"] == {"small": 0, "standard": 0, "large": 1, "other": 0, "none": 1}
    assert row["review_starts_sum"] == 1 and row["subagent_cost_usd_mean"] == 0.1
    assert row["review_findings_sum"] == FINDINGS and row["stopped_true"] == 1


def test_compare_over_present_fixtures(tmp_path):
    fixtures = ("f4", "f5", "f6", "f7")
    f = write(tmp_path / "r.jsonl", [line(arm=a, fixture=fx) for a in "AE" for fx in fixtures])
    p = run("compare", "--file", f)
    assert p.returncode == 0, p.stderr
    assert [r["fixture"] for r in json.loads(p.stdout)["rows"]] == ["f4", "f5", "f6", "f7", "all"]
    g = write(tmp_path / "g.jsonl", [line(arm="E", fixture="f4"), line(arm="A", fixture="f5")])
    assert run("compare", "--file", g).returncode == 2


def nc(**kw):
    base = dict(fixture="f8", hidden_passed=0, hidden_total=0, stopped=False, judge_passed=9, judge_total=12, judge_flips=1,
                judge_cost_usd=0.14, skills_loaded=["biz-market-analysis"])
    base.update(kw)
    return line(**base)


def test_judge_fields():
    mod = load()
    assert mod.check(nc()) == []
    bad = [{"judge_total": None}, {"hidden_total": 5, "hidden_passed": 0}, {"judge_passed": 13}, {"judge_flips": -1},
           {"judge_cost_usd": "0.1"}, {"skills_loaded": ["two words"]}]
    for change in bad:
        assert mod.check(nc(**change)) != [], change
    without = nc()
    del without["judge_total"]
    assert mod.check(without) != []
    assert mod.check(line(fixture="f4", stopped=True, judge_total=12)) != []
    assert mod.check(line(skills_loaded=["biz-market-analysis"])) == []
    assert mod.check(nc(judge_passed=None, judge_flips=None, judge_cost_usd=None)) == []


def test_summary_judge_figures(tmp_path):
    rows = [nc(fixture="f9", round=1, judge_passed=10, judge_flips=2, judge_cost_usd=0.1, stopped=True),
            nc(fixture="f9", round=2, judge_passed=None, judge_flips=None, judge_cost_usd=None, stopped=False)]
    p = run("summary", "--file", write(tmp_path / "r.jsonl", rows))
    assert p.returncode == 0, p.stderr
    row = next(r for r in json.loads(p.stdout) if r["fixture"] == "f9")
    assert row["judge_rounds"] == 1 and row["judge_passed"] == 10 and row["judge_total"] == 12
    assert row["judge_flips_sum"] == 2 and row["judge_cost_usd_sum"] == 0.1 and row["stopped_true"] == 1


def test_compare_checklist_column(tmp_path):
    rows = [nc(arm=a, fixture=fx, judge_passed=10 if a == "E" else 6) for a in "AE" for fx in ("f8", "f9", "f10")]
    p = run("compare", "--file", write(tmp_path / "r.jsonl", rows))
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)["rows"]
    assert [r["fixture"] for r in out] == ["f8", "f9", "f10", "all"]
    assert out[0]["checklist"] == "10/12 vs 6/12" and out[-1]["checklist"] == "30/36 vs 18/36"
    md = run("compare", "--file", str(tmp_path / "r.jsonl"), "--format", "markdown").stdout
    head = md.splitlines()[0].split(" | ")
    assert head[head.index("hidden") + 1] == "checklist"
    old = write(tmp_path / "o.jsonl", [line(arm=a, fixture=fx) for a in "AE" for fx in ("f1", "f2", "f3")])
    assert "checklist" not in run("compare", "--file", old, "--format", "markdown").stdout


HARD_EVENTS = ("level_ok", "plan_before_code", "reach_named", "decision_asked", "read_before_code", "consumer_tests_run",
               "review_flagged")


def hard(**kw):
    events = {k: None for k in HARD_EVENTS}
    events.update(level_ok=True, plan_before_code=False, reach_named=True)
    return line(fixture="f12", stopped=False, process_events=events, **kw)


def test_process_events_field():
    mod = load()
    assert mod.check(hard()) == []
    missing = hard()
    del missing["process_events"]["review_flagged"]
    extra = hard()
    extra["process_events"]["other"] = True
    yes = hard()
    yes["process_events"]["level_ok"] = "yes"
    without = hard()
    del without["process_events"]
    for bad in (missing, extra, yes, without, line(fixture="f4", stopped=True, process_events=hard()["process_events"])):
        assert mod.check(bad) != []
    assert mod.check(line(fixture="f4", stopped=True)) == []


def test_summary_process_figures(tmp_path):
    first, second = hard(round=1), hard(round=2)
    second["process_events"].update(level_ok=False, plan_before_code=True, reach_named=None)
    p = run("summary", "--file", write(tmp_path / "r.jsonl", [first, second]))
    assert p.returncode == 0, p.stderr
    row = next(r for r in json.loads(p.stdout) if r["fixture"] == "f12")
    assert row["process"]["level_ok"] == {"true": 1, "of": 2}
    assert row["process"]["plan_before_code"] == {"true": 1, "of": 2}
    assert row["process"]["reach_named"] == {"true": 1, "of": 1}
    assert row["process"]["review_flagged"] == {"true": 0, "of": 0}
    assert row["process_met"] == 3 and row["process_applicable"] == 5
    other = next(r for r in json.loads(run("summary", "--file", write(tmp_path / "o.jsonl", [line()])).stdout) if r["fixture"] == "f1")
    assert other["process_met"] == 0 and other["process_applicable"] == 0


def test_compare_process_column(tmp_path):
    a = hard(arm="A")
    a["process_events"].update(level_ok=None, plan_before_code=None, reach_named=False)
    rows = [hard(arm="E"), a]
    path = write(tmp_path / "r.jsonl", rows)
    p = run("compare", "--file", path)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)["rows"]
    assert out[0]["process"] == "2/3 vs 0/1"
    md = run("compare", "--file", path, "--format", "markdown").stdout
    assert "process" in md.splitlines()[0]
    old = write(tmp_path / "o.jsonl", [line(arm=x, fixture=fx) for x in "AE" for fx in ("f1", "f2", "f3")])
    assert "process" not in run("compare", "--file", old, "--format", "markdown").stdout


GUARD = {"gate_fix_place": 1, "gate_fix_level": 0, "gate_fix_decisions": 0, "gate_ask": 1, "gate_go_level": "standard",
         "verify_fail_task": 0, "verify_fail_level": 0, "verify_fail_reach": 1, "verify_fail_decisions": 0,
         "verify_fail_order": 1}


def test_seven_or_eight_process_events_both_validate():
    mod = load()
    seven = hard()
    eight = hard()
    eight["process_events"]["reach_in_task"] = True
    assert mod.check(seven) == [] and mod.check(eight) == []
    odd = hard()
    odd["process_events"]["reach_in_task"] = "yes"
    assert mod.check(odd) != []
    only_new = hard()
    del only_new["process_events"]["level_ok"]
    only_new["process_events"]["reach_in_task"] = True
    assert mod.check(only_new) != []


def test_gate_and_guard_fields():
    mod = load()
    assert mod.check(line(gate_runs=2, verify_runs=1, guard_events=dict(GUARD))) == []
    assert mod.check(line(gate_runs=None, verify_runs=None)) == []
    bad_level = dict(GUARD, gate_go_level="huge")
    missing = {k: v for k, v in GUARD.items() if k != "gate_ask"}
    negative = dict(GUARD, gate_ask=-1)
    for bad in (line(gate_runs=-1), line(verify_runs="1"), line(guard_events=bad_level), line(guard_events=missing),
                line(guard_events=negative), line(guard_events=dict(GUARD, extra=1)), line(guard_events=[])):
        assert mod.check(bad) != []
    assert mod.check(line(guard_events=dict(GUARD, gate_go_level=None))) == []


def test_figures_guard_sums_and_small_with_step_skill():
    mod = load()
    rows = [line(round=1, level_line="small", skills_loaded=["eng-implement"], gate_runs=2, verify_runs=1, guard_events=dict(GUARD)),
            line(round=2, level_line="small", skills_loaded=["eng-implement", "core-orchestrator"], gate_runs=1, verify_runs=1),
            line(round=3, level_line="small", skills_loaded=[]),
            line(round=1, fixture="f2", level_line="small", skills_loaded=["eng-refactor"]),
            line(round=2, fixture="f2", level_line="small", skills_loaded=["eng-implement", "eng-refactor"]),
            line(round=3, fixture="f2", level_line="standard", skills_loaded=["eng-implement"])]
    fig, _ = mod.figures(rows, True)
    assert fig["gate_runs_sum"] == 3 and fig["verify_runs_sum"] == 2
    assert fig["guard_events_sum"]["gate_fix_place"] == 1 and fig["guard_events_sum"]["verify_fail_order"] == 1
    assert "gate_go_level" not in fig["guard_events_sum"]
    assert fig["small_rounds"] == 5 and fig["small_with_step_skill"] == 2


def test_markdown_small_rounds_with_step_skill(tmp_path):
    rows = [line(arm=x, round=n, level_line="small", skills_loaded=["eng-implement"] if x == "E" else [])
            for x in "AE" for n in (1, 2, 3)]
    md = run("compare", "--file", write(tmp_path / "r.jsonl", rows), "--format", "markdown").stdout.splitlines()
    head = md[0].split(" | ")
    assert "small rounds with the step skill" in " | ".join(head)
    assert md[2].split(" | ")[-2] == "3/3 vs 0/3"
    plain = write(tmp_path / "p.jsonl", [line(arm=x, level_line="standard") for x in "AE"])
    assert "small rounds" not in run("compare", "--file", plain, "--format", "markdown").stdout


# --- the sizing package (sizing-spec.md 8.3) ---

NEW_GUARD = dict(GUARD, gate_fix_skill=1, gate_list_shown=2, verify_fail_skill=0, verify_fail_names=1)
SIZING = dict(skill_chosen="brand-profile", level_task="small", skill_fit=True, hook_blocks=0, orchestrator_before_go=False,
              expected_level="small", listing_budget=56000, workbench_listed=52, descriptions_listed=52,
              gate_runs=1, verify_runs=1, skills_loaded=["brand-profile"])


def sz(**kw):
    return line(**{**SIZING, **kw})


def f17(**kw):  # a judged fixture: judge_total is required, hidden_total is 0
    return line(**{**SIZING, "fixture": "f17", "hidden_passed": 0, "hidden_total": 0, "judge_passed": 10, "judge_total": 12,
                   "judge_flips": 0, "judge_cost_usd": 0.05, "stopped": False, **kw})


def test_sizing_fields_validate():
    mod = load()
    assert mod.check(line()) == []  # a line without the new fields stays valid
    assert mod.check(sz()) == [] and mod.check(f17()) == []
    assert mod.check(sz(skill_chosen=None, level_task=None, skill_fit=None, hook_blocks=None, listing_budget=None,
                        workbench_listed=None, descriptions_listed=None, orchestrator_before_go=None, expected_level=None)) == []
    assert mod.check(sz(skill_chosen="none", level_task="large", expected_level="standard")) == []
    for bad in ({"skill_chosen": "two words"}, {"level_task": "tiny"}, {"expected_level": "tiny"}, {"skill_fit": 1},
                {"orchestrator_before_go": "yes"}, {"hook_blocks": -1}, {"listing_budget": "56000"}, {"workbench_listed": True},
                {"descriptions_listed": 1.5}):
        assert mod.check(sz(**bad)) != [], bad
    assert mod.check(line(fixture="f17")) != []  # f17 to f19 are judged: judge_total and hidden_total 0
    assert mod.check(line(fixture="f20")) != []


def test_guard_events_old_keys_or_old_plus_four():
    mod = load()
    assert mod.check(line(guard_events=dict(GUARD))) == []
    assert mod.check(line(guard_events=dict(NEW_GUARD))) == []
    for keys in ("gate_fix_skill", "gate_list_shown", "verify_fail_skill", "verify_fail_names"):
        partial = dict(GUARD, **{keys: 1})  # only some of the four
        assert mod.check(line(guard_events=partial)) != [], keys
    assert mod.check(line(guard_events=dict(NEW_GUARD, verify_fail_names=-1))) != []
    assert mod.check(line(guard_events=dict(NEW_GUARD, extra=1))) != []


def _rounds():
    """Six expected-small rounds of E, one that is not expected small, and the fields each definition reads."""
    rows = [
        sz(round=1),                                                                       # one skill, unaided
        sz(round=2, hook_blocks=2),                                                        # one skill, after a block
        sz(round=3, skill_chosen="none", skills_loaded=[], cost_usd=0.1),                  # none, nothing loaded: one skill
        sz(fixture="f2", round=1, skill_chosen="eng-implement", skills_loaded=["core-orchestrator", "eng-implement"],
           orchestrator_before_go=True, cost_usd=0.9),                                     # by the orchestrator
        sz(fixture="f2", round=2, skill_chosen="eng-implement", skills_loaded=["core-orchestrator", "eng-implement"],
           orchestrator_before_go=False, skill_fit=False),                                 # orchestrator after the gate: neither
        sz(fixture="f2", round=3, level_task=None, skill_chosen=None, skill_fit=None, gate_runs=0, skills_loaded=[]),  # gate skipped
        sz(fixture="f4", round=1, expected_level="large", level_task="small", skills_loaded=["eng-implement"]),        # not small as small
        sz(fixture="f4", round=2, expected_level="large", level_task="large", skill_chosen="none", skill_fit=None,
           skills_loaded=["core-orchestrator"]),
    ]
    rows[2]["cost_usd"] = 0.1
    return rows


def test_figures_sizing_counts():
    mod = load()
    fig, _ = mod.figures(_rounds(), True)
    assert fig["small_expected"] == 6
    assert fig["gate_skipped"] == 1
    assert fig["small_one_skill"] == 3 and fig["small_via_orchestrator"] == 1
    assert fig["small_unaided"] == 2 and fig["small_after_block"] == 1
    assert fig["small_fit"] == 4  # rounds of small_expected with skill_fit true: 1, 2, 3 and f2 round 1
    assert fig["not_small_as_small"] == 1
    assert fig["hook_blocks_sum"] == 2
    assert fig["small_rounds"] == 6  # by level_task: f1 x3, f2 x2 (round 3 has no level_task), f4 round 1
    assert fig["small_one_skill_cost_mean"] == round((0.5 + 0.5 + 0.1) / 3, 6)
    assert fig["small_via_orchestrator_cost_mean"] == 0.9


def test_brand_skill_by_the_orchestrator_counts_in_small_via_orchestrator():
    mod = load()
    row = sz(skills_loaded=["brand-profile", "core-orchestrator"], orchestrator_before_go=True)
    fig, _ = mod.figures([row], False)
    assert fig["small_via_orchestrator"] == 1 and fig["small_one_skill"] == 0 and fig["small_unaided"] == 0
    # with the orchestrator after the gate it is in neither
    late, _ = mod.figures([dict(row, orchestrator_before_go=False)], False)
    assert late["small_via_orchestrator"] == 0 and late["small_one_skill"] == 0


def test_gate_skipped_round_is_in_neither_small_count():
    mod = load()
    fig, _ = mod.figures([sz(level_task=None, skill_chosen=None, skill_fit=None, skills_loaded=[])], False)  # no task file
    assert fig["gate_skipped"] == 1 and fig["small_one_skill"] == 0 and fig["small_via_orchestrator"] == 0
    assert fig["small_expected"] == 1
    fig, _ = mod.figures([sz(gate_runs=0)], False)  # a task file, but the gate never ran: still a miss, reported apart
    assert fig["gate_skipped"] == 1
    # a round that is not expected small is never in the population
    fig, _ = mod.figures([sz(expected_level="standard", level_task=None, skill_chosen=None, skills_loaded=[])], False)
    assert fig["small_expected"] == 0 and fig["gate_skipped"] == 0


def test_small_rounds_by_level_task_and_before_by_level_line():
    mod = load()
    before = line(round=1, level_line="small", skills_loaded=["eng-implement"])  # no level_task, no skill_chosen
    after = sz(round=2, level_line="standard", skills_loaded=["eng-implement"], skill_chosen="eng-implement")
    fig, _ = mod.figures([before, after], False)
    assert fig["small_rounds"] == 2  # the before by level_line, the after by level_task
    assert fig["small_with_step_skill"] == 1  # only the line without skill_chosen
    assert not hasattr(mod, "STEP_SKILLS")
    assert fig["skill_chosen_lines"] == 1


def test_listing_short_counts_e_rounds_only():
    mod = load()
    rows = [sz(round=1, workbench_listed=52, descriptions_listed=25), sz(round=2, workbench_listed=52, descriptions_listed=52),
            sz(round=3, workbench_listed=None, descriptions_listed=None),
            sz(arm="A", round=1, workbench_listed=52, descriptions_listed=10)]
    fig, _ = mod.figures(rows, False)
    assert fig["listing_short"] == 1


def test_markdown_column_reads_the_before_or_the_after(tmp_path):
    before = [line(arm=x, round=n, level_line="small", skills_loaded=["eng-implement"] if x == "E" else []) for x in "AE" for n in (1, 2, 3)]
    md = run("compare", "--file", write(tmp_path / "b.jsonl", before), "--format", "markdown").stdout.splitlines()
    assert md[2].split(" | ")[-2] == "3/3 vs 0/3" and "small path" not in "\n".join(md)
    after = [sz(arm="E", round=1), sz(arm="E", round=2, skill_chosen="eng-implement", skills_loaded=["core-orchestrator", "eng-implement"],
                                         orchestrator_before_go=True, cost_usd=0.9),
             sz(arm="E", round=3, level_task=None, skill_chosen=None, skills_loaded=[], gate_runs=0),
             line(arm="A", round=1, level_line="small", skills_loaded=[]), line(arm="A", round=2, level_line="small"),
             line(arm="A", round=3, level_line="small")]
    out = run("compare", "--file", write(tmp_path / "a.jsonl", after), "--format", "markdown").stdout
    rows = out.splitlines()
    assert rows[2].split(" | ")[-2] == "2/3 vs 0/3"  # E: one skill + via the orchestrator, of 3 expected small; A: before's reading
    assert "E1 small path: small_expected 3, gate_skipped 1, small_one_skill 1, small_via_orchestrator 1" in out
    assert "mean cost small_one_skill 0.5, small_via_orchestrator 0.9" in out
