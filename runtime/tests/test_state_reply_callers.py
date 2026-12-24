"""REFUSAL-NOTE-3 (#1391): each caller of the short answer about the state says who hears it, so a messaging app never reads the type and the place of an error nobody expected.

Offline, over the real operations world of test_ops_natural.py; the two reads the answer is made of are stand-ins. One test for each caller: without its `channel`, that test fails.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_state_reply_callers.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from plan_confirm_kit import ASKER, OFF, OWNER, PROF, SENDER_LIST, accept, ok_of, op, ops, ops_natural, ops_say, operations, phrases, rig, say, world  # noqa: F401  (fixtures)

PLACE = "ValueError at step_x.py:12"
ASKED = "como estamos?"


@pytest.fixture
def failed(rig, monkeypatch):  # noqa: F811
    """The project has one task that met an error nobody expected."""
    task = {"id": 2, "title": "Post", "state": "failed", "note": phrases.text("RUN_UNEXPECTED", rig.cfg, error=PLACE)}
    monkeypatch.setattr(ops, "status", lambda project, **_: {"requests": [{"id": 1, "title": "Posts", "state": "planned", "tasks": [task]}], "held": []})
    monkeypatch.setattr(ops, "progress", lambda project, **_: {"progress": {"waiting_for_you": []}})
    rig.says["text"] = op("status")      # on a messaging app the model reads the line and names the read (conversation package 3)
    return rig


def plain(rig, reply):  # noqa: F811
    assert phrases.phone("RUN_UNEXPECTED_SHORT", rig.cfg).rstrip(".") in reply and "ValueError" not in reply and "step_x" not in reply


def test_the_answer_after_the_ok(failed):
    plain(failed, say(failed, OWNER, ASKED, plan_ok=ok_of(say(failed, OWNER, ASKED)))["reply"])


def test_the_answer_at_once_to_a_sender_who_is_not_asked(failed):
    out = say(failed, OFF, ASKED)
    assert "plan_confirm" not in out
    plain(failed, out["reply"])


@pytest.mark.parametrize("name", ["status", "progress"])
def test_the_read_the_router_chose(failed, name):
    ctx = {"cfg": failed.cfg, "project": failed.world["path"]}
    plain(failed, ops_natural._read(failed.world["path"], ctx, name, operations.by_name(name), {}, "messaging", OWNER))


def test_the_answer_to_a_line_no_flow_does(failed, monkeypatch):
    plain(failed, direct_turn(failed, monkeypatch))


def test_a_sender_who_only_talks_is_not_told_the_state(failed, monkeypatch):
    accept(failed.world["path"], policies={**PROF, "asker": {"groups": ["talk"]}}, messaging={"senders": SENDER_LIST})
    channels = ops.config(failed.world["path"])["channels"]
    assert [operations.permitted(name, "messaging", channels, None, ASKER) for name in ("say", "status")] == [True, False]
    reply = direct_turn(failed, monkeypatch, ASKER)
    assert reply.startswith(phrases.text("PHONE_NOT_ALLOWED", failed.cfg)) and "Posts" not in reply and phrases.phone("RUN_UNEXPECTED_SHORT", failed.cfg)[:30] not in reply


def test_a_sender_who_lost_the_right_before_the_ok_is_not_told_the_state(failed, monkeypatch):
    asked = say(failed, OWNER, ASKED)
    permitted = operations.permitted
    monkeypatch.setattr(ops_say.operations, "permitted", lambda name, *a, **k: name != "status" and permitted(name, *a, **k))
    assert say(failed, OWNER, ASKED, plan_ok=ok_of(asked))["reply"] == phrases.text("PHONE_NOT_ALLOWED", failed.cfg)


def direct_turn(failed, monkeypatch, sender=OWNER):
    """What a phone is told when the router has nothing to propose."""
    path = failed.world["path"]
    ctx = ops_say.core.context(path)
    monkeypatch.setattr(ops, "request", lambda project, text, **_: {"request": 1})
    monkeypatch.setattr(st.load("ops_requests"), "_route_request", lambda ctx, request_id, held=False: {"kind": "direct", "next": None, "run_id": None})
    monkeypatch.setattr(ops_say, "_planning_may_start", lambda ctx: (True, ""))
    monkeypatch.setattr(ops_say, "_close_by_code", lambda *a: None)
    return ops_say._say_route(path, ctx, "what is the plan?", 10**9, "messaging", sender=sender, extras={})[0]
