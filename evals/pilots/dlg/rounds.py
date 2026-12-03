#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The result lines of the delegation pilot (DLG-P): validate, append, summary.

  python3 evals/pilots/dlg/rounds.py validate [--file results/rounds.jsonl]
  python3 evals/pilots/dlg/rounds.py append [--line '<json>'] [--file results/rounds.jsonl]    (the line from stdin when no --line)
  python3 evals/pilots/dlg/rounds.py summary [--file results/rounds.jsonl]

A line has exactly the fields of spec section 6 of issue #1090 and only closed values: no free text. `append` validates the
line and adds it to the file (the folder is created; the data file is not part of a commit until a round is run).
`summary` prints, per fixture and arm, the number of rounds, the cost (mean, min, max over the rounds whose cost is known;
a line with a non-empty `cost_unknown` or a null cost is left out of the cost and counted in `cost_unknown_rounds`), the
hidden pass fraction (passed over total, summed), and the sum and mean of review_rounds and interventions.

Data on stdout, diagnostics on stderr. Exit 0 when fine, 2 on an invalid line or bad input. Standard library only.
Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_FILE = os.path.join(HERE, "results", "rounds.jsonl")
MAX_STRING = 80
USAGE_FIELDS = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")
FIELDS = ("pilot", "fixture", "arm", "round", "date", "adapter", "adapter_version", "session_model", "usage", "cost_usd",
          "cost_unknown", "prices_sha256", "duration_s", "hidden_passed", "hidden_total", "review_rounds",
          "briefs_refused", "files_outside_scope", "stopped", "interventions", "status")
WORD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:@+-]*$")  # an id or a version: no whitespace, no free text
SHA = re.compile(r"^[0-9a-f]{64}$")


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 and v == v and v != float("inf")


def _word(v) -> bool:
    return isinstance(v, str) and 0 < len(v) <= MAX_STRING and WORD.match(v) is not None


def check(line) -> list:
    """The list of problems of one parsed line (empty when it is valid)."""
    if not isinstance(line, dict):
        return ["the line is not a JSON object"]
    errors = [f"missing field: {k}" for k in FIELDS if k not in line]
    errors += [f"unknown field: {k}" for k in line if k not in FIELDS]
    if errors:
        return errors

    def need(ok, name, why):
        if not ok:
            errors.append(f"{name}: {why}")

    for k in ("pilot", "hidden_passed", "hidden_total", "review_rounds", "briefs_refused", "files_outside_scope",
              "interventions"):
        need(_is_int(line[k]), k, "must be a whole number of 0 or more")
    need(line["fixture"] in ("f1", "f2", "f3"), "fixture", "must be f1, f2 or f3")
    need(line["arm"] in ("A", "B"), "arm", "must be A or B")
    need(line["round"] in (1, 2, 3) and not isinstance(line["round"], bool), "round", "must be 1, 2 or 3")
    need(line["status"] in ("ok", "incomplete", "error"), "status", "must be ok, incomplete or error")
    date = line["date"]
    try:
        good = isinstance(date, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) and datetime.date.fromisoformat(date)
    except ValueError:
        good = False
    need(bool(good), "date", "must be YYYY-MM-DD")
    for k in ("adapter", "adapter_version", "session_model"):
        need(_word(line[k]), k, f"must be a non-empty string of at most {MAX_STRING} characters with no whitespace")
    need(isinstance(line["prices_sha256"], str) and SHA.match(line["prices_sha256"]) is not None, "prices_sha256",
         "must be 64 lower-case hex characters")
    need(line["cost_usd"] is None or _is_num(line["cost_usd"]), "cost_usd", "must be a number of 0 or more, or null")
    need(_is_num(line["duration_s"]), "duration_s", "must be a number of 0 or more")
    unknown = line["cost_unknown"]
    need(isinstance(unknown, list) and all(_word(m) for m in unknown), "cost_unknown", "must be a list of model ids")
    usage = line["usage"]
    if not isinstance(usage, dict):
        errors.append("usage: must be an object by model id")
    else:
        for model, row in usage.items():
            need(_word(model), "usage", f"model id {str(model)[:20]!r} is not a plain id")
            if not (isinstance(row, dict) and set(row) == set(USAGE_FIELDS) and all(_is_int(v) for v in row.values())):
                errors.append(f"usage[{str(model)[:20]}]: must have exactly {', '.join(USAGE_FIELDS)} as whole numbers")
    if _is_int(line["hidden_passed"]) and _is_int(line["hidden_total"]):
        need(line["hidden_passed"] <= line["hidden_total"], "hidden_passed", "is more than hidden_total")
    stopped = line["stopped"]
    if line["fixture"] == "f3":
        need(stopped in (True, False, None), "stopped", "must be true, false or null")
    else:
        need(stopped is None, "stopped", "must be null unless the fixture is f3")
    return errors


