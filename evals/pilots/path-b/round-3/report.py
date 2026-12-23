#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The report of round 3 of the path B pilot: the tables of one stage, where the runs fail, and the pairs for the blind review.
Standard library only, Python 3.9. It reads files and calls no model. It writes no lab evidence and moves no band.

Usage:
  python3 evals/pilots/path-b/round-3/report.py --results <runs.jsonl> --stage 1|2 --tasks <folder> [--other C]
      [--raw <runs.jsonl>] [--reviews <arm>=<answers.json>,<sides.json>]... [--practice S1,S2,S3] [--write <report.md>]
  python3 evals/pilots/path-b/round-3/report.py --results <runs.jsonl> --tasks <folder> --pairs <new folder> --arm <arm>
      --seed <n>

A report covers one stage. In stage 2 the tables that split the checks wait for the final answer (decide.py's, so --other
and the reviews are needed to reach it). --pairs makes <folder>/review/pair-NN, which the reviewer gets, and
<folder>/sides.json, which the reviewer does not.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import random
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("pilot_b_r3_decide", os.path.join(HERE, "decide.py"))
decide = importlib.util.module_from_spec(_spec)
sys.modules["pilot_b_r3_decide"] = decide
_spec.loader.exec_module(decide)
price = decide.price

KINDS = ("missing", "fact", "carried", "constraint", "code", "untouched")
ENDED = ("empty", "same-list", "all-rounds", "cap", "check-failed", None)
REPAIRS = ("ran", "empty", "check-failed", "not-completed", None)
CHECKED = ("P+", "C", "K", "L", "H", "D", "B+")             # the arms with a check
CHEAP = "claude-haiku-5-5"
STRONG = "claude-sonnet-5-5"
COPIED_ABOVE = 0.10
MOST_FAILED = 5
PAIRS_PER_TASK = 3
WAITS = "Waits for the final answer."
FIXTURE_RULES = (
    "The runtime refuses a code step after a step that edits a tracked document (so B's git leaves `docs/` "
    "out, except `docs/workbench/flows/`).",
    "A file under an ignored `docs/` that is not `.md` does not reach a step, unless its skill declares it (so every file "
    "under `docs/` is a `.md` file).",
    "A step outside the code areas brings back only what it writes under `docs/` (so every written deliverable that is not "
    "code is under `docs/`).",
    "A step gets `AGENTS.md` only if its skill declares it (so the driver gives it to every step).",
    "A pull request needs a change outside the documents. In a task whose files are all under `docs/`, B's "
    "last step is refused before any model call and counts as not done, and no file is lost.",
    "The runtime deletes no document: one that a step of B deletes stays in B's project, and in the other arms "
    "it is gone.")
CANNOT_SAY = (
    "A drop means that no gain of about 25 points or more was seen, not that there is no gain.",
    "Path B with a strong check was not tested. If H passes and B does not, that does not say the process is worse.",
)


def cannot_say(practice: tuple, other: str = None) -> tuple:
    """CANNOT_SAY and the sentence about the practice tasks used; `other` is given for the report of stage 2."""
    ids = ", ".join(practice[:-1]) + (" and " if practice[1:] else "") + practice[-1]
    chosen = f"{other} was chosen, and {decide.RULES['added']} was added," if other else "The arm of stage 1 was chosen"
    return CANNOT_SAY + (f"{chosen} on {len(practice)} kinds of work only: those of {ids}.",)


def count(n: int, word: str, plural: str = None) -> str:
    return f"{n} {word if n == 1 else plural or word + 's'}"


def span(low: float, high: float) -> str:
    return f"{low:.4f} to {high:.4f}"


def rows_of(lines: list) -> list:
    return [a for a in decide.RULES["arms"] if any(x["arm"] == a for x in lines)]


def keys_of(tasks: str, task: str) -> list:
    """The checks of a task's key.json: id, kind, critical. Nothing else of it is kept."""
    with open(os.path.join(tasks, task, "key.json"), encoding="utf-8") as f:
        return [{"id": c["id"], "kind": c["kind"], "critical": bool(c["critical"])} for c in json.load(f)["checks"]]


