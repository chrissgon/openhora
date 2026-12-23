"""What a line may act on (LINE-ONCE-2, issue 1404): only what was open when it arrived (runtime/plan_confirm.py `arrive`, `seen`, `settle`; runtime/pending_items.py `close`, `reopen`, `pop_open`, `renew`; the
rows of runtime/ops_turn.py that read `extras["moment"]`). The question "Shall I go ahead?" is closed to every OK from the moment a newer line of its sender arrives; it opens again only by its id, once, for
the last line that came, and unchanged. Over the REAL operations layer on the stand-in tree; offline, invented names. The same over the messaging bridge: test_line_once_plan.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_line_moment.py
"""
from __future__ import annotations

import datetime

import pytest

import standin_tree as st
from test_ops_natural import KEY, stored, with_senders, world  # noqa: F401

drafts = st.load("drafts")
event_lookup = st.load("event_lookup")
item_refs = st.load("item_refs")
natural = st.load("natural")
ops_core = st.load("ops_core")
ops_file_read = st.load("ops_file_read")
ops_natural = st.load("ops_natural")
ops_say = st.load("ops_say")
ops_todo = st.load("ops_todo")
ops_turn = st.load("ops_turn")
pending_items = st.load("pending_items")
phrases = st.load("phrases")
plan_confirm = st.load("plan_confirm")

ME, OTHER = KEY["owner"], KEY["asker"]
LINE = "stop task {n}"


@pytest.fixture(autouse=True)
def clean():
    pending_items.clear()
    drafts.clear()
    yield
    pending_items.clear()
    drafts.clear()


@pytest.fixture
def project(world):  # noqa: F811
    with_senders(world)
    return world["path"]


def asks(project, n=5, sender=ME) -> dict:
    """The sender is asked "Shall I go ahead?" about task `n`: what the question's Yes button carries."""
    extras = {}
    plan_confirm.ask(project, ops_core.context(project), "stop-task", {"task_id": n}, LINE.format(n=n), sender, extras)
    return {k: extras["plan_confirm"][k] for k in ("item", "sha256")}


def alive(project, sender=ME):
    return (plan_confirm.live(project, sender) or {}).get("id")


# --- the plan a line finds ------------------------------------------------------------------------------------------------------------------------


def test_an_ok_takes_nothing_from_the_moment_a_newer_line_arrives(project):
    yes = asks(project)
    moment = plan_confirm.arrive(project, ME, "what do you think of the sea")
    assert moment["plan"] == yes["item"] and "sea" not in repr(moment), "never the line"
    assert plan_confirm.take(project, ME, yes) is None and plan_confirm.reading(project, ME, yes)
    assert plan_confirm.seen(project, ME, moment)["id"] == yes["item"], "the line itself still reads it: it may be a correction"
    assert plan_confirm.settle(moment) is True and alive(project) is None
    assert plan_confirm.settle(moment) is False, "told once"
    assert plan_confirm.take(project, ME, yes) is None and not plan_confirm.reading(project, ME, yes)


def test_a_line_that_keeps_the_plan_opens_it_again_once(project):
    yes = asks(project)
    moment = plan_confirm.arrive(project, ME, "yes")
    assert plan_confirm.settle(moment, keep=True) is False and not plan_confirm.reading(project, ME, yes)
    second = plan_confirm.arrive(project, ME, "another line")
    assert plan_confirm.settle(moment, keep=True) is False
    assert plan_confirm.reading(project, ME, yes) and plan_confirm.take(project, ME, yes) is None, "the first line's word was used: it opens nothing twice"
    plan_confirm.settle(second, keep=True)
    assert plan_confirm.take(project, ME, yes)["id"] == yes["item"]


def test_an_earlier_line_does_not_open_a_plan_that_a_later_line_closed(project):
    yes = asks(project)
    first, second = plan_confirm.arrive(project, ME, "yes"), plan_confirm.arrive(project, ME, "no, not that one")
    plan_confirm.settle(first, keep=True)
    assert plan_confirm.take(project, ME, yes) is None and plan_confirm.reading(project, ME, yes)
    assert plan_confirm.settle(second) is True and alive(project) is None


