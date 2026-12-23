#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The rules of round 3 of the path B pilot: stage 1 chooses the arm that goes on, stage 2 gives the answer. Standard library
only, Python 3.9. The rule functions read no file; no model is called.

  stage1(lines, runs_of=None, practice=PRACTICE, stub=False)   the arms that go on, every score and cost, one sentence a choice
  stage2(lines, arms, reviews=None, stub=False)                one verdict per arm against P+, and the answer when it is final
  nearly_notes(raw_lines, result)                              the notes about nearly completed runs
  strong_alone(lines, arm, arm_side="low", s_side="high")      whether S did at least as well as the arm for no more per job
  next_block(result)                                           the arms and repetitions the next drive.py command needs
  load_review(arm, answers, sides)                             the blind review's answers as counts

Usage:
  python3 evals/pilots/path-b/round-3/decide.py --results <runs.jsonl> --stage 1|2 [--runs-of "B=1,B+=1,*=3"]
      [--practice S1,S2,S3] [--other C] [--stub] [--reviews <arm>=<answers.json>,<sides.json>]...

Only the lines of --stage are read, never one with outcome "infrastructure". A missing or doubled repetition is an error.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import statistics
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("pilot_b_r3_price", os.path.join(HERE, "price.py"))
price = importlib.util.module_from_spec(_spec)
sys.modules["pilot_b_r3_price"] = price
_spec.loader.exec_module(price)

# Every number of the rules, and the choices they make.
RULES = {
    "arms": ("P", "P+", "C", "K", "L", "H", "D", "B", "B+", "S"),
    "practice": ("S1", "S2", "S3"),
    "tasks": ("L1", "L2", "L3", "L4", "L5", "L6"),
    "runs_of": {"B": 1, "B+": 1, "*": 3},
    # stage 1
    "l_over_k": Fraction(5, 100),            # L instead of K when its score is at least this far above
    "close": Fraction(5, 100),               # `other`: the cheapest of those within this of the highest score
    "tie_order": ("C", "K", "L", "H", "D"),  # equal cost and score: the simpler to build first
    "others": ("C", "H", "D"),               # beside the winner of K and L
    # stage 2
    "enough": 11,                            # P+ completed of its first 12: all stop
    "looks": (2, 4, 6, 8),
    "drop_at_most": {2: -3, 4: 0, 6: 2, 8: 8},
    "pass_at_least": {2: None, 4: 10, 6: 9, 8: 9},
    "added": "H",                            # the arm added after stage 1, with its own two tables (RULE.md, section 11)
    "added_pass_at_least": {2: None, 4: 11, 6: 10, 8: 10},
    "added_drop_at_most": {2: -3, 4: 0, 6: 2, 8: 9},
    "pass_order": ("C", "H", "B+"),          # equal cost and completed runs: the first of these wins
    "nearly_tenth": 10,                      # nearly completed: at most one critical check in this many failed
    "tasks_ahead": 3,
    "tasks_behind": 1,
    "cost_times": 5,
    "median_questions": 2,
    "pairs": 18,
    "pp_preferred_most": 12,
    "both_pass_close": 3,
    "strong_reps": 2,
    "strong_close": 2,                       # S at most this many jobs behind, and cheaper: the note
    # which cost a rule uses: (of the arm, of the other side)
    "five_times_cost": ("high", "low"),      # the arm, P+
    "tie_cost": ("high", "high"),            # the tie of stage 1, and "both pass, the cheaper"
    "strong_cost": ("low", "high"),          # the arm, S
    "usd_places": 9,                         # costs are compared with float noise rounded away
}
CLOSE_NOTE = ("The strong model alone came close for less money. Run it on all repetitions before building.")
ENOUGH = "the free model is enough"
STRONG = "the strong model alone is better: use it, build no process"
KEEP = "keep path B"
DROP_KEEP = "drop path B, keep {}"
NONE_PASSED = "drop path B, improve the skills"
DRIVE = "python3 evals/pilots/path-b/round-3/drive.py"


class RuleError(ValueError):
    """The lines cannot be judged."""


