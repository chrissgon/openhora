#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The second look at a change of a waiting e-mail card (issue 1381, limit L63): one closed question to the model, is the line about this e-mail.

The revise prompt says that the line is an instruction about the e-mail, so a line about something else can be written into it. When the revise call answers with a changed text, code
asks this second question with a small prompt of its own (runtime/mail_look_prompt.txt), before the old card is touched. Only a clear "other" keeps the card as it was and lets the line
go on; "email", "unsure", a refused, failed or malformed call shows the changed card. So the look can never add a wrong change; it can only drop a right one.

  messages(line, subject, body)     (system, user): the prompt, and the line with the subject and the body of the card that waits, as JSON; never a recipient
  read(text)                        one of ANSWERS; anything that is not exactly `{"v":1,"look":...}` with such a word is "unsure"
  look(ctx, sender, entry, line, subject, body)
                                    one of ANSWERS. The call has an admission of its own, so it counts in the sender's rate and the project's day. `entry` is the enabling entry that
                                    pins the prompt (`interpreter_enable.mail_look_active`); with None there is no call and the answer is "unsure"

It only reads: nothing here ends, opens or sends a card. Of an answer only the closed word is written to the service log. Standard library only. Runs on Python 3.9: python3 runtime/mail_look.py --help
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import turn_gate  # noqa: E402

PROMPT_FILE = os.path.join(HERE, "mail_look_prompt.txt")
EMAIL, OTHER, UNSURE = "email", "other", "unsure"
ANSWERS = (EMAIL, OTHER, UNSURE)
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


def messages(line: str, subject: str, body: str) -> tuple:
    return prompt_template(), json.dumps({"line": line, "subject": subject, "body": body}, ensure_ascii=False)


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
    if not isinstance(got, dict) or set(got) != {"v", "look"} or type(got["v"]) is not int or got["v"] != 1 or got["look"] not in ANSWERS:
        return UNSURE
    return got["look"]


def look(ctx: dict, sender, entry, line: str, subject: str, body: str) -> str:
    if entry is None:
        return UNSURE
    admission = turn_gate.admit(ctx, sender)
    if isinstance(admission, turn_gate.Refusal):
        return UNSURE
    called, got = False, {"ok": False}
    try:
        system, user = messages(line, subject, body)
        called = True
        got = turn_gate.call(admission, entry, system, user, deadline_ms=DEADLINE_MS, params=PARAMS)
    except Exception:      # noqa: BLE001 - nothing of the fault is kept: it can hold the person's words
        got = {"ok": False}
    if called and got.get("code") != "E_GATE":
        turn_gate.record(bool(got.get("ok")))
    answer = read(got.get("text")) if got.get("ok") else UNSURE
    print(f"interpreter: second look (mail: {answer})", file=sys.stderr, flush=True)
    return answer


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