B_HELPED = ("**Read this first:** B got four corrections before stage 1, the last one after its last trial. No other "
    "arm got one of its own (RULE.md, introduction and section 11).")


H_ADDED = ("H was added after its result in stage 1 was seen, by the maintainer's decision. It needs one job more than the "
           "others for a pass (RULE.md, section 11).")


def raw_matches(lines: list, raw: list) -> None:
    """--raw is the file before the reading: no line of it was turned, and it holds the runs of --results."""
    if any("turned" in x for x in raw):
        raise decide.RuleError("--raw has a line with `turned`: give the file from before the reading")

    def jobs(rows):
        return sorted((str(x.get("stage")), x["arm"], x["task"], x["run"], x.get("outcome") == "infrastructure") for x in rows)

    if jobs(lines) != jobs(raw):
        raise decide.RuleError("--raw and --results do not have the same arms, tasks, runs and stages")


def raw_answer(raw: dict, got: dict) -> tuple:
    """(the line for the top or None, the line for the notes or None) of the rule on the raw lines."""
    if not raw["final"]:
        need = [f"{a} would need {'a blind review' if v['verdict'] == 'review' else 'more repetitions'}"
                for a, v in raw["arms"].items() if v["verdict"] in ("go-on", "review")]
        if not need:
            need = ["S would need more repetitions" if raw["arms"] else "P+ would need more repetitions"]
        return f"On the raw checks the round would not have ended here: {', '.join(need)}.", None
    if raw["answer"] != got["answer"]:
        return f"On the raw checks the answer would be: {raw['answer']}.", None
    without, mine = raw.get("without_added"), got.get("without_added")
    differs = without and mine and without["answer"] != mine["answer"]                # the line above compares with H only
    return None, "On the raw checks the answer is the same." + (f" Without H it would be: {without['answer']}." if differs else "")


def top_of_stage_2(got: dict, raw: dict) -> tuple:
    """(the paragraphs above "Read this first", the notes beside a final answer)."""
    top, notes = [], []
    if got["final"]:
        said, same = raw_answer(raw, got)
        top += [said] if said else []
        top.append(f"Answer: {got['answer']}.")
        if "without_added" in got:
            top.append(f"Without {decide.RULES['added']}: {got['without_added']['answer']}.")
        plus = got["arms"].get("B+")
        if plus:
            top.append(f"B+ against P+: {plus['verdict']} at {plus['look']} repetitions.")
        else:
            top.append("B+ against P+: not run in stage 2.")
        notes = [n for n in got["notes"] if n not in got.get("other_cost", [])] + ([same] if same else []) + [K_NOTE]
    return top + [H_ADDED], notes


K_NOTE = ("Without an unfair half of one check of S3, stage 1 would have sent K instead of C (RULE.md, section 11).")
S3_UNFAIR = ("**A check of S3 was unfair.** The critical check on the reminder also asks for 18 hours for islanders, "
    "and the project contradicts itself on them. Without that half, P+ would have completed 5 of 9, B+ 2 of 3, "
    "and K would have gone on instead of C. The 2 of P to P+ and the 1 of B to B+ come from this half. The "
    "figures below are those of the frozen key (RULE.md, section 11).")


# --- table 1 ---------------------------------------------------------------------------------------------------------------

def _jobs(lines: list, arm: str) -> set:
    return {(x["task"], x["run"]) for x in lines if x["arm"] == arm}


def money_table(lines: list, rows: list, jobs: set) -> list:
    out = ["| arm | completed | cost (USD) | cost per completed job (USD) |", "| --- | --- | --- | --- |"]
    for arm in rows:
        mine = [x for x in lines if x["arm"] == arm and (x["task"], x["run"]) in jobs]
        done = decide.completed(mine)
        low, high = decide.usd(mine, "low"), decide.usd(mine, "high")
        each = span(low / done, high / done) if done else "none completed"
        out.append(f"| {arm} | {done} of {len(mine)} | {span(low, high)} | {each} |")
    return out


