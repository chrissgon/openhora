"""The prompt and the answer of the quick answer (runtime/quick_answer.py). No model is called.

Run: uv run --with pytest pytest runtime/tests/test_quick_answer.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUNTIME))
import quick_answer  # noqa: E402
import simple_router  # noqa: E402

TOKEN = "ghp_" + "a1B2c3D4" * 5  # security-scan: allow secret -- a made-up token, to see it masked


def data_of(prompt: str) -> dict:
    return json.loads(prompt.split("\n")[-1])


def test_the_first_line_is_of_no_other_prompt():
    first = quick_answer.PROMPT_HEAD.split("\n")[0]
    assert quick_answer.build_prompt("x", "", "").startswith(first + "\n")
    assert first not in simple_router.build_prompt([{"id": "a", "shape": "capability", "text": "b"}], "x")


def test_the_data_is_one_line_and_holds_what_was_given():
    prompt = quick_answer.build_prompt("line\nbreak\u2028here", "A shop.", "",
                                       [{"question": "Q1: which?", "answer": "the first"}])
    assert data_of(prompt) == {"request": "line\nbreak\u2028here", "project": "A shop.",
                               "answers": [{"question": "Q1: which?", "answer": "the first"}]}
    assert prompt.split("\n")[:-1] == quick_answer.PROMPT_HEAD.split("\n")


def test_a_chosen_language_and_the_instructions_are_in_the_prompt_only_when_given():
    plain = quick_answer.build_prompt("x", "", "")
    assert quick_answer.RULE_LANGUAGE not in plain and "language" not in data_of(plain)
    full = quick_answer.build_prompt("x", "", "pt-BR", instructions="THE BLOCK")
    assert quick_answer.RULE_LANGUAGE in full and "THE BLOCK" in full and data_of(full)["language"] == "pt-BR"


def test_an_empty_reply_is_no_answer():
    for reply in ("", "  \n\t ", None):
        assert quick_answer.read(reply) is None


def test_a_long_reply_is_cut_at_the_end_of_a_word():
    assert quick_answer.read("word " * 400) == " ".join(["word"] * 180)
    assert quick_answer.read("abcdefg " * 200) == " ".join(["abcdefg"] * 112)
    assert quick_answer.read("a" * 2000) == "a" * quick_answer.MAX_CHARS


def test_a_credential_is_removed_also_where_the_cut_falls_inside_it():
    for reply in (f"The key is {TOKEN}.", "a" * (quick_answer.MAX_CHARS - 20) + "\n" + TOKEN):
        assert "ghp_a1B2" not in quick_answer.read(reply)
