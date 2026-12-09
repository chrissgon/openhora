#!/usr/bin/env python3
"""Tabulate the assertion verdicts of an eval event folder.

Usage: python3 event_assertions.py --event evals-workspace/<name>/iteration-<n>

Reads every eval-<case>/<variant>/run-<k>/grading.json under the event folder and prints one JSON
object on stdout: "configurations" (the variant folders found), "passed_everywhere" (each assertion
that passed in every run of every configuration of its case) and "failed" (each assertion that failed
in at least one run, with the runs that failed it). Diagnostics go to stderr; exit 2 when no
grading.json is found.
"""
import argparse
import json
import pathlib
import sys


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--event", required=True, help="the event folder")
    root = pathlib.Path(p.parse_args(argv).event)
    rows, configs = {}, {}
    for g in sorted(root.glob("eval-*/*/run-*/grading.json")):
        case, variant, run = g.parts[-4][5:], g.parts[-3], g.parts[-2]
        configs.setdefault(case, set()).add(variant)
        try:
            results = json.loads(g.read_text(encoding="utf-8"))["assertion_results"]
        except (OSError, ValueError, KeyError) as e:
            print(f"skipped {g}: {e}", file=sys.stderr)
            continue
        for r in results:
            row = rows.setdefault((case, int(r["id"])), {"case": case, "assertion": int(r["id"]),
                                  "text": r.get("text", ""), "runs": 0, "seen_in": set(), "failed_in": []})
            row["runs"] += 1
            row["seen_in"].add(variant)
            if not r.get("passed"):
                row["failed_in"].append(f"{variant}/{run}")
    if not rows:
        print(f"no grading.json under {root}", file=sys.stderr)
        return 2
    order = sorted(rows, key=lambda k: (int(k[0]) if k[0].isdigit() else 0, k[0], k[1]))
    keep = ("case", "assertion", "text", "runs")
    out = {"event": str(root), "configurations": sorted(set().union(*configs.values())),
           "passed_everywhere": [{k: rows[o][k] for k in keep} for o in order
                                 if not rows[o]["failed_in"] and rows[o]["seen_in"] == configs[o[0]]],
           "failed": [{**{k: rows[o][k] for k in keep}, "failed_in": rows[o]["failed_in"]}
                      for o in order if rows[o]["failed_in"]]}
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
