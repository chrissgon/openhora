#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Process facts of the main session of a Claude Code run, read from its transcript (the EFF measurement, EFFMIN-6).

  python3 adapters/claude-code/pilot_facts.py --session <main .jsonl> [--session <main .jsonl>]...

Reads only the files given, never their `subagents/` folders, and skips every line with `"isSidechain": true`. The files
are ordered by the earliest `timestamp` in each, then by path (a resumed call may write a second file). Prints ONE JSON
object (sorted keys) on stdout:

  main_messages         the number of model calls of the main session (one per message id)
  first_prompt_tokens   input + cache read + cache writes (5 minutes and 1 hour) of the first model call
  orchestrator_loaded   true when the core-orchestrator skill was loaded (the Skill tool, or a Read of its SKILL.md)
  orchestrator_first    true when that load came before any tool call other than a load, Read, Grep or Glob
  level_line            small, standard, large or other (the word after `Level:`), null when no line has it
  card_shown            true when one text block holds a `Flow:` line and a `Level:` line
  deviation_lines       the number of `Deviation:` lines in the text blocks, each block counted once
  files                 the number of files read

Exit 0, or 2 when a --session is not a file. Standard library only. Runs on Python 3.9. The tool names and the form of a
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

    def read(self, path: str) -> None:
        self.files += 1
        with open(path, encoding="utf-8", errors="replace") as f:
            for number, line in enumerate(f, 1):
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict) and event.get("isSidechain") is not True and event.get("type") == "assistant":
                    self._assistant(event, f"{path}:{number}")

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
                self.calls.setdefault(block.get("id") or f"{where}:{index}", (block.get("name"), block.get("input")))
            elif block.get("type") == "text" and isinstance(block.get("text"), str):
                self.texts.setdefault((key, block["text"]), None)

    def facts(self) -> dict:
        first = next(iter(self.messages.values()), None)
        prompt = sum(first.get(k, 0) for k in ("input", "cache_read", "cache_write_5m", "cache_write_1h")) if first else 0
        loads = [i for i, (name, inp) in enumerate(self.calls.values()) if _is_load(name, inp)]
        other = [i for i, (name, inp) in enumerate(self.calls.values())
                 if not _is_load(name, inp) and name not in READ_ONLY_TOOLS]
        level, card, deviations = None, False, 0
        for _, text in self.texts:
            match = LEVEL_RE.search(text)
            if match and level is None:
                word = match.group(1).lower()
                level = word if word in LEVELS else "other"
            if match and CARD_RE.search(text):
                card = True
            deviations += len(DEVIATION_RE.findall(text))
        return {"main_messages": len(self.messages), "first_prompt_tokens": prompt,
                "orchestrator_loaded": bool(loads),
                "orchestrator_first": bool(loads) and (not other or loads[0] < other[0]),
                "level_line": level, "card_shown": card, "deviation_lines": deviations, "files": self.files}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Process facts of the main session of a Claude Code run, "
                                                 "from its transcript; one JSON object on stdout.")
    parser.add_argument("--session", action="append", required=True,
                        help="path to a main session .jsonl file (repeat for a resumed session)")
    args = parser.parse_args(argv)
    for path in args.session:
        if not os.path.isfile(path):
            print(f"pilot_facts: --session is not a file: {path}", file=sys.stderr)
            return 2
    ordered = sorted(args.session, key=lambda p: (_earliest(p) is None, _earliest(p) or 0.0, p))
    facts = Facts()
    for path in ordered:
        facts.read(path)
    print(json.dumps(facts.facts(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
