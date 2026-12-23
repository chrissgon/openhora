"""Offline tests of what providers/messenger/whatsapp-cloud.py says of a message Meta accepted and then did not deliver (CLOUD-FAILED): the events
`undelivered` and `delivered`, with Meta's code and never a chat, a number or a text. The codes are the ones Meta's page names (read 2026-12-23).

Run: uv run --with pytest==9.1.1 pytest providers/messenger/tests/test_whatsapp_cloud_undelivered.py
"""
from __future__ import annotations

import importlib.util
import json
import time

import pytest

import whatsapp_cloud_kit as kit
from whatsapp_cloud_kit import BSUID, NOW, PERSON, Opener, Rig, envelope, plain, text_message, wc

OTHER = "5511911111111"


@pytest.fixture
def rig(tmp_path):
    made = []

    def make(**options):
        made.append(Rig(tmp_path / str(len(made)), **options).start())
        return made[-1]
    (tmp_path / "0").mkdir()
    (tmp_path / "1").mkdir()
    yield make
    for r in made:
        r.stop()


def failed(wamid, *codes):
    return {"id": wamid, "status": "failed", "recipient_id": PERSON, "errors": [{"code": c, "title": "planted-title", "error_data": {"details": PERSON}} for c in codes]}


def tell(r, *statuses):
    assert r.post(envelope(statuses=list(statuses)))[0] == 200


def went(r, wamid, chat=PERSON, at=NOW):
    r.listener.sender.remember_sent(wamid, chat, at)


def undelivered(r):
    return r.out.events("undelivered")


def test_every_known_code_goes_out_with_its_cause_and_nothing_else(rig):
    r = rig()
    for n, (code, cause) in enumerate(sorted(wc.CAUSE_OF_CODE.items())):
        went(r, f"wamid.{n}")
        tell(r, failed(f"wamid.{n}", code))
        assert undelivered(r)[-1] == {"event": "undelivered", "code": code, "cause": cause}
    assert len(undelivered(r)) == len(wc.CAUSE_OF_CODE)
    assert wc.CAUSE_OF_CODE[131042] == "payment" and 131047 not in wc.CAUSE_OF_CODE
    said = json.dumps(r.out.lines) + "".join(r.logs)
    assert PERSON not in said and "planted-title" not in said and "wamid" not in said


def test_the_causes_are_the_ones_the_record_knows_with_the_same_reach():
    path = kit.SCRIPT.parents[2] / "runtime" / "messaging_delivery.py"
    spec = importlib.util.spec_from_file_location("delivery_for_the_provider_test", path)
    delivery = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(delivery)
    assert set(wc.CAUSE_OF_CODE.values()) | {"unknown"} == set(delivery.CAUSES)
    assert set(wc.CAUSES_FOR_EVERYONE) == {c for c, (everyone, _) in delivery.CAUSES.items() if everyone}


@pytest.mark.parametrize("errors, code", [([{"code": 987654}], 987654), ([], None), ("x", None), ([{"code": "131042"}], None), ([{"code": True}, {"code": 131026}], 131026)])
def test_an_unknown_code_goes_out_as_it_is_and_a_failure_with_no_code_too(rig, errors, code):
    r = rig()
    went(r, "wamid.A")
    tell(r, {"id": "wamid.A", "status": "failed", "errors": errors})
    [event] = undelivered(r)
    assert event["code"] == code and event["cause"] == wc.CAUSE_OF_CODE.get(code, "unknown")


def test_a_message_of_another_process_is_ignored_and_a_repeated_status_is_told_once(rig):
    r = rig()
    tell(r, failed("wamid.ELSE", 131042), {"id": "wamid.ELSE", "status": "delivered"})
    assert undelivered(r) == [] and r.out.events("delivered") == []
    went(r, "wamid.A")
    tell(r, failed("wamid.A", 131042), failed("wamid.A", 131042))
    tell(r, failed("wamid.A", 131042))
    assert len(undelivered(r)) == 1


def test_the_closed_window_works_as_before_and_is_no_undelivered(rig):
    r = rig()
    went(r, "wamid.A")
    tell(r, failed("wamid.A", 131047))
    assert kit.wait_for(lambda: r.opener.of_type("template"), 5)
    assert undelivered(r) == []


def test_a_failed_status_that_comes_before_the_answer_of_its_send_is_not_lost(rig):
    r = rig(opener=Opener([("messages", lambda call: tell(held[0], failed("wamid.FAST", held[1])) or {"messages": [{"id": "wamid.FAST"}]})]))
    held = [r, 131042]
    r.store.note_inbound(PERSON, NOW)
    assert r.ask(1, PERSON, plain("hello"))["ok"] is True
    assert [e["code"] for e in undelivered(r)] == [131042]


def test_a_closed_window_that_comes_before_the_answer_of_its_send_closes_it(rig):
    answers = iter(["wamid.FAST", "wamid.TEMPLATE"])

    def rule(call):
        wamid = next(answers)
        if wamid == "wamid.FAST":
            tell(r, failed(wamid, 131047))
        return {"messages": [{"id": wamid}]}
    r = rig(opener=Opener([("messages", rule)]))
    r.store.note_inbound(PERSON, NOW)
    r.ask(1, PERSON, plain("hello"))
    assert kit.wait_for(lambda: r.opener.of_type("template"), 5) and undelivered(r) == []