def first_tables(lines: list, stage: int) -> list:
    """The jobs every row has; then the jobs the rows without the short ones share (stage 1: without B and B+; stage 2:
    without S)."""
    rows = rows_of(lines)
    order = ["S", "P+"] + [a for a in rows if a not in ("S", "P+")]
    rows = [a for a in order if a in rows]
    short = ("B", "B+") if stage == 1 else ("S",)
    out = ["## Completed, cost, cost per completed job", ""]
    if not rows:
        return out + ["No line.", ""]
    every = set.intersection(*(_jobs(lines, a) for a in rows))
    out += [f"### On the {len(every)} jobs every row has", ""] + money_table(lines, rows, every) + [""]
    rest = [a for a in rows if a not in short]
    gone = [a for a in rows if a in short]
    if rest and gone:
        shared = set.intersection(*(_jobs(lines, a) for a in rest))
        if stage == 1:
            title = f"Without {', '.join(a for a in decide.RULES['arms'] if a in gone)}, on the {len(shared)} jobs those rows have"
            table = money_table(lines, rest, shared)
        else:                                          # S stands beside every table, here on its own jobs
            title = f"Without S's limit, on the {len(shared)} jobs the other rows have"
            own = money_table(lines, ["S"], _jobs(lines, "S"))
            own[2] = own[2].replace("| S |", f"| S (its own {len(_jobs(lines, 'S'))} jobs only) |", 1)
            table = own + money_table(lines, rest, shared)[2:]
        out += [f"### {title}", ""] + table + [""]
    return out


# --- table 2 ---------------------------------------------------------------------------------------------------------------

def kinds_table(lines: list, tasks: str) -> list:
    keys = {t: keys_of(tasks, t) for t in sorted({x["task"] for x in lines})}
    out = ["Failed checks of each kind over all checks of that kind; the critical ones are also given apart.", "",
           "| arm | " + " | ".join(KINDS) + " |", "| --- |" + " --- |" * len(KINDS)]
    below = []
    for arm in rows_of(lines):
        total = {k: [0, 0, 0, 0] for k in KINDS}             # failed, all, critical failed, critical all
        by_check = {}
        for x in (x for x in lines if x["arm"] == arm):
            for check in keys[x["task"]]:
                if check["kind"] not in total:
                    raise decide.RuleError(f"task {x['task']}: check {check['id']} has the unknown kind {check['kind']!r}")
                failed = x["checks"].get(check["id"]) is not True
                got = total[check["kind"]]
                got[0] += failed
                got[1] += 1
                got[2] += failed and check["critical"]
                got[3] += check["critical"]
                if failed:
                    name = f"{x['task']}:{check['id']}"
                    by_check[name] = by_check.get(name, 0) + 1
        out.append(f"| {arm} | " + " | ".join(f"all {a}/{b}; critical {c}/{d}" for a, b, c, d in total.values()) + " |")
        shares = {k: v[0] / v[1] for k, v in total.items() if v[1]}
        most = max(shares.values(), default=0)
        if not most:
            below.append(f"- {arm}: no check failed.")
            continue
        worst = [k for k in KINDS if shares.get(k) == most]
        checks = sorted(by_check, key=lambda n: (-by_check[n], n))[:MOST_FAILED]
        below.append(f"- {arm}: the kind that fails most is {', '.join(worst)}. Checks that fail most: "
                     + ", ".join(f"{n} ({count(by_check[n], 'run')})" for n in checks) + ".")
    return out + [""] + below


# --- per arm ---------------------------------------------------------------------------------------------------------------

