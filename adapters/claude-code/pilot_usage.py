#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Usage, cost and duration of one Claude Code session, read from its transcript (the delegation pilot, DLG-P P3).

Reads the session's .jsonl file and the transcripts of its subagents (the folder `<session-id>/subagents/*.jsonl` next
to it, and any `isSidechain` lines inside the main file) and prints ONE JSON object on stdout:

  usage            per model id, as the transcript names it: input, output, cache_read, cache_write_5m, cache_write_1h
  cost_usd         recomputed from the usage and the price file (runtime/prices.json, read as runtime/prices.py does); the harness's own total is never read
  cost_unknown     model ids with no price; their cost is not guessed (cost_usd is then partial)
  prices_sha256    sha256 of the price file's bytes
  cache_write_priced_as   "5m and 1h": 5-minute writes take cache_write_usd_per_mtok; 1-hour writes take cache_write_1h_usd_per_mtok when the entry has it, else the 5-minute price
  duration_s       first to last event timestamp, in seconds
  subagent_starts  number of Agent/Task tool calls per agent type
  briefs_refused   refused briefs of the DLG pilot, one per tool_use id: the delegation hook's refusal of an implementer start (a tool result
                   that starts with "PreToolUse:Agent hook error:" and holds the hook's phrase), or a check_brief.py answer
                   (a JSON object with "ok": false and a "problems" list); any other JSON with "ok": false does not count
  skipped_lines    lines that are not JSON objects
  files            number of transcript files read

One API message can be written on several lines (streaming): each message id (else request id) counts once, with the
largest value of each token field. A line with no usage, or the `<synthetic>` model, counts nothing.

Usage:
  python3 adapters/claude-code/pilot_usage.py --session <path to the session .jsonl> [--prices <file>]

Diagnostics go to stderr. Exit 0 on a read transcript, 2 on bad input. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import hashlib
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PER_MILLION = 1_000_000
KINDS = ("input", "output", "cache_read", "cache_write", "cache_write_1h")  # cache_write is the 5-minute kind
FIELDS = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")
AGENT_TOOLS = ("Agent", "Task")


def _int(value) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _tokens(usage: dict) -> dict:
    split = usage.get("cache_creation") if isinstance(usage.get("cache_creation"), dict) else {}
    w5, w1 = _int(split.get("ephemeral_5m_input_tokens")), _int(split.get("ephemeral_1h_input_tokens"))
    if not (w5 or w1):  # no split: all cache creation counts as 5 minutes
        w5 = _int(usage.get("cache_creation_input_tokens"))
    return {"input": _int(usage.get("input_tokens")), "output": _int(usage.get("output_tokens")),
            "cache_read": _int(usage.get("cache_read_input_tokens")), "cache_write_5m": w5, "cache_write_1h": w1}


def _price_number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else None


def load_prices(data: bytes) -> dict:
    """{model id: entry} of the price file (runtime/prices.json). The layer map does not let an adapter import the runtime,
    so this reads the file as runtime/prices.py does: an invalid file gives {}, a price that is not a number of 0 or more is
    unknown (dropped)."""
    try:
        models = json.loads(data.decode("utf-8")).get("models")
    except (ValueError, AttributeError):
        return {}
    if not isinstance(models, dict):
        return {}
    return {str(k): v for k, v in models.items() if isinstance(v, dict)}


def price_of(models: dict, name: str):
    """The entry whose id or alias is `name`, else None."""
    if name in models:
        return models[name]
    for entry in models.values():
        if name in (entry.get("aliases") or ()):
            return entry
    return None


def expected_cost(usage: dict, entry):
    """Dollars of this usage at this entry's prices; None when a kind with tokens has no price (nothing is guessed)."""
    if not isinstance(entry, dict):
        return None
    total = 0.0
    for kind in KINDS:
        tokens = usage.get(kind) or 0
        if not tokens:
            continue
        per = _price_number(entry.get(f"{kind}_usd_per_mtok"))
        if per is None and kind == "cache_write_1h":  # an entry with no 1-hour price: 1-hour writes at the 5-minute price
            per = _price_number(entry.get("cache_write_usd_per_mtok"))
        if per is None:
            return None
        total += tokens * per / PER_MILLION
    return total


def _time(value):
    try:
        return datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


HOOK_PREFIX = "PreToolUse:Agent hook error:"
# The stable phrase of the refusal text of the DLG pilot's delegation hook (not on main); copied, not imported.
HOOK_PHRASE = "starts only from a brief that passes"


def _is_refusal(text: str) -> bool:
    if text.lstrip().startswith(HOOK_PREFIX) and HOOK_PHRASE in text:
        return True
    return any(o.get("ok") is False and isinstance(o.get("problems"), list) for o in _json_objects(text))