def test_a_plan_that_changed_since_is_not_opened(project):
    yes = asks(project)
    moment = plan_confirm.arrive(project, ME, "yes")
    plan_confirm.live(project, ME)["state"].update(args={"task_id": 9}, sha256="0" * 64)
    assert plan_confirm.settle(moment, keep=True) is True and alive(project) is None
    assert plan_confirm.take(project, ME, yes) is None


@pytest.mark.parametrize("keep", [False, True])
def test_a_line_neither_sees_nor_ends_nor_opens_a_newer_plan(project, keep):
    asks(project, 5)
    moment = plan_confirm.arrive(project, ME, "a line that waits")
    newer = asks(project, 6)
    assert plan_confirm.seen(project, ME, moment) is None
    assert plan_confirm.settle(moment, keep=keep) is False and alive(project) == newer["item"]
    late = plan_confirm.arrive(project, ME, "a later line")
    plan_confirm.settle(moment, keep=keep)
    assert plan_confirm.reading(project, ME, newer) and late["plan"] == newer["item"], "and it does not open what a later line closed"


def test_a_line_that_came_before_the_plan_leaves_it_alone(project):
    moment = plan_confirm.arrive(project, ME, "a line that came first")
    yes = asks(project)
    assert moment["plan"] is None and plan_confirm.settle(moment) is False
    assert plan_confirm.take(project, ME, yes)["id"] == yes["item"]


def test_nobody_but_the_sender_closes_or_ends_the_plan(project):
    mine, theirs = asks(project, 5, ME), asks(project, 5, OTHER)
    moment = plan_confirm.arrive(project, OTHER, "a line of the other person")
    assert moment["plan"] == theirs["item"] and plan_confirm.settle(moment) is True
    assert alive(project, OTHER) is None and plan_confirm.take(project, ME, mine)["id"] == mine["item"]


def test_a_plan_past_its_time_is_nothing_a_line_finds(project, monkeypatch):
    asks(project)
    now = pending_items.clock()
    monkeypatch.setattr(pending_items, "clock", lambda: now + plan_confirm.PLAN_TTL + 1)
    assert plan_confirm.arrive(project, ME, "a late line")["plan"] is None


# --- one line, delivered twice ---------------------------------------------------------------------------------------------------------------------


def test_the_line_of_the_plan_delivered_twice_ends_nothing_and_the_two_questions_are_one_plan(project):
    yes = asks(project)
    moment = plan_confirm.arrive(project, ME, "  stop   task 5 ")
    assert moment["same"] and plan_confirm.take(project, ME, yes) is None, "closed while it is read, as for any line"
    again = asks(project)
    assert again == yes, "the same call: the first question's button and the second's name one plan"
    assert plan_confirm.settle(moment) is False
    assert plan_confirm.take(project, ME, yes)["id"] == yes["item"] and plan_confirm.take(project, ME, again) is None, "and it runs once"


def test_the_second_delivery_that_came_before_the_first_was_answered_asks_the_same_plan(project):
    moment = plan_confirm.arrive(project, ME, LINE.format(n=5))
    yes = asks(project)
    assert asks(project) == yes and plan_confirm.settle(moment) is False and alive(project) == yes["item"]


def test_asking_the_same_again_does_not_open_a_plan_a_later_line_closed(project):
    yes = asks(project)
    plan_confirm.arrive(project, ME, LINE.format(n=5))
    later = plan_confirm.arrive(project, ME, "no, wait")
    assert asks(project) == yes and plan_confirm.take(project, ME, yes) is None and later["plan"] == yes["item"]


# --- a no ends the plan it was said to -----------------------------------------------------------------------------------------------------------


