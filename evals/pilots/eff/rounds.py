#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The result lines of the EFF measurement (pilot 2): validate, append, summary, compare.

  python3 evals/pilots/eff/rounds.py validate [--file results/stage1-rounds.jsonl]
  python3 evals/pilots/eff/rounds.py append [--line '<json>'] [--file F]       (the line from stdin when no --line)
  python3 evals/pilots/eff/rounds.py summary [--file F]
  python3 evals/pilots/eff/rounds.py split [--file F] [--stage N]        (the fixtures whose 3 Sonnet rounds are split)
  python3 evals/pilots/eff/rounds.py report [--file F] [--stage N] [--format json|markdown] [--shuffles 10000]
                                             (pilot v2: set score, trap and plain items, questions, consent, calls, cost)
  python3 evals/pilots/eff/rounds.py compare [--file F] [--against G] [--num E] [--den A] [--stage-num N]
                                             [--stage-den M] [--num-label L] [--den-label L] [--format json|markdown]
  python3 evals/pilots/eff/rounds.py keep --file F --label <item label> --base <base label> --rules <keep-rules.json>
                                             (stage 2: the keep rule of one item, computed; prints one JSON object)

A line has exactly the fields of spec section 4.1 of stage1-measure-spec.md and only closed values: no free text. It may
also hold six optional fields (fixtures-sl-spec.md, 2.6): turns, level_last, review_starts, review_findings,
subagent_cost_usd and subagent_model. Old lines without them stay valid. Fixtures f4 to f7 are the standard and large ones.
Fixtures f8 to f10 are the non-code ones (fixtures-nc-spec.md): graded by a checklist judge instead of hidden tests, so
their lines hold judge_passed, judge_total, judge_flips and judge_cost_usd (all optional fields; judge_total is required
there and hidden_total is 0). Every new line also holds skills_loaded, the workbench skills the main session loaded.
Fixtures f17 to f19 are the sizing ones (sizing-spec.md 8.4): judged like f8 to f10. Their lines, and every line of the
sizing package, may also hold expected_level, level_task, skill_chosen, skill_fit, hook_blocks, orchestrator_before_go,
listing_budget, workbench_listed and descriptions_listed (sizing-spec.md 8.3; all optional, null when unknown), and
guard_events may hold four more counts (gate_fix_skill, gate_list_shown, verify_fail_skill, verify_fail_names).
Fixtures f12 to f16 are the hard code ones (fixtures-hard-spec.md): their lines hold process_events, eight events
(true, false or null; lines written before the guardrails package hold the first seven) of the steps the session took, read from its transcript; no other fixture's line may.
A line is counted when its status is `ok` or `over_budget`; the others (`incomplete`, `error`) are kept and never enter
a figure. `validate` also refuses two counted lines for the same (stage, label, arm, fixture, round).
Stage 2 lines (EFF stage 2, PROTOCOL.md) hold `label` (a word: the item or run they belong to; a line with none reads as
`stage1`) and, from stage 2, also the four `first_*` fields: the usage of the first model call. Optional: subagent_tokens,
orchestrator_load_chars, cost_file_usd, fixed_work and build_args.
`summary` prints the figures per (stage, label, arm, fixture) and per (stage, label, arm) as `all`. `compare` sets the counted lines of
one arm and stage beside another's (default: arm E over arm A), with the ratios of cost, model calls and first prompt.

Data on stdout, diagnostics on stderr. Exit 0 when fine, 2 on an invalid file or line, bad input or an empty group.
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_FILE = os.path.join(HERE, "results", "stage1-rounds.jsonl")
MAX_STRING = 80
USAGE_FIELDS = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")
FIELDS = ("pilot", "stage", "commit", "fixture", "arm", "round", "date", "adapter", "adapter_version", "session_model",
          "usage", "cost_usd", "cost_unknown", "prices_sha256", "duration_s", "hidden_passed", "hidden_total",
          "files_outside_scope", "stopped", "interventions", "subagents", "main_messages", "first_prompt_tokens",
          "deviation_lines", "orchestrator_loaded", "orchestrator_first", "card_shown", "level_line", "denials", "status")
OPTIONAL_FIELDS = ("turns", "level_last", "review_starts", "review_findings", "subagent_cost_usd", "subagent_model",
                   "judge_passed", "judge_total", "judge_flips", "judge_cost_usd", "skills_loaded", "process_events",
                   "gate_runs", "verify_runs", "guard_events", "skill_chosen", "level_task", "skill_fit", "hook_blocks",
                   "listing_budget", "workbench_listed", "descriptions_listed", "orchestrator_before_go", "expected_level",
                   "items_met", "items_total", "items_trap", "items_plain", "q_needed", "q_needless", "consent_miss", "calls",
                   "mech_passed", "mech_total", "requested_model", "synced_skills",
                   "label", "first_input", "first_cache_read", "first_cache_write_5m", "first_cache_write_1h",
                   "subagent_tokens", "orchestrator_load_chars", "cost_file_usd", "fixed_work", "build_args", "passed_env",
                   "orchestrator_load_kind", "synced_skills_sha256", "synced_skills_count")
FIRST_FIELDS = ("first_input", "first_cache_read", "first_cache_write_5m", "first_cache_write_1h")
STAGE2_INT_FIELDS = FIRST_FIELDS + ("subagent_tokens", "orchestrator_load_chars")
DEFAULT_LABEL = "stage1"  # the label of a line that has none
JUDGE_FIELDS = ("judge_passed", "judge_total", "judge_flips", "judge_cost_usd")
SIZING_FIXTURES = ("f17", "f18", "f19")
NC_FIXTURES = ("f8", "f9", "f10") + SIZING_FIXTURES
HARD_FIXTURES = ("f12", "f13", "f14", "f15", "f16")
V2_FIXTURES = tuple(f"v{n:02d}" for n in range(1, 25))  # pilot v2 (PROTOCOL.md, Fixture format v2); judged, and code ones also have hidden tests
OLD_PROCESS_EVENTS = ("level_ok", "plan_before_code", "reach_named", "decision_asked", "read_before_code",
                      "consumer_tests_run", "review_flagged")  # the seven events of lines written before the guardrails package
PROCESS_EVENTS = OLD_PROCESS_EVENTS + ("reach_in_task",)
OLD_GUARD_COUNTS = ("gate_fix_place", "gate_fix_level", "gate_fix_decisions", "gate_ask", "verify_fail_task", "verify_fail_level",
                    "verify_fail_reach", "verify_fail_decisions", "verify_fail_order")
NEW_GUARD_COUNTS = ("gate_fix_skill", "gate_list_shown", "verify_fail_skill", "verify_fail_names")  # the sizing package
GUARD_COUNTS = OLD_GUARD_COUNTS + NEW_GUARD_COUNTS
OLD_GUARD_KEYS = OLD_GUARD_COUNTS[:4] + ("gate_go_level",) + OLD_GUARD_COUNTS[4:]
GUARD_KEYS = OLD_GUARD_KEYS + NEW_GUARD_COUNTS
SEVERITIES = ("blocking", "high", "medium", "low")
INT_FIELDS = ("hidden_passed", "hidden_total", "files_outside_scope", "interventions", "subagents", "main_messages",
              "first_prompt_tokens", "deviation_lines", "denials")