def arm_block(lines: list, arm: str) -> list:
    mine = [x for x in lines if x["arm"] == arm]
    cost = price.cost([c for x in mine for c in x["calls"]])
    strong = cost["by_model"].get(STRONG, {"low": 0.0, "high": 0.0})
    share = lambda side: strong[side] / cost[side] if cost[side] else 0.0  # noqa: E731
    time = statistics.median(sum(c["wall_ms"] for c in x["calls"]) for x in mine)
    out = [f"### {arm}", "",
           f"- Completed: {decide.completed(mine)} of {len(mine)}; mean score: "
           f"{float(decide.task_mean(mine, decide.score_of)):.3f}",
           f"- Cost (USD): {span(cost['low'], cost['high'])}; the strong model's share: {share('low'):.0%} of the low, "
           f"{share('high'):.0%} of the high",
           f"- Median model time, calls added up: {time / 1000:.1f} s; median questions: "
           f"{statistics.median(x['questions'] for x in mine):g}; releases: {sum(x['releases'] for x in mine)}",
           f"- Checks per run: {sum(x['loops'] for x in mine) / len(mine):.2f}"]
    if arm in CHECKED:
        repairs = [x.get("repair") for x in mine]
        ended = [x.get("ended") for x in mine]
        unknown = [v for v in ended if v not in ENDED] + [v for v in repairs if v not in REPAIRS]
        if unknown:
            raise decide.RuleError(f"arm {arm}: unknown value of repair or ended: {unknown[0]!r}")
        out.append(f"- {arm}: repair: " + ", ".join(f"{v or 'null'} {repairs.count(v)}" for v in REPAIRS))
        out.append(f"- {arm}: ended: " + ", ".join(f"{v or 'null'} {ended.count(v)}" for v in ENDED))
    return out + [""]


# --- what each check brought -----------------------------------------------------------------------------------------------

def _moves(pairs: list, critical: dict) -> tuple:
    """(fail to pass, pass to fail) of the critical checks, over (task, checks before, checks after)."""
    up = down = 0
    for task, before, after in pairs:
        for name in critical[task]:
            was, now = before.get(name) is True, after.get(name) is True
            up += now and not was
            down += was and not now
    return up, down


def _move_text(up: int, down: int) -> str:
    return f"{count(up, 'critical check')} went from fail to pass, {down} from pass to fail"


def brought(lines: list, tasks: str, raw: list = None) -> list:
    critical = {t: [c["id"] for c in keys_of(tasks, t) if c["critical"]] for t in sorted({x["task"] for x in lines})}
    jobs = {a: decide.by_job(lines, a) for a in decide.RULES["arms"]}
    out = []
    for before, after in (("P", "P+"), ("P", "C"), ("B", "B+")):
        both = sorted(set(jobs[before]) & set(jobs[after]))
        if not both:
            out.append(f"- {before} to {after}: no run in both.")
            continue
        up, down = _moves([(k[0], jobs[before][k]["checks"], jobs[after][k]["checks"]) for k in both], critical)
        out.append(f"- {before} to {after}: {_move_text(up, down)} ({count(len(both), 'pair')} of runs).")
    loops = [x for x in lines if x["arm"] == "L"]
    if raw is None and any(len(x["rounds"]) > 1 for x in loops):
        # the reading turns only the last round, so a round counted on these lines would be wrong
        out.append("- L's rounds are counted from the raw checks: give --raw.")
    elif raw is not None:
        mine = {(x["task"], x["run"]) for x in loops}
        before = [x for x in raw if x["arm"] == "L" and (x["task"], x["run"]) in mine
                  and x.get("stage") == loops[0].get("stage")] if loops else []
        for i in range(max((len(x["rounds"]) for x in before), default=1) - 1):
            got = [(x["task"], x["rounds"][i], x["rounds"][i + 1]) for x in before if len(x["rounds"]) > i + 1]
            up, down = _moves(got, critical)
            out.append(f"- L, round {i + 1}, raw checks: {_move_text(up, down)} ({count(len(got), 'run')}).")
    if loops:
        empty = [x for x in loops if x.get("ended") == "empty"]
        out.append(f"- L ended with an empty check in {count(len(empty), 'run')}; {decide.completed(empty)} of them "
                   f"completed.")
    return out


# --- the rest --------------------------------------------------------------------------------------------------------------