def _json_objects(text: str):
    """The JSON objects a tool result's text is: the whole text, else each line."""
    for chunk in [text] + text.splitlines():
        chunk = chunk.strip()
        if chunk.startswith("{"):
            try:
                obj = json.loads(chunk)
            except ValueError:
                continue
            if isinstance(obj, dict):
                yield obj


def _result_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


class Reader:
    def __init__(self):
        self.messages = {}   # key -> {"model": str, field: max}
        self.starts = {}     # tool_use id -> agent type
        self.refused = set()  # tool_use ids of refused-brief results
        self.skipped = 0
        self.times = []
        self.files = 0
        self._anon = 0

    def read(self, path: str) -> None:
        self.files += 1
        with open(path, encoding="utf-8", errors="replace") as f:
            for number, line in enumerate(f):
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    event = None
                if not isinstance(event, dict):
                    self.skipped += 1
                    continue
                self._event(event, f"{path}:{number}")

    def _event(self, event: dict, where: str) -> None:
        stamp = _time(event.get("timestamp"))
        if stamp is not None:
            self.times.append(stamp)
        message = event.get("message")
        if not isinstance(message, dict):
            return
        content = message.get("content")
        blocks = content if isinstance(content, list) else []
        if event.get("type") == "assistant":
            self._usage(event, message, where)
            for block in blocks:
                if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") in AGENT_TOOLS:
                    inp = block.get("input") if isinstance(block.get("input"), dict) else {}
                    kind = inp.get("subagent_type")
                    self.starts[block.get("id") or f"{where}:{id(block)}"] = kind if isinstance(kind, str) and kind else "general-purpose"
        elif event.get("type") == "user":
            for block in blocks:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    text = _result_text(block.get("content"))
                    if _is_refusal(text):
                        self.refused.add(block.get("tool_use_id") or f"{where}:{id(block)}")

    def _usage(self, event: dict, message: dict, where: str) -> None:
        usage, model = message.get("usage"), message.get("model")
        if not isinstance(usage, dict) or not isinstance(model, str) or not model or model == "<synthetic>":
            return
        key = message.get("id") or event.get("requestId") or where
        entry = self.messages.setdefault(key, {"model": model, **{k: 0 for k in FIELDS}})
        for name, value in _tokens(usage).items():
            entry[name] = max(entry[name], value)

    def totals(self) -> dict:
        out = {}
        for entry in self.messages.values():
            row = out.setdefault(entry["model"], {k: 0 for k in FIELDS})
            for k in FIELDS:
                row[k] += entry[k]
        return out


def transcripts(session: str) -> list:
    base = os.path.splitext(session)[0]
    return [session] + sorted(glob.glob(os.path.join(base, "subagents", "*.jsonl")))


def report(session: str, prices_path: str) -> dict:
    reader = Reader()
    for path in transcripts(session):
        reader.read(path)
    with open(prices_path, "rb") as f:
        raw = f.read()
    digest = hashlib.sha256(raw).hexdigest()
    table = load_prices(raw)
    usage, cost, unknown = reader.totals(), 0.0, []
    for model, row in usage.items():
        entry = price_of(table, model)
        priced = {"input": row["input"], "output": row["output"], "cache_read": row["cache_read"],
                  "cache_write": row["cache_write_5m"], "cache_write_1h": row["cache_write_1h"]}
        value = expected_cost(priced, entry)
        if value is None:
            unknown.append(model)
        else:
            cost += value
    starts = {}
    for kind in reader.starts.values():
        starts[kind] = starts.get(kind, 0) + 1
    duration = round(max(reader.times) - min(reader.times), 3) if reader.times else None
    return {"usage": usage, "cost_usd": round(cost, 6), "cost_unknown": sorted(unknown), "prices_sha256": digest,
            "cache_write_priced_as": "5m and 1h", "duration_s": duration,
            "subagent_starts": dict(sorted(starts.items())), "briefs_refused": len(reader.refused),
            "skipped_lines": reader.skipped, "files": reader.files}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Usage, cost and duration of one Claude Code session transcript, "
                                                 "subagents included; one JSON object on stdout.")
    parser.add_argument("--session", required=True, help="path to the session .jsonl file")
    parser.add_argument("--prices", default=os.path.join(REPO, "runtime", "prices.json"), help="the price file")
    args = parser.parse_args(argv)
    for label, path in (("--session", args.session), ("--prices", args.prices)):
        if not os.path.isfile(path):
            print(f"pilot_usage: {label} is not a file: {path}", file=sys.stderr)
            return 2
    result = report(args.session, args.prices)
    if result["skipped_lines"]:
        print(f"pilot_usage: {result['skipped_lines']} line(s) skipped (not JSON objects)", file=sys.stderr)
    if result["cost_unknown"]:
        print(f"pilot_usage: no price for {', '.join(result['cost_unknown'])}; cost is partial", file=sys.stderr)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
