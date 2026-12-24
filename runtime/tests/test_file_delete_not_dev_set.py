"""The development set of the second look before the card of a file (conversation package 4, #1071, #1380): evals/interpreter/file-delete-not-dev-v1.jsonl.

30 fictional lines in the form of evals/interpreter/dev.jsonl: 18 tagged `kind-x` (each with one `why-` tag: the line names a file and does not ask to delete it now) and 12 tagged `kind-y` (each asks
to delete the file it names and holds a word such as not, never, without or no longer). The gold is what the person gets after both looks: no card, or the card of that file. This file holds
the form and the counts, and nothing about any model: dev evidence, never the gate's split, never the blind set. Offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_file_delete_not_dev_set.py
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
SET = FOLDER / "file-delete-not-dev-v1.jsonl"      # evals/interpreter/file-delete-not-dev-v1.jsonl, named literally so the test selector picks this test when the file changes
LANGS = {"pt-BR": 15, "en": 10, "es": 2, "fr": 1, "de": 1, "it": 1}
WHYS = {"do-not", "wait", "only-if", "somebody-else", "done", "keep"}
ID_RE = re.compile(r"dev-(pt-br|en|es|fr|de|it)-66[0-9]{3}")


def items():
    return interpreter_measure.load_corpus(str(SET))[0]


def cards(row) -> list:
    return [g for g in [row["gold"]] + row["also"] if g.get("op") == "file-trash"]


def problems(rows) -> list:
    out = []
    if len(rows) != 30 or len({r["id"] for r in rows}) != 30:
        out.append("count")
    if dict(collections.Counter(r["lang"] for r in rows)) != LANGS:
        out.append("languages")
    if collections.Counter(r["tags"][0] for r in rows) != {"kind-x": 18, "kind-y": 12}:
        out.append("not now and now")
    if {t[4:] for r in rows for t in r["tags"] if t.startswith("why-")} != WHYS:
        out.append("reasons")
    for r in rows:
        who = r["id"]
        if not ID_RE.fullmatch(who) or r["split"] != "dev" or r["frame"] is not None:
            out.append(f"{who}: id")
        if r["tags"][0] == "kind-x" and cards(r):
            out.append(f"{who}: a card is never right")
        if r["tags"][0] == "kind-y" and (len(cards(r)) != 1 or r["gold"] != cards(r)[0] or r["gold"]["slots"]["file"][0] not in r["line"]):
            out.append(f"{who}: the gold names the file of the line")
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
    assert len(mine) == 30 and not mine & others, mine & others


@pytest.mark.parametrize("plant", ["drop", "card-for-not-now", "other-file", "code-line"])
def test_vacuity_a_planted_wrong_set_is_found(plant):
    rows = copy.deepcopy(items())
    no = next(r for r in rows if r["tags"][0] == "kind-x")
    yes = next(r for r in rows if r["tags"][0] == "kind-y")
    if plant == "drop":
        rows.pop()
    elif plant == "card-for-not-now":
        no["also"].append({"outcome": "op", "op": "file-trash", "slots": {}})
    elif plant == "other-file":
        yes["gold"]["slots"]["file"] = ["another.pdf"]
    else:
        no["line"] = "/status"
    assert problems(rows) != []
