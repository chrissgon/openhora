"""A code step says itself, in one fixed line, what of its task it left undone, and code reads that line alone (issue #1589).
The two replies that went on with half a result are below, shortened, with invented names. Offline: no model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_left_undone.py
"""
from __future__ import annotations

import json
import time

import pytest

import standin_tree as st
from test_refusal_note import speak
from test_refusal_note_phone import make_bridge
from test_send_back import IMPLEMENT, REVIEW, flow, go, opened, page, prompt_of, reviews, start, states, tree  # noqa: F401  (tree is a fixture)

autonomy = st.load("autonomy")
endings = st.load("endings")
manifest = st.load("manifest")
ops = st.load("ops")
ops_core = st.load("ops_core")
phrases = st.load("phrases")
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


@pytest.mark.parametrize("skill, reply, alone", [("eng-unit-tests", TESTS_REPLY, "unclassified"), (IMPLEMENT, IMPLEMENT_REPLY, "done")])
def test_the_two_replies_that_went_on_do_not_end_as_done(skill, reply, alone):
    assert ending(skill, reply, asks_left=False) == alone      # both ended `done` in the measured run; the first asks before its last sentence (#1594)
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
        before = endings.classify_line(row, dict(own, line_decides=True))[0]      # without the rule of #1594: the line decides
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


# --- the notes on the card ---

MISSING = "Left undone: the title-length check, which needs the agreed maximum from you."
# two measured replies, shortened: a question with a sentence after it, then a line that names the missing part; both end `unclassified`
UNREAD = {
    "a numbered question": "The address is fixed.\n\n1. What is the maximum title length? Once you give the number, I'll add the check. Recommended: give the number, because the spec is the source.\n\n" + MISSING,
    "a question in prose": "The tests are written.\n\nCould you paste the ticket text? Recommended: send the text, because the case needs its values.\n\n" + MISSING,
}
SENDER = "830461975213"


def note_of(card: dict) -> list:
    return [key for key, _fields in card["payload"].get("notes") or []]


def waiting(tree, reply: str, silent: bool = False) -> tuple:
    if silent:
        (tree["adapter"] / "says-nothing-left").write_text("no\n")
    path, _ = flowed(tree, reply)
    go(path)
    return path, opened(path)[0]


@pytest.mark.parametrize("name", UNREAD)
def test_a_line_that_names_something_gives_the_first_note_whatever_the_ending(tree, name):
    _path, card = waiting(tree, UNREAD[name])
    assert (card["payload"]["ending"], note_of(card)) == ("unclassified", ["STEP_LEFT_A_PART"])
    assert card["body"].startswith(phrases.en("STEP_LEFT_A_PART") + "\n\n") and card["payload"]["left_line"] == MISSING


def test_a_draft_gives_the_first_note(tree):
    assert note_of(waiting(tree, IMPLEMENT_REPLY + "\n\n" + MISSING)[1]) == ["STEP_LEFT_A_PART"]


def test_silence_gives_the_second_note(tree):
    _path, card = waiting(tree, IMPLEMENT_REPLY, silent=True)
    assert note_of(card) == ["STEP_DID_NOT_SAY"] and "left_line" not in card["payload"]


def test_a_card_whose_release_is_refused_gets_neither_note(tree, monkeypatch):
    changeset = st.load("changeset")
    monkeypatch.setattr(changeset, "held_back", lambda summary: "blocked" if summary else None)
    assert not {"STEP_LEFT_A_PART", "STEP_DID_NOT_SAY"} & set(note_of(waiting(tree, IMPLEMENT_REPLY + "\n\n" + MISSING)[1]))


