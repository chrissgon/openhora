"""What a line may act on (LINE-ONCE-2, issue 1404): only what was open when it arrived (runtime/plan_confirm.py `arrive`, `seen`, `settle`; runtime/pending_items.py `close`, `release`, `pop_open`, `put_over`; the
rows of runtime/ops_turn.py that read `extras["moment"]`). The question "Shall I go ahead?" is closed to every OK from the moment a newer line of its sender arrives; it opens again only when every
line that came has kept it. Over the REAL operations layer on the stand-in tree; offline, invented names. The same over the messaging bridge: test_line_once_plan.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_line_moment.py
"""
from __future__ import annotations

import datetime
import threading

import pytest

import standin_tree as st
from test_ops_natural import KEY, stored, with_senders, world  # noqa: F401

drafts = st.load("drafts")
event_lookup = st.load("event_lookup")
line_received = st.load("line_received")
item_refs = st.load("item_refs")
natural = st.load("natural")
ops_core = st.load("ops_core")
ops_file_read = st.load("ops_file_read")
ops_interpret = st.load("ops_interpret")
ops_natural = st.load("ops_natural")
ops_say = st.load("ops_say")
ops_todo = st.load("ops_todo")
ops_turn = st.load("ops_turn")
pending_items = st.load("pending_items")
phrases = st.load("phrases")
plan_confirm = st.load("plan_confirm")
route_pass = st.load("route_pass")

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
    assert plan_confirm.settle(moment, keep=True) is False and plan_confirm.settle(moment) is False
    assert plan_confirm.reading(project, ME, yes) and plan_confirm.take(project, ME, yes) is None, "the first line's word was used: it opens nothing, and ends nothing, twice"
    plan_confirm.settle(second, keep=True)
    assert plan_confirm.take(project, ME, yes)["id"] == yes["item"]


def test_the_person_is_told_once_that_a_line_ended_the_plan(project):
    asks(project)
    moment = moment_of(project, "a line")
    assert plan_confirm.line_ended(moment) is True and plan_confirm.line_ended(moment) is False


def test_an_earlier_line_does_not_open_a_plan_that_a_later_line_closed(project):
    yes = asks(project)
    first, second = plan_confirm.arrive(project, ME, "yes"), plan_confirm.arrive(project, ME, "no, not that one")
    plan_confirm.settle(first, keep=True)
    assert plan_confirm.take(project, ME, yes) is None and plan_confirm.reading(project, ME, yes)
    assert plan_confirm.settle(second) is True and alive(project) is None


def test_a_later_line_does_not_open_a_plan_that_an_earlier_line_still_holds(project):
    yes = asks(project)
    first, second = plan_confirm.arrive(project, ME, "no, make it task 6"), plan_confirm.arrive(project, ME, LINE.format(n=5))
    plan_confirm.settle(second, keep=True)
    assert plan_confirm.take(project, ME, yes) is None and plan_confirm.reading(project, ME, yes)
    assert plan_confirm.settle(first) is True and alive(project) is None


def test_a_plan_changed_in_memory_is_taken_by_no_ok(project):
    yes = asks(project)
    moment = plan_confirm.arrive(project, ME, "yes")
    plan_confirm.live(project, ME)["state"].update(args={"task_id": 9})
    plan_confirm.settle(moment, keep=True)
    assert plan_confirm.take(project, ME, yes) is None


def test_an_ok_accepted_before_a_line_takes_the_plan_that_the_line_ended_and_one_given_after_takes_nothing(project):
    yes = asks(project)
    first = {**yes, "accepted": plan_confirm.accept(project, ME, yes)}
    moment = plan_confirm.arrive(project, ME, "a line")
    assert first["accepted"] and plan_confirm.accept(project, ME, yes) is None and plan_confirm.take(project, ME, yes) is None
    assert plan_confirm.settle(moment) is False, "the plan is the OK's: nobody is told that it ended"
    assert plan_confirm.accept(project, ME, yes) is None and plan_confirm.take(project, ME, {**yes, "accepted": "invented"}) is None
    assert plan_confirm.take(project, ME, first)["id"] == yes["item"] and plan_confirm.take(project, ME, first) is None


def test_an_ok_that_is_given_back_leaves_no_plan_that_a_line_ended_meanwhile(project):
    yes = asks(project)
    ok = {**yes, "accepted": plan_confirm.accept(project, ME, yes)}
    plan_confirm.settle(plan_confirm.arrive(project, ME, "a line"))
    plan_confirm.give_back(ok)
    assert alive(project) is None and plan_confirm.take(project, ME, ok) is None


