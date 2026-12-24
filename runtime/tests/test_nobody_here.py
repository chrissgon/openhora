"""Offline tests of runtime/nobody_here.py: the sentence of work nobody in the project does, and its words. No model.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_nobody_here.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "runtime"))

import nobody_here as nobody  # noqa: E402
import phrases  # noqa: E402
import simple_router as sr  # noqa: E402

LANGUAGES = ("en", "pt-BR")


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_entry_of_the_default_list_has_words_that_hold_no_identifier(language):
    cfg = {"language": language}
    offer = sr.offered({}, str(ROOT))
    for entry in offer:
        key = "WORK_" + entry["id"].upper().replace("-", "_")
        work = phrases.text(key, cfg)
        assert not [other["id"] for other in offer if other["id"] in work] and "/" not in work and "`" not in work, key
        assert work in nobody.text([entry["id"]], cfg)
    for key in ("NOBODY_HERE_TITLE", "NOBODY_HERE", "NOBODY_HERE_PLAIN", "NOT_GIVEN"):
        assert "/" not in phrases.text(key, cfg, **({"work": "x"} if key == "NOBODY_HERE" else {})) and "`" not in phrases.text(key, cfg, **({"work": "x"} if key == "NOBODY_HERE" else {}))


@pytest.mark.parametrize("language", LANGUAGES)
def test_several_works_are_joined_each_once(language):
    cfg = {"language": language}
    one, two = phrases.text("WORK_MKT_ENGAGE", cfg), phrases.text("WORK_FLOW_BRAND", cfg)
    assert nobody.text(["mkt-engage", "flow-brand", "mkt-engage"], cfg) == phrases.text("NOBODY_HERE", cfg, work=f"{one}; {two}")


@pytest.mark.parametrize("ids", [["new-skill"], ["mkt-engage", "new-skill"], []])
def test_an_id_with_no_words_gives_the_sentence_without_a_work(ids):
    assert nobody.text(ids, {}) == phrases.text("NOBODY_HERE_PLAIN", {})


def test_the_ids_of_a_decision_and_whether_they_are_all_of_it():
    of = lambda payload: {"payload": payload}
    assert nobody.ids(of({"nobody_here": ["a"]})) == ["a"] and nobody.ids(of({"nobody_here": [{"path": "x"}]})) == [] and nobody.ids({}) == []
    assert nobody.alone(of({"nobody_here": ["a"]})) and nobody.alone(of({"nobody_here": ["a"], "endings": ["missing", "missing"]}))
    assert not nobody.alone(of({"nobody_here": ["a"], "endings": ["missing", "question"]})) and not nobody.alone(of({}))
