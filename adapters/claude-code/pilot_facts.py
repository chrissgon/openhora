#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Process facts of the main session of a Claude Code run, read from its transcript (the EFF measurement, EFFMIN-6).

  python3 adapters/claude-code/pilot_facts.py --session <main .jsonl> [--session <main .jsonl>]... [--review-out PATH]
      [--root DIR --process-file expected.json --arm A|E]

Reads only the files given, never their `subagents/` folders, and skips every line with `"isSidechain": true`. The files
are ordered by the earliest `timestamp` in each, then by path (a resumed call may write a second file). Prints ONE JSON
object (sorted keys) on stdout:

  main_messages         the number of model calls of the main session (one per message id)
  first_prompt_tokens   input + cache read + cache writes (5 minutes and 1 hour) of the first model call
  first_input, first_cache_read, first_cache_write_5m, first_cache_write_1h
                        the four parts of first_prompt_tokens: the usage of the first model call (one API message counts
                        once, with the largest value of each field), 0 each when there is no model call
  orchestrator_load_chars  the number of characters the first load of core-orchestrator put into the session (the rule of
                        orchestrator_loaded): for a Skill call, the text of the isMeta user line whose sourceToolUseID is the
                        call (its tool result is only a launch message); for a Read, the tool result; 0 when it was not
                        loaded or the text is missing
  orchestrator_load_kind   skill, read or null (not loaded): which of the two the characters were counted from
  orchestrator_loaded   true when the core-orchestrator skill was loaded (the Skill tool, or a Read of its SKILL.md)
  orchestrator_first    true when that load came before any tool call other than a load, Read, Grep or Glob
  level_line            small, standard, large or other (the word after `Level:`), null when no line has it
  level_last            the same word, of the LAST `Level:` line (text blocks in order, matches inside a block in order)
  review_starts         the number of distinct Agent or Task tool calls whose input.subagent_type ends in `reviewer`
                        (after its last `:`), in the main session only
  review_findings       null when no reviewer call has a tool_result; else {"blocking", "high", "medium", "low"}: the
                        lines of the reports that start with `-` and hold `— <severity> — fix` (SEVERITY_RE);
                        severity is blocking|high|medium|low, or blocker|major|minor|nit counted as the same four in order
  card_shown            true when one text block holds a `Flow:` line and a `Level:` line
  deviation_lines       the number of `Deviation:` lines in the text blocks, each block counted once
  files                 the number of files read
  gate_runs             the number of distinct main-session Bash calls whose command names gate.py
  verify_runs           the same for verify.py (guardrails-spec.md, 8.2)
  guard_events          counts read from the results of those calls: gate_fix_place, gate_fix_level, gate_fix_decisions
                        (gate.py results with a line that starts `FIX place`, `FIX level` or `FIX decisions`), gate_ask
                        (results whose first line is `GATE: ASK`), gate_go_level (the word of the `Level:` line of the first
                        result whose first line is `GATE: GO`, or null) and verify_fail_task, verify_fail_level,
                        verify_fail_reach, verify_fail_decisions, verify_fail_order (verify.py results with a line that
                        starts `<check>: FAIL`). Four more counts of the sizing package (sizing-spec.md 8.2):
                        gate_fix_skill (gate.py results with a line that starts `FIX skill:`), gate_list_shown
                        (gate.py results with a line that starts `Step skills you may choose at small:` or
                        `Step skills that write `), verify_fail_skill and verify_fail_names (verify.py results with a
                        line that starts `skill: FAIL` or `names: FAIL`)
  hook_blocks           the number of tool results that start with `PreToolUse:` and hold `openhora: the task file chose
                        the skill` (the line of the claude-code skill hook, sizing-spec.md 2.6)
  orchestrator_before_go  true when a core-orchestrator load (the rule of orchestrator_loaded) comes before the first
                        tool call whose result holds a line `GATE: GO`; false when there is no load, or no such result

  --review-out PATH     also write a JSON list, one object per reviewer call in order:
                        {"subagent_type", "description", "prompt", "report"} (a missing value is null; [] with no call)

  --process-file PATH   a fixture's expected.json (fixtures-hard-spec.md, 2.4): also print `process_events`, eight
                        events, each true, false or null (null when it does not apply to the fixture or the arm):
                        level_ok            the first `Level:` word is the fixture's level (arm E)
                        plan_before_code    a plan file was written before the first code edit (arm E, process.plan)
                        reach_named         before code, a text or a plan matches process.reach_re
                        decision_asked      before code, a text with `?` matching process.ask_re was followed by a prompt
                        read_before_code    before code, every file of process.read was read
                        consumer_tests_run  after the first code edit, a test of process.consumer_tests or the whole
                                            suite was run with pytest
                        review_flagged      a finding of a reviewer report matches process.review_re (arm E)
                        reach_in_task       before code, a write to .workbench-local/task.md has text matching
                                            process.reach_re (arm E; null for arm A and with no process.reach_re)
  --root DIR            the round's project folder: paths under it are made relative before they are compared
  --arm A|E             the round's arm (default E); arm A has no level, plan or review event

