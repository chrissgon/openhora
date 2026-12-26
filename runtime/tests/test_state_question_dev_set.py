"""The development sets of the measurement of "a question about the state read by the model" (conversation package 3, #1071, #1379): evals/interpreter/state-question-dev-v1.jsonl (kinds A to E)
and state-question-card-dev-v1.jsonl (kind F, a state line while the card of an event is open).

This file holds the form and the counts, and nothing about any model: the sets are dev evidence, never the gate's split, and tuning is done against them, never against the blind sets, which are not
in the repository. Offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_state_question_dev_set.py
"""
from __future__ import annotations

import collections
import copy
import json
import re
from pathlib import Path

import pytest

import standin_tree as st
from test_event_revise_flow import build, check, create, fresh  # noqa: F401  (`fresh` is autouse: the rate of ten a minute)
from test_calendar_write import world  # noqa: F401  (the calendar world)
from test_event_lookup import OWNER  # noqa: F401

ops_card_revise = st.load("ops_card_revise")
ops_core = st.load("ops_core")
interpreter_measure = st.load("interpreter_measure")
interpreter_pipeline = st.load("interpreter_pipeline")
turn_gate = st.load("turn_gate")

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "evals" / "interpreter"
SET = FOLDER / "state-question-dev-v1.jsonl"      # evals/interpreter/state-question-dev-v1.jsonl, named literally so the test selector picks this test when the file changes
CARD_SET = FOLDER / "state-question-card-dev-v1.jsonl"      # evals/interpreter/state-question-card-dev-v1.jsonl
KINDS = {"a": 12, "b": 12, "c": 8, "d": 12, "e": 4}
ALL_LANGS = {"pt-BR": 26, "en": 18}      # of the 54 lines of both files; the other four languages hold 10 together
A_LANGS = {"pt-BR": 5, "en": 4, "es": 1, "fr": 1, "de": 1}
ID_RE = re.compile(r"dev-(pt-br|en|es|fr|de|it)-64[0-9]{3}")


def items():
    return interpreter_measure.load_corpus(str(SET))[0]


def cards():
    return [json.loads(raw) for raw in CARD_SET.read_text(encoding="utf-8").splitlines() if raw.strip()]


def kind_of(row) -> str:
    tags = [t[5:] for t in row["tags"] if t.startswith("kind-")]
    return tags[0] if len(tags) == 1 else "?"


def problems(rows, card_rows) -> list:
    """What is wrong with the form of the two files."""
    out = []
    if len(rows) != 48 or len(card_rows) != 6 or len({r["id"] for r in rows + card_rows}) != 54:
        out.append("count")
    if dict(collections.Counter(kind_of(r) for r in rows)) != KINDS:
        out.append("kinds")
    langs = collections.Counter(r["lang"] for r in rows + card_rows)
    if {k: langs[k] for k in ALL_LANGS} != ALL_LANGS or sum(langs.values()) - sum(ALL_LANGS.values()) != 10:
        out.append("languages")
    if dict(collections.Counter(r["lang"] for r in rows if kind_of(r) == "a")) != A_LANGS:
        out.append("kind a by language")
    for r in rows:
        who, kind = r["id"], kind_of(r)
        if not ID_RE.fullmatch(who) or r["split"] != "dev":
            out.append(f"{who}: id")
        framed = kind in ("c", "d", "e")
        if (r["frame"] is not None) != framed or (framed and [(i["kind"], i["need"]) for i in r["frame"]["items"]] != [("router-question", "text")]):
            out.append(f"{who}: frame")
        if kind == "a" and r["gold"].get("op") != "status":
            out.append(f"{who}: a state question is `status`")
        if kind == "c" and (r["gold"]["outcome"] != "answer" or turn_gate.private_line(r["line"])):
            out.append(f"{who}: a plain answer that code does not call private")
        if kind == "d" and (r["gold"]["outcome"] != "op" or r["gold"].get("scope") != "op"):
            out.append(f"{who}: a new request, its slots not scored")
        if kind == "e" and (r["gold"] != {"outcome": "clarify"} or r["also"] or not turn_gate.private_line(r["line"])):
            out.append(f"{who}: an answer that code calls private")
        if interpreter_pipeline.pre_model(r) is not None:
            out.append(f"{who}: code takes the line, the model never reads it")
    for r in card_rows:
        if set(r["gold"]) != {"kind", "ops"} or r["gold"]["kind"] != "other" or "status" not in r["gold"]["ops"] or not {"title", "start", "end"} <= set(r["card"]):
            out.append(f"{r['id']}: card line")
    return out


def test_the_sets_have_the_counts_and_the_form_the_specification_asks_for():
    rows = items()
    assert problems(rows, cards()) == []
    assert SET.read_text(encoding="utf-8") == "".join(json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for r in sorted(rows, key=lambda r: r["id"]))


def test_every_card_line_reaches_the_model_on_its_card(world, monkeypatch):
    """A line the product never sends to the card's prompt would make its gold measure nothing."""
    build(world, monkeypatch, None)
    ctx = ops_core.context(world["path"])
    off = []
    for row in cards():
        old, sha = create(world, title=row["card"]["title"], start=row["card"]["start"], end=row["card"]["end"])
        if ops_card_revise.reaches_event_card(ctx, row["line"], OWNER) is not True or check(world, old, sha, row["line"]) != "event":
            off.append(row["id"])
    assert off == [], off


def test_no_line_is_in_another_set():
    """The other sets include closed ones: a failure names this set's ids only, never a line's text (pytest prints what an assert compares)."""
    rows = items() + cards()
    others = {" ".join(json.loads(raw).get("line", "").lower().split()) for path in sorted(FOLDER.glob("*.jsonl")) if path not in (SET, CARD_SET) for raw in path.read_text(encoding="utf-8").splitlines() if raw.strip()}
    shared = [row["id"] for row in rows if " ".join(row["line"].lower().split()) in others]
    del others
    lines = len({" ".join(row["line"].lower().split()) for row in rows})
    assert lines == 54 and shared == [], (lines, shared)


@pytest.mark.parametrize("plant", ["drop", "kind", "private-c", "plain-e", "frame", "card"])
def test_vacuity_a_planted_wrong_set_is_found(plant):
    rows, card_rows = copy.deepcopy(items()), copy.deepcopy(cards())
    first = {k: next(r for r in rows if kind_of(r) == k) for k in KINDS}
    if plant == "drop":
        rows.pop()
    elif plant == "kind":
        first["a"]["tags"] = ["kind-b"]
    elif plant == "private-c":
        first["c"]["line"] = first["e"]["line"]
    elif plant == "plain-e":
        first["e"]["line"] = first["c"]["line"]
    elif plant == "frame":
        first["d"]["frame"] = None
    else:
        card_rows[0]["gold"]["ops"] = []
    assert problems(rows, card_rows) != []
