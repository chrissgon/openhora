"""`steps.verdict_of` (runtime/steps.py): the answer of a stop copied with its quotes is the word; nothing else becomes a verdict.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_steps_verdict_quotes.py
"""
from __future__ import annotations

import pytest

import standin_tree as st

steps = st.load("steps")


@pytest.mark.parametrize("word", ["continue", "stop"])
def test_a_verdict_copied_with_its_quotes_is_the_verdict(word):
    for text in ("%s", '"%s"', "\u201c%s\u201d", "'%s'", '"%s".', '"%s."', '" %s "'):
        assert steps.verdict_of(text % word) == word, text % word


@pytest.mark.parametrize("answer", ['"continue', 'continue"', '"continue\u201d', 'say "continue"', '"continue" please', '"continue" "stop"', '""continue""', '""', "",
                                    None, '"go on"', '"continuar"', '"yes"'])
def test_no_other_answer_becomes_a_verdict(answer):
    assert steps.verdict_of(answer) is None