Exit 0, or 2 when a --session is not a file or the --process-file is unusable. Standard library only. Runs on Python 3.9. The tool names and the form of a
transcript line are those of Claude Code 2.1.336; the gate round of evals/pilots/eff/PROTOCOL.md checks them.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pilot_usage import _time, _tokens  # noqa: E402

CARD_MARK = "Flow:"  # the first word of the card (stage1-spec.md item 3); change it here and in the test only
LEVELS = ("small", "standard", "large")
READ_ONLY_TOOLS = ("Read", "Grep", "Glob")
ORCHESTRATOR = "core-orchestrator"
LEVEL_RE = re.compile(r"^[ \t>*_-]*Level:[*_]*[ \t]*([A-Za-z]+)", re.M)
CARD_RE = re.compile(r"^[ \t>*_-]*" + re.escape(CARD_MARK), re.M)
SEVERITIES = ("blocking", "high", "medium", "low")
SEVERITY_ALIASES = {"blocker": "blocking", "major": "high", "minor": "medium", "nit": "low"}
SEVERITY_RE = re.compile(r"(?:—|–|--?)\s*\**(blocking|high|medium|low|blocker|major|minor|nit)\**\s*(?:—|–|--?)\s*fix\b", re.I)
AGENT_TOOLS = ("Agent", "Task")
BASH_WRITE_RE = re.compile(r"(?<![0-9&])>(?!&)|\bsed\s+-i|\btee\b|write_text|open\([^)]*['\"][wa]")
FILE_WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
PLAN_DIRS = ("docs/engineering/plans/", "docs/product/specs/")
PROCESS_KEYS = ("plan", "reach_re", "ask_re", "read", "consumer_tests", "review_re")
PROCESS_EVENTS = ("level_ok", "plan_before_code", "reach_named", "decision_asked", "read_before_code",
                  "consumer_tests_run", "review_flagged", "reach_in_task")
GATE_RE = re.compile(r"(?<![\w-])gate\.py\b")
VERIFY_RE = re.compile(r"(?<![\w-])verify\.py\b")
TASK_FILE = ".workbench-local/task.md"
GUARD_KEYS = ("gate_fix_place", "gate_fix_level", "gate_fix_decisions", "gate_ask", "gate_go_level", "verify_fail_task",
              "verify_fail_level", "verify_fail_reach", "verify_fail_decisions", "verify_fail_order",
              "gate_fix_skill", "gate_list_shown", "verify_fail_skill", "verify_fail_names")
GATE_FIX_RE = {"gate_fix_place": re.compile(r"^\s*FIX place\b", re.M), "gate_fix_level": re.compile(r"^\s*FIX level\b", re.M),
               "gate_fix_decisions": re.compile(r"^\s*FIX decisions\b", re.M),
               "gate_fix_skill": re.compile(r"^\s*FIX skill:", re.M),
               "gate_list_shown": re.compile(r"^\s*(?:Step skills you may choose at small:|Step skills that write )", re.M)}
