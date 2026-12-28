#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The second look before the card of an act (conversation-4, limit L63): one closed question to the model, does the person ask in this line for this act now.

The first paid run of the reading found a line that says not to delete a file and opened its card, and a line that asks to delete a task and got the card that marks it done. No list of
words is added: when the conversation's model names one of these acts, code asks it a second question with a small prompt of its own (runtime/act_look_prompt.txt), and only a clear "now"
goes on to the search and the card. The acts: `delete-file` (runtime/ops_interpret.py), `finish-task` (runtime/ops_todo.py) and `replace-file` (runtime/ops_interpret.py, #1506): the new text of
a file, where the question is also whether the text is the WHOLE file or a `part` of it.

  messages(act, line, thing)    (system, user) of the question: the common part of the prompt and the part of this act, never the other one; the line and what the first reader took from it (`thing`: a text, or for `replace-file` an object with `file` and `content`), as JSON
  read(act, text)               one of ANSWERS[act]; anything that is not exactly `{"v":1,"look":...}` with such a word is "unsure"
  look(ctx, sender, entry, act, line, thing)
                                an answer of the act, or a state of `turn_gate` when no answer came: the state that refused the call, or DOWN when it failed. The call has an admission of
                                its own, so it counts in the sender's rate and the project's day. `entry` is the enabling entry that pins the prompt (`interpreter_enable.act_look_active`);
                                with None there is no call and the answer is "unsure"
  held(ctx, sender, entry, act, line, thing, extras)
                                None when the answer is "now"; PART when it is "part" (the caller sends the line on to the planning agent); else the sentence the person gets; in both of the last the
                                caller searches nothing

It only reads: nothing here searches, opens a card or acts. Of an answer only the closed word is written to the service log. Standard library only. Runs on Python 3.9: python3 runtime/act_look.py --help
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phrases  # noqa: E402
import turn_gate  # noqa: E402

PROMPT_FILE = os.path.join(HERE, "act_look_prompt.txt")
NOW, DELETE, NO, UNSURE = "now", "delete", "no", "unsure"
PART = "part"
DELETE_FILE, FINISH_TASK, REPLACE_FILE = "delete-file", "finish-task", "replace-file"
ANSWERS = {DELETE_FILE: (NOW, NO, UNSURE), FINISH_TASK: (NOW, DELETE, NO, UNSURE), REPLACE_FILE: (NOW, PART, NO, UNSURE)}
SENTENCE = {DELETE: "TODO_NO_DELETE", NO: "IX_ASK_AGAIN", UNSURE: "IX_ASK_AGAIN"}
PARAMS = {"temperature": 0, "max_tokens": 60, "reasoning": "off"}
DEADLINE_MS = 6000
OUTPUT_MAX = 200             # characters of an answer that are read: the form has about thirty


def prompt_template(act: str) -> str:
    """The common part and the part of `act` of the prompt file, split at its `=== <act> ===` lines."""
    with open(PROMPT_FILE, encoding="utf-8") as handle:
        pieces = re.split(r"^=== ([a-z-]+) ===\n", handle.read(), flags=re.MULTILINE)
    return pieces[0] + dict(zip(pieces[1::2], pieces[2::2]))[act]


def prompt_sha256() -> str:
    """The sha256 of the prompt's bytes: the version that interpreter_enable.json pins."""
    with open(PROMPT_FILE, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def messages(act: str, line: str, thing) -> tuple:
    return prompt_template(act), json.dumps({"line": line, "thing": thing}, ensure_ascii=False)


def _pairs(pairs) -> dict:
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("repeated key")
    return out


def read(act: str, text) -> str:
    if not isinstance(text, str) or len(text) > OUTPUT_MAX:
        return UNSURE
    try:
        got = json.loads(text, object_pairs_hook=_pairs)
    except (ValueError, RecursionError):
        return UNSURE
    if not isinstance(got, dict) or set(got) != {"v", "look"} or type(got["v"]) is not int or got["v"] != 1 or got["look"] not in ANSWERS[act]:
        return UNSURE
    return got["look"]


def look(ctx: dict, sender, entry, act: str, line: str, thing) -> str:
    if entry is None:
        return UNSURE
    admission = turn_gate.admit(ctx, sender)
    if isinstance(admission, turn_gate.Refusal):
        return admission.state
    called, got = False, {"ok": False}
    try:
        system, user = messages(act, line, thing)
        called = True
        got = turn_gate.call(admission, entry, system, user, deadline_ms=DEADLINE_MS, params=PARAMS)
    except Exception:      # noqa: BLE001 - nothing of the fault is kept: it can hold the person's words
        got = {"ok": False}
    if called and got.get("code") != "E_GATE":
        turn_gate.record(bool(got.get("ok")))
    return read(act, got.get("text")) if got.get("ok") else turn_gate.DOWN


def held(ctx: dict, sender, entry, act: str, line: str, thing, extras: dict):
    got = look(ctx, sender, entry, act, line, thing)
    if got == NOW:
        return None
    if got == PART:
        print(f"interpreter: second look ({act}: {got})", file=sys.stderr, flush=True)
        return PART
    if got in SENTENCE:
        if got != DELETE:
            extras["plan_lost"] = True      # LINE-ONCE-2 (L65): nobody knows what the line said of a waiting plan: it ends, and the reply says so
        print(f"interpreter: second look ({act}: {got})", file=sys.stderr, flush=True)
        return phrases.text(SENTENCE[got], ctx["cfg"])
    if got in turn_gate.CLOSED or got == turn_gate.NOT_TOLD:
        extras["plan_keep"] = True      # as `ops_interpret._no_decision`: a closed conversation drops no plan
    else:
        extras["plan_lost"] = True      # a limit or a model that is down: the line may have changed the plan and nobody read it
    if got in turn_gate.CLOSED:
        extras["closed"] = True
    return phrases.text(turn_gate.SENTENCES.get(got, "IX_DOWN"), ctx["cfg"])


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
