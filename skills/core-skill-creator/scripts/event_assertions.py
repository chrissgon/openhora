#!/usr/bin/env python3
"""Tabulate the assertion verdicts of an eval event folder.

Usage: python3 event_assertions.py --event evals-workspace/<name>/iteration-<n>

Run from the repository root. Reads every eval-<case>/<variant>/run-<k>/grading.json under the event
folder and prints one JSON object on stdout: "configurations" (the variant folders found),
"passed_everywhere" (each assertion that passed in every run of every configuration of its case, with
its "class": guard or format from its tags in skills/<name>/evals/evals.json, result when it has
neither, unknown when the case no longer holds it), "failed" (each assertion that failed in at
least one run, with the runs that failed it) and "failed_runs" (one item per case and configuration
with a failure: the runs, the assertions failed and the grader's evidence for each). Diagnostics go to
stderr; exit 2 when no grading.json is found.
"""
import argparse
import json
import pathlib
import sys


def _classes(root):
    """Map (case, assertion text) to guard, format or result, from the skill's evals.json tags."""
    path = pathlib.Path("skills") / root.resolve().parent.name / "evals" / "evals.json"
    try:
        cases = json.loads(path.read_text(encoding="utf-8"))["evals"]
    except (OSError, ValueError, KeyError) as e:
        print(f"no classes: {path}: {e}", file=sys.stderr)
        return {}
    out = {}
    for c in cases:
        for n, a in enumerate(c.get("assertions", []), 1):
            text, tags = (a, []) if isinstance(a, str) else (a.get("text", ""), a.get("tags", []))
            cls = "guard" if any(t.startswith("guard") for t in tags) else "format" if "format" in tags else "result"
            out[(str(c.get("id")), text)] = out[(str(c.get("id")), n)] = (cls, text)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--event", required=True, help="the event folder")
    root = pathlib.Path(p.parse_args(argv).event)
    rows, configs, runs = {}, {}, {}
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
                item = runs.setdefault((case, variant), {"case": case, "configuration": variant,
                                       "runs": [], "assertions": {}})
                if run not in item["runs"]:
                    item["runs"].append(run)
                item["assertions"].setdefault(str(r["id"]), r.get("evidence", ""))
    if not rows:
        print(f"no grading.json under {root}", file=sys.stderr)
        return 2
    classes = _classes(root)
    caseorder = lambda c: (int(c) if c.isdigit() else 0, c)
    order = sorted(rows, key=lambda k: (*caseorder(k[0]), k[1]))
    keep = ("case", "assertion", "text", "runs")
    out = {"event": str(root), "configurations": sorted(set().union(*configs.values())),
           "passed_everywhere": [{**{k: rows[o][k] for k in keep},
                                  "class": classes.get((o[0], rows[o]["text"] or o[1]), ("unknown",))[0]} for o in order
                                 if not rows[o]["failed_in"] and rows[o]["seen_in"] == configs[o[0]]],
           "failed": [{**{k: rows[o][k] for k in keep}, "failed_in": rows[o]["failed_in"]}
                      for o in order if rows[o]["failed_in"]],
           "failed_runs": [runs[k] for k in sorted(runs, key=lambda k: (*caseorder(k[0]), k[1]))]}
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
