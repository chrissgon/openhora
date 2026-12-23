"""The setting of the conversation (package 1b, issue #1071; limit L63): the project's key, the owner's acceptance of the route's terms, `/conversation`, and what a person meets when it is closed.

The worlds are those of the entry replay (entry_kit.open_world): the real operations layer and bridge, a stand-in model that counts its calls, fictional names. The real functions of
`conversation`, which conftest.py and the worlds replace, are put back here.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_conversation_setting.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

import standin_tree as st

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import conversation  # noqa: E402
import entry_kit as ek
import natural
import old_claim
import operations
import ops
import ops_config
import ops_conversation
import ops_core
import ops_natural
import phrases
import plan_confirm
import project_config
import turn_gate
from test_ask import accept, write_config

shell_kit = st.load("shell_kit")
REAL = {name: getattr(conversation, name) for name in ("accepted", "items", "choice_off")}      # read at import, before any fixture replaces them
OWNER_KEY = ek.OWNER_KEY
LINE = "me conta como foi a semana"      # validate: allow english-only -- a fictional free line in Portuguese
CONV = "conversation="


def scenario(sender="owner", prestate="none"):
    return {"id": "conv.1", "channel": "messaging", "platform": "buttons", "sender": sender, "prestate": prestate, "text": "x", "reply_to": None, "forwarded": False, "kind": "text", "action": None}


@pytest.fixture
def world(tmp_path, monkeypatch):
    made = []

    def build(sender="owner", policies=None):
        if policies is not None:
            monkeypatch.setattr(ek, "PROFILES", policies)
        w = ek.open_world(scenario(sender), tmp_path, monkeypatch)
        for name, function in REAL.items():
            monkeypatch.setattr(conversation, name, function)
        made.append(w)
        return w
    yield build
    for w in made:
        w.close()


def say(w, text, sender=ek.OWNER, **more):
    """The line as the messaging app delivers it; returns what was sent to the chat for it."""
    before = len(w.b.sent())
    update = {"update_id": 5, "sender": sender, "chat": sender, "private": True, "text": text, "action": None, "action_ref": None, "reply_to": None, **more}
    w.b.bridge.handle(update)
    ek.settle(w)
    return [m["message"]["text"] for m in w.b.sent()[before:]]


def ctx(w):
    return ops_core.context(w.path)


def sentence(w, key, **fields):
    return phrases.text(key, ctx(w)["cfg"], **fields)


def pre(w, monkeypatch, name):
    """A pre-state of the entry replay, built as `run_scenario` builds it."""
    monkeypatch.setattr(natural, "understand", old_claim.understand)
    w.model.setup = True
    ek.PRESTATE_FUNCTIONS[name](w)
    ek.settle(w)
    w.model.setup = False


def forget_acceptance(w):
    """A project accepted before this package: it has no record of the conversation."""
    found = ctx(w)
    found["store"].cursor_set(found["conn"], conversation.RECORD, '{"v":1,"routes":[]}')


def stored(w):
    return ops.conversation(w.path) if hasattr(ops, "conversation") else []


# --- the key of runtime.json --------------------------------------------------------------------------------------------------------------------------


def test_the_key_is_on_when_absent_and_closed_to_anything_else():
    assert operations.CONVERSATION_DEFAULT == "on"
    assert project_config._conversation({"default": "off"}) == "off"
    for bad in ({"default": "maybe"}, {}, {"default": "on", "more": 1}, "on", None, True):
        with pytest.raises(project_config.ConfigError):
            project_config._conversation(bad)
    assert conversation.project_on({"conversation": "off"}) is False and conversation.project_on({}) is True


# --- the terms, the record and the widening -----------------------------------------------------------------------------------------------------------

ROW = {"id": "or-deepseek-v4.1-flash", "kind": "http", "upstream_model": "m", "retention": "r", "zdr": False}


def test_the_digest_of_the_terms_changes_with_a_term_and_not_with_a_technical_field():
    base = conversation.terms_digest(ROW, "s")
    assert len(base) == conversation.DIGEST
    for name in ("upstream_model", "retention", "kind", "zdr"):
        assert conversation.terms_digest({**ROW, name: "other"}, "s") != base, name
    assert conversation.terms_digest({**ROW, "cache_breakpoint": 9, "price": 1}, "s") == base
    assert conversation.terms_digest(ROW, "t") != base


def test_a_route_whose_retention_changed_has_no_sentence_so_nothing_is_accepted():
    assert conversation.sentences({**ROW, "retention": "not the text the sentence was written from"}) is None
    assert conversation.sentences({**ROW, "id": "another-route"}) is None


def test_the_record_of_a_project_that_is_off_holds_no_route():
    assert conversation.record_text({"conversation": "off"}, "s", None) == '{"v":1,"routes":[]}'


@pytest.mark.parametrize("record", [None, "", "{", '{"v":2,"routes":["x"]}', '{"v":1,"routes":[1]}', '{"v":1,"routes":"x"}', '{"v":1,"routes":{"x":1}}', '{"v":true,"routes":["x"]}'])
def test_a_record_that_is_absent_or_not_readable_holds_nothing(record):
    assert conversation._held(record) == []


def test_the_widening_item_is_listed_until_the_record_holds_the_route(world):
    w = world()
    forget_acceptance(w)
    cfg, secret = ctx(w)["cfg"], ops_config._digest_key(ctx(w))
    listed = conversation.items(cfg, "", secret)
    assert [item["group"].startswith(CONV) for item in listed] == [True]
    assert "DeepSeek" in listed[0]["means"]
    assert conversation.items(cfg, conversation.record_text(cfg, secret, conversation.shown_row(cfg)), secret) == []
    assert conversation.items({**cfg, "conversation": "off"}, "", secret) == []
    assert conversation.items({**cfg, "messaging": {"senders": {}}}, "", secret) == []
    shown = ops.config(w.path)
    assert any(CONV in str(item) for item in shown["widening"]["items"] if isinstance(item, dict)) if isinstance(shown.get("widening"), dict) else CONV in str(shown)


def test_accept_config_asks_for_the_hash_of_the_list_and_then_writes_the_record(world):
    w = world()
    forget_acceptance(w)
    sha = ctx(w)["cfg"]["sha256"]
    with pytest.raises(ops_core.OpsError) as refused:
        ops.accept_config(w.path, sha)
    assert CONV in str(refused.value)
    assert say(w, LINE) == [sentence(w, "CONV_WAIT")] and w.model.calls == 0
    ops.accept_config(w.path, sha, widen=str(refused.value).split("--widen ")[1].split()[0])
    say(w, LINE)
    assert w.model.calls == 1, "after the acceptance the line is read"


def nobody(w, **entry):
    """The file accepted with no covered sender: no `--widen` for the conversation and no route in the record."""
    keys = {"messaging": {"senders": {"telegram": [entry or ek.OWNER]}}, "accounts": ek.ACCOUNTS}
    if entry:
        keys["policies"] = {"quiet": {"groups": ["read"]}}
    else:
        keys["channels"] = {"messaging": ["read"]}
    forget_acceptance(w)
    accept(w.path, **keys)
    assert CONV not in str(ops.config(w.path))
    found = ctx(w)
    assert found["store"].cursor_get(found["conn"], conversation.RECORD) == '{"v":1,"routes":[]}'


@pytest.mark.parametrize("group", ["talk", "interpret"])
def test_a_sender_who_gains_a_group_after_an_acceptance_with_nobody_covered_is_closed_until_the_owner_accepts(world, group):
    w = world()
    nobody(w, id=ek.OWNER, policy="quiet")
    write_config(w.path, messaging={"senders": {"telegram": [{"id": ek.OWNER, "policy": "quiet"}]}}, accounts=ek.ACCOUNTS, policies={"quiet": {"groups": ["read", "talk"] + [g for g in [group] if g != "talk"]}})
    edited = ops_core.context(w.path, check_config=False)
    assert turn_gate.conversation_state(edited, OWNER_KEY, "hello there", None) == turn_gate.WAIT
    assert CONV in str(ops.config(w.path))
    with pytest.raises(ops_core.OpsError):
        ops.accept_config(w.path, ops.config(w.path)["sha256"])


@pytest.mark.parametrize("gained", [("read", "talk"), ("read", "talk", "interpret")])
def test_a_sender_who_gains_a_group_by_the_default_of_the_channel_is_closed_until_the_owner_accepts(world, monkeypatch, gained):
    w = world()
    monkeypatch.setitem(operations.DEFAULT_POLICY, "messaging", ("read",))
    forget_acceptance(w)
    accept(w.path, messaging={"senders": {"telegram": [ek.OWNER]}}, accounts=ek.ACCOUNTS)
    assert CONV not in str(ops.config(w.path))
    monkeypatch.setitem(operations.DEFAULT_POLICY, "messaging", gained)      # as an update of the code could: the file is the accepted one
    assert turn_gate.conversation_state(ctx(w), OWNER_KEY, "hello there", None) == turn_gate.WAIT
    assert CONV in str(ops.config(w.path))
    if "interpret" in gained:
        assert say(w, LINE) == [sentence(w, "CONV_WAIT")] and w.model.calls == 0


def test_no_messaging_block_lists_nothing_and_writes_no_route(world):
    w = world()
    cfg = {**ctx(w)["cfg"], "messaging": None}
    assert conversation.items(cfg, "", "s") == [] and conversation.record_text(cfg, "s", conversation.shown_row(cfg)) is None


def test_the_record_holds_the_terms_that_were_listed_though_the_route_changes_while_the_file_is_accepted(world, monkeypatch):
    w = world()
    forget_acceptance(w)
    seen = ops.config(w.path)
    first = conversation._route_in_use(ctx(w)["cfg"])
    reads = []
    monkeypatch.setattr(conversation, "_route_in_use", lambda cfg: reads.append(1) or (first if len(reads) == 1 else dict(first, upstream_model="other/model")))
    ops.accept_config(w.path, seen["sha256"], widen=seen["widening_sha256"])
    found = ctx(w)
    secret = ops_config._digest_key(found)
    assert conversation._held(found["store"].cursor_get(found["conn"], conversation.RECORD)) == [conversation.terms_digest(first, secret)]


# --- closed: what a person meets ----------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("closed, key", [("wait", "CONV_WAIT"), ("off", "CONV_OFF_PERSON")])
def test_a_closed_conversation_answers_one_sentence_and_no_model_reads_the_line(world, closed, key):
    w = world()
    if closed == "wait":
        forget_acceptance(w)
    else:
        assert say(w, "/conversation off") == [sentence(w, "CONV_OFF_REPLY")]
    assert say(w, LINE) == [sentence(w, key)]
    assert say(w, "aprova o 12") == [sentence(w, key)], "a decision said in words decides nothing"      # validate: allow english-only -- the Portuguese line under test
    assert w.model.calls == 0
    assert say(w, "/pending") != [sentence(w, key)], "a typed command works as before"
    assert LINE not in str(ctx(w)["store"].cursor_get(ctx(w)["conn"], conversation.RECORD)) and LINE not in str(stored(w))


def test_off_wins_for_a_project_that_was_never_accepted(world):
    w = world()
    forget_acceptance(w)
    say(w, "/conversation off")
    assert say(w, LINE) == [sentence(w, "CONV_OFF_PERSON")] and w.model.calls == 0


def test_the_choice_survives_a_new_context_and_on_opens_it_again(world):
    w = world()
    say(w, "/conversation off")
    assert turn_gate.closed_state(ops_core.context(w.path), OWNER_KEY) == turn_gate.OFF_PERSON
    assert "DeepSeek" in say(w, "/conversation on")[0]
    assert turn_gate.closed_state(ops_core.context(w.path), OWNER_KEY) is None
    say(w, LINE)
    assert w.model.calls == 1


def test_a_value_or_a_store_that_cannot_be_read_is_off(world):
    w = world()
    found = ctx(w)
    found["store"].cursor_set(found["conn"], conversation.choice_key(OWNER_KEY, ops_config._digest_key(found)), "perhaps")
    assert conversation.choice_off(found, OWNER_KEY) is True
    assert conversation.choice_off({"store": None, "conn": None, "cfg": found["cfg"]}, OWNER_KEY) is True


def test_the_persons_on_never_undoes_the_projects_off(world, monkeypatch):
    w = world()
    monkeypatch.setattr(conversation, "project_on", lambda cfg: False)
    assert say(w, "/conversation on") == [sentence(w, "CONV_OFF_PROJECT")]
    assert say(w, LINE) == [sentence(w, "CONV_OFF_PROJECT")] and w.model.calls == 0


def test_a_sender_who_talks_without_interpret_has_conversation_like_any_other(world):
    """Until package 1c this sender was told the conversation was not available: nobody is newly covered before the notice exists."""
    w = world(policies={**ek.PROFILES, "owner": [g for g in ek.PROFILES["owner"] if g != "interpret"]})
    assert say(w, "/conversation")[0].startswith(sentence(w, "CONV_ON", company="x")[:20])
    say(w, LINE)
    assert w.model.calls == 1


def test_a_sender_with_neither_group_gets_the_refusal_of_talk(world):
    w = world(sender="reader")
    found = ctx(w)
    said = say(w, "/conversation off", sender=ek.READER)
    assert said and said != [sentence(w, "CONV_OFF_REPLY")]
    assert found["store"].cursor_get(found["conn"], conversation.choice_key(f"telegram:{ek.READER}", ops_config._digest_key(found))) is None


def test_a_forwarded_command_changes_nothing(world):
    w = world()
    say(w, "/conversation off", forwarded=True)
    assert turn_gate.closed_state(ctx(w), OWNER_KEY) is None


def test_a_wrong_argument_gets_the_usage_and_a_signature_under_the_command_does_not(world):
    w = world()
    assert say(w, "/conversation maybe") == [sentence(w, "CONV_USAGE")]
    assert say(w, "/conversation off\n\n-- \nAna") == [sentence(w, "CONV_OFF_REPLY")]


# --- what stays open ----------------------------------------------------------------------------------------------------------------------------------


def test_an_open_reminder_question_survives_a_refused_line(world, monkeypatch):
    w = world()
    say(w, "/conversation off")
    pre(w, monkeypatch, "reminder_draft")
    assert say(w, LINE) == [sentence(w, "CONV_OFF_PERSON")]
    said = say(w, "tomorrow 3pm")
    assert said != [sentence(w, "CONV_OFF_PERSON")], "the answer still finds the question"


def test_a_live_plan_survives_a_refused_line_and_its_yes_still_answers(world, monkeypatch):
    w = world()
    pre(w, monkeypatch, "plan_last")
    calls = w.model.calls
    say(w, "/conversation off")
    assert say(w, LINE) == [sentence(w, "CONV_OFF_PERSON")]
    assert plan_confirm.live(w.path, OWNER_KEY) is not None
    assert ops_conversation.exact_answer(w.path, OWNER_KEY, "sim")
    assert not ops_conversation.exact_answer(w.path, OWNER_KEY, "sim?")
    assert not ops_conversation.exact_answer(w.path, OWNER_KEY, "aprova o 12")      # validate: allow english-only -- the Portuguese line under test
    said = say(w, "sim")      # the sentence is now the last message, so the yes is told so (L65): code answers it and no model reads it
    assert said != [sentence(w, "CONV_OFF_PERSON")] and w.model.calls == calls


@pytest.mark.parametrize("prestate", ["event_list_shown", "file_list_shown"])
def test_a_number_after_a_list_is_answered_by_code_while_closed(world, monkeypatch, prestate):
    w = world()
    pre(w, monkeypatch, prestate)
    say(w, "/conversation off")
    calls = w.model.calls
    assert ops_conversation.exact_answer(w.path, OWNER_KEY, "2")
    assert say(w, "2") != [sentence(w, "CONV_OFF_PERSON")] and w.model.calls == calls


# --- exact answers that stay while closed -------------------------------------------------------------------------------------------------------------


def close(w, closed):
    """The current project closed to the owner: by the person's own word, or not accepted by the project's owner. Returns the key of the sentence it says."""
    if closed == "off":
        say(w, "/conversation off")
        return "CONV_OFF_PERSON"
    forget_acceptance(w)
    return "CONV_WAIT"


def add_second_project(w):
    """A second project the bridge serves, `second-shop`: a copy of the first whose own setting of the conversation is off, so its state has a sentence of its own."""
    folder = Path(w.tmp_path) / "second-shop"
    shutil.copytree(w.path, folder)
    config = Path(str(ops.config(str(folder))["path"]))
    assert folder in config.parents
    own = Path(w.tmp_path) / "second"      # its own store, data and sources: nothing the first project keeps is read here
    own.mkdir()
    changed = dict(json.loads(config.read_text(encoding="utf-8")), conversation={"default": "off"}, data_dir=str(own / "data"), store_db=str(own / "store.db"), sources_dir=str(own / "sources"))
    config.write_text(json.dumps(changed), encoding="utf-8")
    shown = ops.config(str(folder))
    ops.accept_config(str(folder), shown["sha256"], widen=shown.get("widening_sha256"))
    project = {"id": shell_kit.project_id(str(folder)), "name": "second-shop", "path": str(folder), "data_dir": str(w.world["data"])}
    w.b.bridge.everyone.append(project)
    w.b.bridge.projects.append(project)


@pytest.mark.parametrize("closed", ["off", "wait"])
def test_a_person_in_a_closed_project_can_move_to_another_in_words(world, closed):
    w = world()
    add_second_project(w)
    key = close(w, closed)
    assert say(w, LINE) == [sentence(w, key)]
    assert say(w, "muda para o projeto second-shop") == [sentence(w, "PROJECT_SET", name="second-shop")]      # validate: allow english-only -- the Portuguese line under test
    assert say(w, LINE) == [sentence(w, "CONV_OFF_PROJECT")], "the next free line gets the state of the project chosen"
    assert w.model.calls == 0


def decisions(w):
    return ops.pending(w.path)["pending"]


@pytest.mark.parametrize("closed", ["off", "wait"])
def test_a_position_past_the_end_of_the_list_on_the_screen_sends_the_list_again_while_closed(world, monkeypatch, closed):
    w = world()
    pre(w, monkeypatch, "card_list_shown")
    key, before, calls = close(w, closed), decisions(w), w.model.calls
    if closed == "off":
        pre(w, monkeypatch, "card_list_shown")      # `/conversation off` answered after the list, so the list is sent again to be the last message
        before, calls = decisions(w), w.model.calls
    listed = w.b.sent()[-1]["message"]["text"]
    assert say(w, "aprova o 12") == [listed], "the list again, not the closed sentence"      # validate: allow english-only -- the Portuguese line under test
    assert sentence(w, key) != listed
    assert decisions(w) == before and w.model.calls == calls
