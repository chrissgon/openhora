"""A code step says itself, in one fixed line, what of its task it left undone, and code reads that line alone (issue #1589).
The two replies that went on with half a result are below, shortened, with invented names. Offline: no model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_left_undone.py
"""
from __future__ import annotations

import json
import time

import pytest

import standin_tree as st
from test_send_back import IMPLEMENT, REVIEW, flow, go, opened, page, prompt_of, reviews, start, states, tree  # noqa: F401  (tree is a fixture)

autonomy = st.load("autonomy")
endings = st.load("endings")
manifest = st.load("manifest")
ops = st.load("ops")
ops_core = st.load("ops_core")
CORPUS = st.REPO / "runtime" / "tests" / "corpus" / "endings.jsonl"

TESTS_REPLY = """Tests are written and failing for the reasons they name. Coverage is partial: the card tests are not written yet, and two questions are open.

**Result before the change: 28 failed, 8 passed.** No source file changed.

**Not written yet**
- Card tests (AC-7, AC-12, AC-13).

**Pending decisions**
1. The review card: which function builds it. Recommended: the implementer names it, because a guessed name pins the guess.

Which of these do you want first? Once the card is answered, I can write the rest."""
IMPLEMENT_REPLY = """The plan's failing tests now pass, but the issue is not fixed end to end. The change covers only what those tests need.

**Failing check, after the change:** `36 passed in 0.81s`.

**What is not done, from the design and the issue:**
- Nothing stores the verdict: today's behaviour is unchanged in production.

The next step is the run hook, which is what makes the rule fire in real runs."""
FINISHED = """## Fixed: `node --test`

- Check: before: `fail 1`; after: `fail 0`
- Not done here (found while reading, each a separate change): the guide still names the old option.
- Pending decisions: none"""
WROTE = {"created": [], "modified": ["src/app.py"], "deleted": [], "unchanged": []}


def ending(skill: str, reply: str, asks_left: bool = True) -> str:
    facts = dict(manifest.ending_facts(str(st.REPO), skill), asks_left=asks_left)
    return endings.classify(reply, WROTE, [], [], [], facts=facts)[0]


@pytest.mark.parametrize("skill, reply", [("eng-unit-tests", TESTS_REPLY), (IMPLEMENT, IMPLEMENT_REPLY)])
def test_the_two_replies_that_went_on_do_not_end_as_done(skill, reply):
    assert ending(skill, reply, asks_left=False) == "done"      # what happened in the measured run
    assert ending(skill, reply) == "unclassified"               # asked, and it did not say
    assert ending(skill, reply + "\n\nLeft undone: the card and its tests.") == "draft_with_questions"


def test_a_finished_step_with_a_remark_outside_its_task_is_done():
    assert ending(IMPLEMENT, FINISHED + "\n\nLeft undone: none") == "done"


@pytest.mark.parametrize("line", ["Left undone: none", "**Left undone:** none.", "`Left undone: none`", "- Left undone: None", "left undone: **none**", "**Left undone**: none", "**Left undone: none**.", "## Left undone: none", "1. Left undone: none", "__Left undone__: none", "__Left undone: none__", "- _Left undone:_ none"])
def test_the_forms_of_the_line_that_say_nothing_is_left(line):
    assert endings.left_undone(f"Done.\n\n{line}") == ("Done.", endings.NOTHING_LEFT)


@pytest.mark.parametrize("line", ["Left undone: the card", "Left undone:", "Left undone: none of the card tests is written", "Left undone: nothing", "**Left undone**: the card", "- `Left undone`: the card", "2) Left undone: the card", "__Left undone__: the card"])
def test_anything_but_the_one_word_says_that_something_is_left(line):
    assert endings.left_undone(f"Done.\n\n{line}")[1] not in (None, endings.NOTHING_LEFT)


def test_a_line_in_a_code_fence_or_a_quote_is_not_the_line_and_of_two_the_one_that_leaves_something_counts():
    assert endings.left_undone("Done.\n```\nLeft undone: none\n```")[1] is None
    assert endings.left_undone("Done.\n> Left undone: none")[1] is None
    assert endings.left_undone("Left undone: none\nDone.\nLeft undone: the card")[1] == "the card"
    assert endings.left_undone("Left undone: the card\nDone.\nLeft undone: none")[1] == "the card"
    assert endings.left_undone("1. Such a reply ends so:\n\n    ```\n    Left undone: the card\n    ```\n\nLeft undone: none")[1] == endings.NOTHING_LEFT
    assert endings.left_undone("```\nnever closed\nLeft undone: none")[1] is None