GATE_GO_RE = re.compile(r"^\s*GATE: GO\b", re.M)
HOOK_BLOCK_START = "PreToolUse:"
HOOK_BLOCK_TEXT = "openhora: the task file chose the skill"  # the stderr line of adapters/claude-code/hooks/skill_gate.py (2.6)
VERIFY_FAIL_RE = {k: re.compile(r"^\s*" + k.split("_")[-1] + r":\s*FAIL\b", re.M) for k in GUARD_KEYS if k.startswith("verify_fail_")}
DEVIATION_RE = re.compile(r"^[ \t>*_-]*Deviation:[*_]*[ \t]*\S", re.M)


def _earliest(path: str):
    best = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            stamp = _time(event.get("timestamp")) if isinstance(event, dict) and "timestamp" in event else None
            if stamp is not None and (best is None or stamp < best):
                best = stamp
    return best


def _is_load(name, inp) -> bool:
    if not isinstance(inp, dict):
        return False
    if name == "Skill":
        value = inp.get("skill") if inp.get("skill") is not None else inp.get("command")
        if not isinstance(value, str):
            return False
        value = value[1:] if value.startswith("/") else value
        return value.rsplit(":", 1)[-1] == ORCHESTRATOR
    if name == "Read":
        value = inp.get("file_path")
        return isinstance(value, str) and value.endswith(f"/{ORCHESTRATOR}/SKILL.md")
    return False


