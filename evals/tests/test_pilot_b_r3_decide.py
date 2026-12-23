"""Round 3 of the path B pilot: the price of the calls and the rules (evals/pilots/path-b/round-3/). Offline: no model.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_r3_decide.py
"""
from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

ROUND = Path(__file__).resolve().parents[1] / "pilots" / "path-b" / "round-3"


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROUND / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


price = _load("pilot_b_r3_price_under_test", "price.py")
decide = _load("pilot_b_r3_decide_under_test", "decide.py")

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
M = 1_000_000


def request(prompt, output=0, cache_read=0, cache_write=0):
    return {"prompt": prompt, "input": prompt - cache_read - cache_write, "output": output,
            "cache_read": cache_read, "cache_write": cache_write}


def call(model=HAIKU, requests=None, tokens=None, unknown=0, limit=8.0, call_id="c1"):
    if tokens is None:
        tokens = {k: sum(r[k] for r in requests or []) for k in ("input", "output", "cache_read", "cache_write")}
    return {"id": call_id, "model": model, "requests": requests, "limit_usd": limit,
            "tokens": dict(tokens, unknown_responses=unknown)}


# --- 8. prices ---------------------------------------------------------------------------------------------------------------

def test_a_request_of_100000_prompt_tokens_is_at_the_base_price():
    got = price.cost([call(requests=[request(100_000, output=M)])])
    assert got["low"] == got["high"] == pytest.approx(100_000 * 0.1 / M + 0.5)


def test_a_request_of_100001_prompt_tokens_is_at_the_long_price():
    got = price.cost([call(requests=[request(100_001, output=M)])])
    assert got["low"] == got["high"] == pytest.approx(100_001 * 0.5 / M + 2.5)


def test_the_strong_model_has_no_long_price():
    got = price.cost([call(model=SONNET, requests=[request(200_000)])])
    assert got["low"] == got["high"] == pytest.approx(200_000 * 2 / M)


def test_without_requests_low_is_base_and_high_is_long():
    tokens = {"input": M, "output": M, "cache_read": M, "cache_write": M}
    got = price.cost([call(tokens=tokens)])
    assert got["low"] == pytest.approx(0.1 + 0.5 + 0.01 + 0.125)
    assert got["high"] == pytest.approx(0.5 + 2.5 + 0.05 + 0.625)


def test_an_unknown_response_costs_the_dearest_known_request_in_high():
    requests = [request(1000), request(200_000)]
    got = price.cost([call(requests=requests, unknown=2)])
    small, big = 1000 * 0.1 / M, 200_000 * 0.5 / M
    assert got["low"] == pytest.approx(small + big)
    assert got["high"] == pytest.approx(small + big + 2 * big)


