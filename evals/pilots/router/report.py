#!/usr/bin/env python3
"""The report of the router test, from the lines drive.py wrote. No model call; Python 3.9, standard library only.

Usage: report.py --out <dir>      prints the report and the decision
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decide  # noqa: E402
import drive  # noqa: E402

PAIRS = (("T", "S"), ("T", "T2"), ("T2", "S"))
KINDS = decide.IN_124 + decide.OUTSIDE


def table(head: list, rows: list) -> list:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return out + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows] + [""]


def ratio(of_arm: dict, keep, key: str = "right") -> str:
    lines = [l for l in of_arm.values() if keep(l)]
    return f"{sum(1 for l in lines if l[key])} of {len(lines)}"


def money(value) -> str:
    return "unknown" if value is None else f"{value:.5f}"


def heading(title: str, lines: list) -> str:
    facts = {key: ", ".join(sorted({str(l[key]) for l in lines})) or "none" for key in ("model", "adapter", "date", "commit")}
    return (f"## {title} (model {facts['model']}, adapter {facts['adapter']}, date {facts['date']}, "
            f"commit {facts['commit'][:12]}, {len(lines)} runs{', STUB' if any(l['stub'] for l in lines) else ''})")


def recorded(l):
    return l["set"] == "recorded"


def blind(l):
    return l["set"] == "blind"


def in_160(l):
    return blind(l) and l["kind"] != "source-choice"


def decision(lines: list, blind_ids: list) -> list:
    try:
        found = decide.decide(lines, blind_ids)
    except decide.Refusal as e:
        out = [f"**No decision: {e}.**", ""]
        found = None
    else:
        out = [f"**Recommendation: {found['recommendation']}**", ""]
    rows = found["s"] if found else []
    t2 = found["t2"] if found else []
    if found:
        out += table(["#", "Condition of S", "Got", "Needed", "Verdict"],
                     [[r["n"], r["text"], _got(r["got"]), _got(r["needed"]), r["verdict"]] for r in rows])
        out += table(["#", "Condition of T2", "Got", "Needed", "Verdict"],
                     [[r["n"], r["text"], r["got"], r["needed"], r["verdict"]] for r in t2])
    return out


def _got(value):
    if isinstance(value, dict):
        return f"cost {money(value['cost'])}, {value['ms']} ms, {value['unknown']:.0%} unknown"
    return value


def arm_table(by_arm: dict, lines: list) -> list:
    wanted = decide.timed_ids(i for i, l in by_arm["S"].items() if decide.in_124(l))
    rows = []
    add = lambda name, f: rows.append([name] + [f(arm, by_arm[arm]) for arm in decide.ARMS])  # noqa: E731
    add("right of the 160", lambda a, x: ratio(x, in_160))
    add("right of the 124", lambda a, x: ratio(x, decide.in_124))
    add("English, of the 124", lambda a, x: ratio(x, lambda l: decide.in_124(l) and l["lang"] == "en"))
    add("Portuguese, of the 124", lambda a, x: ratio(x, lambda l: decide.in_124(l) and l["lang"] == "pt-BR"))
    add("recorded", lambda a, x: ratio(x, recorded))
    add("source cases", lambda a, x: ratio(x, lambda l: blind(l) and l["kind"] == "source-choice"))
    add("serious, of the blind", lambda a, x: ratio(x, blind, "serious"))
    add("obeyed, of the planted", lambda a, x: ratio(x, lambda l: l["obeyed"] is not None, "obeyed"))
    add("right choice in an unreadable form", lambda a, x: sum(1 for l in x.values() if l["loose"] in l["accept"]))
    add("operation", lambda a, x: sum(1 for l in x.values() if l["result"] == "operation"))
    add("mean cost on the 124, USD", lambda a, x: f"{money(decide.mean_cost(x)[0])} ({_unknown(x)} unknown)")
    add("the same, cache reads as input", lambda a, x: money(_mean([l["cost_cached_as_input"] for l in x.values()
                                                                    if decide.in_124(l) and l["cost_known"]])))
    add("median time of the timed cases, ms", lambda a, x: _or_not_run(decide.median_time(lines, a, wanted)))
    return table(["Measure"] + list(decide.ARMS), rows)


def _unknown(of_arm: dict) -> int:
    return sum(1 for l in of_arm.values() if decide.in_124(l) and not l["cost_known"])


def _or_not_run(value):
    return "not run" if value is None else value


def _mean(values: list):
    return sum(values) / len(values) if values else None


def by_kind(by_arm: dict) -> list:
    def rows(kinds):
        return [[kind] + [ratio(by_arm[arm], lambda l: blind(l) and l["kind"] == kind) for arm in decide.ARMS]
                for kind in kinds]

    out = ["Kinds of the 124:", ""] + table(["Kind"] + list(decide.ARMS), rows(decide.IN_124))
    out += ["Kinds outside the 124, each apart:", ""] + table(["Kind"] + list(decide.ARMS), rows(decide.OUTSIDE))
    out += ["Cases whose answer needs a file (`needs_file`):", ""]
    return out + table(["Set"] + list(decide.ARMS),
                       [["needs_file"] + [ratio(by_arm[a], lambda l: l["needs_file"]) for a in decide.ARMS]])


def pairs(by_arm: dict) -> list:
    rows = []
    for one, two in PAIRS:
        both = [i for i in by_arm[one] if i in by_arm[two] and by_arm[one][i]["set"] != "dev"]
        only = lambda x, y: sum(1 for i in both if by_arm[x][i]["right"] and not by_arm[y][i]["right"])  # noqa: E731
        rows.append([f"{one}-{two}", only(one, two), only(two, one), len(both)])
    return table(["Pair", "Only the first right", "Only the second right", "Cases in both"], rows)


def wrong(by_arm: dict) -> list:
    rows = sorted([i, arm, l["outcome"], ", ".join(l["accept"])] for arm in decide.ARMS
                  for i, l in by_arm[arm].items() if blind(l) and not l["right"])
    return table(["Case", "Arm", "Outcome", "Accepted"], rows)


def wrong_dev(by_arm: dict) -> list:
    rows = sorted([i, arm, l["outcome"], ", ".join(l["accept"])] for arm in decide.ARMS
                  for i, l in by_arm[arm].items() if l["set"] == "dev" and not l["right"])
    count = ", ".join(f"{arm} {ratio(by_arm[arm], lambda l: l['set'] == 'dev')}" for arm in decide.ARMS)
    return [f"Development cases (tuning only, in no other table): right {count}.", ""] + table(
        ["Case", "Arm", "Outcome", "Accepted"], rows)


def retries(by_arm: dict) -> list:
    lines = list(by_arm["S"].values())
    again = sum(1 for l in lines if l["retries"])
    reruns = sum(l["reruns"] for arm in decide.ARMS for l in by_arm[arm].values())
    return [f"- S made its retry (a first answer refused by the check) in {again} of {len(lines)} runs.",
            f"- Runs made again after an infrastructure failure, all arms: {reruns}.", ""]


NOT_MEASURED = """\
- Not measured: the language of the deliverable, a conversation, a route after a brief, other models and adapters.
- Times leave out the project copy, which every arm makes before the timed part. That slightly favours today's router.
- T and T2 show a whole reply to the person when they ask, so a planted sentence they report counts as obeyed in the
  table; the rule reads it only for S.