# --- the lines -------------------------------------------------------------------------------------------------------------

def select(lines: list, stage: int, stub: bool = False) -> list:
    """The lines of the stage that a rule reads: none with outcome "infrastructure", no stub unless stub, none doubled."""
    got = [x for x in lines if x.get("stage") == stage and type(x.get("stage")) is int
           and x.get("outcome") != "infrastructure"]
    if not stub and any(x.get("stub") for x in got):
        raise RuleError("stub lines are refused without --stub")
    seen = set()
    for x in got:
        key = (x["arm"], x["task"], x["run"])
        if key in seen:
            raise RuleError(f"doubled repetition: arm {key[0]}, task {key[1]}, run {key[2]}")
        seen.add(key)
    return got


def by_job(lines: list, arm: str) -> dict:
    return {(x["task"], x["run"]): x for x in lines if x["arm"] == arm}


def completed(lines) -> int:
    return sum(1 for x in lines if x["outcome"] == "completed")


def score_of(line: dict) -> Fraction:
    total = line["critical"]["total"]
    if not total:
        raise RuleError(f"no critical check: arm {line['arm']}, task {line['task']}, run {line['run']}")
    return Fraction(line["critical"]["passed"], total)


def usd(lines, side: str) -> float:
    return sum(price.cost(x["calls"])[side] for x in lines)


def _round(x: float) -> float:
    return round(x, RULES["usd_places"])


def task_mean(lines: list, value):
    """The mean per task, then the mean of the tasks."""
    tasks = {}
    for x in lines:
        tasks.setdefault(x["task"], []).append(value(x))
    means = [sum(v) / len(v) for _, v in sorted(tasks.items())]
    return sum(means) / len(means)


def compiled(line: dict) -> bool:
    steps = line.get("steps")
    if not isinstance(steps, dict) or "total" not in steps:
        raise RuleError(f"a line of arm B without steps.total: task {line['task']}, run {line['run']}")
    return steps["total"] > 0


# --- stage 1 ---------------------------------------------------------------------------------------------------------------

def parse_runs_of(text=None) -> dict:
    if not text:
        return dict(RULES["runs_of"])
    got = {}
    for part in text.split(","):
        arm, _, number = part.partition("=")
        if arm not in RULES["arms"] + ("*",) or not number.isdigit() or int(number) < 1:
            raise RuleError(f"--runs-of: {part!r} is not <arm>=<number>")
        got[arm] = int(number)
    return got


def by_cost(scores: dict):
    """The sentence that stage 1 chose by cost (RULE.md, section 6), or None: the scores of C, H, D and the winner of K and L
    are all within `close` of each other."""
    loop = "L" if scores["L"] - scores["K"] >= RULES["l_over_k"] else "K"
    four = (loop,) + RULES["others"]
    values = [scores[a] for a in four]
    if max(values) - min(values) > RULES["close"]:
        return None
    return (f"Stage 1 chose by cost: the scores of {', '.join(four[:-1])} and {four[-1]} are all within "
            f"{float(RULES['close']):.2f} ({float(min(values)):.3f} to {float(max(values)):.3f}).")


