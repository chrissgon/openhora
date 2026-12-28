"""The model chosen for large code work (runtime/large_code.py and its record, package SONNET-1). Offline: no model, no key,
no store. The models of the cases are invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_large_code.py
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

import standin_tree as st

large = st.load("large_code")
lab = st.load("lab")

FIRST = {"model": "model-first", "adapter": "adapter-a", "by": "maintainer", "date": "2027-01-04", "why": "An invented choice."}
SECOND = {**FIRST, "model": "vendor/model-second", "adapter": "adapter-b"}
LISTED = {"model-first": "adapter-a", "vendor/model-second": "adapter-b", "model-other": "adapter-a"}


def written(tmp_path, data) -> str:
    path = tmp_path / "large_code.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return str(path)


def every(model):
    return True


# --- the choice -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("word", [None, "", "auto"])
def test_the_first_choice_with_a_key_is_taken_when_the_person_named_no_model(word):
    assert large.pick(word, [FIRST, SECOND], LISTED, every) == "model-first"
    assert large.pick(word, [SECOND, FIRST], LISTED, every) == "vendor/model-second", "the order of the file decides"


def test_a_choice_without_a_key_gives_way_to_the_next_one():
    assert large.pick(None, [FIRST, SECOND], LISTED, lambda model: model != "model-first") == "vendor/model-second"


def test_with_no_key_or_no_choice_there_is_no_model():
    assert large.pick(None, [FIRST, SECOND], LISTED, lambda model: False) is None
    assert large.pick(None, [], LISTED, every) is None


@pytest.mark.parametrize("word", ["model-other", "model-first", "an-alias"])
def test_a_model_the_person_named_stays_theirs_and_no_key_is_asked(word):
    def never(model):
        raise AssertionError("a key was asked for")

    assert large.pick(word, [FIRST], LISTED, never) is None


def test_a_choice_the_gate_file_does_not_list_is_passed_over():
    assert large.pick(None, [dict(FIRST, model="model-gone"), SECOND], LISTED, every) == "vendor/model-second"


def test_a_choice_made_with_another_adapter_is_passed_over():
    assert large.pick(None, [dict(FIRST, adapter="adapter-b")], LISTED, every) is None


def test_no_key_is_asked_after_the_one_that_is_found():
    asked = []
    large.pick(None, [FIRST, SECOND], LISTED, lambda model: asked.append(model) or True)
    assert asked == ["model-first"]


# --- the record -------------------------------------------------------------------------------------------------------


def test_a_record_is_read_in_its_order_and_may_be_empty(tmp_path):
    assert large.load(written(tmp_path, {"version": 2, "chosen": [SECOND, FIRST], "not_finished": []})) == [SECOND, FIRST]
    assert large.load(written(tmp_path, {"version": 2, "chosen": [], "not_finished": []})) == []


@pytest.mark.parametrize("data", [
    "", "{", "[]", "null", pytest.param("[" * 100000, id="deep"),
    {"version": 1, "chosen": [], "not_finished": []}, {"version": True, "chosen": [], "not_finished": []}, {"version": 2}, {"version": 2, "chosen": {}, "not_finished": []},
    {"version": 2, "chosen": [], "not_finished": [], "note": "more"},
    {"version": 2, "chosen": [FIRST, FIRST], "not_finished": []},
    {"version": 2, "chosen": ["model-first"], "not_finished": []},
    {"version": 2, "chosen": []}, {"version": 2, "chosen": [], "not_finished": "model-other"},
    {"version": 2, "chosen": [], "not_finished": [7]}, {"version": 2, "chosen": [FIRST], "not_finished": ["model-first"]},
    '{"version": 2, "chosen": [], "chosen": [], "not_finished": []}',
], ids=str)
def test_another_form_is_refused(tmp_path, data):
    with pytest.raises(large.RecordError):
        large.load(written(tmp_path, data))


@pytest.mark.parametrize("change", [
    {"model": ""}, {"model": 7}, {"adapter": None}, {"by": "somebody"}, {"date": "2027-02-30"}, {"date": "20270104"},
    {"why": " "}, {"why": "x" * 201}, {"why": "two\nlines"}, {"why": "a hidden \u200b character"}, {"jobs": "3"},
], ids=str)
def test_an_entry_of_another_form_is_refused(tmp_path, change):
    with pytest.raises(large.RecordError):
        large.load(written(tmp_path, {"version": 2, "chosen": [{**FIRST, **change}], "not_finished": []}))


def test_a_missing_file_and_an_entry_with_a_key_less_are_refused_and_the_message_quotes_nothing(tmp_path):
    with pytest.raises(large.RecordError) as missing:
        large.load(str(tmp_path / "absent-invented.json"))
    short = {k: v for k, v in FIRST.items() if k != "why"}
    with pytest.raises(large.RecordError) as wrong:
        large.load(written(tmp_path, {"version": 2, "chosen": [short], "not_finished": []}))
    assert str(missing.value) == str(wrong.value) == large.BAD_RECORD


def test_the_models_that_did_not_finish_are_read(tmp_path):
    assert large.not_finished(written(tmp_path, {"version": 2, "chosen": [FIRST], "not_finished": ["model-other"]})) == ["model-other"]


# --- the record of the repository ---------------------------------------------------------------------------------------


def test_the_record_of_the_repository_is_whole_and_each_choice_is_a_pair_of_the_gate_file():
    chosen = large.load()
    assert chosen, "nobody is chosen: large work would go where small work goes"
    listed = {model: lab.reference(model)["adapter"] for model in lab.models()}
    for entry in chosen:
        assert listed.get(entry["model"]) == entry["adapter"], entry["model"]
    assert large.pick(None, chosen, listed, every) == chosen[0]["model"]
    assert set(large.not_finished()) <= set(listed)


def test_help_prints_and_anything_else_is_refused():
    def run(*args):
        return subprocess.run([sys.executable, large.__file__, *args], capture_output=True, text=True, timeout=30)

    asked, wrong = run("--help"), run("--run")
    assert asked.returncode == 0 and "pick(" in asked.stdout and not asked.stderr
    assert wrong.returncode == 2 and not wrong.stdout and wrong.stderr
