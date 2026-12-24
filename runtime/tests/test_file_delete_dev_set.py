"""The development set of the measurement of "delete this file" read by the model (conversation package 4, #1071, #1380): evals/interpreter/file-delete-dev-v1.jsonl.

54 fictional lines in the form of evals/interpreter/dev.jsonl, each with a tag of its kind: `a` one file by its name (16), `b` a file with no name (4), `c` something else is removed (10), `d` more
than one file, or not to the trash (4), `e` a part of a post or of a document (8), `f` a delete and another request (4), `g` no card (4), `h` the planning agent's question open (4: two delete lines,
two answers that speak of deleting). This file holds the form and the counts, and nothing about any model: the set is dev evidence, never the gate's split, and tuning is done against it, never
against the blind set, which is not in the repository. Offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_file_delete_dev_set.py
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
SET = FOLDER / "file-delete-dev-v1.jsonl"      # evals/interpreter/file-delete-dev-v1.jsonl, named literally so the test selector picks this test when the file changes
KINDS = {"a": 16, "b": 4, "c": 10, "d": 4, "e": 8, "f": 4, "g": 4, "h": 4}
LANGS = {"pt-BR": 26, "en": 18, "es": 3, "fr": 3, "de": 2, "it": 2}
A_LANGS = {"pt-BR": 8, "en": 5, "es": 1, "fr": 1, "it": 1}
ID_RE = re.compile(r"dev-(pt-br|en|es|fr|de|it)-65[0-9]{3}")
LISTS_OLD_MISREADS = ("remove the image from the post", "remove the document heading")      # two lines the deleted word list took for a file


def items():
    return interpreter_measure.load_corpus(str(SET))[0]


def kind_of(row) -> str:
    tags = [t[5:] for t in row["tags"] if t.startswith("kind-")]
    return tags[0] if len(tags) == 1 else "?"


def golds(row) -> list:
    return [row["gold"]] + row["also"]


def problems(rows) -> list:
    """What is wrong with the set's form."""
    out = []
    if len(rows) != 54 or len({r["id"] for r in rows}) != 54:
        out.append("count")
    if dict(collections.Counter(kind_of(r) for r in rows)) != KINDS:
        out.append("kinds")
    if dict(collections.Counter(r["lang"] for r in rows)) != LANGS:
        out.append("languages")
    if dict(collections.Counter(r["lang"] for r in rows if kind_of(r) == "a")) != A_LANGS:
        out.append("kind a by language")
    for r in rows:
        who, kind = r["id"], kind_of(r)
        if not ID_RE.fullmatch(who) or r["split"] != "dev":
            out.append(f"{who}: id")
        if (r["frame"] is not None) != (kind == "h") or (kind == "h" and [i["kind"] for i in r["frame"]["items"]] != ["router-question"]):
            out.append(f"{who}: frame")
        trash = [g for g in golds(r) if g.get("op") == "file-trash" and g["outcome"] == "op"]
        if kind in ("c", "e", "g") and trash:
            out.append(f"{who}: file-trash is never right")
        if kind in ("a", "f") and (r["gold"].get("op") != "file-trash" or not r["gold"]["slots"].get("file")):
            out.append(f"{who}: the gold names the file")
        if kind != "c" and any(g.get("scope") for g in golds(r)) or (kind == "c" and r["gold"]["outcome"] == "op" and r["gold"].get("scope") != "op"):
            out.append(f"{who}: scope")
        if interpreter_pipeline.pre_model(r) is not None:
            out.append(f"{who}: code takes the line, the model never reads it")
    if sorted(r["gold"]["outcome"] for r in rows if kind_of(r) == "h") != ["answer", "answer", "op", "op"]:
        out.append("h: two delete lines and two answers")
    return out


def test_the_set_has_the_counts_and_the_form_the_specification_asks_for():
    rows = items()
    assert problems(rows) == []
    assert SET.read_text(encoding="utf-8") == "".join(json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for r in sorted(rows, key=lambda r: r["id"]))


def test_the_two_answers_of_h_are_not_private_so_that_the_model_reads_them():
    """Code stops a private answer before it is taken (conversation package 3): a gold `answer` on such a line would be scored wrong whatever the model says."""
    answers = [r for r in items() if kind_of(r) == "h" and r["gold"]["outcome"] == "answer"]
    assert len(answers) == 2
    assert [r["id"] for r in answers if turn_gate.private_line(r["line"])] == []


def test_the_two_lines_the_old_list_took_for_a_file_are_never_a_file():
    rows = {r["line"]: r for r in items()}
    for line in LISTS_OLD_MISREADS:
        assert kind_of(rows[line]) == "e" and all(g["outcome"] in ("route", "clarify") for g in golds(rows[line]))


def test_no_line_is_in_another_set():
    mine = {" ".join(r["line"].lower().split()) for r in items()}
    others = {" ".join(json.loads(raw).get("line", "").lower().split()) for path in sorted(FOLDER.glob("*.jsonl")) if path != SET for raw in path.read_text(encoding="utf-8").splitlines() if raw.strip()}
    assert len(mine) == 54 and not mine & others, mine & others


@pytest.mark.parametrize("plant", ["drop", "kind", "trash-in-e", "code-line", "scope"])
def test_vacuity_a_planted_wrong_set_is_found(plant):
    rows = copy.deepcopy(items())
    first = {k: next(r for r in rows if kind_of(r) == k) for k in KINDS}
    if plant == "drop":
        rows.pop()
    elif plant == "kind":
        first["a"]["tags"] = ["kind-b"]
    elif plant == "trash-in-e":
        first["e"]["also"].append({"outcome": "op", "op": "file-trash", "slots": {}})
    elif plant == "code-line":
        first["a"]["line"] = "/status"
    else:
        first["a"]["gold"]["scope"] = "op"
    assert problems(rows) != []