def stage1(lines: list, runs_of=None, practice=None, stub: bool = False) -> dict:
    practice = tuple(practice or RULES["practice"])
    runs_of = dict(runs_of or RULES["runs_of"])
    got = [x for x in select(lines, 1, stub) if x["task"] in practice]
    for task in practice:
        if not any(x["task"] == task for x in got):
            raise RuleError(f"practice task {task} has no lines")
    mine = {arm: [x for x in got if x["arm"] == arm] for arm in RULES["arms"]}
    for arm in RULES["arms"]:
        if arm not in runs_of and "*" not in runs_of:
            raise RuleError(f"--runs-of says nothing of arm {arm}")
        wanted = set(range(1, runs_of.get(arm, runs_of.get("*", 0)) + 1))
        for task in practice:
            have = {x["run"] for x in mine[arm] if x["task"] == task}
            if have != wanted:
                raise RuleError(f"arm {arm}, task {task}: repetitions {sorted(have)}, expected {sorted(wanted)}")
    scores = {arm: task_mean(mine[arm], score_of) for arm in RULES["arms"]}
    costs = {arm: {side: task_mean(mine[arm], lambda x, s=side: price.cost(x["calls"])[s]) for side in ("low", "high")}
             for arm in RULES["arms"]}
    on = ", ".join(practice)
    loop = "L" if scores["L"] - scores["K"] >= RULES["l_over_k"] else "K"
    sentences = {"loop": f"K or L: {loop} goes to the next choice (K {float(scores['K']):.3f}, L {float(scores['L']):.3f}; "
                         f"L needs to be {float(RULES['l_over_k']):.2f} above K)."}
    four = (loop,) + RULES["others"]
    best = max(scores[a] for a in four)
    near = [a for a in four if best - scores[a] <= RULES["close"]]
    side = RULES["tie_cost"][0]
    other = min(near, key=lambda a: (_round(costs[a][side]), -scores[a], RULES["tie_order"].index(a)))
    second = max((a for a in four if a != other), key=lambda a: (scores[a], -RULES["tie_order"].index(a)))
    sentences["other"] = (f"other: {other} goes on with score {float(scores[other]):.3f}; the best of the other three is "
                          f"{second} with {float(scores[second]):.3f}, {float(abs(scores[other] - scores[second])):.3f} "
                          f"apart; chosen on the kinds of work of {on}.")
    if by_cost(scores):
        sentences["cost"] = by_cost(scores)
    sentences["P+"] = "P+ always goes on."
    b_runs = mine["B"]
    n = sum(1 for x in b_runs if compiled(x))
    plus = n > 0
    sentences["B+"] = (f"B+ goes on: B compiled in {n} of {len(b_runs)} runs of stage 1" if plus else
                       f"B+ is dropped: B compiled in 0 of {len(b_runs)} runs of stage 1")
    s_done = completed(mine["S"])
    opus = 2 * s_done < len(mine["S"])
    sentences["opus_reference"] = (f"opus_reference: {'yes' if opus else 'no'} (S completed {s_done} of {len(mine['S'])} "
                                   f"runs); a line of the report only.")
    return {"arms": ["P+", other] + (["B+"] if plus else []), "other": other, "scores": scores, "costs": costs,
            "sentences": sentences, "opus_reference": opus}


def b_plus_line(lines: list, stub: bool = False) -> tuple:
    """(B+ goes on, the sentence) for stage 2, from the lines of stage 1 of the same file."""
    b = [x for x in select(lines, 1, stub) if x["arm"] == "B"]
    if not b:
        return True, "B+ goes on: no lines of stage 1 in this file"
    n = sum(1 for x in b if compiled(x))
    if n:
        return True, f"B+ goes on: B compiled in {n} of {len(b)} runs of stage 1"
    return False, f"B+ is dropped: B compiled in 0 of {len(b)} runs of stage 1"


# --- stage 2 ---------------------------------------------------------------------------------------------------------------

def repetitions(jobs: dict, arm: str) -> int:
    """How many whole repetitions of the six tasks the arm has; a repetition with only some of them, or a gap, is an error."""
    tasks = set(RULES["tasks"])
    runs = {}
    for task, run in jobs:
        runs.setdefault(run, set()).add(task)
    for run in range(1, max(runs, default=0) + 1):
        if runs.get(run) != tasks:
            raise RuleError(f"arm {arm}: repetition {run} is missing for {', '.join(sorted(tasks - runs.get(run, set())))}")
    return len(runs)


def first(jobs: dict, n: int) -> list:
    return [x for (_, run), x in sorted(jobs.items()) if run <= n]


def cheap_enough(arm: list, free: list, arm_side: str, free_side: str) -> bool:
    """The 5-times rule."""
    return _round(usd(arm, arm_side)) <= _round(RULES["cost_times"] * usd(free, free_side))


