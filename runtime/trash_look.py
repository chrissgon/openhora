#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The second look before the card of a file (conversation-4, limit L63): one closed question to the model, does the person ask in this line to delete this file now.

The first paid run of the reading found a line that says not to delete a file and opened its card. No list of words is added: when the conversation's model names `file-trash` with a file,
code asks it a second question with a small prompt of its own (runtime/trash_look_prompt.txt), and only a clear "now" goes on to the search and the card (runtime/ops_interpret.py).

  messages(line, file)          (system, user) of the question: the fixed prompt, and the line and the name as a JSON object
  read(text)                    "now", "no" or "unsure"; anything that is not exactly `{"v":1,"delete":...}` is "unsure"
  look(ctx, sender, entry, line, file)
                                "now", "no", "unsure", or a state of `turn_gate` when no answer came: the state that refused the call, or DOWN when it failed. The call has an admission of
                                its own, so it counts in the sender's rate and the project's day. `entry` is the enabling entry that pins this prompt (`interpreter_enable.trash_look_active`);
                                with None there is no call and the answer is "unsure"

It only reads: nothing here searches, opens a card or acts. Nothing is logged, printed or stored. Standard library only. Runs on Python 3.9: python3 runtime/trash_look.py --help
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import turn_gate  # noqa: E402

PROMPT_FILE = os.path.join(HERE, "trash_look_prompt.txt")
NOW, NO, UNSURE = "now", "no", "unsure"
PARAMS = {"temperature": 0, "max_tokens": 60, "reasoning": "off"}
DEADLINE_MS = 6000
OUTPUT_MAX = 200             # characters of an answer that are read: the form has about thirty


def prompt_template() -> str:
    with open(PROMPT_FILE, encoding="utf-8") as handle:
        return handle.read()


def prompt_sha256() -> str:
    """The sha256 of the prompt's bytes: the version that interpreter_enable.json pins."""
    with open(PROMPT_FILE, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def messages(line: str, file: str) -> tuple:
    return prompt_template(), json.dumps({"line": line, "file": file}, ensure_ascii=False)


def _pairs(pairs) -> dict:
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("repeated key")
    return out


def read(text) -> str:
    if not isinstance(text, str) or len(text) > OUTPUT_MAX:
        return UNSURE
    try:
        got = json.loads(text, object_pairs_hook=_pairs)
    except (ValueError, RecursionError):
        return UNSURE
    if not isinstance(got, dict) or set(got) != {"v", "delete"} or type(got["v"]) is not int or got["v"] != 1 or got["delete"] not in (NOW, NO, UNSURE):
        return UNSURE
    return got["delete"]


def look(ctx: dict, sender, entry, line: str, file: str) -> str:
    if entry is None:
        return UNSURE
    admission = turn_gate.admit(ctx, sender)
    if isinstance(admission, turn_gate.Refusal):
        return admission.state
    called, got = False, {"ok": False}
    try:
        system, user = messages(line, file)
        called = True
        got = turn_gate.call(admission, entry, system, user, deadline_ms=DEADLINE_MS, params=PARAMS)
    except Exception:      # noqa: BLE001 - nothing of the fault is kept: it can hold the person's words
        got = {"ok": False}
    if called and got.get("code") != "E_GATE":
        turn_gate.record(bool(got.get("ok")))
    return read(got.get("text")) if got.get("ok") else turn_gate.DOWN


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
