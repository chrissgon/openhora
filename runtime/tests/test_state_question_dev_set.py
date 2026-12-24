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


def test_no_line_is_in_another_set():
    mine = [" ".join(r["line"].lower().split()) for r in items()]
    others = {" ".join(json.loads(raw).get("line", "").lower().split()) for path in sorted(FOLDER.glob("*.jsonl")) if path not in (SET, CARD_SET) for raw in path.read_text(encoding="utf-8").splitlines() if raw.strip()}
    assert len(set(mine)) == 48 and not set(mine) & others, set(mine) & others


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