def test_a_drop_by_id_leaves_every_other_plan(project):
    old, new = asks(project, 5), asks(project, 6)
    assert plan_confirm.drop(project, ME, old["item"]) is False and alive(project) == new["item"]
    theirs = asks(project, 5, OTHER)
    assert plan_confirm.drop(project, ME, theirs["item"]) is False and alive(project, OTHER) == theirs["item"]
    assert plan_confirm.drop(project, ME, new["item"]) is True and alive(project) is None


# --- the rows of code ------------------------------------------------------------------------------------------------------------------------------


def moment_of(project, line, **more) -> dict:
    return {**plan_confirm.arrive(project, ME, line), "question": None, **more}


def rows(world, said, moment, names=ops_turn.WALKED_SKIPS):  # noqa: F811
    return ops_turn.dispatch_rows(names, world["path"], ops_core.context(world["path"]), said, "messaging", None, ME, {"moment": moment})


def test_a_bare_word_answers_the_plan_it_found_and_never_a_newer_one(world, project):  # noqa: F811
    asks(project, 5)
    said_no, said_yes = moment_of(project, "no"), moment_of(project, "yes")
    newer = asks(project, 6)
    for word, moment in (("no", said_no), ("yes", said_yes)):
        assert rows(world, word, moment)[0] == phrases.text("PLAN_GONE", world["ctx"]["cfg"])
        assert alive(project) == newer["item"]
    assert rows(world, "no", moment_of(project, "no"))[0] == phrases.text("PLAN_DROPPED", world["ctx"]["cfg"]) and alive(project) is None


def test_a_bare_word_that_found_no_plan_is_not_the_answer_of_one_that_came_after(world, project):  # noqa: F811
    moment = moment_of(project, "no")
    newer = asks(project, 6)
    assert rows(world, "no", moment) is None and alive(project) == newer["item"]


def test_a_draft_that_came_after_the_line_is_neither_answered_nor_dropped(world, project):  # noqa: F811
    moment = moment_of(project, "no", draft=None)
    drafts.put("messaging", ME, {"kind": "remind", **natural._draft("time", "one", "remind me", "call the bank")}, "remind")
    assert rows(world, "no", moment, ("draft-answer",)) is None and drafts.get("messaging", ME) is not None
    held = moment_of(project, "no", draft=drafts.get("messaging", ME))
    rows(world, "a line about something else", held, ("draft-answer",))
    assert drafts.get("messaging", ME) is None, "the one the line found is dropped by any other line, as before"


def test_a_list_that_came_after_the_line_is_neither_counted_nor_ended_by_it(world, project):  # noqa: F811
    ctx, came = ops_core.context(project), datetime.datetime.now(datetime.timezone.utc)
    later = came + datetime.timedelta(seconds=5)
    for module, more in ((event_lookup, {"op": "event-cancel", "start": None, "shown": [], "more": False, "positional": False}), (ops_file_read, {"purpose": "read"}), (ops_todo, {})):
        module._LISTS[module._slot(ctx, "messaging", ME)] = {"at": later, "items": [("s", 1, "x")], "seen": 0, "pending": 0, **more}
        module.begin_turn(ctx, "messaging", ME, came)
        assert module._LISTS[module._slot(ctx, "messaging", ME)]["seen"] == 0
    assert rows(world, "2", moment_of(project, "2"), ("event-list-number", "file-list-number")) is None
    for module in (event_lookup, ops_file_read, ops_todo):
        assert module._LISTS[module._slot(ctx, "messaging", ME)]["seen"] == 0, "it waits for the next line"
        module.begin_turn(ctx, "messaging", ME, later)
        assert module._LISTS.pop(module._slot(ctx, "messaging", ME))["seen"] == 1
    item_refs._LISTED[item_refs._listed_key(ctx, ME)] = {"at": 20.0, "seen": 0}
    item_refs._MAIL_LISTED[item_refs._listed_key(ctx, ME)] = {"at": 20.0, "seen": 0}
    for moment, seen in ((10.0, 0), (20.0, 1)):
        item_refs.begin_turn(ctx, "messaging", ME, moment)
        assert item_refs._LISTED[item_refs._listed_key(ctx, ME)]["seen"] == item_refs._MAIL_LISTED[item_refs._listed_key(ctx, ME)]["seen"] == seen
    item_refs._LISTED.clear()
    item_refs._MAIL_LISTED.clear()


