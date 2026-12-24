"""Tests of the limit of a person's text where an operation takes it (INBOUND-TEXT-CAP, #1070): `request`, `answer` and the person's own line of `remind`. At the limit
nothing changes; one character past it the text is refused with the sentence, before anything reads or stores it. Offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_person_text_shells.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_reminders import PROFILES, SENDER, THIRD, accept, case, world  # noqa: F401  (the project with listed senders and its clock)

ops = st.load("ops")
ops_core = st.load("ops_core")
natural = st.load("natural")
person_text = st.load("person_text")
turn_gate = st.load("turn_gate")

LIMIT = person_text.DEFAULT
AT, PAST = "a" * LIMIT, "a" * (LIMIT + 1)


def requests(world) -> int:  # noqa: F811
    return len(ops.status(world.path)["requests"])


def refused(call, way):
    with pytest.raises(ops_core.OpsError) as e:
        call()
    assert e.value.code == 2 and str(e.value) == person_text.sentence({"why": "long", "n": LIMIT + 1, "max": LIMIT}, None, way)
    assert "aaaa" not in str(e.value), "the text is never repeated"


def test_a_request_past_the_limit_is_refused_and_not_stored(world):  # noqa: F811
    before = requests(world)
    refused(lambda: ops.request(world.path, PAST), "project")
    refused(lambda: ops.request(world.path, PAST, flow="no-such-flow"), "project")
    assert requests(world) == before
    assert ops.request(world.path, AT)["state"] == "requested" and requests(world) == before + 1


@pytest.mark.parametrize("channel,way", [(None, "project"), ("page", "project")])
def test_an_answer_past_the_limit_is_refused_before_its_decision_is_read(world, channel, way):  # noqa: F811
    refused(lambda: ops.answer(world.path, 999, PAST, channel=channel), way)
    with pytest.raises(ops_core.OpsError) as e:
        ops.answer(world.path, 999, AT, channel=channel)
    assert "999" in str(e.value), "at the limit the answer goes on, to the decision that does not exist"


def test_an_answer_from_a_messaging_app_is_told_what_can_be_done_there(world):  # noqa: F811
    accept(world.path, policies={**PROFILES, "staff": [*PROFILES["staff"], "answer"]})
    refused(lambda: ops.answer(world.path, 999, PAST, channel="messaging", sender=SENDER), "parts")


def test_a_reminders_line_past_the_limit_is_never_read(world, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(natural, "understand", lambda *a, **k: calls.append("understand") or {"cancel": True})
    monkeypatch.setattr(turn_gate, "complete_reminder", lambda *a, **k: calls.append("complete") or {"cancel": True})
    say = lambda text, **k: ops.remind(world.path, said=text, how="command", channel="messaging", sender=SENDER, **k)  # noqa: E731
    refused(lambda: say(PAST), "parts")
    refused(lambda: say(PAST, draft={"need": "when"}), "parts")
    assert calls == []
    assert say(AT)["cancel"] and say(AT, draft={"need": "when"})["cancel"] and calls == ["understand", "complete"]


def test_a_sender_with_no_right_to_reminders_is_told_that_and_not_the_length(world):  # noqa: F811
    with pytest.raises(ops_core.OpsError) as e:
        ops.remind(world.path, said=PAST, how="command", channel="messaging", sender=f"telegram:{THIRD}")
    assert str(LIMIT) not in str(e.value).replace(",", "")


def test_an_answer_is_measured_with_the_line_it_completes(world, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(turn_gate, "complete_reminder", lambda *a, **k: calls.append("complete") or {"cancel": True})
    draft = {"need": "week", "line": "next week " + "9 " * 2000}      # 4,010 characters
    long = "monday " + "9 " * 2500
    assert ops.remind(world.path, said=long, how="command", channel="messaging", sender=SENDER, draft=draft) == {"declined": True} and calls == []
    assert ops.remind(world.path, said="monday", how="command", channel="messaging", sender=SENDER, draft=draft)["cancel"] and calls == ["complete"]