def process_block(lines: list) -> list:
    out = []
    for arm in ("B", "B+"):
        mine = [x for x in lines if x["arm"] == arm and x.get("steps")]
        if not mine:
            continue
        steps = [x["steps"] for x in mine]
        old = [name for s in steps for name in s.get("after_code_outside_code") or []]
        dep = [s.get("dependents") or {} for s in steps]
        out.append(f"- {arm}: steps done {sum(s['done'] for s in steps)} of {sum(s['total'] for s in steps)}; steps that saw "
                   f"the original code: {len(old)}" + (f" ({', '.join(sorted(set(old)))})" if old else "")
                   + f"; dependents offered {sum(len(d.get('offered') or []) for d in dep)}, accepted "
                     f"{sum(len(d.get('accepted') or []) for d in dep)}")
    mine = [x for x in lines if x["arm"] == "D" and x.get("steps")]
    if mine:
        plans = [x["steps"]["total"] for x in mine]
        out.append(f"- D: pieces per plan: {min(plans)} to {max(plans)}, mean {sum(plans) / len(plans):.1f}; pieces done "
                   f"{sum(x['steps']['done'] for x in mine)} of {sum(plans)}")
    return out or ["No line of B, B+ or D."]


def copied_block(lines: list) -> list:
    out, above = [], []
    for arm in rows_of(lines):
        mine = [x for x in lines if x["arm"] == arm]
        shares = [x["copied_share"] for x in mine if x.get("copied_share") is not None]
        words = [c["reply_words"] for x in mine for c in x["calls"] if c["model"] == STRONG]
        if shares or words:
            share = f"mean {sum(shares) / len(shares):.2f}, highest {max(shares):.2f}" if shares else "none"
            out.append(f"- {arm}: copied share: {share}; longest reply of the strong model: "
                       + (f"{max(words)} words" if words else "none"))
        above += [f"{arm} {x['task']} run {x['run']} ({x['copied_share']:.2f})" for x in mine
                  if (x.get("copied_share") or 0) > COPIED_ABOVE]
    out.append(f"- Runs with a copied share above {COPIED_ABOVE:.2f}: {', '.join(above)}" if above else
               f"- No run with a copied share above {COPIED_ABOVE:.2f}.")
    return out


def skills_block(lines: list) -> list:
    out = []
    for arm in rows_of(lines):
        runs = {}
        for x in (x for x in lines if x["arm"] == arm):
            for name in {n for c in x["calls"] for n in c["skills_loaded"]}:
                runs[name] = runs.get(name, 0) + 1
        out.append(f"- {arm}: " + (", ".join(f"{n} ({count(runs[n], 'run')})" for n in sorted(runs)) or "none"))
    return out


def calls_of(all_lines: list) -> list:
    """Every call of the file, each once. A call is its id and its tokens, so that a repeated attempt that reuses an id counts
    and a shared call counts once."""
    calls = {}
    for x in all_lines:
        for c in x.get("calls") or []:
            calls[(c["id"], json.dumps(c["tokens"], sort_keys=True))] = c
    return list(calls.values())


def spent(all_lines: list) -> tuple:
    got = price.cost(calls_of(all_lines))
    return got["low"], got["high"]


def short_line(all_lines: list) -> str:
    """How many calls had requests that show less than their tokens (price.py prices the difference)."""
    found = [price.difference(c) for c in calls_of(all_lines)]
    return (f"- Calls whose requests show less than their tokens: {found.count('output')} short in output only, "
            f"{found.count('missing')} with a missing request")


def weekly(lines: list) -> str:
    def of(x):
        value = (x.get("utilization") or {}).get("seven_day")
        return "unknown" if value is None else f"{value:.2f}"
    return f"- Weekly use: {of(lines[0])} at the first run, {of(lines[-1])} at the last" if lines else "- Weekly use: unknown"


def chose_by_cost(lines: list) -> list:
    """decide.py's sentence that stage 1 chose by cost, when the scores of these lines are that close."""
    arms = ("K", "L") + decide.RULES["others"]
    mine = {a: [x for x in lines if x["arm"] == a] for a in arms}
    if not all(mine.values()):
        return []
    said = decide.by_cost({a: decide.task_mean(mine[a], decide.score_of) for a in arms})
    return [said, ""] if said else []


