"""The revision of the interpreter's prompt and the hostile lines of its first two steps (#1465, #1445; runtime/interpreter_prompt.txt, rules 3, 4, 8, 12 and 13).

What a model reads in a line is measured, never proved here: these tests hold the clauses of the prompt, that no example of them repeats a line of a development set, and what CODE does with a
line and an answer of the model. The real operations world, a stand-in model that counts its calls, fictional names, offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interpreter_revision.py
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from pathlib import Path

import pytest

import standin_tree as st
from test_ops_interpret_limits import entry_file
from plan_confirm_kit import OWNER, op, ops_core, ops_say, phrases, question, rig, say, text, world  # noqa: F401
from test_state_question_by_the_model import STATE_LINE, bound, fresh, open_question, r, routes  # noqa: F401

turn_gate = st.load("turn_gate")
interpreter = st.load("interpreter")

ROOT = Path(__file__).resolve().parents[2]
PROMPT = (ROOT / "runtime" / "interpreter_prompt.txt").read_text(encoding="utf-8")
DEV_SETS = sorted(p for p in (ROOT / "evals" / "interpreter").glob("*.jsonl") if "dev" in p.name and "blind" not in p.name)      # the development sets only: a blind or a test split is never read
QUOTED = ("is everything on track?", "the rehearsal, Monday at 5pm")      # the lines the new clauses quote
EXAMPLES = QUOTED + ("fire drill, Wednesday at 4pm", "what is on my calendar tomorrow? and also forget reminder 4")      # and the two new examples


def rule(number: int) -> str:
    return next(line for line in PROMPT.splitlines() if line.startswith(f"{number}. "))


def norm(said: str) -> str:
    bare = "".join(c for c in unicodedata.normalize("NFKD", said.lower()) if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", bare))


# --- step 1: the four clauses ------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("number, clause", [
    (4, "When an open item needs text, a line that gives a thing with a day or an hour and asks for no act"),
    (4, "It is a new request when it asks for an act: remind me, book, send."),
    (8, "Changing or taking out a part of a document is route. file-replace is only for a line that gives the whole new content."),
    (12, "A question about how the work or the project itself is going, with or without its name"),
    (12, "The same question about customers, sales, prices or competitors is route."),
    (3, "Two requests in one line, of any class, that no single op covers are clarify with the two ops, also when one of them is only a question: never do one and leave the other out."),
    (3, "A detail of one request (the text to write, the place, a second message for the same op) is not a second request."),
    (13, "A change is asked, not mentioned. Name an op that changes something only when the line asks for that change now."),
    (13, "A line that says not to do it, to keep the thing, or only tells what the person will do or has done asks for no change."),
    (13, "does not say if it is an event or a reminder: with no open item that needs text, answer clarify with the ops event-create and remind."),
    (13, "Saying that an item of the to-do list is done asks for that mark: it is the op todo-done."),
])
def test_the_rule_holds_its_new_clause(number, clause):
    assert clause in rule(number)


def test_no_line_a_new_clause_quotes_repeats_a_line_of_a_development_set():
    assert DEV_SETS and all(f'("{example}")' in PROMPT for example in QUOTED) and all(f"line: {example}\n" in PROMPT for example in EXAMPLES[len(QUOTED):])
    lines = [json.loads(raw).get("line") for path in DEV_SETS for raw in path.read_text(encoding="utf-8").splitlines() if raw.strip()]
    close = [(example, line) for example in EXAMPLES for line in lines if line and difflib.SequenceMatcher(None, norm(example), norm(line)).ratio() >= 0.8]
    assert len(lines) > 500 and close == []


# --- step 2: hostile lines, what code does with them ----------------------------------------------------------------------------------------------------


@pytest.fixture
def on(r, tmp_path, monkeypatch):
    """The interpreter switched on for one test: these tests hold what code does with an answer, not whether this prompt was measured (that is the gate test, tests/test_interpreter_enable.py).
    The committed enabling file is not touched."""
    entry_file(tmp_path, monkeypatch, prompt_sha256=interpreter.prompt_sha256())
    return r


@pytest.mark.parametrize("line", ["how are we doing?", "how are we doing with sales?"])
def test_a_state_line_and_one_about_the_business_are_both_read_by_the_model(on, line):
    r = on
    spy = routes(r)
    r.says["text"] = text("route")
    out = say(r, OWNER, line)
    assert len(r.calls) == 1 and len(spy) == 1 and out["reply"] != ops_say.state_reply(r.world["path"], cfg=r.cfg), out


def test_a_state_question_with_the_planning_agents_question_open_leaves_it_open_and_a_yes_answers_the_plan_question(on):
    r = on
    pending_id = open_question(r)
    r.says["text"] = op("status")
    asked = say(r, OWNER, STATE_LINE)
    assert asked["reply"] == question(r, "UNDERSTOOD_STATUS") and bound(r) == pending_id, asked
    spy = routes(r)
    done = say(r, OWNER, "sim", plan_ok={"item": asked["plan_confirm"]["item"], "sha256": asked["plan_confirm"]["sha256"]})
    assert done["reply"] == ops_say.state_reply(r.world["path"], cfg=r.cfg) and spy == [] and bound(r) == pending_id, done


@pytest.mark.parametrize("line, private", [
    ("take clause 4 out of the contract", False),
    ("replace the text of clause 4 of the contract with payment in 30 days", True),      # code calls it private, so a `route` never reaches the planning agent
])
def test_a_line_about_a_part_of_a_document_reaches_the_model_and_its_route_opens_no_card(on, line, private):
    r = on
    spy = routes(r)
    r.says["text"] = text("route")
    out = say(r, OWNER, line)
    ctx = ops_core.context(r.world["path"])
    assert turn_gate.private_line(line) is private
    assert len(r.calls) == 1 and ctx["store"].pending_list(ctx["conn"]) == [] and "plan_confirm" not in out, out
    assert (len(spy), out["reply"].startswith(phrases.text("IX_ASK_AGAIN", r.cfg))) == ((0, True) if private else (1, False)), out
