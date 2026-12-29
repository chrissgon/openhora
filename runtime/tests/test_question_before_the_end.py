"""A reply whose last line asks the person something and then says one more sentence is a question, not a finished step (issue #1594).
Offline: the replies are invented, or the archived ones of runtime/tests/corpus/; no model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_question_before_the_end.py
"""
from __future__ import annotations

import json
import time

import pytest

import standin_tree as st

endings = st.load("endings")
manifest = st.load("manifest")
CORPUS = st.REPO / "runtime" / "tests" / "corpus" / "endings.jsonl"
PLAN = "docs/marketing/content-plan.md"
WROTE = {"created": [PLAN], "modified": [], "deleted": [], "unchanged": []}
FACTS = manifest.ending_facts(str(st.REPO), "mkt-content-plan")


def ending(last: str, changes=None) -> str:
    changes = changes or WROTE
    return endings.classify("The calendar is written.\n\n" + last, changes, changes["created"], [], [], facts=FACTS)[0]


@pytest.mark.parametrize("last", [
    "Approve these topics, or say which ones change? Publication is approved later.",
    "**Approve these topics?** Publication is approved later.",
    "**Approve these topics? Publication is approved later.**",
    "Next: have you run it yet? When you bring the picture, I will read it.",
    "Should `dueLabel` change (or stay?) I recommend that it changes.",
])
def test_a_question_with_a_sentence_after_it_waits_for_the_person(last):
    assert ending(last) == "draft_with_questions"
    nothing = {"created": [], "modified": [], "deleted": [], "unchanged": [PLAN]}
    assert endings.classify(last, nothing, [], [], [], facts={**FACTS, "outputs_present": [PLAN]})[0] == "unclassified"      # nor done with nothing to write


@pytest.mark.parametrize("last", [
    "The calendar has 12 topics.",
    'The first post opens with "Do you know your costs?" and ends with the offer.',
    "The first post opens with \u201cDo you know your costs?\u201d and ends with the offer.",
    "The pattern `colou?r` or `a ? b : c` is in the file.",
    "The source is https://studio.example/find?q=rent and it was read today.",
    "?? docs/marketing/content-plan.md",
    "Files changed: ?? docs/marketing/ and ?? AGENTS.md",
    "| Mon | How much does rent cost? | Reel |",
    "The post is called **How much does it cost to open?** and it goes out on Monday.",
    "The post is called _How much does it cost?_ (and it goes out on Monday).",
    "See www.studio.example/find? for the source.",
    "It answers which of the two costs less? and why.",
    "The source is https://studio.example/find? and it was read today.",
])
def test_a_question_mark_that_asks_the_person_nothing_is_still_done(last):
    assert ending(last) == "done"


def test_a_missing_output_still_comes_first():
    """Else a run that wrote one of its two outputs would become a draft, which a flow with `draft_passes` lets go on."""
    last = "Approve these topics? Publication is approved later."
    assert endings.classify(last, WROTE, [PLAN], ["docs/marketing/calendar.md"], [], facts=FACTS)[0] == "unclassified"
    assert endings.classify(last, WROTE, [PLAN], [], [], facts=FACTS)[0] == "draft_with_questions"


def test_the_fixed_line_of_a_code_step_decides():
    facts = dict(manifest.ending_facts(str(st.REPO), "eng-implement"), asks_left=True)
    wrote = {"created": [], "modified": ["src/app.py"], "deleted": [], "unchanged": []}
    read = lambda line: endings.classify("Fixed.\n\nAny questions? Reply here." + line, wrote, [], [], [], facts=facts)[0]
    assert (read("\n\nLeft undone: none"), read("\n\nLeft undone: the card"), read("")) == ("done", "draft_with_questions", "unclassified")


def test_no_archived_reply_that_ends_as_done_asks_in_its_last_line():
    facts, done = {}, []
    for raw in CORPUS.read_text(encoding="ascii").splitlines():
        row = json.loads(raw)
        own = facts.setdefault(row["skill"], manifest.ending_facts(str(st.REPO), row["skill"]))
        if endings.classify_line(row, own)[0] == "done":
            done.append(row)
    assert len(done) == 97 and not [r["id"] for r in done if "?" in r["response"].strip().splitlines()[-1]]      # 109 before, 12 of them asked


@pytest.mark.parametrize("line", ["\u201c" * 10**6, '"' * (10**6 + 1), "`" * (10**6 + 1), "?" * 10**6 + "x", "? " * 500_000 + "x", "?" + "*" * 10**6 + "x y"])
def test_a_line_of_a_million_characters_is_read_fast(line):
    started = time.monotonic()
    endings.classify("Done.\n" + line, WROTE, [PLAN], [], [], facts=FACTS)
    assert time.monotonic() - started < 2