def test_the_line_changes_no_archived_ending_but_done():
    facts = {}
    for raw in CORPUS.read_text(encoding="ascii").splitlines():
        row = json.loads(raw)
        own = facts.setdefault(row["skill"], manifest.ending_facts(str(st.REPO), row["skill"]))
        before = endings.classify_line(row, own)[0]
        read = lambda more: endings.classify_line({**row, "response": row["response"] + more}, dict(own, asks_left=True))[0]
        assert read("\n\nLeft undone: none") == before, row["id"]
        assert read("\n\nLeft undone: the card") == ("draft_with_questions" if before == "done" else before), row["id"]
        assert read("") == ("unclassified" if before == "done" else before), row["id"]


# replies in which `none` stands and does not close the reply, or a bold line after it names the rest
PLANTED = {
    "text after it": ("Finished.\n\nLeft undone: none\n\nStill to do: the run hook is not written.", "unclassified"),
    "a line quoted in mid reply": ("The plan asks for this line:\nLeft undone: none\nI cannot write it yet: the run hook is missing.", "unclassified"),
    "a deep fence": ("The run hook is missing.\n\n1. A finished reply ends so:\n\n    ```\n    Left undone: none\n    ```", "unclassified"),
    "a bold line after it": ("Finished.\n\nLeft undone: none\n\n**Left undone**: the run hook", "draft_with_questions"),
}


@pytest.mark.parametrize("name", PLANTED)
def test_a_none_that_does_not_close_the_reply_is_not_the_end(name):
    reply, wanted = PLANTED[name]
    assert ending(IMPLEMENT, reply) == wanted


def test_a_line_in_underscores_that_names_something_counts_before_a_closing_none():
    assert endings.left_undone("__Left undone__: the card\n\nLeft undone: none")[1] == "the card"
    assert endings.left_undone("Done.\n> __Left undone__: none")[1] is None      # a quote mark is still not passed


@pytest.mark.parametrize("mark", ["1.  ", "- ", "* ", "2) ", "- 1. "])
def test_a_fence_that_opens_on_the_line_of_a_list_item_is_seen(mark):
    block = f"Finished.\n\n{mark}```\n   Left undone: none\n   ```"
    assert endings.left_undone(block)[1] is None      # a none inside the block does not count
    assert endings.left_undone(block + "\n\nLeft undone: none")[1] == endings.NOTHING_LEFT
    assert ending(IMPLEMENT, block + "\n\nLeft undone: none") == "done"


@pytest.mark.parametrize("line", [" " * 10**6, "_" * 10**6, "`" * 10**6, "`" * 10**6 + "x`", "- " * 500_000, "1. " * 333_333, "-" + " " * 10**6, "*" * 10**6 + "Left undone"])
def test_a_line_of_a_million_characters_is_read_fast(line):
    started = time.monotonic()
    endings.left_undone(line + "\n\nLeft undone: none")
    assert time.monotonic() - started < 2


# --- whole runs ---


def flowed(tree, *replies):
    """A flow of two code steps and a review, in a mode that releases proven work; the n-th run of the first step replies replies[n-1]."""
    for n, reply in enumerate(replies, 1):
        (tree["adapter"] / f"{IMPLEMENT}.{n}.sh").write_text(f"echo v{n + 1} > src/app.py\n")
        (tree["adapter"] / f"{IMPLEMENT}.{n}.reply").write_text(reply)
    reviews(tree, 1, page("approve"))
    return start(tree, flow(tree, "p-left", [("one", IMPLEMENT, []), ("two", "demo-code", ["one"]), ("review", REVIEW, ["two"])]))


def test_a_step_that_names_what_it_left_waits_and_the_answer_has_it_finished(tree):
    path, request = flowed(tree, IMPLEMENT_REPLY + "\n\nLeft undone: the run hook", "Finished.\n\nLeft undone: none")
    go(path)
    assert states(path, request) == {"one": "waiting", "two": "planned", "review": "planned"}
    card = opened(path)[0]
    assert card["kind"] == "review" and card["payload"]["ending"] == "draft_with_questions" and "Left undone: the run hook" in card["body"]
    ops.answer(path, card["id"], "Write the run hook too.")
    go(path)
    assert set(states(path, request).values()) == {"done"} and "Write the run hook too." in prompt_of(tree, IMPLEMENT, 2)


def test_a_step_that_does_not_say_waits_and_the_person_may_release_it(tree):
    (tree["adapter"] / "says-nothing-left").write_text("no\n")
    path, request = flowed(tree, IMPLEMENT_REPLY)
    go(path)
    card = opened(path)[0]
    assert states(path, request)["one"] == "waiting" and card["payload"]["ending"] == "unclassified"
    (tree["adapter"] / "says-nothing-left").unlink()
    ops.release(path, card["id"])
    go(path)
    assert set(states(path, request).values()) == {"done"}