@pytest.mark.parametrize("reply, text, line", [
    ("Half.\n\n**Left undone**: the card", "Half.\n\nLeft undone: the card", "Left undone: the card"),
    ("Half.\nLeft undone: the card\nMore words.", "Half.\nLeft undone: the card\nMore words.\n\nLeft undone: the card", "Left undone: the card"),
    ("Half.\n\nLeft undone: the card\n\nMore words.", "Half.\n\nMore words.\n\nLeft undone: the card", "Left undone: the card"),
    ("Left undone: the card\nMore.\nLeft undone: none", "Left undone: the card\nMore.\n\nLeft undone: the card", "Left undone: the card"),
    ("A.\nLeft undone: the card\nB.\nLeft undone: the hook", "A.\nLeft undone: the card\nB.\nLeft undone: the hook\n\nLeft undone: the card", "Left undone: the card"),
    ("Left undone: the card\nA.\nLeft undone: the card", "Left undone: the card\nA.\n\nLeft undone: the card", "Left undone: the card"),
    ("```\nLeft undone: the card\n```\nLeft undone: the card\nEnd.", "```\nLeft undone: the card\n```\nLeft undone: the card\nEnd.\n\nLeft undone: the card", "Left undone: the card"),
    ("> Left undone: the card\n\nLeft undone: the card", "> Left undone: the card\n\nLeft undone: the card", "Left undone: the card"),
    ("Half.\n\nLeft undone: handle `ctx`", "Half.\n\nLeft undone: handle `ctx`", "Left undone: handle `ctx`"),
    ("Half.\n\n- `Left undone: the card`", "Half.\n\nLeft undone: the card", "Left undone: the card"),
    ("Half.\n\n**Left undone: the card**.", "Half.\n\nLeft undone: the card.", "Left undone: the card."),
    ("Left undone: the card", "Left undone: the card", "Left undone: the card"),
    ("Done.\n\nLeft undone: none", "Done.", ""), ("Left undone: none", "Left undone: none", ""), ("Done.", "Done.", ""), ("Half.\n\nLeft undone:", "Half.\n\nLeft undone:", "")])
def test_what_is_missing_ends_the_text_on_the_card(reply, text, line):
    assert endings.shown(reply) == (text, line)


def test_every_reader_gets_the_note_in_their_language(tree):
    path, card = waiting(tree, IMPLEMENT_REPLY + "\n\n" + MISSING)
    speak(path, "pt-BR")
    want = phrases.text("STEP_LEFT_A_PART", {"language": "pt-BR"})
    assert want != phrases.en("STEP_LEFT_A_PART")
    for channel in ("terminal", "page", "chat"):
        body = ops.pending(path, card["id"], channel=channel)["body"]
        assert body.startswith(want + "\n\n") and MISSING in body, channel


