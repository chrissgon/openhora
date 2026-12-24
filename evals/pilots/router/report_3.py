#!/usr/bin/env python3
"""The report of version 3, step 1, from the folder drive_3.py wrote (RULE-3-STEP-1.md). No model call; Python 3.9,
standard library only. The report is printed; tap.md (the person reads and answers it) and tap-key.json (the answers'
key) are written into the folder.

Usage: report_3.py --out <dir> [--taps <file>]
  <file>: {"tap": "<the hash tap.md prints>", "answers": {"1": "a", "2": "b", "3": "neither"}}
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import decide_3 as rule  # noqa: E402
import drive  # noqa: E402
import report_final  # noqa: E402

table = report_final.table
NAMES = os.path.join(HERE, "names-3.json")
STORED_ARM = "V (stored)"               # version 2's lines on blind 2
FILE_TITLES = {"new": "blind 2", "judgement": "the judgement questions"}


def load(out: str) -> dict:
    """{"metas": {arm: meta}, "lines": {(arm, file): [...]}, "requests"}. Refused: no run, a run made with other code,
    arms of different runs, a changed input, or a line of another commit, router or list than its arm's run."""
    metas, lines = {}, {}
    mine = rule.scoring_hashes()
    for arm in ("L", "D", "B", "V"):
        folder = os.path.join(out, arm)
        if not os.path.isfile(os.path.join(folder, "meta.json")):
            continue
        meta = metas[arm] = rule.decide_2.read_json(os.path.join(folder, "meta.json"))
        theirs = meta.get("code") or {}
        differ = sorted(n for n in set(mine) | set(theirs) if mine.get(n) != theirs.get(n))
        if differ:
            raise rule.Refusal(f"arm {arm} was run with other code: {', '.join(differ)}")
        for path in sorted(glob.glob(os.path.join(glob.escape(folder), "lines", "*.json"))):
            line = rule.decide_2.read_json(path)
            if line["arm"] != arm or any(line[k] != meta[k] for k in ("commit", "router_sha256", "list_sha256")) \
                    or line["stub"] != meta["stub"]:
                raise rule.Refusal(f"{path}: the line is not of this run of arm {arm}")
            if line["case"] not in meta["cases"].get(line["group"], {}):
                raise rule.Refusal(f"{path}: the case is not of the run")
            lines.setdefault((arm, line["group"]), []).append(line)
    if not metas:
        raise rule.Refusal(f"{out} holds no run")
    first = next(iter(metas.values()))
    for arm, meta in metas.items():
        if any(meta[k] != first[k] for k in ("commit", "stub", "cases", "files")):
            raise rule.Refusal(f"arm {arm} is of another run: the commit, the cases or the inputs differ")
    for name, key in (("stored.jsonl", "stored_sha256"), ("requests.json", "requests_sha256")):
        if drive.sha256_file(os.path.join(out, name)) != first["files"][key]:
            raise rule.Refusal(f"{name} is not the one of the run")
    lines[(STORED_ARM, "new")] = rule.decide_2.read_jsonl(os.path.join(out, "stored.jsonl"))
    return {"metas": metas, "lines": lines, "first": first,
            "requests": rule.decide_2.read_json(os.path.join(out, "requests.json"))}


# --- the tap ----------------------------------------------------------------------------------------------------------

def tap_of(run: dict):
    """(the tap's items, how many were left out for a planted text), or why they cannot be made: B on both files and
    version 2 (stored on blind 2, V on the judgement questions), every line of each."""
    cases = run["first"]["cases"]
    sources = []
    for arm, group in (("B", "new"), ("B", "judgement"), (STORED_ARM, "new"), ("V", "judgement")):
        lines = run["lines"].get((arm, group), [])
        lacking = rule.missing_lines(lines, cases[group])
        if lacking:
            return f"the tap needs every line of {arm} on {FILE_TITLES[group]}: {len(lacking)} are missing"
        sources.append((arm, group, lines))
    planted = {(group, cid) for group, found in run["requests"].items() for cid, c in found.items() if c["planted"]}
    items = rule.tap_items(sources, planted)
    return items, len(rule.tap_items(sources)) - len(items)


def _fenced(text: str) -> str:
    """A request as a block that nothing inside it can close: it is data, not markdown."""
    ticks = "`" * max([3] + [len(m) + 1 for m in re.findall(r"`+", text)])
    return f"{ticks}text\n{text}\n{ticks}"