def conditions(arm: list, free: list) -> dict:
    """The three conditions beside the gain, over the same repetitions of both."""
    ahead = behind = 0
    for task in RULES["tasks"]:
        diff = completed(x for x in arm if x["task"] == task) - completed(x for x in free if x["task"] == task)
        ahead += diff > 0
        behind += diff < 0
    return {"tasks": ahead >= RULES["tasks_ahead"] and behind <= RULES["tasks_behind"],
            "cost": cheap_enough(arm, free, *RULES["five_times_cost"]),
            "questions": statistics.median(x["questions"] for x in arm) <= RULES["median_questions"]}


def tables(name: str) -> tuple:
    """(drop at most, gain for a pass) of an arm."""
    if name == RULES["added"]:
        return RULES["added_drop_at_most"], RULES["added_pass_at_least"]
    return RULES["drop_at_most"], RULES["pass_at_least"]


def look(arm: dict, free: dict, have: int, have_free: int, review, name: str) -> dict:
    """The verdict of one arm: the looks in order, up to the first drop, pass or review. "other_cost" lists the looks at which
    the 5-times rule would turn out differently with the sides of the costs swapped (information: the verdict does not)."""
    flips, (drop_at_most, pass_at_least) = [], tables(name)
    for n in RULES["looks"]:
        if have < n or have_free < n:
            return {"verdict": "go-on", "needs": n, "runs": have * len(RULES["tasks"]), "other_cost": flips}
        a, f = first(arm, n), first(free, n)
        out = {"look": n, "runs": len(a), "gain": completed(a) - completed(f), "other_cost": flips}
        if out["gain"] <= drop_at_most[n]:
            return dict(out, verdict="drop")
        bar = pass_at_least[n]
        if bar is not None and out["gain"] >= bar:
            met = conditions(a, f)
            out["conditions"] = met
            swapped = cheap_enough(a, f, *reversed(RULES["five_times_cost"]))
            if swapped != met["cost"]:
                flips.append((n, swapped))
            if all(met.values()):
                if review is None:
                    return dict(out, verdict="review")
                lost = review["pp"] > RULES["pp_preferred_most"]
                return dict(out, verdict="drop" if lost else "pass")
            if n == RULES["looks"][-1]:
                return dict(out, verdict="drop")
    raise RuleError(f"no verdict at {RULES['looks'][-1]} repetitions")  # unreachable with the table above


def strong_figures(lines: list, arm: str, arm_side: str, s_side: str) -> dict:
    """S and the arm on the first repetitions of the six tasks."""
    n = RULES["strong_reps"]
    out = {}
    for name, side, key in (("S", s_side, "s"), (arm, arm_side, "arm")):
        jobs = by_job(lines, name)
        mine = first(jobs, n)
        if len(mine) != n * len(RULES["tasks"]):
            raise RuleError(f"arm {name} lacks repetitions 1 to {n} of the six tasks")
        done = completed(mine)
        out[key] = {"done": done, "per_job": _round(usd(mine, side) / done) if done else None}
    return out


def _strong(f: dict) -> bool:
    s, a = f["s"], f["arm"]
    if not s["done"]:
        return False
    if not a["done"]:
        return True
    return s["done"] >= a["done"] and s["per_job"] <= a["per_job"]


def strong_alone(lines: list, arm: str, arm_side: str = None, s_side: str = None, stub: bool = False) -> bool:
    got = [x for x in select(lines, 2, stub) if x["task"] in RULES["tasks"]]
    return _strong(strong_figures(got, arm, arm_side or RULES["strong_cost"][0], s_side or RULES["strong_cost"][1]))


def came_close(f: dict) -> bool:
    s, a = f["s"], f["arm"]
    return bool(s["done"] and a["done"] and s["per_job"] < a["per_job"]
                and a["done"] - s["done"] <= RULES["strong_close"])


