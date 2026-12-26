"""Two requests in one message, one a quick question and the other one that gets no plan (issue #1474): the person reads the quick
answer and then the question or the sentence that says what cannot be done. The stand-in project of test_simple_route_runs.py,
whose stand-in lab answers the light router's calls, so no model runs. Offline; invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_two_requests_one_message.py
"""
from __future__ import annotations

import pytest

import phrase_kit as pk
import standin_tree as st
from test_chat import tree as chat_tree  # noqa: F401  (the fixtures)
from test_router_question_phone import OWNER, POLICIES, accept
from test_sender_profiles import OWNER_KEY
from test_simple_route_runs import said, world  # noqa: F401  (a fixture)

ops = st.load("ops")
ops_core = st.load("ops_core")
ops_say = st.load("ops_say")
phrases = st.load("phrases")

PT = {"language": "pt-BR"}
ANSWER = "Mugs sell best to other studios."
ITEMS = {"question": "which mug sells best", "other": "the code"}
ORDERS = [("question", "other"), ("other", "question")]
ORDER_IDS = ["question-first", "question-second"]
CHANNELS = ["phone", "page", "terminal"]
ASK = said("ask", text="Which country?", recommended="Yours")
NONE = said("none")
QUESTION = said("question")


def message(order) -> str:
    return "For the studio:\n\n" + "\n".join(f"- {ITEMS[kind]}" for kind in order)


def allow_phone(world, language=None) -> None:
    keys = {"policies": POLICIES, "channels": {"messaging": "staff"},
            "messaging": {"senders": {"telegram": [{"id": OWNER, "policy": "owner"}]}, "notices": "text"}}
    accept(world["path"], language=language, **keys) if language else accept(world["path"], **keys)


def say(world, channel, line):
    if channel == "phone":
        return ops.say(world["path"], line, channel="messaging", sender=OWNER_KEY)
    return ops.say(world["path"], line, channel={"page": "page", "terminal": "chat"}[channel])


def load(world, order, other, answers=(ANSWER,)) -> None:
    world["lab"].load([QUESTION if kind == "question" else other for kind in order], third=list(answers))


def state(world, request_id) -> str:
    return ops_core.context(world["path"])["store"].task_get(ops_core.context(world["path"])["conn"], request_id)["state"]


def only_request(world) -> int:
    """The id of the one request of the test: a phone's reply to a cancelled one carries no id."""
    ctx = ops_core.context(world["path"])
    [found] = [t["id"] for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] is None]
    return found


def open_questions(world) -> list:
    return [p for p in ops.pending(world["path"])["pending"] if p["kind"] == "question"]


def stored(world) -> list:
    return ops.conversation(world["path"])["messages"]


@pytest.mark.parametrize("channel", CHANNELS)
@pytest.mark.parametrize("order", ORDERS, ids=ORDER_IDS)
def test_the_answer_then_the_question(world, order, channel):
    allow_phone(world)
    load(world, order, ASK)
    out = say(world, channel, message(order))
    text = out["reply"]
    assert text.startswith(ANSWER + "\n\n"), text
    assert "Which country?" in text and text.index(ANSWER) < text.index("Which country?")
    key = "ASK_NEXT_PHONE" if channel == "phone" else "ASK_NEXT"
    pk.assert_said(text.rsplit("\n\n", 1)[1], key)
    assert not pk.said(text.rsplit("\n\n", 1)[1], "PHONE_NOT_UNDERSTOOD")
    assert state(world, out["request_id"]) == "requested"
    [found] = open_questions(world)
    assert found["id"] == out["pending_id"]
    assert ops.pending(world["path"], found["id"])["body"] == "Q1: Which country? Recommended: Yours"


@pytest.mark.parametrize("channel", CHANNELS)
@pytest.mark.parametrize("order", ORDERS, ids=ORDER_IDS)
def test_the_answer_then_what_was_not_found(world, order, channel):
    allow_phone(world)
    load(world, order, NONE)
    out = say(world, channel, message(order))
    parts = out["reply"].split("\n\n")
    number = order.index("other") + 1
    assert parts[0] == ANSWER
    pk.assert_said(parts[1], "PHONE_NOT_PLANNED", n=number, item=ITEMS["other"])
    if channel == "phone":
        pk.assert_said(parts[2], "PHONE_NOT_UNDERSTOOD")
        assert len(parts) == 3 and state(world, only_request(world)) == "cancelled" and open_questions(world) == []
    else:
        request = out["request_id"]
        pk.assert_said(parts[2], "BODY_NOT_NAMED", request=request)
        assert parts[3] == phrases.text("NOT_NAMED_NEXT", None, request=request,
                                        route=ops_core._command("route", world["path"], request_id=request, flow="<name>"))
        assert len(parts) == 4 and state(world, request) == "requested" and len(open_questions(world)) == 1