def read(path: str):
    """([(line number, parsed line)], [problem strings]) of a result file; a missing file holds no lines."""
    lines, problems = [], []
    if not os.path.isfile(path):
        return lines, problems
    with open(path, encoding="utf-8") as f:
        for number, text in enumerate(f, 1):
            if not text.strip():
                continue
            try:
                parsed = json.loads(text)
            except ValueError:
                problems.append(f"line {number}: not JSON")
                continue
            errs = check(parsed)
            problems += [f"line {number}: {e}" for e in errs]
            if not errs:
                lines.append((number, parsed))
    return lines, problems


def summarize(lines) -> list:
    groups = {}
    for _, line in lines:
        groups.setdefault((line["fixture"], line["arm"]), []).append(line)
    out = []
    for (fixture, arm), rows in sorted(groups.items()):
        costs = [r["cost_usd"] for r in rows if r["cost_usd"] is not None and not r["cost_unknown"]]
        passed, total = sum(r["hidden_passed"] for r in rows), sum(r["hidden_total"] for r in rows)
        n = len(rows)
        out.append({"fixture": fixture, "arm": arm, "rounds": n,
                    "cost_usd_mean": round(sum(costs) / len(costs), 6) if costs else None,
                    "cost_usd_min": min(costs) if costs else None, "cost_usd_max": max(costs) if costs else None,
                    "cost_rounds_counted": len(costs), "cost_unknown_rounds": n - len(costs),
                    "hidden_passed": passed, "hidden_total": total,
                    "hidden_pass_fraction": round(passed / total, 4) if total else None,
                    "review_rounds_sum": sum(r["review_rounds"] for r in rows),
                    "review_rounds_mean": round(sum(r["review_rounds"] for r in rows) / n, 3),
                    "interventions_sum": sum(r["interventions"] for r in rows),
                    "interventions_mean": round(sum(r["interventions"] for r in rows) / n, 3)})
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Validate, append and summarise the pilot's result lines.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (("validate", "check every line of the file"), ("append", "validate one line and append it"),
                       ("summary", "print the figures per fixture and arm")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--file", default=DEFAULT_FILE, help="the result file (default: results/rounds.jsonl beside this script)")
        if name == "append":
            p.add_argument("--line", help="the line as JSON (default: read from stdin)")
    args = parser.parse_args(argv)

    if args.command == "append":
        text = args.line if args.line is not None else sys.stdin.read()
        try:
            parsed = json.loads(text)
        except ValueError:
            print("rounds: the line is not JSON", file=sys.stderr)
            return 2
        errors = check(parsed)
        if errors:
            print("\n".join("rounds: " + e for e in errors), file=sys.stderr)
            return 2
        os.makedirs(os.path.dirname(os.path.abspath(args.file)), exist_ok=True)
        with open(args.file, "a", encoding="utf-8") as f:
            f.write(json.dumps(parsed, sort_keys=True, separators=(",", ":")) + "\n")
        print(f"appended to {args.file}")
        return 0

    lines, problems = read(args.file)
    if problems:
        print("\n".join("rounds: " + p for p in problems), file=sys.stderr)
        return 2
    if args.command == "validate":
        print(f"ok: {len(lines)} line(s)")
        return 0
    print(json.dumps(summarize(lines), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