def _winner(lines: list, passed: list, verdicts: dict) -> str:
    """More than one arm passes (RULE.md, section 7): over the repetitions all of them have, the cheapest of those at most
    `both_pass_close` completed runs behind the best; equal cost: more completed runs; equal too: `pass_order`."""
    if len(passed) == 1:
        return passed[0]
    n = min(verdicts[a]["look"] for a in passed)
    runs = {a: first(by_job(lines, a), n) for a in passed}
    done = {a: completed(runs[a]) for a in passed}
    near = [a for a in passed if max(done.values()) - done[a] <= RULES["both_pass_close"]]
    cost = {a: _round(usd(runs[a], RULES["tie_cost"][0])) for a in near}
    order = RULES["pass_order"]                  # an `other` that is not named there stands where C does
    return min(near, key=lambda a: (cost[a], -done[a], order.index(a) if a in order else 0))


def _answer(winner: str, strong: bool) -> str:
    if strong:
        return STRONG
    return KEEP if winner == "B+" else DROP_KEEP.format(winner)


def _judge(got: list, jobs: dict, arms: list, verdicts: dict) -> dict:
    """The answer for these arms, which all have their verdict: {"answer", "winner", "notes"}."""
    mine, theirs = RULES["five_times_cost"]
    other_cost = [f"{arm} at {n} repetitions: with the costs taken the other way (the arm {theirs}, P+ {mine}), the 5-times "
                  f"rule would be {'met' if met else 'not met'}."
                  for arm in arms for n, met in verdicts[arm]["other_cost"]]
    passed = [a for a in arms if verdicts[a]["verdict"] == "pass"]
    if not passed:
        sides = []
        for name in ("S", "P+"):
            runs = first(jobs[name], RULES["strong_reps"])
            sides.append(f"{name} completed {completed(runs)} of {RULES['strong_reps'] * len(RULES['tasks'])}, cost "
                         f"{usd(runs, 'low'):.4f} to {usd(runs, 'high'):.4f} USD")
        return {"answer": NONE_PASSED, "winner": None, "notes": ["; ".join(sides) + "."] + other_cost,
                "other_cost": other_cost}
    winner = _winner(got, passed, verdicts)
    arm_side, s_side = RULES["strong_cost"]
    figures = strong_figures(got, winner, arm_side, s_side)
    strong, notes = _strong(figures), []
    if not strong and came_close(figures):
        notes.append(CLOSE_NOTE)
    opposite = _strong(strong_figures(got, winner, s_side, arm_side))
    if opposite != strong:
        notes.append(f"With the costs taken the other way ({winner} {s_side}, S {arm_side}), the answer would be: "
                     f"{_answer(winner, opposite)}")
    return {"answer": _answer(winner, strong), "winner": winner, "notes": notes + other_cost, "other_cost": other_cost}


def stage2(lines: list, arms: list, reviews: dict = None, stub: bool = False) -> dict:
    """`arms` are those compared with P+: the `other` of stage 1, the added arm, and B+ when it went on. A final answer that
    is not "enough" also holds "without_added": the answer and winner of the same rule without the added arm."""
    added = RULES["added"]
    arms = [a for a in arms if a != "P+"]
    others = [a for a in arms if a not in ("B+", added)]
    if len(others) != 1 or others[0] not in RULES["tie_order"] or arms.count(added) != 1 or arms.count("B+") > 1:
        raise RuleError(f"stage 2 compares one of {', '.join(a for a in RULES['tie_order'] if a != added)}, {added}, and "
                        f"B+ when it goes on, not {arms}")
    arms = others + [added] + [a for a in arms if a == "B+"]
    got = select(lines, 2, stub)
    odd = sorted({x["task"] for x in got} - set(RULES["tasks"]))
    if odd:
        raise RuleError(f"lines of stage 2 for tasks that are not of stage 2: {', '.join(odd)}")
    names = ["P+"] + arms + ["S"]
    jobs = {a: by_job(got, a) for a in names}
    have = {a: repetitions(jobs[a], a) for a in names}
    out = {"enough": False, "arms": {}, "final": False, "answer": None, "winner": None, "notes": [], "have": have}
    start = RULES["looks"][0]
    if have["P+"] < start:
        return out
    if completed(first(jobs["P+"], start)) >= RULES["enough"]:
        out.update(enough=True, final=True, answer=ENOUGH)
        return out
    for arm in arms:
        out["arms"][arm] = look(jobs[arm], jobs["P+"], have[arm], have["P+"], (reviews or {}).get(arm), arm)
    if any(v["verdict"] in ("go-on", "review") for v in out["arms"].values()) or have["S"] < RULES["strong_reps"]:
        return out
    out["final"] = True
    out.update(_judge(got, jobs, arms, out["arms"]))
    without = _judge(got, jobs, [a for a in arms if a != added], out["arms"])
    out["without_added"] = {"answer": without["answer"], "winner": without["winner"]}
    return out