# --- the router's question -----------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def routed(monkeypatch):
    """What reaches the planning agent: the question each line was taken for."""
    seen = []
    monkeypatch.setattr(ops_say, "_say_route", lambda *a, answer_to=None, **k: seen.append(answer_to) or ("routed", None, None, True, None))
    return seen


def go(world, said, moment, open_now, monkeypatch, **extras):  # noqa: F811
    monkeypatch.setattr(ops_say, "_open_question", lambda ctx, channel, sender=None: open_now)
    return ops_turn.dispatch(world["path"], ops_core.context(world["path"]), said, "messaging", None, ME, {"moment": moment, **extras})[0]


def test_a_line_answers_the_question_that_waited_when_it_came(world, project, routed, monkeypatch):  # noqa: F811
    go(world, "the second market", moment_of(project, "x", question=7), 7, monkeypatch)
    assert routed == [7]


@pytest.mark.parametrize("open_now", [None, 8])
def test_a_retry_whose_question_is_gone_gets_one_sentence_and_no_run(world, project, routed, monkeypatch, open_now):  # noqa: F811
    moment = moment_of(project, "x", question=7, walked=True, answers=7)
    assert go(world, "the second market", moment, open_now, monkeypatch) == phrases.text("QUESTION_GONE", world["ctx"]["cfg"]) and routed == []


@pytest.mark.parametrize("open_now", [None, 8])
def test_a_word_alone_whose_question_is_gone_starts_no_run_and_a_sentence_is_a_new_request(world, project, routed, monkeypatch, open_now):  # noqa: F811
    assert go(world, "no", moment_of(project, "no", question=7), open_now, monkeypatch) == phrases.text("QUESTION_GONE", world["ctx"]["cfg"]) and routed == []
    go(world, "which market first", moment_of(project, "x", question=7), open_now, monkeypatch)
    assert routed == [None], "a new request, and never the answer to the question that came after it"


def test_a_line_that_came_before_the_question_is_a_new_request(world, project, routed, monkeypatch):  # noqa: F811
    go(world, "which market first", moment_of(project, "x"), 8, monkeypatch)
    assert routed == [None]


def test_a_walked_line_meets_no_row_of_code_again(world, project, routed, monkeypatch):  # noqa: F811
    met = []
    for name in ops_turn.WALKED_SKIPS:
        monkeypatch.setitem(ops_turn.ROWS, name, lambda *a, _name=name: met.append(_name))
    go(world, "no", moment_of(project, "no", walked=True, answers=None), None, monkeypatch)
    assert met == [] and routed == [None]
    go(world, "a line", moment_of(project, "a line"), None, monkeypatch)
    assert sorted(met) == sorted(ops_turn.WALKED_SKIPS)


# --- the answer and the queue, in one write ------------------------------------------------------------------------------------------------------


def test_a_message_and_a_cursor_are_written_together_or_not_at_all(world):  # noqa: F811
    ctx = world["ctx"]
    store, conn = ctx["store"], ctx["conn"]
    store.cursor_set(conn, "demo:queue", "[1]")
    store.message_add(conn, conversation="project", role="assistant", text="done", cursor=("demo:queue", "[]"))
    assert store.cursor_get(conn, "demo:queue") == "[]" and [m["text"] for m in stored(world)] == ["done"]
    for bad in ({"run_id": 999}, {"task_id": 999}, {"cursor": ("demo:queue", "x" * 100_000)}):
        with pytest.raises(store.StoreError):
            store.message_add(conn, **{"conversation": "project", "role": "assistant", "text": "late", "cursor": ("demo:queue", "[2]"), **bad})
        assert store.cursor_get(conn, "demo:queue") == "[]" and [m["text"] for m in stored(world)] == ["done"]