def test_a_closed_window_whose_send_is_answered_between_the_two_looks_closes_it(rig):
    r = rig()
    real = r.listener.hook.sent_info
    looks = []

    def look(wamid):
        looks.append(wamid)
        if len(looks) == 1:
            went(r, wamid)
            return None
        return real(wamid)
    r.listener.hook.sent_info = look
    tell(r, failed("wamid.A", 131047))
    assert kit.wait_for(lambda: r.opener.of_type("template"), 5) and undelivered(r) == []


def test_a_message_that_arrives_before_the_answer_of_its_send_ends_the_failure(rig):
    r = rig()
    went(r, "wamid.1", at=NOW + 1)
    tell(r, failed("wamid.1", 131042), {"id": "wamid.2", "status": "delivered"})
    assert r.out.events("delivered") == []
    went(r, "wamid.2", at=NOW + 2)
    assert r.out.events("delivered") == [{"event": "delivered", "still": []}]


def test_the_held_statuses_are_bounded(rig):
    r = rig()
    for n in range(wc.EARLY_MAX + 50):
        r.listener.hook.status({"id": f"wamid.d{n}", "status": "delivered"})
    assert len(r.listener.sender.outcomes.early_arrived) == wc.EARLY_MAX and r.listener.sender.outcomes.early == {}
    for n in range(wc.EARLY_MAX + 50):
        r.listener.hook.status(failed(f"wamid.{n}", 131042))
    assert len(r.listener.sender.outcomes.early) == wc.EARLY_MAX


def test_the_reminder_template_that_fails_is_told_of(rig):
    r = rig()                                        # nobody wrote: the window is closed, so the send is deferred and the template goes out
    assert r.ask(1, PERSON, plain("hello"))["kind"] == "deferred"
    tell(r, failed("wamid.OUT2" if r.opener.count > 1 else "wamid.OUT1", 131042))
    assert [e["cause"] for e in undelivered(r)] == ["payment"]


@pytest.mark.parametrize("state", ["delivered", "read"])
def test_a_later_message_that_arrives_ends_the_failure_and_an_earlier_one_or_a_sent_status_does_not(rig, state):
    r = rig()
    for wamid, at in (("1", 1), ("2", 2), ("3", 3), ("3b", 3), ("4", -500)):      # 3b: a second part of the same send; 4: the clock stepped back
        went(r, f"wamid.{wamid}", at=NOW + at)
    tell(r, failed("wamid.3", 131042))
    tell(r, {"id": "wamid.4", "status": "sent"})
    assert r.out.events("delivered") == []
    tell(r, {"id": "wamid.2", "status": state}, {"id": "wamid.3b", "status": state})
    assert [e["still"] for e in r.out.events("delivered")] == [[131042]], "the first one of a process is told, and it says what still fails"
    tell(r, {"id": "wamid.4", "status": state})
    assert [e["still"] for e in r.out.events("delivered")] == [[131042], []]
    tell(r, {"id": "wamid.4", "status": "read"})
    assert len(r.out.events("delivered")) == 2, "nothing is said while nothing changes"


def test_a_failure_of_one_person_ends_only_with_a_message_to_that_person(rig):
    r = rig()
    went(r, "wamid.1", at=NOW + 1)
    went(r, "wamid.2", OTHER, at=NOW + 2)
    went(r, "wamid.3", at=NOW + 3)
    tell(r, failed("wamid.1", 131026), {"id": "wamid.2", "status": "delivered"})
    assert r.out.events("delivered")[-1] == {"event": "delivered", "still": [131026]}
    tell(r, {"id": "wamid.3", "status": "delivered"})
    assert r.out.events("delivered")[-1] == {"event": "delivered", "still": []}


def test_a_failure_of_the_account_ends_with_a_message_to_anyone(rig):
    r = rig()
    went(r, "wamid.1", at=NOW + 1)
    went(r, "wamid.2", OTHER, at=NOW + 2)
    tell(r, failed("wamid.1", 131042), {"id": "wamid.2", "status": "delivered"})
    assert r.out.events("delivered") == [{"event": "delivered", "still": []}]


def test_a_person_known_by_two_names_is_one_person(rig):
    r = rig()
    r.post(envelope([text_message()]))               # the number learns the pair of the two ids
    went(r, "wamid.1", BSUID, at=NOW + 1)
    went(r, "wamid.2", PERSON, at=NOW + 2)
    tell(r, failed("wamid.1", 131026), {"id": "wamid.2", "status": "delivered"})
    assert r.out.events("delivered") == [{"event": "delivered", "still": []}]


def test_a_failed_message_is_not_sent_again(rig):
    r = rig()
    r.store.note_inbound(PERSON, NOW)
    r.ask(1, PERSON, plain("hello"))
    tell(r, failed("wamid.OUT2" if r.opener.count > 1 else "wamid.OUT1", 131042))
    assert undelivered(r)
    time.sleep(0.1)
    assert len(r.opener.sent()) == 1