def render(all_lines: list, tasks: str, stage: int, other: str = None, reviews: dict = None,
           practice: tuple = None, raw: list = None) -> str:
    stub = any(x.get("stub") for x in all_lines)
    practice = tuple(practice or decide.RULES["practice"])
    other_cost = []
    lines = decide.select(all_lines, stage, stub=True)
    if raw is not None:
        raw_matches(all_lines, raw)
    above, notes = [], []
    if stage == 1:
        lines = [x for x in lines if x["task"] in practice]
        final = True
    else:
        if not other:
            raise decide.RuleError("a report of stage 2 needs --other")
        plus, _ = decide.b_plus_line(all_lines, stub=True)
        arms = [other, decide.RULES["added"]] + (["B+"] if plus else [])
        got = decide.stage2(all_lines, arms, reviews, stub=True)
        final, other_cost = got["final"], got.get("other_cost", [])
        before = None
        if final:
            if raw is None:
                raise decide.RuleError("a report of stage 2 with its final answer needs --raw <runs.jsonl>")
            before = decide.stage2(raw, arms, reviews, stub=True)
        above, notes = top_of_stage_2(got, before)
        if final:
            notes += decide.nearly_notes(raw, got)
    out = [f"# {'STUB: ' if stub else ''}Round 3 of the path B pilot: stage {stage}", ""]
    if stage == 1 and "S3" in practice:
        above = [S3_UNFAIR]
    for paragraph in above:
        out += [paragraph, ""]
    out += [B_HELPED, ""]
    if notes:
        out += ["## Notes beside the answer", ""] + [f"- {n}" for n in notes] + [""]
    out += first_tables(lines, stage)
    if stage == 1:
        out += chose_by_cost(lines)
    if other_cost:
        out += ["## The 5-times rule with the other costs", ""] + [f"- {line}" for line in other_cost] + [""]
    out += ["## Where the runs fail", ""] + (kinds_table(lines, tasks) if final else [WAITS]) + [""]
    out += ["## Per arm", ""]
    for arm in rows_of(lines):
        out += arm_block(lines, arm)
    out += ["## What each check brought", ""] + (brought(lines, tasks, raw) if final else [WAITS]) + [""]
    out += ["## The process and the pieces", ""] + process_block(lines) + [""]
    out += ["## Copied text", ""] + copied_block(lines) + [""]
    out += ["## Skills loaded", ""] + skills_block(lines) + [""]
    low, high = spent(all_lines)
    out += ["## Use and money", "", weekly(lines), f"- Money really spent: {span(low, high)} USD (every line of the file, "
            f"each call once)", "- Failed attempts are counted only where a line holds them.", short_line(all_lines), ""]
    out += ["## Hidden defects of the runtime", "",
            "These rules of the fixtures and the driver removed obstacles that would only hurt B. A \"keep path B\" means they must be fixed in the "
            "product:", ""] + [f"- {s}" for s in FIXTURE_RULES] + [""]
    out += ["## What this round cannot say", ""] + [f"- {s}" for s in cannot_say(practice, other if stage == 2 else None)]
    out += ["", "This report writes no lab evidence and moves no band."]
    return "\n".join(out) + "\n"


# --- the pairs -------------------------------------------------------------------------------------------------------------

def _left_out(parts: list) -> bool:
    return (".git" in parts or "__pycache__" in parts or parts[0] == "hidden"
            or parts[:2] == ["docs", "workbench"])


def project_files(root: str) -> dict:
    """{relative path: file} of a project, without what is not the work: .git, hidden/, caches and docs/workbench/. A root
    .gitignore is work: the driver writes none. A link is followed only to a file inside the project."""
    found, inside = {}, os.path.realpath(root) + os.sep
    for folder, _, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if _left_out(rel.split("/")) or not os.path.isfile(path):
                continue
            if os.path.islink(path) and not os.path.realpath(path).startswith(inside):
                continue
            found[rel] = path
    return found


def _bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def _write(path: str, body: bytes) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(body)


