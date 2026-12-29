"""What a person reads when a task that is ready does not start: what happened and what to do, in their language, on the
terminal, in the answer about the state and on the page, never the word of the code. Offline, on the stand-in tree. Invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_held_said.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
import test_interface_app_card as cards
from test_caps_by_billing import AGENTS, API_KEY, configure, credentials, plan_single, seed, tree  # noqa: F401  (tree is a fixture)
from test_interface_app_reads import needs_node
from test_refusal_note import speak

dispatcher = st.load("dispatcher")
ops = st.load("ops")
ops_reads = st.load("ops_reads")
ops_say = st.load("ops_say")
phrases = st.load("phrases")
WORD = "cap: usd per day"


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_a_task_held_by_the_money_of_the_day_says_it_and_what_to_do(tree, monkeypatch, language):  # noqa: F811
    path = str(tree["project"])
    credentials(monkeypatch, strong=[API_KEY], floor_key=False)
    monkeypatch.setenv(API_KEY, "invented-value-never-shown")
    configure(tree, {"business": dict(AGENTS["business"], max_runs_per_day=0, max_usd_per_day=1.0)})
    plan_single(tree)
    seed(tree, [("m", "metered", 1.0)])
    assert ops.dispatch(path)["ran"] == []
    if language != "en":
        speak(path, language)
    want = phrases.text("HELD_DAY_MONEY", {"language": language})
    [held] = ops.status(path)["held"]
    assert (held["reason"], held["next"]) == (WORD, want)      # the word stays for the code and the page
    said = ops_say.state_reply(path, channel="messaging")
    assert want.rstrip(".") in said and WORD not in said


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_a_request_the_planning_agent_may_not_start_says_it_too(tree, monkeypatch, language):  # noqa: F811
    path = str(tree["project"])
    configure(tree, {"planning": dict(AGENTS["business"])})
    if language != "en":
        speak(path, language)
    monkeypatch.setattr(ops_say, "_planning_may_start", lambda ctx: (False, WORD))
    said = ops.say(path, "plan the launch", channel="terminal")["reply"]
    assert phrases.text("HELD_DAY_MONEY", {"language": language}).rstrip(".") in said and WORD not in said


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_every_word_of_a_held_task_has_a_sentence(language):
    assert set(phrases.HELD_SAID) == set(dispatcher.REASONS)
    for word, key in phrases.HELD_SAID.items():
        said = phrases.text(key, {"language": language})
        assert " " in said and said != word and "max_" not in said and "cap:" not in said, word
        assert language == "en" or said != phrases.en(key), word


@pytest.mark.parametrize("word", ["stopped", "cap: runs per day"])
def test_the_word_of_an_agent_that_may_not_start_is_said_to_the_person(tree, monkeypatch, word):  # noqa: F811
    path = str(tree["project"])
    credentials(monkeypatch)
    configure(tree, {"business": dict(AGENTS["business"], **({"mode": "stopped"} if word == "stopped" else {"max_runs_per_day": 1}))})
    plan_single(tree)
    seed(tree, [("m", "subscription", None)])
    assert ops.dispatch(path)["ran"] == []
    [held] = ops.status(path)["held"]
    want = phrases.en(phrases.HELD_SAID[word])
    assert (held["reason"], held["next"]) == (word, want)
    said = ops_say.state_reply(path, channel="messaging")
    assert want.rstrip(".") in said and "cap:" not in said


@pytest.mark.parametrize("limit, word", [("max_usd_per_day", "cap: usd per day"), ("max_runs_per_day", "cap: runs per day")])
def test_a_daily_limit_that_is_not_written_is_zero_and_its_sentence_promises_no_tomorrow(tree, monkeypatch, limit, word):  # noqa: F811
    path = str(tree["project"])
    if limit == "max_usd_per_day":
        credentials(monkeypatch, strong=[API_KEY], floor_key=False)
        monkeypatch.setenv(API_KEY, "invented-value-never-shown")
    else:
        credentials(monkeypatch)
    configure(tree, {"business": {k: v for k, v in AGENTS["business"].items() if k != limit}})
    plan_single(tree)      # and nothing ran or was spent today
    assert ops.dispatch(path)["ran"] == []
    [held] = ops.status(path)["held"]
    assert held["reason"] == word and "unless that" in held["next"] and held["next"].endswith("is zero.")
    assert "reached" not in held["next"] and phrases.text(phrases.HELD_SAID[word], {"language": "pt-BR"}).endswith("seja zero.")


def test_a_wait_that_ends_by_itself_has_nothing_to_get_past(tree):  # noqa: F811
    path = str(tree["project"])
    assert set(phrases.HELD_ENDS_ALONE) < set(dispatcher.REASONS)
    assert [ops_reads.held_next(path, word) for word in phrases.HELD_ENDS_ALONE] == [None] * len(phrases.HELD_ENDS_ALONE)


@needs_node
def test_the_page_says_its_own_sentence_once_and_draws_no_sentence_as_a_command(tmp_path):
    out = cards.node(tmp_path, r"""
import { HELD_SENTENCES, heldBlock } from "@JS@/app/models/board.js";
const said = %s;
console.log(JSON.stringify(said.map((reason) => ({ reason, own: HELD_SENTENCES[reason] || null, block: heldBlock({ reason, next: "The sentence of the runtime.", commands: [] }) }))));
""" % json.dumps(sorted(phrases.HELD_SAID)))
    commands, more = {"dispatch off", "secret store"}, {"credential", "the chosen model cannot be used here"}
    shorter = commands | more | {"image", "start it by hand", "the money of this request ran out"}      # the page has the rest beside it, or names the place itself
    assert len(out) == len(dispatcher.REASONS)
    for row in out:
        word, block = row["reason"], row["block"]
        assert row["own"] and block["reason"] == row["own"] + (" The sentence of the runtime." if word in more else ""), word
        assert len(block["commands"]) == (word in commands), word
        assert word in shorter or row["own"].rstrip(".").lower() == phrases.en(phrases.HELD_SAID[word]).rstrip(".").lower(), word