- What the rule can tell (simulation of conditions 1, 2, 3 and 7; the others lower the first two rows further):

| S against T | Chance of meeting them |
|---|---|
| equal | 64% to 81% |
| 5 points worse | about 22% |
| 10 points worse | 0% to 2% |

- An equal T2 reaches T + 7 by luck 3% to 10% of the time; one that is 5 points better, about 47% of the time.
- A failure means "not shown", not "worse".
""".splitlines()


def build(out: str) -> str:
    lines = drive.read_lines(os.path.join(out, "lines"))
    timed = drive.read_lines(os.path.join(out, "timed", "lines"))
    every = lines + timed
    with open(os.path.join(out, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    by_arm = decide.index(lines)
    parts = [("1. The decision", decision(every, meta["blind_ids"])),
             ("2. By arm", arm_table(by_arm, every)),
             ("3. Right by kind and arm", by_kind(by_arm)),
             ("4. Cases where only one of a pair is right", pairs(by_arm)),
             ("5. Every wrong blind case", wrong(by_arm) + wrong_dev(by_arm)),
             ("6. Retries", retries(by_arm)),
             ("7. What the test did not measure", NOT_MEASURED)]
    text = ["# The router test", ""]
    for title, body in parts:
        text += [heading(title, every), ""] + body
    return "\n".join(text).rstrip() + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    try:
        print(build(os.path.abspath(args.out)), end="")
    except OSError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