def phoned(path, card, tmp_path, monkeypatch, language: str, caps: dict) -> tuple:
    speak(path, language, policies={"mine": {"groups": ["read", "talk", "answer", "release", "reject-cancel"]}}, channels={"messaging": "mine"},
          messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
    made, project, sent = make_bridge({"path": path}, tmp_path, monkeypatch)
    (tmp_path / "standin" / "caps.json").write_text(json.dumps(caps))
    assert made.send_card(project, made.settings(project), ops.pending(path, card["id"]), SENDER) is True
    ref = [c for c in made.ledger.data["cards"] if c["pending_id"] == card["id"]][-1]["message_id"]
    texts = [json.loads(row)["message"]["text"] for row in sent().splitlines()]
    return texts, lambda line: made.handle({"kind": "reply", "sender": SENDER, "chat": SENDER, "text": line, "reply_to": ref, "private": True, "update_id": 1})


@pytest.mark.parametrize("language", ["en", "pt-BR"])
@pytest.mark.parametrize("silent", [False, True])
def test_a_reply_to_the_card_on_a_messaging_app_answers_the_step(tree, tmp_path, monkeypatch, language, silent):
    path, card = waiting(tree, IMPLEMENT_REPLY + ("" if silent else "\n\n" + MISSING), silent=silent)
    texts, reply = phoned(path, card, tmp_path, monkeypatch, language, {"buttons": True, "documents": True})
    assert phrases.text("STEP_DID_NOT_SAY" if silent else "STEP_LEFT_A_PART", {"language": language}) in texts[-1]
    reply("The maximum is 60.")
    item = ops.pending(path, card["id"])
    assert (item["status"], item["resolution"], item["answer"]) == ("resolved", "answered", "The maximum is 60.")


@pytest.mark.parametrize("line", ["release it anyway", "liberar assim mesmo", "cancel the request"])
def test_a_reply_that_says_another_choice_of_the_card_is_no_answer(tree, tmp_path, monkeypatch, line):
    path, card = waiting(tree, IMPLEMENT_REPLY + "\n\n" + MISSING)
    monkeypatch.setattr(st.load("messaging_bridge").Bridge, "say", lambda self, project, chat, text: None)
    _texts, reply = phoned(path, card, tmp_path, monkeypatch, "en", {"buttons": True, "documents": True})
    reply(line)
    assert ops.pending(path, card["id"])["status"] == "open"


SHORTEST = 1600      # the shortest message of the providers


@pytest.mark.parametrize("caps", [{"documents": True}, {"documents": False}])
@pytest.mark.parametrize("line", [MISSING, "Left undone: " + "a long part, " * 200])
def test_a_cut_card_still_ends_with_what_is_missing(caps, line):
    cards, operations = st.load("messaging_cards"), st.load("operations")
    note = phrases.en("STEP_LEFT_A_PART")
    item = {"id": 7, "kind": "review", "title": "eng-implement: draft with questions", "actions": ["released"],
            "body": f"{note}\n\n" + "What was done. " * 400 + f"\n\n{line}\n\nChange set: 1 file(s), 0 removed", "payload": {"left_line": line}}
    built = cards.build("Invented", item, {"buttons": True, "max_buttons": 3, "max_text": SHORTEST, **caps}, None, operations=operations)
    text = built["message"]["text"]
    assert len(text) <= SHORTEST and note in text
    kept = text[text.index("Left undone: "):]
    assert kept.startswith(line if line == MISSING else line[:400]) and "What was done" not in kept
    assert (phrases.en("WHOLE") if caps["documents"] else phrases.en("CUT")) in kept
    plain = cards.build("Invented", {**item, "payload": {}}, {"buttons": True, "max_buttons": 3, "max_text": SHORTEST, **caps}, None, operations=operations)
    assert "Left undone" not in plain["message"]["text"]      # any other card is cut as before
    assert cards.build("Invented", {**item, "body": f"{note}\n\nHalf.\n\n{MISSING}"}, {"max_text": SHORTEST}, None, operations=operations)["message"]["text"].count("Left undone") == 1


def test_a_long_card_sent_to_a_messaging_app_says_the_note_first_and_what_is_missing_last(tree, tmp_path, monkeypatch):
    path, card = waiting(tree, "What was done.\n" * 400 + "\n" + MISSING)
    texts, _reply = phoned(path, card, tmp_path, monkeypatch, "pt-BR", {"buttons": True, "documents": True, "max_text": SHORTEST})
    text = next(t for t in texts if phrases.text("STEP_LEFT_A_PART", {"language": "pt-BR"}) in t)
    assert len(text) <= SHORTEST and text.index("What was done.") < text.index(MISSING) and "What was done." not in text[text.index(MISSING):]
    assert "Change set" not in text      # it was cut: the list of files comes after the reply


SENTENCE = "I will write Left undone: the card at the end."
LONG = "Left undone: " + "one more part, " * 45 + "and the last"      # over LEFT_LINE_MAX, under the shortest message
FILLER = "More words. " * 500
CHANGED = "Change set: 500 file(s), 0 removed" + "".join(f"\n- src/file_{n}.py" for n in range(500))


def card_text(body: str, line: str, documents: bool) -> str:
    cards, operations = st.load("messaging_cards"), st.load("operations")
    item = {"id": 7, "kind": "review", "title": "eng-implement: draft with questions", "actions": ["released"], "body": body, "payload": {"left_line": line}}
    text = cards.build("Invented", item, {"buttons": True, "max_buttons": 3, "max_text": SHORTEST, "documents": documents}, None, operations=operations)["message"]["text"]
    assert len(text) <= SHORTEST
    return text


def stored(reply: str, after: str = "") -> tuple:
    """The body and the line of the card of such a reply, as ops_task_run writes them."""
    text, line = endings.shown(reply)
    return "\n\n".join(part for part in (phrases.en("STEP_LEFT_A_PART"), text, after) if part), line


@pytest.mark.parametrize("documents", [True, False])
@pytest.mark.parametrize("name, reply, after", [
    ("early", "Half.\nLeft undone: the card\n\n" + FILLER, ""),
    ("in a sentence", SENTENCE + "\n" + FILLER + "\n\nLeft undone: the card", ""),
    ("in a sentence, cut before the end", "Half. " + SENTENCE + " " + FILLER + "\n\nLeft undone: the card", ""),
    ("markup", "**Left undone**: the card\n" + FILLER, ""),
    ("long, cut before it", FILLER + "\n\n" + LONG, ""),
    ("long, cut in half", "x" * 500 + "\n\n" + LONG, CHANGED),
    ("short, cut in half", "x" * 900 + "\n\nLeft undone: " + "a part " * 40, CHANGED),
    ("long, cut in the files", "Half.\n\n" + LONG, CHANGED),
    ("short, cut in the files", "Half.\n\nLeft undone: the card", CHANGED),
])
def test_a_cut_card_shows_the_line_exactly_once(documents, name, reply, after):
    body, line = stored(reply, after)
    text = card_text(body, line, documents)
    whole = [row for row in text.split("\n") if row.startswith("Left undone: ")]
    assert len(whole) == 1, text
    if "in a sentence" not in name:      # the words inside a sentence are the reply's own
        assert text.count("Left undone: ") == 1, text
    assert whole[0] == line or (len(line) > 500 and line.startswith(whole[0][:-1]))


def test_a_step_whose_draft_passes_is_not_told_that_the_work_stopped(tree):
    (tree["tree"] / "flows" / "p-passes.json").write_text(json.dumps({"flow": "p-passes", "title": "p-passes", "tasks": [
        {"key": "one", "skill": IMPLEMENT, "title": "one", "text": "do it.", "depends_on": [], "draft_passes": True},
        {"key": "two", "skill": "demo-code", "title": "two", "text": "do it.", "depends_on": ["one"]}]}))
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    (tree["adapter"] / f"{IMPLEMENT}.1.reply").write_text(IMPLEMENT_REPLY + "\n\n" + MISSING)
    path, request = start(tree, "p-passes")
    go(path)
    ctx = ops_core.context(path)
    card = next(p for p in ops_core._stored(ctx, ctx["store"].pending_list, "resolved") if p["title"].startswith(IMPLEMENT))
    assert card["payload"]["ending"] == "draft_with_questions" and states(path, request)["one"] == "done"
    assert note_of(card) == ["STEP_LEFT_A_PART_MAY_PASS"] and "stopped" not in phrases.en("STEP_LEFT_A_PART_MAY_PASS")


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_a_step_whose_draft_passes_says_what_is_missing_where_the_mode_makes_it_wait(tree, tmp_path, monkeypatch, language):
    (tree["tree"] / "flows" / "p-passes.json").write_text(json.dumps({"flow": "p-passes", "title": "p-passes", "tasks": [
        {"key": "one", "skill": IMPLEMENT, "title": "one", "text": "do it.", "depends_on": [], "draft_passes": True}]}))
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    (tree["adapter"] / f"{IMPLEMENT}.1.reply").write_text(IMPLEMENT_REPLY + "\n\n" + MISSING)
    path, _request = start(tree, "p-passes", mode=None)      # every step waits for the person
    ops.run_next(path)
    card = opened(path)[0]
    assert (card["payload"]["ending"], note_of(card)) == ("draft_with_questions", ["STEP_LEFT_A_PART_MAY_PASS"])
    texts, reply = phoned(path, card, tmp_path, monkeypatch, language, {"buttons": True, "documents": True})
    assert phrases.text("STEP_LEFT_A_PART_MAY_PASS", {"language": language}) in texts[-1]
    reply("Write the check too.")
    assert ops.pending(path, card["id"])["resolution"] == "answered"


def test_a_step_whose_draft_passes_keeps_the_note_when_it_still_waits(tree):
    (tree["tree"] / "flows" / "p-passes.json").write_text(json.dumps({"flow": "p-passes", "title": "p-passes", "tasks": [
        {"key": "one", "skill": IMPLEMENT, "title": "one", "text": "do it.", "depends_on": [], "draft_passes": True}]}))
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    (tree["adapter"] / f"{IMPLEMENT}.1.reply").write_text(UNREAD["a question in prose"])
    path, _request = start(tree, "p-passes")
    go(path)
    card = opened(path)[0]
    assert card["payload"]["ending"] == "unclassified" and note_of(card) == ["STEP_LEFT_A_PART"]


# text that belongs to the line: (the reply, the last line of the card's text)
BELONGS = {
    "a list right below": ("Half.\n\nLeft undone: these parts\n- the hook\n- the card", "Left undone: these parts"),
    "a list after a blank line": ("Half.\n\nLeft undone: these parts\n\n1. the hook\n2. the card", "Left undone: these parts"),
    "a colon and its list": ("Half.\n\nLeft undone: these:\n\nthe hook and the card.", "Left undone: these:"),
    "a more indented line": ("Half.\n\nLeft undone: the check\n\n    the maximum is not agreed", "Left undone: the check"),
    "a wrapped sentence": ("Half.\n\nLeft undone: the check, which needs\nthe maximum from you.", "Left undone: the check, which needs"),
    "words after it": ("Half.\nLeft undone: the card\nMore words.", "Left undone: the card"),
}


@pytest.mark.parametrize("name", BELONGS)
def test_a_line_with_text_of_its_own_below_is_not_moved(name):
    reply, line = BELONGS[name]
    assert endings.shown(reply) == (f"{reply}\n\n{line}", line)


@pytest.mark.parametrize("documents", [True, False])
@pytest.mark.parametrize("name", BELONGS)
def test_a_cut_card_of_such_a_reply_still_ends_with_the_line(documents, name):
    reply, line = BELONGS[name]
    body, said = stored(reply + "\n\n" + FILLER)
    rows = card_text(body, said, documents).split("\n")
    assert line in rows and "More words." not in "\n".join(rows[len(rows) - rows[::-1].index(line):])      # the last of them is the end of the reply's text