def test_both_models_in_one_arm():
    got = price.cost([call(requests=[request(M // 10, output=M)], call_id="a"),
                      call(model=SONNET, requests=[request(1000, output=M)], call_id="b")])
    assert set(got["by_model"]) == {HAIKU, SONNET}
    assert got["by_model"][SONNET]["high"] == pytest.approx(1000 * 2 / M + 10)
    assert got["high"] == pytest.approx(sum(m["high"] for m in got["by_model"].values()))


# --- the lines of the rules --------------------------------------------------------------------------------------------------

PRACTICE, TASKS = decide.RULES["practice"], decide.RULES["tasks"]
ARMS = decide.RULES["arms"]


def line(arm, task, run, stage=2, passed=8, total=8, outcome=None, tokens=1000, questions=0, **extra):
    """A result line whose cost grows with `tokens` (input tokens of one cheap request)."""
    steps = {"done": 3, "total": 3} if arm in ("B", "B+") else None
    got = {"stage": stage, "arm": arm, "task": task, "run": run, "attempt": 1,
           "outcome": outcome or ("completed" if passed == total else "incomplete"),
           "critical": {"passed": passed, "total": total}, "questions": questions, "steps": steps,
           "calls": [call(requests=[request(tokens)], call_id=f"{arm}-{task}-{run}")], "stub": False}
    got.update(extra)
    return got


def rounds_of(arm, per_task, runs, **extra):
    """Lines of stage 2: `per_task` is the completed count of each of the six tasks over `runs` repetitions."""
    out = []
    for task, done in zip(TASKS, per_task):
        out += [line(arm, task, run, passed=8 if run <= done else 0, **extra) for run in range(1, runs + 1)]
    return out


def spread(total, runs):
    """`total` completed runs over the six tasks, as evenly as it goes."""
    return [total // 6 + (1 if i < total % 6 else 0) for i in range(6)]


FREE = [0] * 6


def with_gains(gains):
    """Lines of P+ and H whose gain at the looks 2, 4, ... is `gains`, spread over the tasks."""
    lines, before = [], 0
    for block, gain in enumerate(gains):
        slots = [(task, run) for run in (2 * block + 1, 2 * block + 2) for task in TASKS]
        delta, before = gain - before, gain
        for i, (task, run) in enumerate(slots):
            lines.append(line("P+", task, run, passed=8 if i < -delta else 0))
            lines.append(line("H", task, run, passed=8 if i < delta else 0))
    return lines


# --- 1. each cell of the table of stage 2 ------------------------------------------------------------------------------------

GO_ON = {2: 0, 4: 1, 6: 3}                                       # a gain at each look that decides nothing


@pytest.mark.parametrize("n,gain,expected", [
    (2, -3, "drop"), (2, -2, "go-on"), (2, 12, "go-on"),
    (4, 0, "drop"), (4, 1, "go-on"), (4, 9, "go-on"), (4, 10, "pass"),
    (6, 2, "drop"), (6, 3, "go-on"), (6, 8, "go-on"), (6, 9, "pass"),
    (8, 8, "drop"), (8, 9, "pass"),
])
def test_each_cell_of_the_table(n, gain, expected):
    lines = with_gains([GO_ON[k] for k in (2, 4, 6) if k < n] + [gain])
    got = decide.stage2(lines, ["H"], {"H": {"arm": 18, "pp": 0, "equal": 0}})["arms"]["H"]
    assert got["verdict"] == expected, got
    if expected == "go-on":
        assert got["needs"] == n + 2
    else:
        assert got["look"] == n


# --- 2. the three conditions and the review ----------------------------------------------------------------------------------

def judged(mine, free, n=4, arm_extra=None, reviews="won"):
    lines = rounds_of("P+", free, n) + rounds_of("H", mine, n, **(arm_extra or {}))
    reviews = None if reviews is None else {"H": {"arm": 0, "pp": reviews if isinstance(reviews, int) else 0, "equal": 0}}
    return decide.stage2(lines, ["H"], reviews)["arms"]["H"]


GOOD = ([4, 4, 4, 0, 0, 0], [0, 0, 0, 0, 0, 0])
TWO_TASKS = ([4, 4, 2, 0, 0, 0], [0, 0, 2, 0, 0, 0])                 # gain 8 at 4: not enough on its own
ONE_BEHIND = ([4, 4, 4, 2, 0, 0], [0, 0, 0, 0, 2, 2])


def test_a_pass_holds_all_three():
    assert judged([4, 4, 4, 0, 0, 0], FREE)["verdict"] == "pass"


@pytest.mark.parametrize("mine,free,extra", [
    ([4, 4, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0], None),                                   # ahead in 2 tasks only
    ([4, 4, 4, 4, 0, 0], [0, 0, 0, 0, 1, 1], None),                                   # behind in 2 tasks
    ([4, 4, 4, 0, 0, 0], [0, 0, 0, 0, 0, 0], {"tokens": 5001}),                       # cost over 5 times
    ([4, 4, 4, 0, 0, 0], [0, 0, 0, 0, 0, 0], {"questions": 3}),                       # median questions over 2
])
def test_each_condition_alone(mine, free, extra, monkeypatch):
    if sum(mine) - sum(free) < 10:
        monkeypatch.setitem(decide.RULES["pass_at_least"], 4, 8)
    got = judged(mine, free, 4, extra)
    assert got["verdict"] == "go-on" and got["needs"] == 6
    lines = rounds_of("P+", [x * 2 for x in free], 8) + rounds_of("H", [x * 2 for x in mine], 8, **(extra or {}))
    monkeypatch.setitem(decide.RULES["pass_at_least"], 4, 99)
    monkeypatch.setitem(decide.RULES["pass_at_least"], 6, 99)
    last = decide.stage2(lines, ["H"])["arms"]["H"]
    assert last["verdict"] == "drop" and last["look"] == 8


def test_cost_of_five_times_and_two_questions_pass():
    assert judged([4, 4, 4, 0, 0, 0], FREE, 4, {"tokens": 5000, "questions": 2})["verdict"] == "pass"


def test_the_review_at_12_and_13():
    assert judged([4, 4, 4, 0, 0, 0], FREE, reviews=None)["verdict"] == "review"
    assert judged([4, 4, 4, 0, 0, 0], FREE, reviews=12)["verdict"] == "pass"
    got = judged([4, 4, 4, 0, 0, 0], FREE, reviews=13)
    assert got["verdict"] == "drop" and got["look"] == 4


def test_an_arm_keeps_its_verdict():
    early = rounds_of("P+", FREE, 4) + rounds_of("H", [4, 4, 4, 0, 0, 0], 4)
    later = [line(a, t, r, passed=0 if a == "H" else 8) for a in ("P+", "H") for t in TASKS for r in range(5, 9)]
    got = decide.stage2(early + later, ["H"])["arms"]["H"]
    assert got["verdict"] == "review" and got["look"] == 4


# --- 3. the free model is enough ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("done,enough", [(10, False), (11, True), (12, True)])
def test_the_free_model_is_enough(done, enough):
    got = decide.stage2(rounds_of("P+", spread(done, 2), 2), ["H", "B+"])
    assert got["enough"] is enough
    if enough:
        assert got["answer"] == "the free model is enough" and decide.next_block(got) is None
    else:
        assert decide.next_block(got) == (["H", "B+", "S"], 1, 2)


def test_the_blocks():
    assert decide.next_block(decide.stage2([], ["H"])) == (["P+"], 1, 2)
    lines = rounds_of("P+", [0] * 6, 2) + rounds_of("H", [1] * 6, 2) + rounds_of("S", [0] * 6, 2)
    assert decide.next_block(decide.stage2(lines, ["H"])) == (["P+", "H"], 3, 4)
    lines += [line("P+", t, r, passed=0) for t in TASKS for r in (3, 4)]
    assert decide.next_block(decide.stage2(lines, ["H"])) == (["H"], 3, 4)


# --- 4. both pass ------------------------------------------------------------------------------------------------------------

def both(h, b, n_h=4, n_b=4, h_extra=None, b_extra=None, s=(0,) * 6):
    free = [0] * 6
    lines = rounds_of("P+", free, max(n_h, n_b)) + rounds_of("H", h, n_h, **(h_extra or {}))
    lines += rounds_of("B+", b, n_b, **(b_extra or {})) + rounds_of("S", list(s), 2)
    won = {"arm": 18, "pp": 0, "equal": 0}
    return decide.stage2(lines, ["H", "B+"], {"H": won, "B+": won})


def test_both_pass_a_difference_of_4():
    got = both([4, 4, 4, 0, 0, 0], [4, 4, 4, 4, 0, 0], h_extra={"tokens": 10})
    assert got["winner"] == "B+" and got["answer"] == "keep path B"


def test_both_pass_a_difference_of_3_takes_the_cheaper():
    got = both([4, 4, 4, 0, 0, 0], [4, 4, 4, 3, 0, 0], h_extra={"tokens": 10})
    assert got["winner"] == "H" and got["answer"] == "drop path B, keep H"


def test_both_pass_equal_cost_takes_more_completed_then_the_other():
    assert both([4, 4, 4, 0, 0, 0], [4, 4, 4, 1, 0, 0])["winner"] == "B+"
    assert both([4, 4, 4, 0, 0, 0], [4, 4, 4, 0, 0, 0])["winner"] == "H"


def test_both_pass_at_different_looks_compares_the_repetitions_both_have():
    # H passes at 4 with 12; B+ passes at 6, with 12 in its first 4 repetitions and 18 in all
    h = rounds_of("H", [4, 4, 4, 0, 0, 0], 4, tokens=10)
    b = [line("B+", t, r, passed=8 if i < 3 else 0) for i, t in enumerate(TASKS) for r in range(1, 7)]
    for x in b:
        if x["run"] == 4 and x["task"] == TASKS[2]:
            x.update(outcome="incomplete")                                          # 11 at 4: gain 11, a pass at 4
    lines = rounds_of("P+", [0] * 6, 6) + h + b + rounds_of("S", [0] * 6, 2)
    won = {"arm": 18, "pp": 0, "equal": 0}
    got = decide.stage2(lines, ["H", "B+"], {"H": won, "B+": won})
    assert got["winner"] == "H"


def test_one_passes_and_the_other_goes_on_is_not_final():
    got = both([4, 4, 4, 0, 0, 0], [1, 1, 1, 0, 0, 0])
    assert not got["final"] and decide.next_block(got) == (["P+", "B+"], 5, 6)


def test_no_arm_passed_says_s_against_p_plus():
    got = decide.stage2(rounds_of("P+", [1] * 6, 4) + rounds_of("H", [0] * 6, 4) + rounds_of("S", [2] * 6, 2), ["H"])
    assert got["answer"] == "drop path B, improve the skills"
    assert got["notes"][0].startswith("S completed 12 of 12, cost ") and "P+ completed 6 of 12" in got["notes"][0]


# --- 5. stage 1 --------------------------------------------------------------------------------------------------------------

def stage1_lines(scores=None, tokens=None, compiles=3, s_done=3):
    """Stage 1: `scores` is the critical checks passed of 100 for each arm (default 50)."""
    scores, tokens = scores or {}, tokens or {}
    out = []
    for arm in ARMS:
        for i, task in enumerate(PRACTICE):
            for run in range(1, decide.RULES["runs_of"].get(arm, 3) + 1):
                got = line(arm, task, run, stage=1, passed=scores.get(arm, 50), total=100, tokens=tokens.get(arm, 1000),
                           outcome="completed" if arm == "S" and run <= s_done else "incomplete")
                if arm in ("B", "B+"):
                    got["steps"] = {"done": 0, "total": 4 if i < compiles else 0}
                out.append(got)
    return out


def test_the_tie_goes_to_the_cheaper():
    got = decide.stage1(stage1_lines({"C": 80, "H": 75}, {"H": 10}))
    assert got["other"] == "H"                                     # exactly 0.05 below is a tie
    assert decide.stage1(stage1_lines({"C": 80, "H": 74}, {"H": 10}))["other"] == "C"


def test_equal_cost_takes_the_higher_score_then_the_order():
    assert decide.stage1(stage1_lines({"C": 76, "H": 80}))["other"] == "H"
    assert decide.stage1(stage1_lines({"C": 80, "H": 80, "D": 80, "K": 80}))["other"] == "C"
    assert decide.stage1(stage1_lines({"K": 80, "H": 80, "D": 80}))["other"] == "K"
    assert decide.stage1(stage1_lines({"H": 80, "D": 80}))["other"] == "H"


def test_k_l_and_h_send_k():
    got = decide.stage1(stage1_lines({"K": 85, "L": 75, "H": 78}))
    assert got["other"] == "K" and got["arms"] == ["P+", "K", "B+"]
    assert "H with 0.780" in got["sentences"]["other"] and "S1, S2, S3" in got["sentences"]["other"]


def test_l_needs_five_hundredths():
    assert decide.stage1(stage1_lines({"K": 80, "L": 85}))["other"] == "L"
    assert decide.stage1(stage1_lines({"K": 80, "L": 84}))["other"] == "K"


def test_the_best_goes_on_even_below_p_plus():
    assert decide.stage1(stage1_lines({"P+": 99, "D": 60}))["other"] == "D"


def test_b_plus_and_the_opus_reference():
    assert "B+" in decide.stage1(stage1_lines(compiles=1))["arms"]
    got = decide.stage1(stage1_lines(compiles=0, s_done=1))
    assert "B+" not in got["arms"] and got["opus_reference"] is True
    assert decide.stage1(stage1_lines(s_done=2))["opus_reference"] is False


def test_b_plus_line_of_stage_2():
    assert decide.b_plus_line([]) == (True, "B+ goes on: no lines of stage 1 in this file")
    assert decide.b_plus_line(stage1_lines(compiles=1)) == (True, "B+ goes on: B compiled in 1 of 3 runs of stage 1")
    assert decide.b_plus_line(stage1_lines(compiles=0))[0] is False


# --- 6. S against a passing arm ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("arm_done,s_done,s_tokens,expected", [
    (6, 6, 100, True),           # equal count, S cheaper (5 times the price of the model: 100 tokens of it)
    (6, 6, 2000, False),         # equal count, S dearer
    (6, 5, 10, False),           # fewer completed
    (6, 0, 10, False),           # S none
    (0, 0, 10, False),
    (0, 1, 100000, True),        # the arm none
])
def test_strong_alone(arm_done, s_done, s_tokens, expected):
    lines = rounds_of("H", spread(arm_done, 2), 2) + rounds_of("S", spread(s_done, 2), 2, tokens=s_tokens)
    assert decide.strong_alone(lines, "H") is expected


def test_strong_alone_answers_and_the_close_note():
    got = both([4, 4, 4, 0, 0, 0], [0] * 6, s=(2, 2, 2, 0, 0, 0))
    assert got["answer"] == "the strong model alone is better: use it, build no process"
    close = decide.stage2(rounds_of("P+", [0] * 6, 4) + rounds_of("H", [4, 4, 4, 0, 0, 0], 4)
                          + rounds_of("S", [2, 2, 0, 0, 0, 0], 2, tokens=10), ["H"], {"H": {"arm": 1, "pp": 0, "equal": 0}})
    assert close["answer"] == "drop path B, keep H" and decide.CLOSE_NOTE in close["notes"]


def test_the_opposite_cost_that_changes_the_answer_is_printed():
    # no requests: low is the base price, high the long one, five times as much
    lines = rounds_of("P+", [0] * 6, 4)
    for x in rounds_of("H", [4, 4, 4, 0, 0, 0], 4) + rounds_of("S", [2, 2, 2, 2, 2, 2], 2):
        tokens = {"input": 1000 if x["arm"] == "H" else 100}
        lines.append(dict(x, calls=[call(tokens=tokens, call_id=f"{x['arm']}-{x['task']}-{x['run']}")]))
    got = decide.stage2(lines, ["H"], {"H": {"arm": 1, "pp": 0, "equal": 0}})
    assert got["answer"] == "the strong model alone is better: use it, build no process"
    assert not any("taken the other way" in n for n in got["notes"])
    for x in lines:
        if x["arm"] == "S":
            x["calls"] = [call(tokens={"input": 500}, call_id=f"{x['arm']}-{x['task']}-{x['run']}")]
    got = decide.stage2(lines, ["H"], {"H": {"arm": 1, "pp": 0, "equal": 0}})
    assert got["answer"] == "drop path B, keep H"
    assert any("taken the other way" in n and "the strong model alone" in n for n in got["notes"])


# --- 7. the lines that are read ----------------------------------------------------------------------------------------------

def test_a_missing_and_a_doubled_repetition():
    whole = stage1_lines()
    assert decide.stage1(whole)
    with pytest.raises(decide.RuleError, match="expected"):
        decide.stage1(whole[:-1])
    with pytest.raises(decide.RuleError, match="doubled"):
        decide.stage1(whole + whole[-1:])
    with pytest.raises(decide.RuleError, match="expected"):
        decide.stage1(whole + [dict(whole[-1], run=9)])
    lines = rounds_of("P+", [0] * 6, 2)
    with pytest.raises(decide.RuleError, match="missing"):
        decide.stage2(lines[:-1], ["H"])
    with pytest.raises(decide.RuleError, match="doubled"):
        decide.stage2(lines + lines[:1], ["H"])
    with pytest.raises(decide.RuleError, match="not of stage 2"):
        decide.stage2(lines + [line("P+", "S1", 1)], ["H"])


def test_lines_that_are_not_read():
    whole = stage1_lines()
    noise = [dict(whole[0], outcome="infrastructure"), dict(whole[0], stage="trial"), line("P", "S1", 1, stage=2)]
    assert decide.stage1(whole + noise)["scores"] == decide.stage1(whole)["scores"]
    stubbed = [dict(x, stub=True) for x in whole]
    with pytest.raises(decide.RuleError, match="stub"):
        decide.stage1(stubbed)
    assert decide.stage1(stubbed, stub=True)
    with pytest.raises(decide.RuleError, match="no lines"):
        decide.stage1(whole, practice=("S1", "S2", "S4"))


def test_runs_of():
    assert decide.parse_runs_of("B=1,B+=1,*=5")["*"] == 5
    with pytest.raises(decide.RuleError):
        decide.parse_runs_of("Z=1")


# --- the review --------------------------------------------------------------------------------------------------------------

def test_load_review():
    sides = {"arm": "H", "pairs": {f"pair-{i:02d}": {"A": "H", "B": "P+"} for i in range(1, 19)}}
    answers = {name: "B" if i < 13 else ("A" if i < 16 else "equal") for i, name in enumerate(sides["pairs"])}
    assert decide.load_review("H", answers, sides) == {"arm": 3, "pp": 13, "equal": 2}
    with pytest.raises(decide.RuleError):
        decide.load_review("H", dict(list(answers.items())[:17]), sides)
    with pytest.raises(decide.RuleError):
        decide.load_review("B+", answers, sides)


# --- the command -------------------------------------------------------------------------------------------------------------

def test_the_command_prints_the_next_block_and_no_task_in_stage_2(tmp_path, capsys):
    results = tmp_path / "runs.jsonl"
    results.write_text("".join(json.dumps(x) + "\n" for x in rounds_of("P+", [1] * 6, 2)))
    assert decide.main(["--results", str(results), "--stage", "2", "--other", "H"]) == 0
    out = capsys.readouterr().out
    assert (f"--out {tmp_path} --stage 2 --arms H,B+,S --tasks L1,L2,L3,L4,L5,L6 --runs 1-2 --resume") in out
    assert "L1:" not in out and "B+ goes on: no lines of stage 1" in out
    results.write_text("".join(json.dumps(x) + "\n" for x in stage1_lines()))
    assert decide.main(["--results", str(results), "--stage", "1"]) == 0
    assert "--stage 2 --arms P+ --tasks L1,L2,L3,L4,L5,L6 --runs 1-2 --resume" in capsys.readouterr().out
    assert decide.main(["--results", str(results), "--stage", "2"]) == 2


# --- 12. the rule as simulated -----------------------------------------------------------------------------------------------

def simulate(rng, rates, rounds):
    """How often each arm passes, with cost, questions and review met."""
    passed = {a: 0 for a in rates if a != "P+"}
    won = {a: {"arm": 18, "pp": 0, "equal": 0} for a in passed}
    base = {a: {(t, r): line(a, t, r) for t in TASKS for r in range(1, 9)} for a in rates}
    for _ in range(rounds):
        jobs = {a: {k: {**x, "outcome": "completed" if rng.random() < rates[a] else "incomplete", "calls": []}
                    for k, x in base[a].items()} for a in rates}
        if decide.completed(decide.first(jobs["P+"], 2)) >= decide.RULES["enough"]:
            continue
        for a in passed:
            passed[a] += decide.look(jobs[a], jobs["P+"], 8, 8, won[a])["verdict"] == "pass"
    return {a: n / rounds for a, n in passed.items()}


def test_the_rule_as_simulated_with_equal_arms():
    got = simulate(random.Random(3), {"P+": 0.5, "H": 0.5, "B+": 0.5}, 2000)
    assert all(0.03 <= share <= 0.07 for share in got.values()), got


def test_the_rule_as_simulated_with_one_better_arm():
    got = simulate(random.Random(3), {"P+": 0.5, "H": 0.75}, 2000)
    assert 0.72 <= got["H"] <= 0.82, got


# --- the side of each cost a rule uses ---------------------------------------------------------------------------------------

def without_requests(lines, arm, tokens):
    """The lines of `arm` with calls whose low (base price) and high (long price, five times as much) differ."""
    for x in lines:
        if x["arm"] == arm:
            x["calls"] = [call(tokens={"input": tokens}, call_id=f"{arm}-{x['task']}-{x['run']}")]
    return lines


def test_five_times_takes_the_arm_high_and_p_plus_low():
    # P+ low is 1000 base units a run; the arm may reach 5000: 1000 tokens at the long price, and 1001 are over
    for tokens, expected in ((1000, "pass"), (1001, "go-on")):
        lines = rounds_of("P+", [0] * 6, 4) + rounds_of("H", [4, 4, 4, 0, 0, 0], 4)
        lines = without_requests(without_requests(lines, "P+", 1000), "H", tokens)
        got = decide.stage2(lines, ["H"], {"H": {"arm": 1, "pp": 0, "equal": 0}})["arms"]["H"]
        assert got["verdict"] == expected, tokens


def test_the_tie_of_stage_1_takes_the_high_cost():
    # C has a lower low than H (400 against 1000 base units) and a higher high (2000 against 1000)
    lines = stage1_lines({"C": 80, "H": 80})
    without_requests(lines, "C", 400)
    assert decide.stage1(lines)["other"] == "H"


def test_both_pass_takes_the_high_cost():
    free, mine = [0] * 6, [4, 4, 4, 0, 0, 0]
    lines = rounds_of("P+", free, 4) + rounds_of("H", mine, 4) + rounds_of("B+", mine, 4, tokens=3000)
    lines += rounds_of("S", free, 2)
    without_requests(lines, "H", 800)                     # low 800, high 4000 base units; B+ 3000 both
    won = {"arm": 18, "pp": 0, "equal": 0}
    assert decide.stage2(lines, ["H", "B+"], {"H": won, "B+": won})["winner"] == "B+"


def test_both_pass_at_different_looks_does_not_read_the_later_repetitions():
    # H passes at 4 with 12 and stops; B+ has 9 at 4, goes on, and passes at 6 with 21
    h = rounds_of("H", [4, 4, 4, 0, 0, 0], 4, tokens=10)
    b = [line("B+", t, r, passed=8 if (i < 3 and r <= 3) or r >= 5 else 0)
         for i, t in enumerate(TASKS) for r in range(1, 7)]
    lines = rounds_of("P+", [0] * 6, 6) + h + b + rounds_of("S", [0] * 6, 2)
    won = {"arm": 18, "pp": 0, "equal": 0}
    got = decide.stage2(lines, ["H", "B+"], {"H": won, "B+": won})
    assert (got["arms"]["H"]["look"], got["arms"]["B+"]["look"]) == (4, 6)
    assert got["winner"] == "H"                          # 12 against 9 of the 4 both have: the cheaper


@pytest.mark.parametrize("arm_done,s_done,s_tokens,close", [
    (6, 4, 100, True),       # 2 behind, cheaper per job
    (7, 4, 100, False),      # 3 behind
    (6, 4, 0, True),
])
def test_the_close_note_at_two_jobs(arm_done, s_done, s_tokens, close):
    lines = rounds_of("H", spread(arm_done, 2), 2) + rounds_of("S", spread(s_done, 2), 2, tokens=s_tokens)
    figures = decide.strong_figures(lines, "H", "low", "high")
    assert decide.came_close(figures) is close


def test_the_close_note_needs_a_cheaper_s():
    assert not decide.came_close({"s": {"done": 4, "per_job": 1.0}, "arm": {"done": 6, "per_job": 1.0}})


def test_an_unknown_response_without_requests_costs_the_limit_in_high():
    got = price.cost([call(tokens={"input": 1000}, unknown=1, limit=2.0)])
    assert got["low"] == pytest.approx(1000 * 0.1 / M) and got["high"] == 2.0
    assert price.cost([call(requests=[], tokens={}, unknown=1, limit=2.0)])["high"] == 2.0
    assert price.cost([call(tokens={"input": 10 * M}, unknown=1, limit=2.0)])["high"] == pytest.approx(5.0)


# --- requests that show less than the tokens ---------------------------------------------------------------------------------

def short_call(requests, **extra):
    """A call whose tokens are the sum of the requests plus `extra`."""
    tokens = {k: sum(r[k] for r in requests) + extra.get(k, 0) for k in ("input", "output", "cache_read", "cache_write")}
    return call(requests=requests, tokens=tokens)


def test_only_the_output_short_without_a_long_request():
    got = short_call([request(50_000, output=1)] * 20, output=59_980)
    known = 20 * (50_000 * 0.1 + 0.5) / M
    assert price.difference(got) == "output"
    cost = price.cost([got])
    assert cost["low"] == cost["high"] == pytest.approx(known + 59_980 * 0.5 / M)
    assert cost["low"] == pytest.approx(0.13)


def test_only_the_output_short_with_a_long_request():
    cost = price.cost([short_call([request(200_000)], output=M)])
    assert cost["low"] == pytest.approx(0.1 + 0.5) and cost["high"] == pytest.approx(0.1 + 2.5)


def test_a_whole_request_missing():
    got = short_call([request(1000)], input=M, output=M)
    cost, known = price.cost([got]), 1000 * 0.1 / M
    assert price.difference(got) == "missing"
    assert cost["low"] == pytest.approx(known + 0.1 + 0.5) and cost["high"] == pytest.approx(known + 0.5 + 2.5)


def test_requests_above_the_tokens_are_kept():
    got = call(requests=[request(1000, output=10)], tokens={"input": 5, "output": 0})
    assert price.difference(got) is None
    assert price.cost([got])["low"] == pytest.approx((1000 * 0.1 + 10 * 0.5) / M)


# --- the 5-times rule with the other costs -----------------------------------------------------------------------------------

def test_the_5_times_rule_with_the_other_costs_is_a_line():
    # P+ has no requests (low 1000, high 5000 base units); H is at 6000: over 5 times the low, under 5 times the high
    lines = rounds_of("P+", [0] * 6, 8) + rounds_of("H", [8, 8, 8, 0, 0, 0], 8, tokens=6000) + rounds_of("S", [0] * 6, 2)
    lines = without_requests(lines, "P+", 1000)
    got = decide.stage2(lines, ["H"])
    assert got["arms"]["H"]["verdict"] == "drop"
    assert ("H at 4 repetitions: with the costs taken the other way (the arm low, P+ high), the 5-times rule would be met."
            in got["notes"])