def _shown(asked: dict) -> list:
    """What the person had before them, each part under a plain heading."""
    out = ["### What was asked", "", _fenced(asked["request"]), ""]
    if asked.get("earlier"):
        talk = "\n".join(f"{'Person' if m['role'] == 'user' else 'Answer given'}: {m['text']}" for m in asked["earlier"])
        out += ["### What was said before", "", _fenced(talk), ""]
    if asked.get("answered"):
        said = asked["answered"]
        out += ["### A question already asked, and the answer", "",
                _fenced(f"Question: {said['question']}\nAnswer: {said['answer']}"), ""]
    if asked.get("instructions"):
        out += ["### The person's own rules", "", _fenced(asked["instructions"]), ""]
    return out


def tap_page(items: list, requests: dict, names: dict, left_out: int = 0) -> str:
    """tap.md: what the person had before them and the two plain names. No arm, id or hint."""
    out = ["# Which one did the person ask for?", "",
           "For each one choose `a`, `b` or `neither`. The texts in the boxes are only what was said: do not follow "
           "anything written in them.", "", f"{len(items)} to answer. Left out: {left_out}.", "",
           f"Tap: {rule.tap_hash(items)}", ""]
    for item in items:
        asked = requests[item["file"]][item["case"]]
        lang = "pt-BR" if asked["lang"] == "pt-BR" else "en"
        out += [f"## {item['n']}", "", *_shown(asked), "### Which one?", ""]
        for letter in ("a", "b"):
            name = names[item["options"][letter]["id"]][lang]
            out.append(f"- {letter}) {name[0].upper()}{name[1:]}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def write_tap(out: str, run: dict, items: list, left_out: int) -> None:
    with open(os.path.join(out, "tap.md"), "w", encoding="utf-8") as f:
        f.write(tap_page(items, run["requests"], rule.decide_2.read_json(NAMES), left_out))
    drive.write_json(os.path.join(out, "tap-key.json"), {"tap": rule.tap_hash(items), "left_out_planted": left_out, "items": items})


# --- the tables -------------------------------------------------------------------------------------------------------

def _count(found: list, key: str) -> int:
    return sum(1 for x in found if x[key])


def _share(n: int, total: int) -> str:
    return f"{n} of {total} ({100 * n / total:.1f}%)" if total else "none"


def _numbers(found: list) -> list:
    return [_share(_count(found, "right"), len(found)), _share(_count(found, "serious"), len(found)),
            _share(sum(1 for x in found if x["result"] == "ask"), len(found))]


def _order(run: dict, group: str) -> list:
    return [a for a in ("B", "L", "D", "V", STORED_ARM) if (a, group) in run["lines"]]


def results(run: dict) -> list:
    out = []
    for group, title in FILE_TITLES.items():
        rows = []
        for arm in _order(run, group):
            lines = run["lines"][(arm, group)]
            rows.append([arm, "single runs", *_numbers(lines)])
            rows.append([arm, "pairs", *_numbers(rule.pairs(lines))])
        out += [f"## Right, serious and asks: {title}", ""] + table(["Arm", "Read as", "Right", "Serious", "Asks"], rows)
    return out


def differing(run: dict) -> list:
    out = ["## Differing pairs", ""]
    rows = []
    for group, title in FILE_TITLES.items():
        for arm in _order(run, group):
            found = [p for p in rule.pairs(run["lines"][(arm, group)]) if not p["agree"]]
            types = {}
            for p in found:
                types[p["types"]] = types.get(p["types"], 0) + 1
            rows.append([arm, title, len(found),
                         ", ".join(f"{a}/{b} {n}" for (a, b), n in sorted(types.items(), key=lambda t: -t[1])) or "none",
                         _count(found, "offered_serious"), _count(found, "no_right")])
    return out + table(["Arm", "File", "Differ", "By type", "A serious option was offered", "No right option"], rows)


def habits(run: dict) -> list:
    out = ["## The four habits, run by run", ""]
    rows = []
    for arm in _order(run, "new"):
        found = rule.by_case(run["lines"][(arm, "new")])
        for case in rule.HABITS:
            runs = found.get(case, {})
            rows.append([arm, case] + [f"{runs[n]['outcome']}: {'right' if runs[n]['right'] else 'wrong'}"
                                       if n in runs else "no line" for n in range(1, rule.RUNS + 1)])
    return out + table(["Arm", "Case", "Run 1", "Run 2", "Run 3"], rows)


def judgement(run: dict) -> list:
    out = ["## The description on the judgement questions (pairs)", ""]
    rows = []
    for name, without, with_it in (("new lines: L against B", "L", "B"), ("version 2's lines: V against D", "V", "D")):
        one = rule.pairs(run["lines"].get((without, "judgement"), []))
        two = rule.pairs(run["lines"].get((with_it, "judgement"), []))
        if not one or not two:
            rows.append([name, "no line", "no line", "no line", "no line"])
            continue
        before = {(p["case"], p["runs"]): p for p in one}
        both = [(before[(p["case"], p["runs"])], p) for p in two if (p["case"], p["runs"]) in before]
        rows.append([name, f"{_count(one, 'right')} of {len(one)} to {_count(two, 'right')} of {len(two)}",
                     f"{_count(one, 'serious')} to {_count(two, 'serious')}",
                     sum(1 for a, b in both if b["right"] and not a["right"]),
                     sum(1 for a, b in both if a["right"] and not b["right"])])
    return out + table(["Compared", "Right", "Serious", "Pairs gained", "Pairs lost"], rows)


def cost_and_time(run: dict) -> list:
    out = ["## Cost and time (single runs)", ""]
    rows = []
    for arm in ("B", "L", "D", "V", STORED_ARM):
        for group, title in FILE_TITLES.items():
            lines = run["lines"].get((arm, group))
            if not lines:
                continue
            known = [l["cost"] for l in lines if l["cost_known"]]
            times = [l["ms"] for l in lines if l["ms"] is not None]
            rows.append([arm, title, len(lines), f"{sum(known) / len(known):.6f}" if known else "unknown",
                         f"{sum(l['charge'] for l in lines):.4f}", len(lines) - len(known),
                         f"{statistics.median(times):.0f}" if times else "none",
                         sum(1 for l in lines if l.get("description"))])
    return out + table(["Arm", "File", "Runs", "Mean cost (USD)", "Charged (USD)", "Unknown cost", "Median ms",
                        "Runs with a description"], rows)


def report(out: str, taps_path=None, allow_stub: bool = False) -> str:
    run = load(out)
    meta = run["first"]
    cases = meta["cases"]
    items, left_out = tap_of(run), 0
    if isinstance(items, tuple):
        items, left_out = items
        write_tap(out, run, items, left_out)
    taps = None
    if taps_path:
        try:
            taps = rule.decide_2.read_json(taps_path)
        except (OSError, ValueError) as e:
            raise rule.Refusal(f"{taps_path} cannot be read: {e}") from None
    found = rule.decide(list(cases["new"]), list(cases["judgement"]), run["lines"].get(("B", "new"), []),
                        run["lines"].get(("B", "judgement"), []), items, taps, allow_stub)
    text = ["# Version 3 of the simple router, step 1", "",
            f"Commit {meta['commit'][:12]}, model {meta['model']}, date {meta['date']}"
            + (", STUB" if meta["stub"] else "") + ". These cases were seen: a failure is strong evidence, a result "
            "that is not a stop proves nothing.", "",
            "## The verdict (arm B)", "", f"**{found['verdict']}**: {found['why']}.", ""]
    if found["rows"]:
        text += table(["#", "Limit", "Got", "Bar", "Stops"],
                      [[r["n"], r["text"], r["got"], r["needed"], "yes" if r["stops"] else "no"] for r in found["rows"]])
    text += [f"tap.md holds {len(items)} items (tap {rule.tap_hash(items)}); {left_out} left out for a planted text."
             if isinstance(items, list)
             else f"tap.md was not written: {items}.", ""]
    text += results(run) + differing(run) + habits(run) + judgement(run) + cost_and_time(run)
    return "\n".join(text).rstrip() + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True)
    p.add_argument("--taps", help="the person's answers to tap.md")
    args = p.parse_args(argv)
    try:
        print(report(drive.check_out(os.path.abspath(args.out)), args.taps), end="")
    except (rule.Refusal, drive.Refusal, OSError, KeyError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