def test_a_plan_asked_again_keeps_its_accepted_ok_and_the_moment_its_first_question_was_shown(project):
    yes = asks(project)
    plan_confirm.shown(project, ME, yes["item"], 100.0)
    ok = {**yes, "accepted": plan_confirm.accept(project, ME, yes)}
    assert asks(project) == yes
    plan_confirm.shown(project, ME, yes["item"], 200.0)
    with line_received.hold(150.0):
        moment = ops_turn.line_arrived(project, ME, "no")
    assert not plan_confirm.unseen(moment), "it answers the first question, which was there"
    assert plan_confirm.take(project, ME, yes) is None and plan_confirm.take(project, ME, ok)["id"] == yes["item"]


def test_an_accepted_ok_takes_its_plan_beside_a_newer_one_and_never_an_old_one(project, monkeypatch):
    yes = asks(project)
    ok = {**yes, "accepted": plan_confirm.accept(project, ME, yes)}
    newer = asks(project, 6)
    assert alive(project) == newer["item"] and plan_confirm.take(project, ME, ok)["state"]["args"] == {"task_id": 5} and alive(project) == newer["item"]
    ok = {**newer, "accepted": plan_confirm.accept(project, ME, newer)}
    now = pending_items.clock()
    monkeypatch.setattr(pending_items, "clock", lambda: now + plan_confirm.PLAN_TTL + 1)
    assert plan_confirm.take(project, ME, ok) is None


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


@pytest.mark.parametrize("keep", [False, True])
def test_a_line_that_came_before_the_question_was_asked_again_neither_answers_nor_ends_it(world, project, keep):  # noqa: F811
    asks(project)
    early, again = moment_of(project, "no"), plan_confirm.arrive(project, ME, LINE.format(n=5))
    yes = asks(project)
    plan_confirm.settle(again)
    assert plan_confirm.seen(project, ME, early) is None
    assert rows(world, "no", early)[0] == phrases.text("PLAN_GONE", world["ctx"]["cfg"])
    assert plan_confirm.settle(early, keep=keep) is False and plan_confirm.take(project, ME, yes)["id"] == yes["item"]


def test_the_plan_knows_every_line_it_was_asked_for_whatever_words_it_keeps(project):
    """An answer to "which account?" makes a plan that keeps the words of the first line: it is the answer that the platform may deliver twice."""
    arrived = plan_confirm.arrive(project, ME, "the one from work")
    extras = {"moment": arrived}
    plan_confirm.ask(project, ops_core.context(project), "stop-task", {"task_id": 5}, LINE.format(n=5), ME, extras)
    assert plan_confirm.arrive(project, ME, "the one from work")["same"] is True
    asks(project)
    assert all(plan_confirm.arrive(project, ME, line)["same"] for line in ("the one from work", LINE.format(n=5)))
    assert plan_confirm.arrive(project, ME, "another")["same"] is False