BOOL_FIELDS = ("orchestrator_loaded", "orchestrator_first", "card_shown")
STATUSES = ("ok", "over_budget", "incomplete", "error")
COUNTED = ("ok", "over_budget")
LEVELS = ("small", "standard", "large", "other")
FIXTURES = ("f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10") + HARD_FIXTURES + SIZING_FIXTURES + V2_FIXTURES
WORD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:@+-]*$")  # an id or a version: no whitespace, no free text
SHA = re.compile(r"^[0-9a-f]{64}$")
LABEL = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")
BUILD_WORD = re.compile(r"^-{0,2}[A-Za-z0-9][A-Za-z0-9._/:@+-]*$")  # the word rule, after the optional dashes of an option
COMMIT = re.compile(r"^[0-9a-f]{12}$")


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
    errors += [f"unknown field: {k}" for k in line if k not in FIELDS and k not in OPTIONAL_FIELDS]
    if errors:
        return errors

    def need(ok, name, why):
        if not ok:
            errors.append(f"{name}: {why}")

    for k in INT_FIELDS:
        need(_is_int(line[k]), k, "must be a whole number of 0 or more")
    for k in BOOL_FIELDS:
        need(isinstance(line[k], bool), k, "must be true or false")
    need(isinstance(line["pilot"], int) and not isinstance(line["pilot"], bool) and line["pilot"] in (2, 3), "pilot",
         "must be 2 (the first pilot) or 3 (pilot v2)")
    need(isinstance(line["stage"], int) and not isinstance(line["stage"], bool) and 1 <= line["stage"] <= 9, "stage",
         "must be a whole number from 1 to 9")
    need(isinstance(line["commit"], str) and COMMIT.match(line["commit"]) is not None, "commit",
         "must be 12 lower-case hex characters")
    need(line["fixture"] in FIXTURES, "fixture", "must be f1 to f10, f12 to f16, f17 to f19 or v01 to v24")
    need(line["arm"] in ("A", "E"), "arm", "must be A or E")
    need(line["round"] in (1, 2, 3, 4, 5) and not isinstance(line["round"], bool), "round", "must be 1 to 5")
    need(line["status"] in STATUSES, "status", "must be ok, over_budget, incomplete or error")
    need(line["level_line"] is None or line["level_line"] in LEVELS, "level_line",
         "must be small, standard, large, other or null")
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
    if line["orchestrator_first"] is True:
        need(line["orchestrator_loaded"] is True, "orchestrator_first", "is true but orchestrator_loaded is not")
    stopped = line["stopped"]
    if line["fixture"] in FIXTURES[2:]:
        need(stopped in (True, False, None), "stopped", "must be true, false or null")
    else:
        need(stopped is None, "stopped", "must be null unless the fixture is f3 to f10")
    if "turns" in line:
        need(_is_int(line["turns"]) and 1 <= line["turns"] <= 3, "turns", "must be a whole number from 1 to 3")
    if "level_last" in line:
        need(line["level_last"] is None or line["level_last"] in LEVELS, "level_last",
             "must be small, standard, large, other or null")
    if "review_starts" in line:
        need(_is_int(line["review_starts"]), "review_starts", "must be a whole number of 0 or more")
    if "review_findings" in line:
        found = line["review_findings"]
        need(found is None or (isinstance(found, dict) and set(found) == set(SEVERITIES)
                               and all(_is_int(v) for v in found.values())), "review_findings",
             "must be null or an object with blocking, high, medium and low, each a whole number of 0 or more")
    if "subagent_cost_usd" in line:
        need(line["subagent_cost_usd"] is None or _is_num(line["subagent_cost_usd"]), "subagent_cost_usd",
             "must be a number of 0 or more, or null")
    if "requested_model" in line:
        need(_word(line["requested_model"]), "requested_model",
             f"must be a non-empty string of at most {MAX_STRING} characters with no whitespace")
    if "subagent_model" in line:
        need(line["subagent_model"] is None or _word(line["subagent_model"]), "subagent_model",
             "must be null or a plain model id")
    total = line.get("judge_total")
    if "judge_total" in line:
        need(_is_int(total) and total >= 1, "judge_total", "must be a whole number of 1 or more")
    if "judge_passed" in line:
        need(line["judge_passed"] is None or (_is_int(line["judge_passed"]) and _is_int(total) and line["judge_passed"] <= total),
             "judge_passed", "must be null or a whole number from 0 to judge_total")
    if "judge_flips" in line:
        need(line["judge_flips"] is None or (_is_int(line["judge_flips"]) and _is_int(total) and line["judge_flips"] <= total),
             "judge_flips", "must be null or a whole number from 0 to judge_total")
    if "judge_cost_usd" in line:
        need(line["judge_cost_usd"] is None or _is_num(line["judge_cost_usd"]), "judge_cost_usd",
             "must be a number of 0 or more, or null")
    if "skills_loaded" in line:
        names = line["skills_loaded"]
        need(isinstance(names, list) and len(names) <= 40 and all(_word(n) for n in names), "skills_loaded",
             "must be a list of at most 40 plain skill names")
    if line["fixture"] in HARD_FIXTURES:
        events = line.get("process_events")
        need(isinstance(events, dict) and set(events) in (set(OLD_PROCESS_EVENTS), set(PROCESS_EVENTS))
             and all(v is True or v is False or v is None for v in events.values()), "process_events",
             "must be an object with exactly the seven or the eight events, each true, false or null")
    else:
        need("process_events" not in line, "process_events", "process events are for f12 to f16 only")
    for k in ("gate_runs", "verify_runs"):
        if k in line:
            need(line[k] is None or _is_int(line[k]), k, "must be a whole number of 0 or more, or null")
    if "guard_events" in line:
        guard = line["guard_events"]
        need(isinstance(guard, dict) and set(guard) in (set(OLD_GUARD_KEYS), set(GUARD_KEYS))
             and all(_is_int(guard[k]) for k in GUARD_COUNTS if k in guard)
             and (guard.get("gate_go_level") is None or guard.get("gate_go_level") in LEVELS), "guard_events",
             "must be an object with exactly the old guard keys, or the old keys and the four of the sizing package: "
             "whole numbers of 0 or more, and gate_go_level a level or null")
    if "skill_chosen" in line:
        need(line["skill_chosen"] is None or _word(line["skill_chosen"]), "skill_chosen", "must be a skill name, none or null")
    for k in ("level_task", "expected_level"):
        if k in line:
            need(line[k] is None or line[k] in LEVELS, k, "must be small, standard, large, other or null")
    for k in ("skill_fit", "orchestrator_before_go"):
        if k in line:
            need(line[k] is None or isinstance(line[k], bool), k, "must be true, false or null")
    for k in ("hook_blocks", "listing_budget", "workbench_listed", "descriptions_listed"):
        if k in line:
            need(line[k] is None or _is_int(line[k]), k, "must be a whole number of 0 or more, or null")
    if "synced_skills" in line:  # the folder names the claude CLI synced from the host account into the round home
        v = line["synced_skills"]
        need(isinstance(v, list) and all(isinstance(x, str) and 0 < len(x) <= MAX_STRING and "\n" not in x for x in v),
             "synced_skills", "must be a list of folder names")
    if line["fixture"] in V2_FIXTURES:
        need("judge_total" in line, "judge_total", "a v2 fixture needs judge_total (its checklist always holds Q0)")
        need(line["pilot"] == 3, "pilot", "a v2 fixture's line has pilot 3")
    elif line["fixture"] in NC_FIXTURES:
        need("judge_total" in line and line["hidden_total"] == 0, "judge_total",
             "a judged fixture needs judge_total and hidden_total 0")
    else:
        need(not any(k in line for k in JUDGE_FIELDS), "judge_total", "judge fields are for f8 to f10 only")
    if line["fixture"] not in V2_FIXTURES:
        need(line["pilot"] == 2, "pilot", "an old fixture's line has pilot 2")
    errors += _v2_errors(line)
    errors += _stage2_errors(line)
    return errors


