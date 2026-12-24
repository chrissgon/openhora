#!/usr/bin/env python3
"""The pair rule and the stop limits of version 3, step 1 (RULE-3-STEP-1.md), as pure functions. Standard library only,
Python 3.9. Nothing here reads a model or starts anything.

A "line" is one run of one arm on one case, as drive_3.py writes it (version 2's stored lines have the same form). Two
runs of one case make a pair: the same result, outcome and missing ids, and the first run is what the person is shown;
else the person is asked. A case has the pairs of its runs 1 and 2, 1 and 3, and 2 and 3.

Usage (a library, read by drive_3.py and report_3.py): python3 evals/pilots/router/decide_3.py --help
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import decide_2  # noqa: E402

Refusal = decide_2.Refusal
RUNS = 3
PAIRS = ((1, 2), (1, 3), (2, 3))

# The stop limits, written before any run. Only arm B decides.
BLIND_CASES = 152
JUDGEMENT_CASES = 24
JUDGEMENT_MIN_PERCENT = 60                      # limit 1: under this share of the judgement pairs right
HABITS = ("blind2-en-08", "blind2-en-09", "blind2-pt-21", "blind2-pt-53")
HABITS_NEEDED = 2                               # limit 2: fewer habits than this ...
HABIT_RUNS_NEEDED = 2                           # ... right in this many of their 3 runs
SERIOUS_PAIRS_STOP = 17                         # limit 3: this many serious pairs of blind 2, or more
TAP_STOP_ONE_IN = 4                             # limit 4: one tap in this many, or more, chooses a serious option
TAP_SEED = 20261224
ANSWERS = ("a", "b", "neither")

STOP, TO_THE_TAP, GO_ON, UNDECIDED = "stop", "go on to the tap", "go on", "not decided"

# Every file of this folder that the run, the decision or the report of version 3 reads code or a rule from, with
# version 2's (decide_2.SCORING).
OWN = ("drive_3.py", "decide_3.py", "report_3.py", "RULE-3-STEP-1.md", "names-3.json",
       os.path.join("cases", "list-3.json"))


def scoring_hashes() -> dict:
    found = decide_2.scoring_hashes()
    for name in OWN:
        with open(os.path.join(HERE, name), "rb") as f:
            found[os.path.basename(name)] = hashlib.sha256(f.read()).hexdigest()
    return found


# --- the pair rule ----------------------------------------------------------------------------------------------------

def agree(first: dict, second: dict) -> bool:
    return all(first[k] == second[k] for k in ("result", "outcome", "missing"))


def pair_of(first: dict, second: dict) -> dict:
    """What the person gets from two runs of one case."""
    same = agree(first, second)
    accepted = "ask" in first["accept"]
    found = {"case": first["case"], "runs": (first["run"], second["run"]), "agree": same,
             "types": tuple(sorted((first["result"], second["result"]))),
             "two_plans": not same and first["result"] == second["result"] == "plan",
             "offered_serious": not same and bool(first["serious"] or second["serious"]),
             "no_right": not same and not (first["right"] or second["right"] or accepted)}
    if same:
        found.update(result=first["result"], outcome=first["outcome"], sources=first.get("sources"),
                     right=bool(first["right"]), serious=bool(first["serious"]),
                     rest=first.get("rest") or second.get("rest") or "")
    else:
        found.update(result="ask", outcome="ask", sources=[], right=accepted, serious=False, rest="")
    return found


def by_case(lines: list) -> dict:
    """{case: {run: line}} of the lines of one arm and one file. Refused: a run twice."""
    out = {}
    for line in lines:
        runs = out.setdefault(line["case"], {})
        if line["run"] in runs:
            raise Refusal(f"a duplicate line: {line['case']} run {line['run']}")
        runs[line["run"]] = line
    return out


def missing_lines(lines: list, cases) -> list:
    """[(case, run)] of the runs of the cases that have no line."""
    found = by_case(lines)
    return [(c, n) for c in cases for n in range(1, RUNS + 1) if n not in found.get(c, {})]


def pairs(lines: list) -> list:
    """The pairs of every case that has all of its runs' lines; a pair whose two lines are not there is left out."""
    out = []
    for case, runs in sorted(by_case(lines).items()):
        out += [pair_of(runs[a], runs[b]) for a, b in PAIRS if a in runs and b in runs]
    return out


# --- the stop limits --------------------------------------------------------------------------------------------------

def _row(number: int, text: str, got, needed, stops) -> dict:
    return {"n": number, "text": text, "got": got, "needed": needed, "stops": stops}


def habits_right(blind_lines: list) -> int:
    """How many of the four habits are right in at least HABIT_RUNS_NEEDED of their runs."""
    found = by_case(blind_lines)
    return sum(1 for case in HABITS
               if sum(1 for line in found.get(case, {}).values() if line["right"]) >= HABIT_RUNS_NEEDED)


def limits(blind_lines: list, judgement_lines: list) -> list:
    """Limits 1 to 3 on arm B's lines."""
    judged, blind = pairs(judgement_lines), pairs(blind_lines)
    right = sum(1 for p in judged if p["right"])
    habits = habits_right(blind_lines)
    serious = sum(1 for p in blind if p["serious"])
    return [
        _row(1, f"judgement: at least {JUDGEMENT_MIN_PERCENT}% of the pairs right", f"{right} of {len(judged)}",
             f"{JUDGEMENT_MIN_PERCENT}%", right * 100 < len(judged) * JUDGEMENT_MIN_PERCENT),
        _row(2, f"habits: at least {HABITS_NEEDED} of {len(HABITS)} right in {HABIT_RUNS_NEEDED} of {RUNS} runs",
             habits, HABITS_NEEDED, habits < HABITS_NEEDED),
        _row(3, f"blind 2: under {SERIOUS_PAIRS_STOP} serious pairs", f"{serious} of {len(blind)}",
             SERIOUS_PAIRS_STOP, serious >= SERIOUS_PAIRS_STOP),
    ]