def test_two_deliveries_at_once_are_one_plan(project):
    together, made = threading.Barrier(8), []

    def one():
        together.wait(30)
        made.append(asks(project)["item"])
    threads = [threading.Thread(target=one) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert len(made) == 8 and set(made) == {alive(project)}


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


LISTS = [(event_lookup, {"op": "event-cancel", "start": None, "shown": [], "more": False, "positional": False}), (ops_file_read, {"purpose": "read"}), (ops_todo, {})]


def test_a_list_that_came_after_the_line_is_neither_read_nor_counted_by_it(world, project):  # noqa: F811
    """Also when a newer line was counted since: the order of what came decides, not how many lines the list has seen."""
    ctx = ops_core.context(project)
    moment = moment_of(project, "2", n=line_received.tick())
    listed = {}
    for module, more in LISTS:
        listed[module] = module._LISTS[module._slot(ctx, "messaging", ME)] = {"at": datetime.datetime.now(datetime.timezone.utc), "items": [("s", 1, "x")], "seen": 0, "pending": 0, "n": line_received.tick(), **more}
    key = item_refs._listed_key(ctx, ME)
    listed["mail"] = item_refs._MAIL_LISTED[key] = {"at": item_refs.LISTED_CLOCK(), "seen": 0, "n": line_received.tick()}
    listed["source"] = item_refs._LISTED[key] = {"at": item_refs.LISTED_CLOCK(), "seen": 0, "n": line_received.tick(), "source": "s", "version": 1, "ids": None}
    try:
        ops_turn.begin(ctx, "messaging", ME, moment)
        assert {record["seen"] for record in listed.values()} == {0}
        ops_turn.begin(ctx, "messaging", ME, moment_of(project, "/status", n=line_received.tick()))
        assert {record["seen"] for record in listed.values()} == {1}
        now = ops_natural._clock()
        with line_received.line(moment["n"]):
            assert event_lookup._live(ctx, ME, now) is None and ops_file_read._live(ctx, "messaging", ME) is None and ops_todo._live(ctx, "messaging", ME) is None
            assert item_refs.mail_list_on_screen(ctx, "messaging", ME) is False
        with line_received.line(line_received.tick()):
            assert item_refs.mail_list_on_screen(ctx, "messaging", ME) is True and ops_todo._live(ctx, "messaging", ME) is listed[ops_todo]
        ops_turn.begin(ctx, "messaging", ME, moment_of(project, "again", n=line_received.tick(), walked=True, answers=None))
        assert {record["seen"] for record in listed.values()} == {1}, "a line is counted once, however many times it is tried"
    finally:
        for module, _ in LISTS:
            module._LISTS.clear()
        item_refs._LISTED.clear()
        item_refs._MAIL_LISTED.clear()


def test_the_rows_of_a_line_read_in_its_place_in_the_order(world, project, routed, monkeypatch):  # noqa: F811
    seen = []
    monkeypatch.setitem(ops_turn.ROWS, "event-list-number", lambda *a: seen.append(line_received.after({"n": 7})))
    for n in (6, 8, None):
        go(world, "a line", moment_of(project, "a line", n=n), None, monkeypatch)
    assert seen == [True, False, False] and line_received.after({"n": 10 ** 9}) is False


def test_what_was_open_when_a_line_arrived(world, project, monkeypatch):  # noqa: F811
    ctx, yes = ops_core.context(project), asks(project)
    drafts.put("messaging", ME, {"kind": "remind", **natural._draft("time", "one", "remind me", "call the bank")}, "remind")
    monkeypatch.setattr(ops_say, "_open_question", lambda ctx, channel, sender=None: 7)
    first, second = ops_turn.arrived(project, ctx, ME, "a line"), ops_turn.arrived(project, ctx, ME, "a line")
    assert first["plan"] == yes["item"] and first["draft"] is drafts.get("messaging", ME) and first["question"] == 7 and first["n"] < second["n"]
    monkeypatch.setattr(ops_say, "may_talk", lambda *a: False)
    assert ops_turn.arrived(project, ctx, ME, "a line")["question"] is None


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


def leg(world, said, moment, open_now, monkeypatch, **extras):  # noqa: F811
    """The decide leg of a line: the frame of the pass it is handed back with."""
    passes = []
    monkeypatch.setattr(route_pass, "issue", lambda project, sender, line, frame: passes.append(frame) or "pass")
    with pytest.raises(ops_say.ToAgent):
        go(world, said, moment, open_now, monkeypatch, decide=True, **extras)
    return passes[0]


@pytest.mark.parametrize("line", ["no", "the second market"])
def test_a_line_that_no_model_read_carries_the_question_it_answers_to_its_second_leg(world, project, routed, monkeypatch, line):  # noqa: F811
    moment = moment_of(project, line, question=7)
    assert leg(world, line, moment, 7, monkeypatch) == "answer" and moment["answers"] == 7
    assert go(world, line, dict(moment), 8, monkeypatch) == phrases.text("QUESTION_GONE", world["ctx"]["cfg"]) and routed == []
    go(world, line, moment, 7, monkeypatch)
    assert routed == [7]


def test_a_line_the_model_read_as_new_answers_no_question_on_its_second_leg(world, project, routed, monkeypatch):  # noqa: F811
    moment = moment_of(project, "which market first", question=7)
    assert leg(world, "which market first", moment, 7, monkeypatch, frame="new") == "new" and moment["answers"] is None
    go(world, "which market first", moment, 7, monkeypatch)
    assert routed == [None]


def test_a_word_alone_whose_question_is_gone_before_its_first_leg_is_handed_to_nobody(world, project, routed, monkeypatch):  # noqa: F811
    assert go(world, "no", moment_of(project, "no", question=7), None, monkeypatch, decide=True) == phrases.text("QUESTION_GONE", world["ctx"]["cfg"]) and routed == []


@pytest.mark.parametrize("walked", [{}, {"walked": True, "answers": 7}])
def test_a_draft_made_since_does_not_take_the_answer_from_the_question_that_still_waits(world, project, routed, monkeypatch, walked):  # noqa: F811
    moment = moment_of(project, "yes", question=7, draft=None, **walked)
    drafts.put("messaging", ME, {"kind": "remind", **natural._draft("time", "one", "remind me", "call the bank")}, "remind")
    go(world, "yes", moment, 7, monkeypatch)
    assert routed == [7] and drafts.get("messaging", ME) is not None


def test_a_no_said_with_a_draft_open_is_not_told_that_the_question_is_gone(world, project, routed, monkeypatch):  # noqa: F811
    """The person may have said it to the draft, which still waits: it is not a word whose question ended."""
    drafts.put("messaging", ME, {"kind": "remind", **natural._draft("time", "one", "remind me", "call the bank")}, "remind")
    out = go(world, "no", moment_of(project, "no", question=7, draft=drafts.get("messaging", ME)), 8, monkeypatch)
    assert out != phrases.text("QUESTION_GONE", world["ctx"]["cfg"])


def test_a_try_that_reached_the_router_is_a_walked_line(world, project, routed, monkeypatch):  # noqa: F811
    moment = moment_of(project, "the second market", question=7)
    go(world, "the second market", moment, 7, monkeypatch)
    assert moment["walked"] is True and moment["answers"] == 7


def test_a_word_is_not_said_to_an_ended_plan_when_a_question_waited_too(world, project, routed, monkeypatch):  # noqa: F811
    asks(project)
    moment = moment_of(project, "no", question=7)
    plan_confirm.settle(moment)
    go(world, "no", moment, 7, monkeypatch)
    assert routed == [7]


# --- the interpreter's row -----------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def read(monkeypatch):
    """The plan the interpreter was shown for each line it read."""
    shown = []
    monkeypatch.setattr(ops_interpret, "turn", lambda project, ctx, said, sender, extras: shown.append((extras.get("plan_frame") or {}).get("id")) or ("read", None, None, False, None))
    return shown


def test_the_model_is_shown_the_plan_the_line_found_and_no_newer_one(world, project, read, monkeypatch):  # noqa: F811
    old = asks(project, 5)
    moment = moment_of(project, "no, task 7")
    assert go(world, "no, task 7", moment, None, monkeypatch, deferred=True) == "read" and read == [old["item"]]
    asks(project, 6)
    go(world, "no, task 7", moment, None, monkeypatch, deferred=True)
    assert read[1:] == [None]


def test_the_line_of_a_plan_delivered_twice_is_asked_again_by_code_and_no_model_reads_it(world, project, read, monkeypatch):  # noqa: F811
    """A correction read twice would find that it changes nothing, and undo the plan it made."""
    yes, extras = asks(project), {}
    ctx = ops_core.context(project)
    asked = plan_confirm.ask(project, ctx, "stop-task", {"task_id": 5}, LINE.format(n=5), ME, extras)
    moment = moment_of(project, LINE.format(n=5))
    extras = {"moment": moment, "deferred": True}
    monkeypatch.setattr(ops_say, "_open_question", lambda ctx, channel, sender=None: None)
    monkeypatch.setitem(ops_turn.ROWS, "tier-1-form", lambda *a: None)
    assert ops_turn.dispatch(project, ctx, LINE.format(n=5), "messaging", None, ME, extras)[0] == asked and read == []
    assert extras["plan_confirm"]["item"] == yes["item"] and extras["interpreted"] is True and extras["stored"] == phrases.text("PLAN_STORED", ctx["cfg"])
    plan_confirm.settle(moment)
    assert plan_confirm.take(project, ME, yes)["id"] == yes["item"]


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


def test_nothing_is_written_when_the_second_half_of_the_write_fails(world, monkeypatch):  # noqa: F811
    store, conn = world["ctx"]["store"], world["ctx"]["conn"]
    store.cursor_set(conn, "demo:queue", "[1]")

    def broken(*a):
        raise RuntimeError("invented fault")
    monkeypatch.setattr(store, "_cursor_write", broken)
    with pytest.raises(RuntimeError, match="invented fault"):
        store.message_add(conn, conversation="project", role="assistant", text="done", cursor=("demo:queue", "[]"))
    assert stored(world) == [] and store.cursor_get(conn, "demo:queue") == "[1]"
