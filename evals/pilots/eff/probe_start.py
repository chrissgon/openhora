#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The probe of a stable session start (EFF minimal stage 2, issue #1126, item 1): does the next session's first model call
read the start (tools, system prompt, project files, skill listing) from the prompt cache?

  python3 evals/pilots/eff/probe_start.py --file <rounds.jsonl> --work <out>/work --label <base|probe> \\
      --fixtures f1,f2,f3 --model claude-sonnet-5-5 --prices runtime/prices.json [--format json|markdown]

For each counted line of the label, arm A or E and one of the fixtures given: total = first_input + first_cache_read +
first_cache_write_5m + first_cache_write_1h, reuse = first_cache_read / total (null when total is 0). R_A and R_E are the
median reuse of rounds 2 and 3 over the fixtures, per arm; round 1 follows another fixture and is reported apart. bound_usd
is the mean over E's rounds 2 and 3 of the cache-write tokens times (the 1-hour write price minus the read price): the most a
fix could save per session start. `events` reduces the events of each round's main transcript before the first `assistant`
event to a kind and a hash (the volatile keys removed, the session id replaced) and names the kinds whose hashes differ
between rounds 2 and 3 of one fixture. The output holds kinds, hashes and numbers only, never text from a transcript.

Verdict (the decision rule of the spec):
  harness   R_A < 0.50: the CLI does not reuse a start without the plugin; item 1 is not built.
  reused    R_A >= 0.50 and R_E >= R_A - 0.10: the plugin keeps the reuse; item 1 is not built.
  plugin    R_A >= 0.50, R_E < R_A - 0.10 and bound_usd >= 0.01: item 1 is worth building (`build` is true).
  plugin_below_bound   the same, with bound_usd < 0.01: not built (the fix costs more to measure than it saves).

Data on stdout, diagnostics on stderr. Exit 0 when fine, 2 on bad input, an invalid file, rounds of one arm and fixture that
differ in `date` or `adapter_version`, or a missing transcript. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import importlib.util
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST = ("first_input", "first_cache_read", "first_cache_write_5m", "first_cache_write_1h")
USED_ROUNDS = (2, 3)
VOLATILE = ("uuid", "parentUuid", "sessionId", "timestamp", "requestId", "messageId", "promptId")
HARNESS_BELOW = 0.50
REUSE_MARGIN = 0.10
BOUND_MIN_USD = 0.01


class Refuse(Exception):
    pass


