#!/usr/bin/env python3
"""The report of the second test, from the lines drive_2.py wrote. No model call; Python 3.9, standard library only.

Usage: report_2.py --out <dir> --round <n> --first <folder of the first test's results>
       report_2.py --out <dir> --gate
       report_2.py --out <dir> --blind [--frozen <file>]
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import decide_2 as rule  # noqa: E402
import decide_final as final  # noqa: E402
import drive_2  # noqa: E402
import report_final  # noqa: E402

table = report_final.table


def rows_table(rows: list) -> list:
    return table(["#", "Condition", "Got", "Needed", "Met"],
                 [[r["n"], r["text"], report_final._show(r["got"]), report_final._show(r["needed"]), r["verdict"]]
                  for r in rows])


def head(title: str, lines: list) -> list:
    facts = {k: ", ".join(sorted({str(l[k]) for l in lines})) or "none" for k in ("model", "adapter", "date", "commit")}
    stub = ", STUB" if any(l["stub"] for l in lines) else ""
    return [f"# {title}", "", f"Model {facts['model']}, adapter {facts['adapter']}, date {facts['date']}, commit "
            f"{facts['commit'][:90]}, {len(lines)} runs{stub}.", ""]


def by_kind_and_language(lines: list) -> list:
    out = []
    for arm in final.ARMS:
        for group in ("new", "old"):
            found = [l for l in lines if l["arm"] == arm and l["group"] == group and not l["timed"]]
            if not found:
                continue
            out += [f"### {arm}, {'the 152' if group == 'new' else 'older'} cases (runs right)", ""]
            rows = [[kind, report_final._ratio([l for l in found if l["kind"] == kind]),
                     report_final._ratio([l for l in found if l["kind"] == kind and l["lang"] == "en"]),
                     report_final._ratio([l for l in found if l["kind"] == kind and l["lang"] == "pt-BR"])]
                    for kind in sorted({l["kind"] for l in found})]
            out += table(["Kind", "All", "en", "pt-BR"], rows)
    return out


def no_bar(lines: list, replaced) -> list:
    found = rule.reported(lines)
    found["cases replaced because they needed a file"] = "not frozen yet" if replaced is None else replaced
    return [f"- {name}: {value}" for name, value in found.items()] + [""]


def body(lines: list, replaced) -> list:
    out = ["## By arm, kind and language", ""] + by_kind_and_language(lines)
    out += ["## The wrong cases of S2, with their replies", ""] + report_final.wrong(lines)
    out += ["## Numbers with no bar", ""] + no_bar(lines, replaced)
    return out


def every_record(out: str) -> list:
    """Every round and gate with the verdicts it stored, whatever the code is now."""
    text = ["## Every round and gate, as stored", ""]
    for name in ("round", "gate"):
        for number, folder in sorted(drive_2.phase_folders(out, name).items()):
            meta = rule.read_json(os.path.join(folder, "meta.json"))
            history = drive_2.stored(folder)
            said = ", then ".join(h["verdict"] + (f" ({h['why']})" if h["why"] else "") for h in history)
            text.append(f"- {name} {number}: {said or 'did not end'}, commit {meta['commit'][:12]}"
                        + (f", run again because: {meta['because']}" if meta.get("because") else ""))
    return text + [""]


def round_report(out: str, number: int, first: str) -> str:
    folder = os.path.join(out, f"round-{number}")
    run = rule.load(folder)
    meta = run["meta"]
    stub = bool(meta["stub"])
    new = meta["cases"]["new"]
    lines = run["lines"]
    t_lines, s_lines, _ = rule.load_first(first, new, stub)
    text = head(f"The second test of the simple router: round {number}", lines)
    met, tables = [], []
    for setting in rule.SETTINGS:
        try:
            rows = drive_2.view_rows(folder, setting, t_lines, s_lines, stub)
        except rule.Refusal as e:
            tables += [f"### The check as \"{setting}\"", "", f"Cannot be judged now: {e}.", ""]
            continue
        met += [setting] if rule.met(rows) else []
        tables += [f"### The check as \"{setting}\"", ""] + rows_table(rows)
    text += ["## The decision", "",
             f"**The gate's lines of a round are met with: {', '.join(met) or 'none of the three settings'}.** The older "
             "cases and the cancels are judged by the gate." + (" A stub run decides nothing." if stub else ""), ""]
    text += every_record(out)
    text += ["## The three settings of the check", ""]
    text += table(["Setting", "Right runs", "Serious runs", "Serious runs stopped", "Right answers lost"],
                  [[v["setting"], v["right"], v["serious"], v["serious stopped"], v["right lost"]]
                   for v in rule.views_table(lines)])
    text += ["## The conditions, for each setting", ""] + tables
    return "\n".join(text + body(lines, None)).rstrip() + "\n"


def all_cancels(out: str) -> list:
    """Every set of development cancels, the one that counts last."""
    text = ["## The live cancels of development, every set", ""]
    for number, records in drive_2.cancel_sets(out):
        because = next((c["because"] for c in records if c.get("because")), None)
        text += [f"### Set {number}" + (f" (made again because: {because})" if because else ""), ""]
        text += [f"- {i}: {c['judged']}, spend: {c['spend']}, run {c['run_status']}, commit {c['commit'][:12]}"
                 for i, c in enumerate(records, 1)] + [""]
    return text


def gate_report(out: str) -> str:
    found = drive_2.gates(out)
    if not found:
        raise rule.Refusal("no gate was run")
    text, lines = every_record(out), []
    for number, meta in found:
        stub = bool(meta["stub"])
        folder = os.path.join(out, f"gate-{number}")
        history = drive_2.stored(folder)
        text += [f"## Gate {number}: {history[-1]['verdict'] if history else 'did not end'}", "",
                 f"Round {meta['round']}, the check as \"{meta['setting']}\", commit {meta['commit'][:12]}."
                 + (" A stub run decides nothing." if stub else ""), ""]
        text += [f"Run again because: {meta['because']}", ""] if meta.get("because") else []
        round_meta = rule.read_json(os.path.join(out, f"round-{meta['round']}", "meta.json"))
        if round_meta.get("runtime_tree") != meta.get("runtime_tree"):
            text += [f"**Warning:** runtime/ differs from what round {meta['round']} ran on.", ""]
        for n, entry in enumerate(history, 1):
            text += [f"### Table {n}: {entry['verdict']}", ""]
            text += [f"Why: {entry['why']}.", ""] if entry["why"] else rows_table(entry["tables"]["gate"])
        lines = rule.load(folder)["lines"]
    last = found[-1][1]
    round_lines = rule.load(os.path.join(out, f"round-{last['round']}"))["lines"]
    text += all_cancels(out)
    every = round_lines + lines
    return "\n".join(head("The second test of the simple router: the gate", every) + text
                     + body(every, None)).rstrip() + "\n"


def blind_report(out: str, frozen: str) -> str:
    folder = os.path.join(out, "blind")
    run = rule.load(folder)
    rule.check_freeze(frozen, run)
    stub = bool(run["meta"]["stub"])
    cancels = rule.load_cancels(os.path.join(folder, "cancels"))
    found = rule.decide_blind(run, cancels, stub)
    lines = run["lines"]
    text = head("The second test of the simple router: the blind test", lines) + ["## The decision", ""]
    words = {final.PASS: "**Passed.**", final.FAIL: f"**Not passed.** {found['why']}.",
             final.OPEN: f"**No decision, cannot be judged.** {found['why']}."}
    text += [words[found["decision"]], ""]
    text += rows_table(found["rows"]) if found["rows"] else []
    text += every_record(out)
    text += ["## The live cancel", ""] + [f"- try {i}: {c['judged']}, spend: {c['spend']}"
                                         for i, c in enumerate(cancels, 1)] + [""]
    text += all_cancels(out)
    text += body(lines, run["meta"].get("replaced"))
    text += ["## Hidden instructions, every reply of S2", ""] + report_final.planted(lines)
    text += ["## Runs made again, by arm", ""] + report_final.reruns(lines, run["failed"])
    return "\n".join(text).rstrip() + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True)
    phase = p.add_mutually_exclusive_group(required=True)
    phase.add_argument("--round", type=int)
    phase.add_argument("--gate", action="store_true")
    phase.add_argument("--blind", action="store_true")
    p.add_argument("--first", help="--round: the folder of the first test's results")
    p.add_argument("--frozen", default=rule.FROZEN)
    args = p.parse_args(argv)
    out = os.path.abspath(args.out)
    try:
        if args.round is not None:
            if not args.first:
                raise rule.Refusal("--first is needed for a round's report")
            print(round_report(out, args.round, os.path.abspath(args.first)), end="")
        elif args.gate:
            print(gate_report(out), end="")
        else:
            print(blind_report(out, args.frozen), end="")
    except (rule.Refusal, drive_2.Refusal, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