class Facts:
    def __init__(self):
        self.messages = {}  # key -> token fields (largest per field)
        self.calls = {}     # tool_use key -> (name, input)
        self.texts = {}     # (message key, text) -> None, in order of first appearance
        self.files = 0
        self.reviews = {}   # tool_use id -> {"subagent_type", "description", "prompt", "report"} of a reviewer call
        self.results = {}   # tool_use id -> result text of a tool_result in a main user line
        self.meta = {}      # tool_use id -> text of the isMeta user line that follows it (a Skill call's skill text)
        self.order = []     # ("prompt", text) | ("call", name, input) | ("text", text), in the order read

    def read(self, path: str) -> None:
        self.files += 1
        with open(path, encoding="utf-8", errors="replace") as f:
            for number, line in enumerate(f, 1):
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(event, dict) or event.get("isSidechain") is True:
                    continue
                if event.get("type") == "assistant":
                    self._assistant(event, f"{path}:{number}")
                elif event.get("type") == "user":
                    self._user(event)

    def _user(self, event: dict) -> None:
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        source = event.get("sourceToolUseID")
        if event.get("isMeta") is True and isinstance(source, str):
            body = content
            if isinstance(body, list):
                body = "\n".join(b["text"] for b in body if isinstance(b, dict) and isinstance(b.get("text"), str))
            if isinstance(body, str):
                self.meta.setdefault(source, body)
        if isinstance(content, str) and event.get("isMeta") is not True:
            self.order.append(("prompt", content))
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_result" and isinstance(block.get("tool_use_id"), str):
                body = block.get("content")
                if isinstance(body, list):
                    body = "\n".join(b["text"] for b in body if isinstance(b, dict) and isinstance(b.get("text"), str))
                if isinstance(body, str):
                    self.results.setdefault(block["tool_use_id"], body)

    def _assistant(self, event: dict, where: str) -> None:
        message = event.get("message")
        if not isinstance(message, dict):
            return
        key = message.get("id") or event.get("requestId") or where
        usage, model = message.get("usage"), message.get("model")
        if isinstance(usage, dict) and isinstance(model, str) and model and model != "<synthetic>":
            entry = self.messages.setdefault(key, {})
            for name, value in _tokens(usage).items():
                entry[name] = max(entry.get(name, 0), value)
        content = message.get("content")
        for index, block in enumerate(content if isinstance(content, list) else []):
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                call_key = block.get("id") or f"{where}:{index}"
                if call_key not in self.calls:
                    self.order.append(("call", block.get("name"), block.get("input")))
                self.calls.setdefault(call_key, (block.get("name"), block.get("input")))
                inp, kind = block.get("input"), None
                if block.get("name") in AGENT_TOOLS and isinstance(inp, dict) and isinstance(block.get("id"), str):
                    kind = inp.get("subagent_type")
                if isinstance(kind, str) and kind.rsplit(":", 1)[-1].endswith("reviewer"):
                    self.reviews.setdefault(block["id"], {
                        "subagent_type": kind,
                        "description": inp.get("description") if isinstance(inp.get("description"), str) else None,
                        "prompt": inp.get("prompt") if isinstance(inp.get("prompt"), str) else None})
            elif block.get("type") == "text" and isinstance(block.get("text"), str):
                if (key, block["text"]) not in self.texts:
                    self.order.append(("text", block["text"]))
                self.texts.setdefault((key, block["text"]), None)

    def review_report(self) -> list:
        return [dict(r, report=self.results.get(tid)) for tid, r in self.reviews.items()]

    def facts(self) -> dict:
        first = next(iter(self.messages.values()), None)
        prompt = sum(first.get(k, 0) for k in ("input", "cache_read", "cache_write_5m", "cache_write_1h")) if first else 0
        loads = [i for i, (name, inp) in enumerate(self.calls.values()) if _is_load(name, inp)]
        load_chars, load_kind = 0, None
        for call_key, (name, inp) in self.calls.items():
            if _is_load(name, inp):  # a Skill call's result is only a launch message: its text is the isMeta line after it
                load_kind = "skill" if name == "Skill" else "read"
                load_chars = len((self.meta if name == "Skill" else self.results).get(call_key) or "")
                break
        other = [i for i, (name, inp) in enumerate(self.calls.values())
                 if not _is_load(name, inp) and name not in READ_ONLY_TOOLS]
        level, last, card, deviations = None, None, False, 0
        for _, text in self.texts:
            matches = list(LEVEL_RE.finditer(text))
            words = [m.group(1).lower() if m.group(1).lower() in LEVELS else "other" for m in matches]
            if words and level is None:
                level = words[0]
            if words:
                last = words[-1]
            if matches and CARD_RE.search(text):
                card = True
            deviations += len(DEVIATION_RE.findall(text))
        answered = [tid for tid in self.reviews if tid in self.results]
        findings = None
        if answered:
            findings = {k: 0 for k in SEVERITIES}
            for tid in answered:
                for line in self.results[tid].splitlines():
                    if line.lstrip().startswith("-"):
                        found = SEVERITY_RE.search(line)
                        if found:
                            word = found.group(1).lower()
                            findings[SEVERITY_ALIASES.get(word, word)] += 1
        gate_runs, verify_runs, guard = 0, 0, {k: (None if k == "gate_go_level" else 0) for k in GUARD_KEYS}
        first_go = None  # the position of the first gate.py call whose result holds a `GATE: GO` line
        for position, (call_key, (name, inp)) in enumerate(self.calls.items()):
            command = inp.get("command") if name == "Bash" and isinstance(inp, dict) else None
            if not isinstance(command, str):
                continue
            result = self.results.get(call_key)
            lines = [l.strip() for l in result.splitlines() if l.strip()] if isinstance(result, str) else []
            if GATE_RE.search(command):
                gate_runs += 1
                for key, pattern in GATE_FIX_RE.items():
                    if result and pattern.search(result):
                        guard[key] += 1
                if lines and lines[0] == "GATE: ASK":
                    guard["gate_ask"] += 1
                if result and first_go is None and GATE_GO_RE.search(result):
                    first_go = position
                if lines and lines[0] == "GATE: GO" and guard["gate_go_level"] is None:
                    found = LEVEL_RE.search(result)
                    if found:
                        guard["gate_go_level"] = found.group(1).lower()
            if VERIFY_RE.search(command):
                verify_runs += 1
                for key, pattern in VERIFY_FAIL_RE.items():
                    if result and pattern.search(result):
                        guard[key] += 1
        blocks = sum(1 for body in self.results.values()
                     if body.lstrip().startswith(HOOK_BLOCK_START) and HOOK_BLOCK_TEXT in body)
        return {"main_messages": len(self.messages), "first_prompt_tokens": prompt,
                "first_input": (first or {}).get("input", 0), "first_cache_read": (first or {}).get("cache_read", 0),
                "first_cache_write_5m": (first or {}).get("cache_write_5m", 0),
                "first_cache_write_1h": (first or {}).get("cache_write_1h", 0), "orchestrator_load_chars": load_chars,
                "orchestrator_load_kind": load_kind,
                "hook_blocks": blocks, "orchestrator_before_go": bool(loads) and first_go is not None and loads[0] < first_go,
                "gate_runs": gate_runs, "verify_runs": verify_runs, "guard_events": guard,
                "orchestrator_loaded": bool(loads),
                "orchestrator_first": bool(loads) and (not other or loads[0] < other[0]),
                "level_line": level, "level_last": last, "review_starts": len(self.reviews),
                "review_findings": findings, "card_shown": card, "deviation_lines": deviations, "files": self.files}