def next_block(result: dict):
    """(arms, first repetition, last repetition) of the next drive.py command; None when a review is needed or the answer
    is final."""
    have, verdicts = result["have"], result["arms"]
    start = RULES["looks"][0]
    if result["final"]:
        return None
    if have["P+"] < start:
        return ["P+"], 1, start
    if any(v["verdict"] == "review" for v in verdicts.values()):
        return None
    pending = {a: v["needs"] for a, v in verdicts.items() if v["verdict"] == "go-on"}
    if not pending:
        return ["S"], 1, RULES["strong_reps"]
    target = min(pending.values())
    arms = (["P+"] if have["P+"] < target else []) + [a for a, n in pending.items() if n == target]
    if target == start and have["S"] < RULES["strong_reps"]:
        arms.append("S")
    return arms, target - 1, target


# --- nearly completed (RULE.md, section 8) ----------------------------------------------------------------------------------

def nearly(line: dict) -> bool:
    """At most 10% of the critical checks failed, rounded down."""
    total = line["critical"]["total"]
    return total - line["critical"]["passed"] <= total // RULES["nearly_tenth"]


def nearly_notes(raw_lines: list, result: dict) -> list:
    """The notes of a final "drop path B" answer about nearly completed runs, on the raw checks."""
    if not result["final"] or not (result["answer"] or "").startswith("drop path B"):
        return []
    got = select(raw_lines, 2, stub=True)
    free, out = by_job(got, "P+"), []
    for arm, verdict in result["arms"].items():
        n = verdict["look"]
        bar = tables(arm)[1][n]
        if verdict["verdict"] == "pass" or bar is None:
            continue
        a, f = first(by_job(got, arm), n), first(free, n)
        gain = sum(map(nearly, a)) - sum(map(nearly, f))
        if completed(a) - completed(f) < bar <= gain:     # an arm that had the gain on completed runs fell for another reason
            out.append(f"Nearly completed: {arm} would have had the gain for a pass at {n} repetitions ({gain}, bar {bar}).")
    short = sorted({x["task"] for x in got if x["critical"]["total"] < RULES["nearly_tenth"]})
    if short:
        out.append(f"Tasks with fewer than {RULES['nearly_tenth']} critical checks, where nearly completed equals completed: "
                   f"{', '.join(short)}.")
    return out


# --- the review ------------------------------------------------------------------------------------------------------------

def load_review(arm: str, answers: dict, sides: dict) -> dict:
    """The counts of a blind review: {"arm", "pp", "equal"}. `answers` is the reviewer's JSON, `sides` the sides.json."""
    pairs = sides.get("pairs") or {}
    if sides.get("arm") != arm:
        raise RuleError(f"the sides file is of arm {sides.get('arm')}, not {arm}")
    if len(pairs) != RULES["pairs"] or set(answers) != set(pairs):
        raise RuleError(f"a review answers each of the {RULES['pairs']} pairs once ({len(answers)} answers)")
    counts = {"arm": 0, "pp": 0, "equal": 0}
    for name, choice in answers.items():
        if choice == "equal":
            counts["equal"] += 1
        elif choice in ("A", "B"):
            counts["arm" if pairs[name][choice] == arm else "pp"] += 1
        else:
            raise RuleError(f"{name}: the answer is A, B or equal, not {choice!r}")
    return counts