def _rounds_module():
    spec = importlib.util.spec_from_file_location("eff_rounds_probe", os.path.join(HERE, "rounds.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def price_row(prices, model):
    """The price entry of a model: by its key, `anthropic/<model>` or one of its aliases."""
    models = prices.get("models", {})
    for key, row in models.items():
        if model == key or model == key.split("/", 1)[-1] or model in row.get("aliases", []):
            return row
    raise Refuse(f"the prices file has no entry for the model {model!r}")


def write_minus_read(prices, model):
    """Dollars per token that a 1-hour cache write costs more than a read."""
    row = price_row(prices, model)
    for k in ("cache_write_1h_usd_per_mtok", "cache_read_usd_per_mtok"):
        if not isinstance(row.get(k), (int, float)):
            raise Refuse(f"the price entry of {model!r} has no {k}")
    return (row["cache_write_1h_usd_per_mtok"] - row["cache_read_usd_per_mtok"]) / 1e6


def reuse_of(line):
    total = sum(line[k] for k in FIRST)
    return total, (line["first_cache_read"] / total if total else None)


def _strip(value):
    if isinstance(value, dict):
        return {k: _strip(v) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return [_strip(v) for v in value]
    return value


def event_kind(event):
    kind = str(event.get("type", "unknown"))
    att = event.get("attachment")
    sub = att.get("type") if isinstance(att, dict) else None
    sub = sub or event.get("subtype")
    return f"{kind}:{sub}" if sub else kind


def event_hash(event, sid):
    text = json.dumps(_strip(event), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if sid:
        text = text.replace(sid, "<sid>")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def start_events(work, rid):
    """[(kind, hash)] of the events before the first `assistant` event of the round's main transcript."""
    found = sorted(glob.glob(os.path.join(work, rid, "home", ".claude", "projects", "*", "*.jsonl")))
    if len(found) != 1:
        raise Refuse(f"round {rid}: expected exactly one main transcript under {work}/{rid}/home/.claude/projects, "
                     f"found {len(found)}")
    sid = os.path.splitext(os.path.basename(found[0]))[0]
    out = []
    with open(found[0], encoding="utf-8") as f:
        for number, text in enumerate(f, 1):
            if not text.strip():
                continue
            try:
                event = json.loads(text)
            except ValueError:
                raise Refuse(f"round {rid}: transcript line {number} is not JSON")
            if not isinstance(event, dict):
                continue
            if event.get("type") == "assistant":
                break
            out.append((event_kind(event), event_hash(event, sid)))
    return out


def by_kind(events):
    groups = {}
    for kind, h in events:
        groups.setdefault(kind, []).append(h)
    return groups


def differing_kinds(ev2, ev3):
    a, b = by_kind(ev2), by_kind(ev3)
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def median(values):
    return round(statistics.median(values), 6) if values else None


def verdict_of(r_a, r_e, bound):
    if r_a is None or r_e is None:
        raise Refuse("a median reuse cannot be computed: an arm has no round 2 or 3 with a non-zero first prompt")
    if round(r_a, 9) < HARNESS_BELOW:
        return "harness", False
    if round(r_e, 9) >= round(r_a - REUSE_MARGIN, 9):
        return "reused", False
    if round(bound, 9) >= BOUND_MIN_USD:
        return "plugin", True
    return "plugin_below_bound", False


def probe(rounds, lines, work, label, fixtures, model, prices):
    rows = [l for _, l in lines if rounds.counted(l) and rounds.label_of(l) == label and l["arm"] in ("A", "E")
            and l["fixture"] in fixtures]
    if not rows:
        raise Refuse(f"no counted line of the label {label!r} for arms A and E and the fixtures given")
    for arm in ("A", "E"):
        for fx in fixtures:
            cell = [l for l in rows if l["arm"] == arm and l["fixture"] == fx]
            if not cell:
                raise Refuse(f"arm {arm}, fixture {fx}: no counted line")
            if len({l["date"] for l in cell}) > 1 or len({l["adapter_version"] for l in cell}) > 1:
                raise Refuse(f"arm {arm}, fixture {fx}: the rounds differ in date or adapter_version")
            have = {l["round"] for l in cell}
            if not set(USED_ROUNDS) <= have:
                raise Refuse(f"arm {arm}, fixture {fx}: rounds 2 and 3 are both needed, found {sorted(have)}")
    table = []
    for l in sorted(rows, key=lambda x: (x["arm"], x["fixture"], x["round"])):
        total, reuse = reuse_of(l)
        entry = {"arm": l["arm"], "fixture": l["fixture"], "round": l["round"], "total": total, "reuse": None if reuse is None else round(reuse, 6)}
        entry.update({k: l[k] for k in FIRST})
        table.append(entry)
    med = {}
    for arm in ("A", "E"):
        med[arm] = median([e["reuse"] for e in table if e["arm"] == arm and e["round"] in USED_ROUNDS and e["reuse"] is not None])
    per_token = write_minus_read(prices, model)
    e_rows = [l for l in rows if l["arm"] == "E" and l["round"] in USED_ROUNDS]
    bound = statistics.mean((l["first_cache_write_5m"] + l["first_cache_write_1h"]) * per_token for l in e_rows)
    events = {}
    for arm in ("A", "E"):
        for fx in fixtures:
            ev = {}
            for l in rows:
                if l["arm"] == arm and l["fixture"] == fx and l["round"] in USED_ROUNDS:
                    ev[l["round"]] = start_events(work, f"{label}-{arm}-{fx}-{l['round']}")
            events[f"{arm}-{fx}"] = {"count": {str(n): len(v) for n, v in sorted(ev.items())},
                                     "differing_kinds": differing_kinds(ev[2], ev[3]),
                                     "hashes": {str(n): {k: v for k, v in sorted(by_kind(e).items())} for n, e in sorted(ev.items())}}
    verdict, build = verdict_of(med["A"], med["E"], bound)
    first = rows[0]
    return {"label": label, "model": model, "date": first["date"], "adapter_version": first["adapter_version"],
            "fixtures": list(fixtures), "R_A": med["A"], "R_E": med["E"], "bound_usd": round(bound, 6),
            "verdict": verdict, "build": build, "rounds": table, "events": events}


def markdown(rep):
    out = [f"Probe of a stable session start: label {rep['label']}, model {rep['model']}, adapter version "
           f"{rep['adapter_version']}, date {rep['date']}. Three rounds a fixture are indicative.", "",
           "| arm | fixture | round | first_input | first_cache_read | first_cache_write_5m | first_cache_write_1h | reuse |",
           "|---|---|---|---|---|---|---|---|"]
    for e in rep["rounds"]:
        r = "null" if e["reuse"] is None else f"{e['reuse']:.3f}"
        out.append(f"| {e['arm']} | {e['fixture']} | {e['round']}{' (apart)' if e['round'] == 1 else ''} | {e['first_input']} | "
                   f"{e['first_cache_read']} | {e['first_cache_write_5m']} | {e['first_cache_write_1h']} | {r} |")
    out += ["", f"R_A: {rep['R_A']}", f"R_E: {rep['R_E']}", f"bound_usd: {rep['bound_usd']}", "", "Differing event kinds (round 2 against round 3):"]
    for key, ev in rep["events"].items():
        out.append(f"- {key}: {', '.join(ev['differing_kinds']) or 'none'}")
    out += ["", f"Verdict: {rep['verdict']} (build item 1: {'yes' if rep['build'] else 'no'})"]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="The probe of a stable session start (see the module docstring).")
    ap.add_argument("--file", required=True, help="the rounds.jsonl of the run")
    ap.add_argument("--work", required=True, help="<out>/work: the folder that holds one folder per round id")
    ap.add_argument("--label", required=True, help="the label of the run to read (base or probe)")
    ap.add_argument("--fixtures", required=True, help="comma-separated fixtures, for example f1,f2,f3")
    ap.add_argument("--model", required=True, help="the model id, to find its prices")
    ap.add_argument("--prices", required=True, help="the prices file (runtime/prices.json)")
    ap.add_argument("--format", choices=("json", "markdown"), default="json")
    a = ap.parse_args(argv)
    try:
        rounds = _rounds_module()
        lines, problems = rounds.read(a.file)
        if problems:
            raise Refuse("the rounds file is invalid: " + "; ".join(problems[:5]))
        with open(a.prices, encoding="utf-8") as f:
            prices = json.load(f)
        fixtures = [x for x in a.fixtures.split(",") if x]
        rep = probe(rounds, lines, a.work, a.label, fixtures, a.model, prices)
    except (Refuse, OSError, ValueError) as e:
        print(f"probe_start: {e}", file=sys.stderr)
        return 2
    print(markdown(rep) if a.format == "markdown" else json.dumps(rep, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