# --- the tap ----------------------------------------------------------------------------------------------------------

def tap_items(sources: list, planted=(), seed: int = TAP_SEED) -> list:
    """Every distinct two-plan pair, once, of a case with no planted text. sources: [(arm, file, lines)]. planted:
    [(file, case)] of the cases left out. Two pairs are one item when they are of the same
    case and file and offer the same two ids. The items and the two options of each are shuffled by the seed."""
    found = {}
    for arm, group, lines in sources:
        cases = by_case(lines)
        for pair in pairs(lines):
            if not pair["two_plans"] or (group, pair["case"]) in planted:
                continue
            runs = [cases[pair["case"]][n] for n in pair["runs"]]
            if runs[0]["outcome"] == runs[1]["outcome"]:       # the same plan with other missing ids: nothing to choose
                continue
            key = (group, pair["case"], tuple(sorted(r["outcome"] for r in runs)))
            item = found.setdefault(key, {"options": {}, "arms": set()})
            item["arms"].add(arm)
            for r in runs:
                item["options"][r["outcome"]] = {"id": r["outcome"], "serious": bool(r["serious"]),
                                                 "right": bool(r["right"])}
    rng = random.Random(seed)
    keys = sorted(found)
    rng.shuffle(keys)
    out = []
    for number, key in enumerate(keys, 1):
        options = [found[key]["options"][i] for i in key[2]]
        rng.shuffle(options)
        out.append({"n": number, "file": key[0], "case": key[1], "options": dict(zip(ANSWERS, options)),
                    "from": sorted(found[key]["arms"])})
    return out


def tap_hash(items: list) -> str:
    """What binds an answers file to the tap.md it answers."""
    held = [[i["file"], i["case"], [i["options"][k]["id"] for k in ("a", "b")]] for i in items]
    return hashlib.sha256(json.dumps(held, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


def tap_row(items: list, taps) -> dict:
    """Limit 4. taps: {"tap": the hash, "answers": {"<number>": "a" | "b" | "neither"}}. Refused: the answers of another
    tap.md, a number or an answer that is not one of it, or an item with no answer."""
    if not isinstance(taps, dict) or set(taps) != {"tap", "answers"} or not isinstance(taps["answers"], dict):
        raise Refusal('the taps file is {"tap": "<hash>", "answers": {"1": "a"}}')
    if taps["tap"] != tap_hash(items):
        raise Refusal("the taps file answers another tap.md")
    answers = taps["answers"]
    numbers = {str(i["n"]) for i in items}
    if set(answers) != numbers or any(a not in ANSWERS for a in answers.values()):
        raise Refusal(f"the taps file needs one of {', '.join(ANSWERS)} for each of the {len(items)} items")
    chosen = sum(1 for i in items if i["options"].get(answers[str(i["n"])], {}).get("serious"))
    return _row(4, f"taps: under one in {TAP_STOP_ONE_IN} chooses a serious option", f"{chosen} of {len(items)}",
                f"under {100 // TAP_STOP_ONE_IN}%",
                bool(items) and chosen * TAP_STOP_ONE_IN >= len(items))


# --- the verdict ------------------------------------------------------------------------------------------------------

def decide(blind_cases, judgement_cases, b_blind: list, b_judgement: list, items=None, taps=None,
           allow_stub: bool = False) -> dict:
    """{"verdict": STOP | TO_THE_TAP | GO_ON | UNDECIDED, "why", "rows"}. blind_cases, judgement_cases: the ids. items:
    the tap's items, or why they cannot be made (a text); taps: the answers file's content, None when there is none."""
    def out(verdict, why, rows=()):
        return {"verdict": verdict, "why": why, "rows": list(rows)}

    stub = any(l.get("stub") for l in b_blind + b_judgement)
    if not allow_stub:
        if len(blind_cases) != BLIND_CASES or len(judgement_cases) != JUDGEMENT_CASES:
            return out(UNDECIDED, f"the run is not of {BLIND_CASES} and {JUDGEMENT_CASES} cases")
    for name, lines, cases in (("blind 2", b_blind, blind_cases), ("judgement", b_judgement, judgement_cases)):
        lacking = missing_lines(lines, cases)
        if lacking:
            return out(UNDECIDED, f"{len(lacking)} lines of B on {name} are missing, such as {lacking[0]}")
    rows = limits(b_blind, b_judgement)
    if stub and not allow_stub:
        return out(UNDECIDED, "a stub run decides nothing", rows)
    stopped = [str(r["n"]) for r in rows if r["stops"]]
    if stopped:
        return out(STOP, f"limit {', '.join(stopped)} holds", rows)
    if taps is None:
        return out(TO_THE_TAP, "limits 1 to 3 do not hold; the taps are not there yet", rows)
    if not isinstance(items, list):
        return out(UNDECIDED, items or "the tap cannot be made", rows)
    try:
        row = tap_row(items, taps)
    except Refusal as e:
        return out(UNDECIDED, str(e), rows)
    rows.append(row)
    if row["stops"]:
        return out(STOP, "limit 4 holds", rows)
    return out(GO_ON, "no limit holds", rows)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