def _side(home: str, run: dict, task: dict, fixture: str, run_paths: list) -> None:
    graded = run.get("graded_dir")
    if not graded or not os.path.isdir(graded):
        raise decide.RuleError(f"arm {run['arm']}, task {run['task']}, run {run['run']}: no graded folder")
    before, after = project_files(fixture), project_files(graded)
    hide = {p for path in [graded] + run_paths for p in (os.path.abspath(path), os.path.realpath(path))}
    os.makedirs(home)
    for rel, path in sorted(after.items()):
        body = _bytes(path)
        if rel in before and _bytes(before[rel]) == body:
            continue
        for found in sorted(hide, key=len, reverse=True):
            body = body.replace(found.encode(), b"<run>")
        _write(os.path.join(home, rel if rel in task["deliverables"] else os.path.join("extra", rel)), body)
    deleted = sorted(set(before) - set(after))
    if deleted:
        _write(os.path.join(home, "deleted.txt"), "".join(f"{rel}\n" for rel in deleted).encode())


def make_pairs(all_lines: list, tasks: str, out: str, arm: str, seed: int, out_folder: str) -> None:
    """18 pairs of the arm and P+, three repetitions of each task, drawn with the seed from those both have."""
    lines = decide.select(all_lines, 2, stub=True)
    jobs = {a: decide.by_job(lines, a) for a in (arm, "P+")}
    if arm == "P+" or not jobs[arm]:
        raise decide.RuleError(f"no lines of stage 2 for the arm {arm}")
    if os.path.exists(out) and os.listdir(out):
        raise decide.RuleError(f"{out} is not empty")
    rng = random.Random(seed)
    drawn = []
    for task in decide.RULES["tasks"]:
        both = sorted(r for t, r in set(jobs[arm]) & set(jobs["P+"]) if t == task)
        if len(both) < PAIRS_PER_TASK:
            raise decide.RuleError(f"task {task}: {arm} and P+ need {PAIRS_PER_TASK} repetitions both have, not {len(both)}")
        drawn += [(task, run) for run in sorted(rng.sample(both, PAIRS_PER_TASK))]
    sides = {"arm": arm, "seed": seed, "pairs": {}}
    for number, (task, run) in enumerate(drawn, 1):
        name = f"pair-{number:02d}"
        first, second = (arm, "P+") if rng.random() < 0.5 else ("P+", arm)
        sides["pairs"][name] = {"A": first, "B": second, "task": task, "run": run}
        with open(os.path.join(tasks, task, "task.json"), encoding="utf-8") as f:
            described = json.load(f)
        home = os.path.join(out, "review", name)
        _write(os.path.join(home, "request.md"), (described["request"] + "\n").encode())
        for letter, who in (("A", first), ("B", second)):
            _side(os.path.join(home, letter), jobs[who][(task, run)], described, os.path.join(tasks, task, "fixture"),
                  [out_folder])
    _write(os.path.join(out, "sides.json"), (json.dumps(sides, indent=1) + "\n").encode())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--results", required=True)
    parser.add_argument("--tasks", required=True)
    parser.add_argument("--stage", type=int, choices=(1, 2))
    parser.add_argument("--other", choices=decide.RULES["tie_order"])
    parser.add_argument("--reviews", action="append")
    parser.add_argument("--raw")
    parser.add_argument("--practice")
    parser.add_argument("--write")
    parser.add_argument("--pairs")
    parser.add_argument("--arm", choices=decide.RULES["arms"])
    parser.add_argument("--seed", type=int)
    args = parser.parse_args(argv)
    try:
        lines = decide.read_jsonl(args.results)
        if args.pairs:
            if args.arm is None or args.seed is None:
                raise decide.RuleError("--pairs needs --arm and --seed")
            make_pairs(lines, args.tasks, args.pairs, args.arm, args.seed,
                       os.path.dirname(os.path.abspath(args.results)))
            return 0
        if args.stage is None:
            raise decide.RuleError("a report needs --stage")
        text = render(lines, args.tasks, args.stage, other=args.other, reviews=decide.read_reviews(args.reviews),
                      practice=args.practice.split(",") if args.practice else None,
                      raw=decide.read_jsonl(args.raw) if args.raw else None)
    except (OSError, ValueError, KeyError) as e:
        print(f"Error: {e!r}" if isinstance(e, KeyError) else f"Error: {e}", file=sys.stderr)
        return 2
    if args.write:
        with open(args.write, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