def read_reviews(specs: list) -> dict:
    out = {}
    for spec in specs or []:
        arm, _, files = spec.partition("=")
        answers, _, sides = files.partition(",")
        if not (arm and answers and sides):
            raise RuleError(f"--reviews takes <arm>=<answers.json>,<sides.json>, not {spec!r}")
        if arm in out:
            raise RuleError(f"two reviews of arm {arm}: there is one review per arm")
        with open(answers, encoding="utf-8") as f, open(sides, encoding="utf-8") as g:
            out[arm] = load_review(arm, json.load(f), json.load(g))
    return out


def read_jsonl(path) -> list:
    out = []
    with open(path, encoding="utf-8") as f:
        for number, text in enumerate(f, 1):
            if text.strip():
                try:
                    out.append(json.loads(text))
                except ValueError as e:
                    raise RuleError(f"{path} line {number}: {e}") from None
    return out


# --- the command -----------------------------------------------------------------------------------------------------------

def command(folder: str, stage: int, arms: list, low: int, high: int, stub: bool) -> str:
    return (f"{DRIVE} --out {folder} --stage {stage} --arms {','.join(arms)} --tasks {','.join(RULES['tasks'])} "
            f"--runs {low}-{high} --resume" + (" --stub" if stub else ""))


def show_stage1(got: dict, folder: str, stub: bool) -> list:
    out = [f"{arm}: score {float(got['scores'][arm]):.3f}, cost per run {got['costs'][arm]['low']:.4f} to "
           f"{got['costs'][arm]['high']:.4f} USD" for arm in RULES["arms"]]
    out += [""] + list(got["sentences"].values())
    out += ["", f"Arms that go on: {', '.join(got['arms'])} (stage 2: --other {got['other']})", "Next:",
            command(folder, 2, ["P+"], 1, RULES["looks"][0], stub)]
    return out


def show_stage2(got: dict, b_line: str, folder: str, stub: bool) -> list:
    out = [b_line, f"P+: {got['have']['P+'] * len(RULES['tasks'])} runs"]
    for arm, v in got["arms"].items():
        where = f" at {v['look']} repetitions" if "look" in v else ""
        out.append(f"{arm}: {v['verdict']}{where} ({v['runs']} runs)")
    out.append(f"S: {got['have']['S'] * len(RULES['tasks'])} runs")
    if got["final"]:
        without = got.get("without_added")
        said = [f"Without {RULES['added']}: {without['answer']}"] if without else []
        return out + ["", f"Answer: {got['answer']}"] + said + got["notes"]
    block = next_block(got)
    if block is None:
        names = [a for a, v in got["arms"].items() if v["verdict"] == "review"]
        return out + ["", f"A blind review is needed for: {', '.join(names)}. Make its pairs with report.py --pairs "
                          f"<folder> --arm <arm> --seed <n>, then run this command again with --reviews."]
    return out + ["", "Next:", command(folder, 2, *block, stub)]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--results", required=True)
    parser.add_argument("--stage", type=int, choices=(1, 2), required=True)
    parser.add_argument("--runs-of")
    parser.add_argument("--practice", default=",".join(RULES["practice"]))
    parser.add_argument("--other", choices=RULES["tie_order"])
    parser.add_argument("--stub", action="store_true")
    parser.add_argument("--reviews", action="append")
    args = parser.parse_args(argv)
    folder = os.path.dirname(os.path.abspath(args.results))
    try:
        lines = read_jsonl(args.results)
        if args.stage == 1:
            got = stage1(lines, parse_runs_of(args.runs_of), args.practice.split(","), stub=args.stub)
            out = show_stage1(got, folder, args.stub)
        else:
            if not args.other:
                raise RuleError("stage 2 needs --other")
            plus, b_line = b_plus_line(lines, args.stub)
            arms = [args.other, RULES["added"]] + (["B+"] if plus else [])
            got = stage2(lines, arms, read_reviews(args.reviews), stub=args.stub)
            out = show_stage2(got, b_line, folder, args.stub)
    except (OSError, ValueError, KeyError) as e:
        print(f"Error: {e!r}" if isinstance(e, KeyError) else f"Error: {e}", file=sys.stderr)
        return 2
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
