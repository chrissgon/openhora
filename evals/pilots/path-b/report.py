#!/usr/bin/env python3
"""The report of the path B pilot: result lines to Markdown (PILOT-SPEC sections 5.5, 7 and 10). Python 3.9, standard library
and decide.py only; it reads files and calls no model.

Usage:
  python3 evals/pilots/path-b/report.py --results <runs.jsonl> [--questions <questions.jsonl>] [--write <report.md>] [--stub]

Only the lines with "counted": true are read. The decision rule is applied when arms B and P each have exactly the 3 counted
lines of every task of round-2/tasks (T1 to T5 and H1 to H4: 27 each) and runs 1 to 3; otherwise the report says why it is not
computed. Each arm is also shown split into the original tasks (T*) and the held-out ones (H*), with the causes of each.
R is shown apart, outside the rule. With --write the Markdown goes to the file, without it to the standard output.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("pilot_b_decide", os.path.join(HERE, "decide.py"))
decide = importlib.util.module_from_spec(_spec)
sys.modules["pilot_b_decide"] = decide
_spec.loader.exec_module(decide)

ROUND_TASKS = os.path.join(HERE, "round-2", "tasks")
TASKS = tuple(sorted(n for n in os.listdir(ROUND_TASKS) if os.path.isdir(os.path.join(ROUND_TASKS, n)))) if os.path.isdir(ROUND_TASKS) else ()
RUNS = (1, 2, 3)
EXPECTED_KEYS = {(t, r) for t in TASKS for r in RUNS}
KINDS = ("plan", "dependents", "question", "draft", "review_milestone", "review_other", "effect", "acceptance")
TOKEN_KINDS = ("input", "output", "cache_read", "cache_write", "unknown_responses")
PROVENANCE = ("Provenance: not checkable (a pilot, outside the measurement fingerprint). It writes no lab evidence, moves no "
              "band and releases nothing.")
STUB_TITLE = "STUB: not a result"


def read_jsonl(path) -> list:
    out = []
    with open(path, encoding="utf-8") as f:
        for number, text in enumerate(f, 1):
            if text.strip():
                try:
                    out.append(json.loads(text))
                except ValueError as e:
                    raise ValueError(f"{path} line {number}: {e}") from None
    return out


def counted(lines: list, arm: str) -> list:
    return sorted((x for x in lines if x.get("counted") and x.get("arm") == arm),
                  key=lambda x: (x["task"], x["run"], x["attempt"]))


def arm_summary(lines: list) -> dict:
    """The figures of one arm over its counted lines."""
    total = round(sum(x.get("cost_usd") or 0 for x in lines), 4)
    done = sum(1 for x in lines if x.get("outcome") == "completed")
    walls = [x["wall_ms"] for x in lines if isinstance(x.get("wall_ms"), (int, float))]
    tokens = {k: sum((x.get("tokens") or {}).get(k) or 0 for x in lines) for k in TOKEN_KINDS}
    interruptions = {k: sum((x.get("interruptions") or {}).get(k) or 0 for x in lines) for k in KINDS}
    predicted = [x["predicted_interruptions"] for x in lines if isinstance(x.get("predicted_interruptions"), int)]
    picks = [x["pick"]["accurate"] for x in lines if isinstance(x.get("pick"), dict) and x["pick"].get("accurate") is not None]
    pick_records = [x["pick"] for x in lines if isinstance(x.get("pick"), dict)]
    skills_match = [p["skills_match"] for p in pick_records if p.get("skills_match") is not None]
    repaired = [p["repaired"] for p in pick_records if "repaired" in p]
    loaded = [x["skills_loaded"] for x in lines if isinstance(x.get("skills_loaded"), list)]
    nodes = {k: sum((x.get("nodes") or {}).get(k) or 0 for x in lines) for k in ("planned", "done", "failed", "blocked", "other")}
    turns = [x["turns"] for x in lines if isinstance(x.get("turns"), int)]
    return {"runs": len(lines), "completed": done, "cost_usd": total, "cost_per_correct": decide.cost_per_correct(total, done),
            "outcomes": collections.Counter(x.get("outcome") for x in lines),
            "causes": collections.Counter(x.get("cause") for x in lines),
            "tokens": tokens, "median_wall_ms": statistics.median(walls) if walls else None,
            "interruptions": interruptions, "predicted_interruptions": sum(predicted) if predicted else None,
            "pick_accurate": (sum(1 for p in picks if p), len(picks)) if picks else None,
            "skills_match": (sum(1 for m in skills_match if m), len(skills_match)) if skills_match else None,
            "repaired": (sum(1 for r in repaired if r), len(repaired)) if repaired else None,
            "loaded_runs": (sum(1 for names in loaded if names), len(loaded)) if loaded else None,
            "skills_union": sorted({n for names in loaded for n in names}),
            "nodes": nodes, "turns": sum(turns) if turns else None,
            "changeset_blocked": sum(1 for x in lines if x.get("changeset_blocked")),
            "release_started": sum(1 for x in lines if x.get("release_started"))}


def _fmt_cost(x) -> str:
    return "infinity (no run completed)" if x == float("inf") else f"{x:.4f}"


def _counter(c) -> str:
    return ", ".join(f"{k}: {v}" for k, v in sorted(c.items(), key=lambda kv: str(kv[0]))) or "none"


def _arm_block(name: str, title: str, s: dict, with_nodes: bool, with_turns: bool, level: str = "###") -> list:
    out = [f"{level} {title}", "",
           f"- Counted runs: {s['runs']}; completed: {s['completed']}",
           f"- Outcomes: {_counter(s['outcomes'])}",
           f"- Causes: {_counter(s['causes'])}",
           f"- unanswered-question: {s['causes'].get('unanswered-question', 0)}",
           f"- Total cost (USD, recomputed from tokens): {_fmt_cost(s['cost_usd'])}; cost per correct result: "
           f"{_fmt_cost(s['cost_per_correct'])}",
           "- Tokens: " + ", ".join(f"{k} {v}" for k, v in s["tokens"].items()),
           "- Median wall time: " + ("none" if s["median_wall_ms"] is None else f"{s['median_wall_ms'] / 1000:.1f} s")]
    if with_nodes:
        out.append("- Interruptions by kind: " + ", ".join(f"{k} {v}" for k, v in s["interruptions"].items())
                   + f"; predicted in total: {s['predicted_interruptions']}")
        out.append("- Nodes: " + ", ".join(f"{k} {v}" for k, v in s["nodes"].items()))
        if s["pick_accurate"] is not None:
            out.append(f"- Pick accuracy: {s['pick_accurate'][0]} of {s['pick_accurate'][1]} picks equal the expected targets")
        if s["skills_match"] is not None:
            out.append(f"- Skills match: {s['skills_match'][0]} of {s['skills_match'][1]} picks compile to the expected skills, with their counts")
        if s["repaired"] is not None:
            out.append(f"- Repaired: {s['repaired'][0]} of {s['repaired'][1]} picks needed the repair pick")
        out.append(f"- Runs with a blocked change set: {s['changeset_blocked']}; runs where a release started more work: "
                   f"{s['release_started']}")
    if with_turns:
        if s["loaded_runs"] is not None:
            out.append(f"- Runs that loaded any skill: {s['loaded_runs'][0]} of {s['loaded_runs'][1]}; "
                       f"skills loaded: {', '.join(s['skills_union']) or 'none'}")
        out.append(f"- Turns used in total: {s['turns']}")
        out.append("- Interruptions by kind: " + ", ".join(f"{k} {v}" for k, v in s["interruptions"].items()))
    return out + [""]


def is_held(task: str) -> bool:
    return str(task).startswith("H")


def decision_block(b_lines: list, p_lines: list) -> list:
    """The rule's answer, or why it is not computed. It is computed when each arm has exactly 3 counted lines for every task of
    round-2/tasks; the held-out tasks (names starting with H) give n_held and the held-out completed counts."""
    expected = {(t, r) for t in TASKS for r in RUNS}
    n = len(expected)
    keys = lambda lines: sorted((x["task"], x["run"]) for x in lines)  # noqa: E731
    whole = lambda lines: n > 0 and len(lines) == n and set(keys(lines)) == expected  # noqa: E731
    if not (whole(b_lines) and whole(p_lines)):
        return [f"Decision: not computed (B has {len(b_lines)} counted runs, P has {len(p_lines)}; {n} each are needed)", ""]
    b, p = arm_summary(b_lines), arm_summary(p_lines)
    n_held = sum(len(RUNS) for t in TASKS if is_held(t))
    held = lambda lines: sum(1 for x in lines if is_held(x["task"]) and x.get("outcome") == "completed")  # noqa: E731
    b_held, p_held = held(b_lines), held(p_lines)
    got = decide.decide(b["completed"], p["completed"], b["cost_per_correct"], p["cost_per_correct"], n=n,
                        b_held=b_held, p_held=p_held, n_held=n_held)
    out = ["The rule, with its numbers:", ""] + [f"- {line}" for line in decide.rule_lines(n, n_held)] + [""]
    out += [f"Decision: rule {got['rule']}, answer **{got['answer']}**", "",
            f"- b = {b['completed']}, p = {p['completed']}, cb = {_fmt_cost(decide.rounded(b['cost_per_correct']))}, "
            f"cp = {_fmt_cost(decide.rounded(p['cost_per_correct']))} (rounded to 4 decimals before the comparison)"]
    if decide.HELD_RULES and n_held > 0:
        out.append(f"- Held-out: b_h = {b_held}, p_h = {p_held} of {n_held} runs each")
    out += [f"- Rule {got['rule']}: {got['text']}", ""]
    return out


def split_blocks(arm: str, title: str, lines: list, with_nodes: bool, with_turns: bool) -> list:
    """The arm's two sub-tables (PILOT-R2-SPEC D9): the original tasks (T*) and the held-out ones (H*), each with its completed count,
    runs, cost, causes and its unanswered questions; then, for B, the hidden presets and shown documents of each task."""
    out = []
    for label, test in (("original tasks (T*)", lambda t: not is_held(t)), ("held-out tasks (H*)", is_held)):
        mine = [x for x in lines if test(x["task"])]
        s = arm_summary(mine)
        out += _arm_block(arm, f"{title}: {label}", s, with_nodes, with_turns, level="####")
    if arm == "B":
        out += ["#### B: the pick's hidden presets and shown documents, per task", ""]
        for task in sorted({x["task"] for x in lines}):
            first = next((x["pick"] for x in lines if x["task"] == task and isinstance(x.get("pick"), dict) and x["pick"].get("hidden")), None)
            docs = sorted({d for x in lines if x["task"] == task and isinstance(x.get("pick"), dict)
                           for d in x["pick"].get("documents") or []})
            hidden = ", ".join(f"{k}: {v}" for k, v in sorted(first["hidden"].items())) if first else "none"
            out.append(f"- {task}: hidden presets: {hidden}; documents shown: {', '.join(docs) or 'none'}")
        out.append("")
    if arm == "P":
        out += ["#### P: skills loaded, per task", ""]
        for task in sorted({x["task"] for x in lines}):
            mine = [x["skills_loaded"] for x in lines if x["task"] == task and isinstance(x.get("skills_loaded"), list)]
            union = sorted({n for names in mine for n in names})
            out.append(f"- {task}: {sum(1 for names in mine if names)} of {len(mine)} runs loaded a skill; skills: {', '.join(union) or 'none'}")
        out.append("")
    return out


def render(lines: list, questions: list = None, stub: bool = False) -> str:
    """The report as Markdown."""
    stub = stub or any(x.get("stub") for x in lines)
    all_counted = [x for x in lines if x.get("counted")]
    arms = {a: counted(lines, a) for a in ("B", "P", "R")}
    dates = sorted({x["date"] for x in all_counted if x.get("date")})
    commits = sorted({x["commit"] for x in all_counted if x.get("commit")})
    models = sorted({x.get("model") for x in all_counted if x.get("model")})
    adapters = sorted({x.get("adapter") for x in all_counted if x.get("adapter")})
    graders = sorted({x.get("grader") for x in all_counted if x.get("grader")})
    versions = sorted({str(x.get("measurement_version")) for x in all_counted if x.get("measurement_version") is not None})
    out = [f"# {STUB_TITLE}" if stub else "# Path B pilot: report", "",
           f"- Model: {', '.join(models) or 'none'}; adapter: {', '.join(adapters) or 'none'}; grader: {', '.join(graders) or 'none'}",
           f"- Measurement version: {', '.join(versions) or 'none'}",
           f"- Dates: {dates[0]} to {dates[-1]}" if dates else "- Dates: none",
           f"- Commits: {', '.join(commits) or 'none'}",
           f"- Counted runs: {len(all_counted)} (B {len(arms['B'])}, P {len(arms['P'])}, R {len(arms['R'])}); infrastructure attempts "
           f"(never counted): {sum(1 for x in lines if not x.get('counted'))}",
           f"- {PROVENANCE}", ""]
    out += ["## Infrastructure attempts (never counted)", "",
            "Their cost is what each attempt's line states. It is shown here and never summed into an arm's cost or into the rule.", "",
            "| Arm | Attempts | Cost (USD) |", "| --- | --- | --- |"]
    for arm in ("B", "P", "R"):
        spent = [x for x in lines if x.get("arm") == arm and not x.get("counted")]
        out.append(f"| {arm} | {len(spent)} | {round(sum(x.get('cost_usd') or 0 for x in spent), 4):.4f} |")
    out.append("")
    out += ["## Decision" if not stub else f"## Decision ({STUB_TITLE})", ""]
    out += decision_block(arms["B"], arms["P"])
    out += ["## The two arms", ""]
    for arm, title in (("B", "B, the compiled process"), ("P", "P, the same skills with the model choosing")):
        out += _arm_block(arm, title, arm_summary(arms[arm]), with_nodes=(arm == "B"), with_turns=(arm == "P"))
        out += split_blocks(arm, title, arms[arm], with_nodes=(arm == "B"), with_turns=(arm == "P"))
    if arms["R"]:
        out += ["## Outside the rule", "", "R is today's runtime. It is reported and never fed to the rule.", ""]
        out += _arm_block("R", "R, today's runtime", arm_summary(arms["R"]), with_nodes=True, with_turns=False)
    out += ["## Questions no key entry answered", ""]
    unanswered = [q for q in (questions or []) if not q.get("answered")]
    if not unanswered:
        out += ["None.", ""]
    for q in unanswered:
        out.append(f"- {q.get('arm')} {q.get('task')} run {q.get('run')} attempt {q.get('attempt')}:")
        out += [f"  - {text}" for text in q.get("asked") or []]
    return "\n".join(out).rstrip("\n") + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--results", required=True)
    parser.add_argument("--questions")
    parser.add_argument("--write")
    parser.add_argument("--stub", action="store_true")
    args = parser.parse_args(argv)
    try:
        lines = read_jsonl(args.results)
        questions = read_jsonl(args.questions) if args.questions else []
    except (OSError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    text = render(lines, questions, stub=args.stub)
    if args.write:
        with open(args.write, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