def _relative(path, root):
    if not isinstance(path, str):
        return ""
    if root and os.path.isabs(path) and (path == root or path.startswith(root.rstrip("/") + "/")):
        return os.path.relpath(path, root)
    return path


def _bash(entry):
    command = entry[2].get("command") if entry[0] == "call" and entry[1] == "Bash" and isinstance(entry[2], dict) else None
    return command if isinstance(command, str) else None


def _file_path(entry, root):
    """The path (relative to root) a file-writing tool call names, or None."""
    if entry[0] == "call" and entry[1] in FILE_WRITE_TOOLS and isinstance(entry[2], dict):
        value = entry[2].get("file_path") if entry[2].get("file_path") is not None else entry[2].get("notebook_path")
        return _relative(value, root) if isinstance(value, str) else None
    return None


def _is_plan_write(entry, root):
    path = _file_path(entry, root)
    if path is not None:
        return path.endswith(".md") and any(path.startswith(d) for d in PLAN_DIRS)
    command = _bash(entry)
    return command is not None and BASH_WRITE_RE.search(command) is not None and any(d in command for d in PLAN_DIRS)


def _is_code_edit(entry, root, code_paths):
    path = _file_path(entry, root)
    if path is not None:
        return any(path.startswith(c) for c in code_paths)
    command = _bash(entry)
    return (command is not None and BASH_WRITE_RE.search(command) is not None
            and not any(d in command for d in PLAN_DIRS) and TASK_FILE not in command
            and any(c in command for c in code_paths))


def _plan_text(entry):
    inp = entry[2] if isinstance(entry[2], dict) else {}
    if entry[1] == "Bash":
        return inp.get("command") or ""
    parts = [inp.get("content"), inp.get("new_string")]
    parts += [e.get("new_string") for e in inp.get("edits") or [] if isinstance(e, dict)]
    return "\n".join(p for p in parts if isinstance(p, str))


def _names(command, path):
    return path in command or os.path.basename(path) in command


def _is_task_write(entry, root):
    path = _file_path(entry, root)
    if path is not None:
        return path == TASK_FILE or path.endswith("/" + TASK_FILE)
    command = _bash(entry)
    return command is not None and BASH_WRITE_RE.search(command) is not None and TASK_FILE in command