@pytest.mark.parametrize("channel", ["phone", "page"])
def test_the_next_line_answers_that_question(world, channel):
    allow_phone(world)
    load(world, ORDERS[0], ASK)
    asked = say(world, channel, message(ORDERS[0]))
    assert ops.pending(world["path"], asked["pending_id"])["body"] == "Q1: Which country? Recommended: Yours"
    load(world, ORDERS[0], said("demo-writes"))
    answered = say(world, channel, "Portugal.")
    assert answered["request_id"] == asked["request_id"]
    assert ops.pending(world["path"], answered["pending_id"])["kind"] == "plan"
    assert ops.pending(world["path"], asked["pending_id"])["answer"] == "Portugal."


@pytest.mark.parametrize("other", [ASK, NONE], ids=["ask", "none"])
def test_a_queued_list_tells_its_answer(world, other):
    load(world, ORDERS[0], other)
    request = ops.request(world["path"], message(ORDERS[0]))["request"]
    with ops_core._route_lock(ops_core.context(world["path"])["cfg"]):
        assert ops.route(world["path"], request, channel="page")["queued"] is True
    before = len(stored(world))
    assert ops.route_queued(world["path"])["routed"] == "route"
    [told] = stored(world)[before:]
    assert told["role"] == "assistant" and told["task_id"] == request and told["run_id"]
    assert told["text"].startswith(ANSWER + "\n\n")
    assert ("Which country?" in told["text"]) == (other == ASK)
    assert ops_say._queue_read(ops_core.context(world["path"])) == []


@pytest.mark.parametrize("channel", ["phone", "page"])
def test_two_asks_are_numbered_and_both_shown(world, channel):
    allow_phone(world)
    world["lab"].load([ASK, said("ask", text="Which city?", recommended="Theirs")])
    out = say(world, channel, "For the studio:\n\n- the market\n- the code")
    body = ops.pending(world["path"], out["pending_id"])["body"]
    assert body == "Q1: Which country? Recommended: Yours\nQ2: Which city? Recommended: Theirs"
    assert "Which country?" in out["reply"] and "Which city?" in out["reply"]


@pytest.mark.parametrize("channel", ["phone", "page"])
def test_an_answer_and_a_skill_that_cannot_run_yet(world, channel):
    allow_phone(world)
    (world["tree"] / "skills" / "demo-writes" / "evals" / "runtime-manifest.json").unlink()
    load(world, ORDERS[0], said("demo-writes"))
    out = say(world, channel, message(ORDERS[0]))
    parts = out["reply"].split("\n\n")
    assert parts[0] == ANSWER
    pk.assert_said(parts[1], "PHONE_NOT_PLANNED", n=2, item=ITEMS["other"])
    pk.assert_said(parts[2], "BODY_CANNOT_YET", request=only_request(world))
    assert not any(pk.said(part, "PHONE_NOT_UNDERSTOOD") for part in parts)


@pytest.mark.parametrize("channel", ["phone", "page"])
def test_the_line_of_a_skill_that_cannot_run_keeps_its_reason_beside_a_question(world, channel):
    allow_phone(world)
    (world["tree"] / "skills" / "demo-writes" / "evals" / "runtime-manifest.json").unlink()
    world["lab"].load([QUESTION, ASK, said("demo-writes")], third=[ANSWER])
    out = say(world, channel, "For the studio:\n\n- which mug sells best\n- the market\n- the code")
    parts = out["reply"].split("\n\n")
    assert parts[0] == ANSWER
    assert parts[1] == phrases.text("PHONE_NOT_PLANNED", None, n=3, item="the code") + " " + phrases.text("TITLE_CANNOT_YET") + "."
    assert "Which country?" in out["reply"]


def test_a_phone_reads_the_quick_answer_without_a_fence_or_a_skill_s_name(world):
    allow_phone(world)
    raw = "```\nUse core-orchestrator for that.\n```"
    load(world, ORDERS[0], NONE, answers=(raw,))
    shown = say(world, "phone", message(ORDERS[0]))["reply"]
    assert "```" not in shown and "core-orchestrator" not in shown and "for that." in shown


def test_the_phone_says_it_in_portuguese(world):
    allow_phone(world, language="pt-BR")
    load(world, ORDERS[0], NONE)
    out = say(world, "phone", message(ORDERS[0]))
    parts = out["reply"].split("\n\n")
    assert parts == [ANSWER, phrases.text("PHONE_NOT_PLANNED", PT, n=2, item=ITEMS["other"]), phrases.text("PHONE_NOT_UNDERSTOOD", PT)]
    assert parts[1] != phrases.text("PHONE_NOT_PLANNED", None, n=2, item=ITEMS["other"])