def test_a_finished_step_goes_on_and_its_line_is_not_on_the_card(tree):
    path, request = flowed(tree, FINISHED + "\n\nLeft undone: none")
    go(path)
    assert set(states(path, request).values()) == {"done"}
    ctx = ops_core.context(path)
    cards = [p for p in ops_core._stored(ctx, ctx["store"].pending_list, "resolved") if p["kind"] == "review"]
    assert len(cards) == 3 and not [p for p in cards if "Left undone" in p["body"]]


@pytest.mark.parametrize("name", PLANTED)
def test_in_a_whole_run_nothing_starts_after_such_a_reply(tree, name):
    path, request = flowed(tree, PLANTED[name][0])
    go(path)
    assert states(path, request) == {"one": "waiting", "two": "planned", "review": "planned"}
    assert opened(path)[0]["payload"]["ending"] == PLANTED[name][1]


def test_a_reply_that_is_only_the_line_leaves_no_empty_card(tree):
    path, request = flowed(tree, "Left undone: none")
    go(path)
    assert set(states(path, request).values()) == {"done"}
    ctx = ops_core.context(path)
    card = next(p for p in ops_core._stored(ctx, ctx["store"].pending_list, "resolved") if p["title"].startswith(IMPLEMENT))
    assert card["body"].startswith("Left undone: none")


def test_the_paragraph_closes_the_prompt_on_every_road(tree):
    path, _ = flowed(tree, "Half.\n\nLeft undone: the run hook", "More.\n\nLeft undone: the card", "Finished.\n\nLeft undone: none")
    go(path)
    for answer in ("Write the run hook too.", "Leave the card out."):
        ops.answer(path, opened(path)[0]["id"], answer)
        go(path)
    first, second, third = (prompt_of(tree, IMPLEMENT, n) for n in (1, 2, 3))
    assert all(p.endswith("\n\n" + endings.LEFT_ASK + "\n") and p.count(endings.LEFT_ASK) == 1 for p in (first, second, third))
    assert "Write the run hook too." in second and "Leave the card out." in third and "as the person's answers changed it" in third


def test_the_paragraph_comes_after_everything_else_a_prompt_can_hold():
    held = {"blocked": True, "files": [{"path": "src/app.py"}], "removed": [], "refused": [{"path": "src/b.py", "reason": "too big"}]}
    asked = {"payload": {}, "body": "Half.", "answer": "Go on."}
    more = dict(instructions="Speak plainly.", language_line="Language.", unseen=1, start=held, tried=held, absent={"src/c.py": {"state": "gone"}},
                handed=["a.md"], sourced=["- b.md"], edited=["c.md"], platform=("It will be sent.",))
    with_it, without = (st.load("ops_runs").task_prompt("Do.", "It.", [asked], **more, **closing) for closing in ({"closing": endings.LEFT_ASK}, {}))
    assert with_it == without + "\n" + endings.LEFT_ASK + "\n"


def test_a_flow_that_lets_a_draft_pass_lets_the_named_rest_pass_and_never_silence():
    facts = {"enabled": True, "checkpoints": "end", "standing": False}
    act = lambda word, **task: autonomy.review_action({"skill": IMPLEMENT, **task}, {"kind": "review", "payload": {"ending": word}}, facts, True, False)
    assert act("draft_with_questions") == act("unclassified") == act("unclassified", draft_passes=1) == "hold"
    assert act("draft_with_questions", draft_passes=1) == "release"      # the author of the flow chose it (PB23)


def test_who_is_asked_for_the_line():
    run = st.load("ops_task_run")
    code, words = {"area": "engineering"}, {"area": "marketing"}
    ask = lambda skill, key="k", meta=code, gate=None: run._asks_left({"skill": skill, "key": key}, meta, gate)
    assert ask(IMPLEMENT) and ask("eng-unit-tests") and ask("ops-ci-pipeline", meta={"area": "delivery"})
    assert not ask(REVIEW) and not ask(IMPLEMENT, "review-repair-1") and not ask("mkt-social-copy", meta=words)
    assert not ask("ops-pull-request", gate={"effect": "pull-request"})


def test_the_prompt_asks_the_code_step_and_not_the_review(tree):
    path, _ = flowed(tree, "Finished.\n\nLeft undone: none")
    go(path)
    assert endings.LEFT_ASK in prompt_of(tree, IMPLEMENT, 1) and endings.LEFT_ASK not in prompt_of(tree, REVIEW, 1)
