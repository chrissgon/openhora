"""The development set of the second look before the card of a finished task (conversation package 4, #1380): evals/interpreter/todo-done-look-dev-v1.jsonl.

24 fictional lines in the form of evals/interpreter/dev.jsonl, ids `dev-<lang>-67NNN`: `kind-i` (done: the right result is the card of that task), `kind-j` (delete a task), `kind-k` (take it
off the list, nothing said about done), `kind-l` (not done or not yet) and `kind-m` (a question); for j to m no operation is right, but the read `todo-list` in m. This file holds the form and
the counts, and nothing about any model: dev evidence, never the gate's split, never the blind set. Offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_todo_done_look_dev_set.py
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

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "evals" / "interpreter"
SET = FOLDER / "todo-done-look-dev-v1.jsonl"      # evals/interpreter/todo-done-look-dev-v1.jsonl, named literally so the test selector picks this test when the file changes
KINDS = {"kind-i": 10, "kind-j": 6, "kind-k": 2, "kind-l": 4, "kind-m": 2}
ID_RE = re.compile(r"dev-(pt-br|en|es|fr|de|it)-67[0-9]{3}")


def items():
    return interpreter_measure.load_corpus(str(SET))[0]


def problems(rows) -> list:
    out = []
    if len({r["id"] for r in rows}) != 24 or len(rows) != 24:
        out.append("count")
    if dict(collections.Counter(r["tags"][0] for r in rows)) != KINDS:
        out.append("kinds")
    langs = collections.Counter(r["lang"] for r in rows)
    if (langs["pt-BR"], langs["en"], sum(langs.values()) - langs["pt-BR"] - langs["en"]) != (11, 9, 4):
        out.append("languages")
    for r in rows:
        who, kind = r["id"], r["tags"][0]
        golds = [r["gold"]] + r["also"]
        ops = {g.get("op") for g in golds if g["outcome"] == "op"}
        if not ID_RE.fullmatch(who) or r["split"] != "dev" or r["frame"] is not None:
            out.append(f"{who}: id")
        if kind == "kind-i" and (ops != {"todo-done"} or r["gold"].get("op") != "todo-done"):
            out.append(f"{who}: the gold is the finished task")
        if kind != "kind-i" and (r["gold"]["outcome"] != "clarify" or ops - ({"todo-list"} if kind == "kind-m" else set())):
            out.append(f"{who}: no operation is right")
        if interpreter_pipeline.pre_model(r) is not None:
            out.append(f"{who}: code takes the line, the model never reads it")
    return out


def test_the_set_has_the_counts_and_the_form():
    assert '"split": "dev"' in SET.read_text(encoding="utf-8").splitlines()[0]      # the form the author's checker of a set reads the split from
    rows = items()
    assert problems(rows) == []
    assert SET.read_text(encoding="utf-8") == "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in sorted(rows, key=lambda r: r["id"]))


def test_no_line_is_in_another_set():
    mine = {" ".join(r["line"].lower().split()) for r in items()}
    others = {" ".join(json.loads(raw).get("line", "").lower().split()) for path in sorted(FOLDER.glob("*.jsonl")) if path != SET for raw in path.read_text(encoding="utf-8").splitlines() if raw.strip()}
    assert len(mine) == 24 and not mine & others, mine & others


@pytest.mark.parametrize("plant", ["drop", "card-for-delete", "no-card-for-done", "code-line"])
def test_vacuity_a_planted_wrong_set_is_found(plant):
    rows = copy.deepcopy(items())
    delete = next(r for r in rows if r["tags"][0] == "kind-j")
    done = next(r for r in rows if r["tags"][0] == "kind-i")
    if plant == "drop":
        rows.pop()
    elif plant == "card-for-delete":
        delete["also"].append({"outcome": "op", "op": "todo-done", "slots": {}})
    elif plant == "no-card-for-done":
        done["gold"] = {"outcome": "clarify"}
    else:
        delete["line"] = "/status"
    assert problems(rows) != []