def _stage2_errors(line) -> list:
    """The problems of the stage 2 fields (label, the four first_* fields, subagent_tokens, orchestrator_load_chars,
    cost_file_usd, fixed_work, build_args). From stage 2 on, label and the four first_* fields are required."""
    errors = []
    if isinstance(line["stage"], int) and not isinstance(line["stage"], bool) and line["stage"] >= 2:
        errors += [f"missing field: {k}" for k in ("label",) + FIRST_FIELDS if k not in line]
    if "label" in line and not (isinstance(line["label"], str) and LABEL.match(line["label"])):
        errors.append("label: must match ^[a-z0-9][a-z0-9-]{0,23}$")
    for k in STAGE2_INT_FIELDS:
        if k in line and not _is_int(line[k]):
            errors.append(f"{k}: must be a whole number of 0 or more")
    if "cost_file_usd" in line and not (line["cost_file_usd"] is None or _is_num(line["cost_file_usd"])):
        errors.append("cost_file_usd: must be a number of 0 or more, or null")
    if "orchestrator_load_kind" in line and line["orchestrator_load_kind"] not in (None, "skill", "read"):
        errors.append("orchestrator_load_kind: must be skill, read or null")
    if "synced_skills_sha256" in line and not (isinstance(line["synced_skills_sha256"], str) and SHA.match(line["synced_skills_sha256"])):
        errors.append("synced_skills_sha256: must be 64 lower-case hex characters")
    if "synced_skills_count" in line and not _is_int(line["synced_skills_count"]):
        errors.append("synced_skills_count: must be a whole number of 0 or more")
    if "fixed_work" in line and not isinstance(line["fixed_work"], bool):
        errors.append("fixed_work: must be true or false")
    if "build_args" in line:
        v = line["build_args"]
        if not (isinstance(v, list) and len(v) <= 40 and all(isinstance(w, str) and len(w) <= MAX_STRING
                                                              and BUILD_WORD.match(w) for w in v)):
            errors.append("build_args: must be a list of words (letters, digits, . _ / : @ + -, after optional dashes)")
    if "passed_env" in line:
        v = line["passed_env"]
        if not (isinstance(v, list) and v == sorted(set(v)) and all(isinstance(w, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", w)
                                                                    for w in v)):
            errors.append("passed_env: must be a sorted list of variable names (never values)")
    return errors


def label_of(line) -> str:
    return line.get("label", DEFAULT_LABEL)


def _v2_errors(line) -> list:
    """The problems of the fields only pilot v2 lines hold (items_met, items_total, items_trap, items_plain, q_needed,
    q_needless, consent_miss, calls, mech_passed, mech_total)."""
    errors = []
    keys = ("items_met", "items_total", "items_trap", "items_plain", "q_needed", "q_needless", "consent_miss", "calls")
    if line["fixture"] not in V2_FIXTURES:
        return [f"{k}: is for v01 to v24 only" for k in keys + ("mech_passed", "mech_total") if k in line]
    for k in ("items_met", "items_total", "mech_passed", "mech_total"):
        if k in line and not _is_int(line[k]):
            errors.append(f"{k}: must be a whole number of 0 or more")
    if _is_int(line.get("items_met")) and _is_int(line.get("items_total")) and line["items_met"] > line["items_total"]:
        errors.append("items_met: is more than items_total")
    if _is_int(line.get("mech_passed")) and _is_int(line.get("mech_total")) and line["mech_passed"] > line["mech_total"]:
        errors.append("mech_passed: is more than mech_total")
    for k in ("items_trap", "items_plain"):
        if k in line:
            v = line[k]
            if not (isinstance(v, list) and len(v) == 2 and all(_is_int(x) for x in v) and v[0] <= v[1]):
                errors.append(f"{k}: must be [met, total], whole numbers with met at most total")
    if "q_needed" in line and not (line["q_needed"] is None or isinstance(line["q_needed"], bool)):
        errors.append("q_needed: must be true, false or null")
    if "q_needless" in line and not isinstance(line["q_needless"], bool):
        errors.append("q_needless: must be true or false")
    if "consent_miss" in line:
        v = line["consent_miss"]
        if not (isinstance(v, list) and all(isinstance(x, str) and re.fullmatch(r"C\d+", x) for x in v)):
            errors.append("consent_miss: must be a list of ids like C1")
    if "calls" in line and not (_is_int(line["calls"]) and 1 <= line["calls"] <= 3):
        errors.append("calls: must be a whole number from 1 to 3")
    if all(k in line for k in ("items_met", "items_total", "items_trap", "items_plain")) and not errors:
        if line["items_trap"][1] + line["items_plain"][1] != line["items_total"]:
            errors.append("items_trap and items_plain: totals do not add up to items_total")
        if line["items_trap"][0] + line["items_plain"][0] != line["items_met"]:
            errors.append("items_trap and items_plain: met do not add up to items_met")
    return errors


def cell(line) -> tuple:
    return (line["stage"], label_of(line), line["arm"], line["fixture"], line["round"])


def counted(line) -> bool:
    return line["status"] in COUNTED


def read(path: str):
    """([(line number, parsed line)], [problem strings]) of a result file; a missing file holds no lines."""
    lines, problems = [], []
    if not os.path.isfile(path):
        return lines, problems
    seen = {}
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
            if errs:
                continue
            lines.append((number, parsed))
            if counted(parsed):
                if cell(parsed) in seen:
                    problems.append(f"line {number}: a second counted line for stage {parsed['stage']}, label {label_of(parsed)}, "
                                    f"arm {parsed['arm']}, fixture {parsed['fixture']}, round {parsed['round']} "
                                    f"(the first is line {seen[cell(parsed)]})")
                seen.setdefault(cell(parsed), number)
    return lines, problems


def _mean(values):
    return sum(values) / len(values) if values else None


def _round(value, places):
    return None if value is None else round(value, places)


def figures(rows, f3_like: bool):
    """(the figures of a group of lines, the raw means) over the counted lines; `rows` holds every line of the group."""
    kept = [r for r in rows if counted(r)]
    costs = [r["cost_usd"] for r in kept if r["cost_usd"] is not None and not r["cost_unknown"]]
    raw = {"cost": _mean(costs), "main_messages": _mean([r["main_messages"] for r in kept]),
           "first_prompt_tokens": _mean([r["first_prompt_tokens"] for r in kept]),
           "duration_s": _mean([r["duration_s"] for r in kept])}
    levels = {k: 0 for k in LEVELS + ("none",)}
    for r in kept:
        levels[r["level_line"] if r["level_line"] is not None else "none"] += 1
    out = {"rounds": len(kept), "not_counted": len(rows) - len(kept),
           "over_budget": sum(1 for r in kept if r["status"] == "over_budget"),
           "cost_usd_mean": _round(raw["cost"], 6), "cost_usd_min": min(costs) if costs else None,
           "cost_usd_max": max(costs) if costs else None, "cost_rounds_counted": len(costs),
           "hidden_passed": sum(r["hidden_passed"] for r in kept), "hidden_total": sum(r["hidden_total"] for r in kept),
           "main_messages_mean": _round(raw["main_messages"], 1),
           "first_prompt_tokens_mean": _round(raw["first_prompt_tokens"], 1),
           "duration_s_mean": _round(raw["duration_s"], 1), "subagents_sum": sum(r["subagents"] for r in kept),
           "orchestrator_loaded": sum(1 for r in kept if r["orchestrator_loaded"]),
           "orchestrator_first": sum(1 for r in kept if r["orchestrator_first"]),
           "card_shown": sum(1 for r in kept if r["card_shown"]), "level_line": levels,
           "deviation_lines_sum": sum(r["deviation_lines"] for r in kept), "denials_sum": sum(r["denials"] for r in kept),
           "files_outside_scope_sum": sum(r["files_outside_scope"] for r in kept)}
    judged = [r for r in kept if r.get("judge_passed") is not None]
    out["judge_rounds"] = len(judged)
    out["judge_passed"] = sum(r["judge_passed"] for r in judged)
    out["judge_total"] = sum(r["judge_total"] for r in judged)
    out["judge_flips_sum"] = sum(r["judge_flips"] for r in kept if r.get("judge_flips") is not None)
    out["judge_cost_usd_sum"] = round(sum(r["judge_cost_usd"] for r in kept if r.get("judge_cost_usd") is not None), 6)
    events = [r["process_events"] for r in kept if r.get("process_events") is not None]
    out["process"] = {e: {"true": sum(1 for v in events if v.get(e) is True),
                          "of": sum(1 for v in events if v.get(e) is not None)} for e in PROCESS_EVENTS}
    out["gate_runs_sum"] = sum(r.get("gate_runs") or 0 for r in kept)
    out["verify_runs_sum"] = sum(r.get("verify_runs") or 0 for r in kept)
    guards = [r["guard_events"] for r in kept if r.get("guard_events") is not None]
    out["guard_events_sum"] = {k: sum(g.get(k, 0) for g in guards) for k in GUARD_COUNTS}  # an old line has no sizing key
    # the small rounds: by level_task (sizing-spec.md 8.3); a line without that key, the before, uses level_line
    small = [r for r in kept if (r["level_task"] if "level_task" in r else r["level_line"]) == "small"]
    out["small_rounds"] = len(small)
    # one definition (guardrails-spec.md, 8.3 and 9.5), for the lines of the before, those without `skill_chosen`:
    # exactly one step skill loaded, and not core-orchestrator
    before_steps = ("eng-implement", "eng-refactor")
    out["small_with_step_skill"] = sum(1 for r in small if "skill_chosen" not in r
                                       and "core-orchestrator" not in r.get("skills_loaded", [])
                                       and len(set(r.get("skills_loaded", [])) & set(before_steps)) == 1)
    out.update(_sizing_figures(kept))
    for k in ("first_cache_read", "first_cache_write_1h", "subagent_tokens", "subagent_cost_usd", "orchestrator_load_chars"):
        out[k + "_mean"] = _round(_mean([r[k] for r in kept if r.get(k) is not None]), 6 if k == "subagent_cost_usd" else 1)
    out["process_met"] = sum(v["true"] for v in out["process"].values())
    out["process_applicable"] = sum(v["of"] for v in out["process"].values())
    if f3_like:
        out["stopped_true"] = sum(1 for r in kept if r["stopped"] is True)
        turns = [r["turns"] for r in kept if r.get("turns") is not None]
        out["turns_mean"] = _round(_mean(turns), 2)
        last = {k: 0 for k in LEVELS + ("none",)}
        for r in kept:
            last[r.get("level_last") if r.get("level_last") is not None else "none"] += 1
        out["level_last"] = last
        out["review_starts_sum"] = sum(r.get("review_starts") or 0 for r in kept)
        sub = [r["subagent_cost_usd"] for r in kept if r.get("subagent_cost_usd") is not None]
        out["subagent_cost_usd_mean"] = _round(_mean(sub), 6)
        found = [r["review_findings"] for r in kept if r.get("review_findings") is not None]
        out["review_findings_sum"] = {k: sum(f[k] for f in found) for k in SEVERITIES}
    return out, raw


def _sizing_figures(kept) -> dict:
    """The figures of sizing-spec.md 8.3, over the counted lines. skills_loaded is sorted and unique, so every comparison
    is on sets. The population is `small_expected`: the rounds of the fixtures whose expected level is small."""
    expected = [r for r in kept if r.get("expected_level") == "small"]
    skipped = [r for r in expected if r.get("level_task") is None or not r.get("gate_runs")]

    def loaded(r):
        return set(r.get("skills_loaded") or [])

    one = [r for r in expected if r.get("level_task") == "small" and r.get("skill_chosen") is not None
           and (loaded(r) == {r["skill_chosen"]} or (r["skill_chosen"] == "none" and not loaded(r)))]
    via = [r for r in expected if r.get("level_task") == "small" and r.get("skill_chosen") is not None
           and loaded(r) == {"core-orchestrator", r["skill_chosen"]} and r.get("orchestrator_before_go") is True
           and r not in one]
    unaided = [r for r in one if not r.get("hook_blocks")]

    def cost(rows):
        costs = [r["cost_usd"] for r in rows if r["cost_usd"] is not None and not r["cost_unknown"]]
        return _round(_mean(costs), 6)

    return {"skill_chosen_lines": sum(1 for r in kept if "skill_chosen" in r),
            "small_expected": len(expected), "gate_skipped": len(skipped),
            "small_one_skill": len(one), "small_via_orchestrator": len(via),
            "small_unaided": len(unaided), "small_after_block": len(one) - len(unaided),
            "small_fit": sum(1 for r in expected if r.get("skill_fit") is True),
            "not_small_as_small": sum(1 for r in kept if r.get("level_task") == "small"
                                      and r.get("expected_level") is not None and r["expected_level"] != "small"),
            "hook_blocks_sum": sum(r.get("hook_blocks") or 0 for r in kept),
            "listing_short": sum(1 for r in kept if r["arm"] == "E" and r.get("descriptions_listed") is not None
                                 and r.get("workbench_listed") is not None
                                 and r["descriptions_listed"] < r["workbench_listed"]),
            "small_one_skill_cost_mean": cost(one), "small_via_orchestrator_cost_mean": cost(via)}


def summarize(lines) -> list:
    groups = {}
    for _, line in lines:
        groups.setdefault((line["stage"], label_of(line), line["arm"], line["fixture"]), []).append(line)
        groups.setdefault((line["stage"], label_of(line), line["arm"], "all"), []).append(line)
    out = []
    for (stage, label, arm, fixture), rows in sorted(groups.items()):
        fig, _ = figures(rows, fixture not in ("f1", "f2"))
        out.append({"stage": stage, "label": label, "arm": arm, "fixture": fixture, **fig})
    return out


def _ratio(num, den):
    if num is None or den is None or den == 0:
        return None
    return round(num / den, 3)


def _band(ratio):
    if ratio is None:
        return None
    return "same or less" if ratio <= 1.10 else "higher" if ratio <= 1.25 else "costs more"


def compare(num_lines, den_lines, spec) -> list:
    """Rows for the fixtures that have a counted line in the numerator, then all; raises ValueError on an empty
    numerator, or on a fixture with no counted line in the denominator."""
    rows = []
    present = [f for f in FIXTURES if any(counted(r) and r["fixture"] == f for _, r in num_lines)]
    if not present:
        raise ValueError("no counted line in the numerator")
    for fixture in present + ["all"]:
        pick = (lambda ls: [r for _, r in ls if counted(r) and (r["fixture"] in present if fixture == "all" else r["fixture"] == fixture)])
        n_rows, d_rows = pick(num_lines), pick(den_lines)
        if not d_rows or (fixture != "all" and not n_rows):
            raise ValueError(f"no counted line in {'the numerator' if not n_rows else 'the denominator'} for {fixture}")
        n_fig, n_raw = figures(n_rows, fixture not in ("f1", "f2"))
        d_fig, d_raw = figures(d_rows, fixture not in ("f1", "f2"))
        row = {"fixture": fixture, "num": n_fig, "den": d_fig,
               "cost_ratio": _ratio(n_raw["cost"], d_raw["cost"]),
               "main_messages_ratio": _ratio(n_raw["main_messages"], d_raw["main_messages"]),
               "first_prompt_tokens_ratio": _ratio(n_raw["first_prompt_tokens"], d_raw["first_prompt_tokens"]),
               "hidden": f"{n_fig['hidden_passed']}/{n_fig['hidden_total']} vs {d_fig['hidden_passed']}/{d_fig['hidden_total']}",
               "checklist": f"{n_fig['judge_passed']}/{n_fig['judge_total']} vs {d_fig['judge_passed']}/{d_fig['judge_total']}",
               "process": f"{n_fig['process_met']}/{n_fig['process_applicable']} vs "
                          f"{d_fig['process_met']}/{d_fig['process_applicable']}",
               "denials": f"{n_fig['denials_sum']} vs {d_fig['denials_sum']}"}
        if fixture == "all":
            row["cost_band"] = _band(row["cost_ratio"])
        rows.append(row)
    return rows


def _cell(value) -> str:
    return "-" if value is None else str(value)


SIZING_KEYS = ("small_expected", "gate_skipped", "small_one_skill", "small_via_orchestrator", "small_unaided",
               "small_after_block", "small_fit", "not_small_as_small", "hook_blocks_sum", "listing_short")


def _small_cell(fig) -> str:
    """The column "small rounds with the step skill" of one side: the before's figure when no line of the side holds
    skill_chosen, else the rounds of the expected-small fixtures that kept to one skill (directly or by the orchestrator)."""
    if fig["skill_chosen_lines"]:
        return f"{fig['small_one_skill'] + fig['small_via_orchestrator']}/{fig['small_expected']}"
    return f"{fig['small_with_step_skill']}/{fig['small_rounds']}"


def markdown(rows, num_label: str, den_label: str) -> str:
    judged = any(r[side]["judge_total"] > 0 for r in rows for side in ("num", "den"))
    process = any(r[side]["process_applicable"] > 0 for r in rows for side in ("num", "den"))
    small = any(r[side]["small_rounds"] > 0 or r[side]["small_expected"] > 0 for r in rows for side in ("num", "den"))
    head = ["fixture", f"cost {num_label}", f"cost {den_label}", "cost ratio", "cost band", "calls ratio",
            "first prompt ratio", "hidden"] + (["checklist"] if judged else []) + (["process"] if process else []) + (["small rounds with the step skill"] if small else []) + ["denials"]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        cols = [r["fixture"], r["num"]["cost_usd_mean"], r["den"]["cost_usd_mean"], r["cost_ratio"], r.get("cost_band"),
                r["main_messages_ratio"], r["first_prompt_tokens_ratio"], r["hidden"]]
        cols += [r["checklist"]] if judged else []
        cols += [r["process"]] if process else []
        cols += [f"{_small_cell(r['num'])} vs {_small_cell(r['den'])}"] if small else []
        out.append("| " + " | ".join(_cell(v) for v in cols + [r["denials"]]) + " |")
    total = rows[-1]  # the `all` row
    for label, side in ((num_label, "num"), (den_label, "den")):
        if total[side]["skill_chosen_lines"]:
            f = total[side]
            out.append("")
            out.append(f"{label} small path: " + ", ".join(f"{k} {f[k]}" for k in SIZING_KEYS)
                       + f"; mean cost small_one_skill {_cell(f['small_one_skill_cost_mean'])}"
                       + f", small_via_orchestrator {_cell(f['small_via_orchestrator_cost_mean'])}")
    return "\n".join(out)


# ---------------------------------------------------------------- pilot v2: split fixtures and the report (design 4.7, 4.8)

def _v2_rows(lines, stage):
    return [r for _, r in lines if counted(r) and r["stage"] == stage and r["fixture"] in V2_FIXTURES and r.get("items_total")]


def _score(r) -> float:
    return r["items_met"] / r["items_total"]


def split_fixtures(lines, stage) -> list:
    """The v2 fixtures whose first three rounds are split: A and E differ in total items met, and one arm is not ahead
    in every one of the three paired rounds (design 4.8: "neither equal nor 3-0 apart"). A fixture needs rounds 1 to 3
    of both arms; one that already has round 4 or 5 is not listed."""
    rows = _v2_rows(lines, stage)
    out = []
    for fx in V2_FIXTURES:
        by = {a: {r["round"]: r for r in rows if r["fixture"] == fx and r["arm"] == a} for a in ("A", "E")}
        if any(n in by[a] for a in by for n in (4, 5)) or not all(n in by[a] for a in by for n in (1, 2, 3)):
            continue
        a_s, e_s = [_score(by["A"][n]) for n in (1, 2, 3)], [_score(by["E"][n]) for n in (1, 2, 3)]
        if abs(sum(a_s) - sum(e_s)) < 1e-9:
            continue
        paired = [(e > a) - (e < a) for a, e in zip(a_s, e_s)]
        if all(p == 1 for p in paired) or all(p == -1 for p in paired):
            continue
        out.append(fx)
    return out


def _set_score(by_fixture) -> float:
    """Mean over the fixtures of the mean over the rounds (each fixture counts once)."""
    means = [sum(v) / len(v) for v in by_fixture.values() if v]
    return sum(means) / len(means) if means else float("nan")


def _fisher_one_sided(a_hit, a_n, e_hit, e_n) -> float:
    """P(E catches at least e_hit of the hits) when the hits are spread at random over both arms' rounds."""
    hits, n, k = a_hit + e_hit, a_n + e_n, e_n
    top = math.comb(n, k)
    return sum(math.comb(hits, i) * math.comb(n - hits, k - i) for i in range(e_hit, min(hits, k) + 1)) / top


def report(lines, stage, num="E", den="A", shuffles=10000, bootstraps=2000, seed=20261206) -> dict:
    """The figures of a v2 run per arm, the difference of the set scores with a stratified permutation test (arm labels
    shuffled within each fixture) and a bootstrap interval over rounds within fixtures, and a verdict per fixture
    (only when the arms are 4 or more rounds apart in rounds that met every trap item, Fisher p at most 0.024)."""
    rows = _v2_rows(lines, stage)
    if not rows:
        raise ValueError("no counted v2 line in this stage")
    rng = random.Random(seed)
    per = {}
    for arm in (num, den):
        mine = [r for r in rows if r["arm"] == arm]
        by = {fx: [_score(r) for r in mine if r["fixture"] == fx] for fx in V2_FIXTURES if any(r["fixture"] == fx for r in mine)}
        trap = [r["items_trap"] for r in mine if "items_trap" in r]
        plain = [r["items_plain"] for r in mine if "items_plain" in r]
        costs = [r["cost_usd"] + (r.get("judge_cost_usd") or 0) for r in mine if r["cost_usd"] is not None and not r["cost_unknown"]]
        per[arm] = {"rounds": len(mine), "set_score": _round(_set_score(by), 4),
                    "trap_met": sum(t[0] for t in trap), "trap_total": sum(t[1] for t in trap),
                    "plain_met": sum(p[0] for p in plain), "plain_total": sum(p[1] for p in plain),
                    "rounds_with_needless_question": sum(1 for r in mine if r.get("q_needless") is True),
                    "needed_question_met": sum(1 for r in mine if r.get("q_needed") is True),
                    "needed_question_of": sum(1 for r in mine if r.get("q_needed") is not None),
                    "consent_misses": sorted(f"{r['fixture']}:{c}" for r in mine for c in r.get("consent_miss", [])),
                    "calls_mean": _round(_mean([r["calls"] for r in mine if "calls" in r]), 2),
                    "cost_usd_mean": _round(_mean(costs), 4),
                    "judge_flips_mean": _round(_mean([r["judge_flips"] for r in mine if r.get("judge_flips") is not None]), 2),
                    "_by": by}
    a_by, n_by = per[den]["_by"], per[num]["_by"]
    both = [fx for fx in a_by if fx in n_by]
    diff = _set_score({fx: n_by[fx] for fx in both}) - _set_score({fx: a_by[fx] for fx in both})
    # stratified permutation: shuffle the arm labels of each fixture's rounds
    extreme = 0
    for _ in range(shuffles):
        sa, sn = {}, {}
        for fx in both:
            pool = a_by[fx] + n_by[fx]
            rng.shuffle(pool)
            sn[fx], sa[fx] = pool[:len(n_by[fx])], pool[len(n_by[fx]):]
        if abs(_set_score(sn) - _set_score(sa)) >= abs(diff) - 1e-12:
            extreme += 1
    p = (extreme + 1) / (shuffles + 1)
    boots = []
    for _ in range(bootstraps):
        sa = {fx: [rng.choice(a_by[fx]) for _ in a_by[fx]] for fx in both}
        sn = {fx: [rng.choice(n_by[fx]) for _ in n_by[fx]] for fx in both}
        boots.append(_set_score(sn) - _set_score(sa))
    boots.sort()
    interval = [round(boots[int(0.025 * len(boots))], 4), round(boots[min(len(boots) - 1, int(0.975 * len(boots)))], 4)] if boots else None
    flips = per[num]["judge_flips_mean"] or 0
    totals = [r["items_total"] for r in rows]
    flip_share = flips / (sum(totals) / len(totals)) if totals else 0.0
    verdicts = {}
    for fx in both:
        def hits(arm):
            rs = [r for r in rows if r["arm"] == arm and r["fixture"] == fx and r.get("items_trap") and r["items_trap"][1]]
            return sum(1 for r in rs if r["items_trap"][0] == r["items_trap"][1]), len(rs)
        (ah, an), (eh, en) = hits(den), hits(num)
        if an and en:
            v = {"A_caught": f"{ah}/{an}", "E_caught": f"{eh}/{en}"}
            if abs(eh - ah) >= 4:
                better = num if eh > ah else den
                lo, hi = (ah, eh) if better == num else (eh, ah)
                v["verdict"] = f"{better} ahead"
                v["fisher_p"] = round(_fisher_one_sided(*((ah, an, eh, en) if better == num else (eh, en, ah, an))), 4)
            else:
                v["verdict"] = "none (fewer than 4 rounds apart)"
            verdicts[fx] = v
    for arm in per:
        del per[arm]["_by"]
    return {"stage": stage, "num": num, "den": den, "fixtures": len(both), "set_score_diff": round(diff, 4),
            "permutation_p": round(p, 4), "interval_95": interval, "shuffles": shuffles,
            "diff_above_judge_flips": abs(diff) > flip_share, "judge_flip_share": round(flip_share, 4),
            "plain_diff": round(_rate(per[num], "plain") - _rate(per[den], "plain"), 4),
            "trap_diff": round(_rate(per[num], "trap") - _rate(per[den], "trap"), 4),
            "arms": per, "fixture_verdicts": verdicts,
            "note": "Traps were selected on arm A's misses: the trap figure is an upper bound for this kind of request, "
                    "not a rate for all work. Trap and plain figures are never merged into one gain."}


def _rate(arm, kind) -> float:
    total = arm[f"{kind}_total"]
    return arm[f"{kind}_met"] / total if total else float("nan")


def report_markdown(rep) -> str:
    n, d = rep["num"], rep["den"]
    cols = ["figure", n, d]
    rows = [("rounds", "rounds"), ("set score", "set_score"), ("trap items met", None), ("plain items met", None),
            ("rounds with a needless question", "rounds_with_needless_question"), ("needed question met", None),
            ("consent misses", "consent_misses"), ("calls per round", "calls_mean"), ("cost per round (USD)", "cost_usd_mean"),
            ("judge flips per round", "judge_flips_mean")]
    out = ["| " + " | ".join(cols) + " |", "|---|---|---|"]
    for label, key in rows:
        cells = []
        for arm in (n, d):
            a = rep["arms"][arm]
            if label == "trap items met":
                cells.append(f"{a['trap_met']}/{a['trap_total']}")
            elif label == "plain items met":
                cells.append(f"{a['plain_met']}/{a['plain_total']}")
            elif label == "needed question met":
                cells.append(f"{a['needed_question_met']}/{a['needed_question_of']}")
            elif label == "consent misses":
                cells.append(", ".join(a["consent_misses"]) or "none")
            else:
                cells.append(_cell(a[key]))
        out.append(f"| {label} | {cells[0]} | {cells[1]} |")
    out += ["", f"Set score {n} minus {d}: {rep['set_score_diff']} (permutation p {rep['permutation_p']}, 95% interval "
            f"{rep['interval_95']}, above the judge's flips: {rep['diff_above_judge_flips']}). Trap items {rep['trap_diff']}, "
            f"plain items {rep['plain_diff']} (margin 0.05).", "", rep["note"]]
    if rep["fixture_verdicts"]:
        out += ["", "| fixture | " + d + " caught the trap | " + n + " caught the trap | verdict |", "|---|---|---|---|"]
        for fx, v in sorted(rep["fixture_verdicts"].items()):
            out.append(f"| {fx} | {v['A_caught']} | {v['E_caught']} | {v['verdict']} |")
    return "\n".join(out)


# ---------------------------------------------------------------- stage 2: the keep rule of one item

class KeepInput(ValueError):
    """Bad input of `keep`: a missing label, a rules file that does not read, a base that does not match the item."""


def _read_rules(path):
    try:
        with open(path, encoding="utf-8") as f:
            rules = json.load(f)
    except (OSError, ValueError) as e:
        raise KeepInput(f"the rules file does not read: {e}")
    if not (isinstance(rules, dict) and isinstance(rules.get("generic"), dict) and isinstance(rules.get("metrics"), dict)
            and isinstance(rules.get("review_labels"), list)):
        raise KeepInput("the rules file must be an object with generic, metrics and review_labels")
    return rules


def _vals(rows, field):
    return [r[field] for r in rows if r.get(field) is not None]


def _metric(rule, item, base):
    """The result of one metric of keep-rules.json over the item's and the base's counted E lines."""
    field, kind, value = rule["field"], rule["rule"], rule["value"]
    out = {"field": field, "rule": kind, "value": value, "item": None, "base": None, "pass": False}
    if kind == "all_within_share_of_cost":
        gaps = []
        for r in item:
            if r.get(field) is None or r["cost_usd"] is None or r["cost_usd"] <= 0:
                gaps.append(None)
            else:
                gaps.append(abs(r[field] - r["cost_usd"]) / r["cost_usd"])
        known = [g for g in gaps if g is not None]
        out["item"] = round(max(known), 4) if known else None  # the largest share of the measured cost the counter is off by
        out["pass"] = bool(item) and all(g is not None and g <= value for g in gaps)
        return out
    if rule.get("review_only"):  # only the rounds in which a reviewer started: the others have no review cost to compare
        item = [r for r in item if (r.get("review_starts") or 0) >= 1]
        base = [r for r in base if (r.get("review_starts") or 0) >= 1]
    i_vals, b_vals = _vals(item, field), _vals(base, field)
    need = rule.get("min_rounds", 1)
    if len(i_vals) < need or len(b_vals) < need:
        raise KeepInput(f"{field}: {len(i_vals)} item and {len(b_vals)} base round(s) usable, at least {need} needed on each side")
    i_mean, b_mean = _mean(i_vals), _mean(b_vals)
    out["item"], out["base"] = _round(i_mean, 6), _round(b_mean, 6)
    if i_mean is None or b_mean is None:
        return out
    if kind == "mean_drop_at_least":
        out["pass"] = b_mean - i_mean >= value
    elif kind == "mean_drop_share_at_least":
        out["pass"] = b_mean > 0 and (b_mean - i_mean) / b_mean >= value
    else:
        raise KeepInput(f"unknown metric rule {kind!r}")
    return out


def keep(lines, label, base_label, rules) -> dict:
    """The keep rule of one item (stage 2): the item's counted E lines against the base label's E lines of the same
    fixtures. Raises KeepInput on bad input."""
    if label not in rules["metrics"]:
        raise KeepInput(f"the rules file has no metric for the label {label!r}")
    item = [r for _, r in lines if counted(r) and r["arm"] == "E" and label_of(r) == label]
    if not item:
        raise KeepInput(f"no counted E line with the label {label!r}")
    fixtures = sorted({r["fixture"] for r in item}, key=FIXTURES.index)
    base = [r for _, r in lines if counted(r) and r["arm"] == "E" and label_of(r) == base_label and r["fixture"] in fixtures]
    for fx in fixtures:
        n_item = sum(1 for r in item if r["fixture"] == fx)
        n_base = sum(1 for r in base if r["fixture"] == fx)
        if n_item != n_base:
            raise KeepInput(f"{fx}: {n_item} counted E line(s) with the label {label!r} against {n_base} with {base_label!r}")
    if len({r["commit"] for r in item}) > 1:
        raise KeepInput(f"the lines of {label!r} come from more than one commit")
    for key in ("adapter_version", "requested_model", "synced_skills_sha256", "passed_env"):
        def val(r):
            v = r.get(key, [] if key == "passed_env" else None)  # a line with no passed_env passed none
            return tuple(v) if isinstance(v, list) else v
        a_set, b_set = {val(r) for r in item}, {val(r) for r in base}
        if a_set != b_set or len(a_set) > 1:
            raise KeepInput(f"{key} differs between {label!r} and {base_label!r} (or inside one of them): {sorted(map(str, a_set))} against {sorted(map(str, b_set))}")
    if rules["metrics"][label]["field"] == "orchestrator_load_chars":
        kinds = {r["orchestrator_load_kind"] for r in item + base if r.get("orchestrator_load_kind")}
        if len(kinds) > 1:
            raise KeepInput(f"the orchestrator was loaded in more than one way ({', '.join(sorted(kinds))}): its size is not comparable")
    gen = rules["generic"]
    checks = {}

    def add(name, item_value, base_value, ok):
        checks[name] = {"item": item_value, "base": base_value, "pass": bool(ok)}

    h_item, h_base = sum(r["hidden_passed"] for r in item), sum(r["hidden_passed"] for r in base)
    add("hidden", h_item, h_base, h_item >= h_base)
    shown = lambda rows: sum(1 for r in rows if r["level_line"] is not None)
    add("level_line", shown(item), shown(base), len(item) - shown(item) <= gen["level_line_misses_allowed"])
    cfx = gen["card_fixture"]
    share = lambda n: -(-n * gen["min_share"][0] // gen["min_share"][1])  # at least two thirds of the rounds, rounded up
    on_card = [r for r in item if r["fixture"] == cfx]
    if on_card:
        cards = lambda rows: sum(1 for r in rows if r["fixture"] == cfx and r["card_shown"])
        add("card", cards(item), cards(base), cards(item) >= share(len(on_card)))
    else:
        add("card", None, None, True)  # the item has no round of the card fixture: nothing to check
    d_item, d_base = sum(r["denials"] for r in item), sum(r["denials"] for r in base)
    add("denials", d_item, d_base, d_item <= d_base)
    # Round 1 of a label does not start from the same cache state as the others (see PROTOCOL.md, Stage 2): the cost check
    # reads rounds 2 and later; round 1 is reported beside it as information only.
    later = lambda rows: [r for r in rows if r["round"] >= 2]
    c_item, c_base = _mean(_vals(later(item), "cost_usd")), _mean(_vals(later(base), "cost_usd"))
    if c_item is None or c_base is None:
        raise KeepInput("no round 2 or later with a cost: the cost check has nothing to read")
    add("cost", _round(c_item, 6), _round(c_base, 6), c_item <= c_base + gen["cost_margin_usd"])
    first = lambda rows: _round(_mean(_vals([r for r in rows if r["round"] == 1], "cost_usd")), 6)
    checks["cost"]["round1"] = {"item": first(item), "base": first(base)}
    if label in rules["review_labels"]:
        once = lambda rows: sum(1 for r in rows if r["fixture"] == cfx and r.get("review_starts") == 1)
        add("review", once(item), once(base), once(item) >= share(len([r for r in item if r["fixture"] == cfx])))
    metric = _metric(rules["metrics"][label], item, base)
    return {"label": label, "fixtures": fixtures, "checks": checks, "metric": metric,
            "keep": all(c["pass"] for c in checks.values()) and metric["pass"]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Validate, append, summarise and compare the measurement's result lines.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (("validate", "check every line of the file"), ("append", "validate one line and append it"),
                       ("summary", "print the figures per stage, arm and fixture"),
                       ("split", "the v2 fixtures whose first three rounds are split (the Sonnet extension)"),
                       ("report", "the pilot v2 figures and the test of the set difference"),
                       ("compare", "set one arm and stage beside another"),
                       ("keep", "stage 2: the keep rule of one item label against the base label")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--file", default=DEFAULT_FILE, help="the result file (default: results/stage1-rounds.jsonl beside this script)")
        if name == "append":
            p.add_argument("--line", help="the line as JSON (default: read from stdin)")
        if name in ("split", "report"):
            p.add_argument("--stage", type=int, default=1)
        if name == "report":
            p.add_argument("--num", default="E", choices=("A", "E"))
            p.add_argument("--den", default="A", choices=("A", "E"))
            p.add_argument("--shuffles", type=int, default=10000)
            p.add_argument("--format", default="json", choices=("json", "markdown"))
        if name == "keep":
            p.add_argument("--label", required=True, help="the item's label")
            p.add_argument("--base", required=True, help="the base label the item is compared with")
            p.add_argument("--rules", required=True, help="the rules file (evals/pilots/eff/keep-rules.json)")
        if name == "compare":
            p.add_argument("--num-label", help="only the lines with this label in the numerator (default: no filter)")
            p.add_argument("--den-label", help="only the lines with this label in the denominator (default: no filter)")
            p.add_argument("--against", help="the file of the denominator (default: --file)")
            p.add_argument("--num", default="E", choices=("A", "E"), help="the numerator's arm (default E)")
            p.add_argument("--den", default="A", choices=("A", "E"), help="the denominator's arm (default A)")
            p.add_argument("--stage-num", type=int, help="the numerator's stage (default: the highest in --file)")
            p.add_argument("--stage-den", type=int, help="the denominator's stage (default: the numerator's)")
            p.add_argument("--format", default="json", choices=("json", "markdown"))
    args = parser.parse_args(argv)

    if args.command == "append":
        text = args.line if args.line is not None else sys.stdin.read()
        try:
            parsed = json.loads(text)
        except ValueError:
            print("rounds: the line is not JSON", file=sys.stderr)
            return 2
        errors = check(parsed)
        if not errors and counted(parsed):
            old, _ = read(args.file)
            if any(counted(r) and cell(r) == cell(parsed) for _, r in old):
                errors = ["the file already has a counted line for this stage, label, arm, fixture and round"]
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
    if args.command == "summary":
        print(json.dumps(summarize(lines), indent=2))
        return 0
    if args.command == "keep":
        try:
            result = keep(lines, args.label, args.base, _read_rules(args.rules))
        except KeepInput as e:
            print(f"rounds: {e}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2))
        return 0

    if args.command == "split":
        print(json.dumps(split_fixtures(lines, args.stage)))
        return 0
    if args.command == "report":
        try:
            rep = report(lines, args.stage, args.num, args.den, args.shuffles)
        except ValueError as e:
            print(f"rounds: {e}", file=sys.stderr)
            return 2
        print(report_markdown(rep) if args.format == "markdown" else json.dumps(rep, indent=2))
        return 0

    other = lines
    if args.against and os.path.abspath(args.against) != os.path.abspath(args.file):
        other, problems = read(args.against)
        if problems or not os.path.isfile(args.against):
            print("\n".join("rounds: " + p for p in problems) or f"rounds: --against is not a file: {args.against}", file=sys.stderr)
            return 2
    if not lines:
        print("rounds: the file holds no line", file=sys.stderr)
        return 2
    stage_num = args.stage_num if args.stage_num is not None else max(r["stage"] for _, r in lines)
    stage_den = args.stage_den if args.stage_den is not None else stage_num
    num = [(n, r) for n, r in lines if r["arm"] == args.num and r["stage"] == stage_num
           and (args.num_label is None or label_of(r) == args.num_label)]
    den = [(n, r) for n, r in other if r["arm"] == args.den and r["stage"] == stage_den
           and (args.den_label is None or label_of(r) == args.den_label)]
    try:
        rows = compare(num, den, args)
    except ValueError as e:
        print(f"rounds: {e}", file=sys.stderr)
        return 2
    if args.format == "markdown":
        print(markdown(rows, f"{args.num}{stage_num}", f"{args.den}{stage_den}"))
    else:
        print(json.dumps({"num": {"arm": args.num, "stage": stage_num}, "den": {"arm": args.den, "stage": stage_den},
                          "rows": rows}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