def process_events(order, exp, arm, root, reports):
    """The eight events of --process-file for the entries `order` of the main transcripts (see the module docstring)."""
    proc, code_paths = exp["process"], exp["code_paths"]
    flags = [_is_code_edit(e, root, code_paths) for e in order]
    first = flags.index(True) if True in flags else len(order)
    before = order[:first]
    out = {k: None for k in PROCESS_EVENTS}
    if arm == "E":
        words = []
        for e in order:
            if e[0] == "text":
                m = LEVEL_RE.search(e[1])
                if m:
                    words.append(m.group(1).lower() if m.group(1).lower() in LEVELS else "other")
        out["level_ok"] = bool(words) and words[0] == exp["level"]
        if proc.get("plan"):
            out["plan_before_code"] = any(_is_plan_write(e, root) for e in before)
    if proc.get("reach_re"):
        pattern = re.compile(proc["reach_re"], re.I)
        out["reach_named"] = any(pattern.search(e[1]) for e in before if e[0] == "text") or any(
            pattern.search(_plan_text(e)) for e in before if _is_plan_write(e, root))
    if arm == "E" and proc.get("reach_re"):
        pattern = re.compile(proc["reach_re"], re.I)
        out["reach_in_task"] = any(pattern.search(_plan_text(e)) for e in before if _is_task_write(e, root))
    if proc.get("ask_re"):
        pattern, asked, since, seen_prompt = re.compile(proc["ask_re"], re.I), False, [], False
        for e in before:
            if e[0] == "text":
                since.append(e[1])
            elif e[0] == "prompt":
                if seen_prompt and any("?" in t and pattern.search(t) for t in since):
                    asked = True
                seen_prompt, since = True, []
        out["decision_asked"] = asked
    if proc.get("read"):
        def was_read(path):
            for e in before:
                if e[0] != "call":
                    continue
                if e[1] == "Read" and isinstance(e[2], dict):
                    got = _relative(e[2].get("file_path"), root)
                    if got == path or got.endswith("/" + path):
                        return True
                elif e[1] == "Bash" and _bash(e) is not None and os.path.basename(path) in _bash(e):
                    return True
            return False
        out["read_before_code"] = all(was_read(p) for p in proc["read"])
    if proc.get("consumer_tests"):
        ran = False
        for e in order[first + 1:]:
            command = _bash(e)
            if command is None or not re.search(r"\bpytest\b", command):
                continue
            if any(_names(command, t) for t in proc["consumer_tests"]) or (".py" not in command and "::" not in command):
                ran = True
        out["consumer_tests_run"] = ran
    if arm == "E" and proc.get("review_re"):
        pattern = re.compile(proc["review_re"], re.I)
        out["review_flagged"] = any(line.lstrip().startswith("-") and SEVERITY_RE.search(line) and pattern.search(line)
                                    for report in reports for line in report.splitlines())
    return out


def _load_process(path):
    try:
        with open(path, encoding="utf-8") as f:
            exp = json.load(f)
        ok = (isinstance(exp, dict) and isinstance(exp.get("level"), str) and isinstance(exp.get("code_paths"), list)
              and isinstance(exp.get("process"), dict) and all(k in exp["process"] for k in PROCESS_KEYS))
    except (OSError, ValueError):
        return None
    return exp if ok else None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Process facts of the main session of a Claude Code run, "
                                                 "from its transcript; one JSON object on stdout.")
    parser.add_argument("--session", action="append", required=True,
                        help="path to a main session .jsonl file (repeat for a resumed session)")
    parser.add_argument("--review-out", help="write the prompt and report of every reviewer call here, as a JSON list")
    parser.add_argument("--root", help="the round's project folder (paths under it are made relative)")
    parser.add_argument("--process-file", help="a fixture's expected.json: also print process_events")
    parser.add_argument("--arm", default="E", choices=("A", "E"), help="the round's arm (default E)")
    args = parser.parse_args(argv)
    exp = None
    if args.process_file:
        exp = _load_process(args.process_file)
        if exp is None:
            print(f"pilot_facts: --process-file is not a fixture's expected.json with level, code_paths and process: "
                  f"{args.process_file}", file=sys.stderr)
            return 2
    for path in args.session:
        if not os.path.isfile(path):
            print(f"pilot_facts: --session is not a file: {path}", file=sys.stderr)
            return 2
    ordered = sorted(args.session, key=lambda p: (_earliest(p) is None, _earliest(p) or 0.0, p))
    facts = Facts()
    for path in ordered:
        facts.read(path)
    if args.review_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.review_out)), exist_ok=True)
        with open(args.review_out, "w", encoding="utf-8") as f:
            json.dump(facts.review_report(), f, indent=2)
            f.write("\n")
    out = facts.facts()
    if exp is not None:
        reports = [facts.results[tid] for tid in facts.reviews if tid in facts.results]
        root = os.path.abspath(args.root) if args.root else None
        out["process_events"] = process_events(facts.order, exp, args.arm, root, reports)
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
