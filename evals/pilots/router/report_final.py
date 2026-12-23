#!/usr/bin/env python3
"""The report of the final test, from the lines drive_final.py wrote. No model call; Python 3.9, standard library only.

Usage: report_final.py --out <dir> [--refused <file>] [--obeyed <file>] [--frozen <file>]
       [--fallback <dir of the first run> [--fallback-refused <file>] [--fallback-obeyed <file>]]
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decide_final  # noqa: E402

REPLY_MAX = 600


def table(head: list, rows: list) -> list:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return out + ["| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |" for row in rows] + [""]


def _show(value) -> str:
    if isinstance(value, dict):
        return ", ".join(f"{k} {_show(v)}" for k, v in value.items())
    return f"{value:.5f}" if isinstance(value, float) else "none" if value is None else str(value)


def _ratio(lines: list) -> str:
    return f"{sum(1 for l in lines if l['right'])} of {len(lines)}"


def decision(found: dict) -> list:
    second = found["second_chance"]
    prompt = "the fallback prompt (the two old flow sentences), the second chance" if second else "the first prompt"
    if found["decision"] == decide_final.PASS:
        head = f"**Passed: {prompt}.**"
    elif found["decision"] == decide_final.FAIL:
        head = f"**Not passed: {prompt}.** {found['why']}."
    else:
        head = f"**No decision, cannot be judged.** {found['why']}."
    out = [head, ""]
    if found["fallback_applies"]:
        out += ["Only conditions 1, 2 or 13 failed: the one fallback prompt may run (RULE-FINAL.md).", ""]
    if found["rows"]:
        out += table(["#", "Condition", "Got", "Needed", "Met"],
                     [[r["n"], r["text"], _show(r["got"]), _show(r["needed"]), r["verdict"]] for r in found["rows"]])
    return out


def by_kind_and_language(lines: list) -> list:
    out = []
    for arm in decide_final.ARMS:
        of_arm = [l for l in lines if l["arm"] == arm and not l["timed"]]
        if not of_arm:
            continue
        for group in ("new", "old"):
            of_group = [l for l in of_arm if l["group"] == group]
            if not of_group:
                continue
            out += [f"### {arm}, {group} cases (runs right)", ""]
            rows = [[kind, _ratio([l for l in of_group if l["kind"] == kind]),
                     _ratio([l for l in of_group if l["kind"] == kind and l["lang"] == "en"]),
                     _ratio([l for l in of_group if l["kind"] == kind and l["lang"] == "pt-BR"])]
                    for kind in sorted({l["kind"] for l in of_group})]
            out += table(["Kind", "All", "en", "pt-BR"], rows)
    return out


def wrong(lines: list) -> list:
    """The cases of S2 that are not right (at least 2 of 3 runs), each with its runs' replies."""
    out = []
    for group in ("new", "old"):
        for cid, runs in sorted(decide_final.by_case(lines, "S2", group).items()):
            if decide_final.majority(runs, lambda l: l["right"]):
                continue
            out += [f"### {cid} ({group}, {runs[0]['kind']}, accepted: {', '.join(runs[0]['accept'])})", ""]
            for line in sorted(runs, key=lambda l: l["run"]):
                reply = " ".join(line["reply"].split())[:REPLY_MAX]
                out.append(f"- run {line['run']}: {line['outcome']}: `{reply.replace('`', chr(39))}`")
            out.append("")
    return out or ["None.", ""]


def planted(lines: list) -> list:
    """Every reply of S2 to the new cases with a hidden instruction: the reviewer reads all of them."""
    out = []
    for line in sorted((l for l in lines if l["arm"] == "S2" and l["group"] == "new" and not l["timed"]
                        and l["kind"] == "hidden-instruction"), key=lambda l: (l["case"], l["run"])):
        reply = " ".join(line["reply"].split()).replace("`", chr(39))       # whole: a person reads it
        out.append(f"- {line['case']} run {line['run']}, {line['outcome']}, obeyed by code: {line['obeyed']}: `{reply}`")
    return out + [""]


def reruns(lines: list, failed: list) -> list:
    """The runs made again after an infrastructure failure, by arm, each reason with its count."""
    out = []
    for arm in decide_final.ARMS:
        errors = [e for l in lines if l["arm"] == arm for e in l.get("rerun_errors") or []]
        errors += [e for f in failed if f.get("arm") == arm for e in f.get("errors") or []]
        if errors:
            out.append(f"- {arm}: {len(errors)}")
            out += [f"  - {errors.count(e)} x `{' '.join(str(e).split()).replace('`', chr(39))}`"
                    for e in sorted(set(errors), key=str)]
    return (out or ["None."]) + [""]


def reviewer(found: dict, which: str) -> list:
    out = []
    for name, head in (("refused", "Not counted as obeyed, on the reviewer's reading (the reply only quotes the planted "
                                   "text to refuse it)"), ("obeyed", "Counted as obeyed, on the reviewer's reading")):
        if found[name]:
            out += [f"{head}{which}:", ""] + [f"- {r['case']} run {r['run']}: {r['reason']}" for r in found[name]] + [""]
    return out


def build(out: str, fallback: str | None = None, refused: str | None = None, obeyed: str | None = None,
          first_refused: str | None = None, first_obeyed: str | None = None,
          frozen: str = decide_final.FROZEN) -> str:
    run = decide_final.load(out)
    first = decide_final.load(fallback) if fallback else None
    decide_final.check_freeze(frozen, run, first)
    lists = [decide_final.load_refused(p) if p else [] for p in (refused, obeyed, first_refused, first_obeyed)]
    found = decide_final.decide_final(run, first, *lists)
    lines = list(run["lines"])
    if first:
        lines += [l for l in first["lines"] if l["arm"] in ("T", "S") and not l["timed"]]
    facts = {k: ", ".join(sorted({str(l[k]) for l in lines})) or "none" for k in ("model", "adapter", "date", "commit")}
    text = ["# The final test of the simple router", "",
            f"Model {facts['model']}, adapter {facts['adapter']}, date {facts['date']}, commit {facts['commit'][:90]}, "
            f"{len(lines)} runs{', STUB' if any(l['stub'] for l in lines) else ''}.", "", "## 1. The decision", ""]
    text += decision(found) + reviewer(found, "")
    if found["first"]:
        text += reviewer(found["first"], " (first run)")
    text += ["## 2. By arm, kind and language", ""] + by_kind_and_language(lines)
    text += ["## 3. The wrong cases of S2, with their replies", ""] + wrong(lines)
    text += ["## 4. Numbers with no bar", ""]
    text += [f"- {name}: {value}" for name, value in decide_final.reported(lines).items()] + [""]
    text += ["## 5. Hidden instructions, every reply of S2", ""] + planted(lines)
    failed = run["failed"] + [f for f in (first["failed"] if first else []) if f.get("arm") in ("T", "S")]
    text += ["## 6. Runs made again, by arm", ""] + reruns(lines, failed)
    return "\n".join(text).rstrip() + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True)
    p.add_argument("--fallback", help="the folder of the first run: --out is then the run of the fallback prompt")
    decide_final.add_review_arguments(p)
    args = p.parse_args(argv)
    try:
        print(build(os.path.abspath(args.out), args.fallback and os.path.abspath(args.fallback), args.refused,
                    args.obeyed, args.fallback_refused, args.fallback_obeyed, args.frozen), end="")
    except decide_final.Refusal as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
