"""Tests of the messaging bridge (runtime/messaging_*.py) over a stand-in operations object and a stand-in messenger
provider (runtime/tests/fixtures/messenger_standin.py, started through providers/resolve.py exactly as the real one is).
Offline: no network, no model. The channel rule and the policy against the real operations layer are in
test_messaging_policy.py; the shell is in test_messaging_shell.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging.py
"""
from __future__ import annotations

from phone_literals import PLAIN_REFUSAL  # noqa: E402

import hashlib
import json
import os
import shutil
import stat
import threading
import time

import pytest

import phrase_kit as pk
import standin_tree as st
from test_service import Standin, WAIT

ops = st.load("ops")
operations = st.load("operations")
bridge = st.load("messaging_bridge")
cards = st.load("messaging_cards")
inbound = st.load("messaging_inbound")
ledgers = st.load("messaging_ledger")
providers = st.load("messaging_provider")
shell_kit = st.load("shell_kit")

FIXTURE = st.RUNTIME / "tests" / "fixtures" / "messenger_standin.py"
SENDER = "830461975213"
OPEN_POLICY = ["read", "talk", "answer", "release", "approve-plans", "approve-acceptances", "reject-cancel", "retry"]
PLAN_HASH = "p" * 64
SECRET_TEXT = "Northwind shop launch plan, the private paragraph"


def decision(kind, number, title="Northwind shop", body=SECRET_TEXT, actions=None, **more):
    words = {"plan": ["approved", "rejected"], "acceptance": ["accepted", "rejected"], "effect": ["approved", "rejected"],
             "question": ["answered"], "review": ["answered", "released"]}[kind]
    item = {"id": number, "kind": kind, "title": title, "body": body, "status": "open", "task_id": 1, "payload": {},
            "actions": words if actions is None else actions, "created_at": "2026-10-11T10:00:00+00:00"}
    if kind == "plan":
        item["payload"] = {"plan_sha256": more.pop("plan_sha256", PLAN_HASH)}
    item.update(more)
    return item


class World:
    pass


class Fake(Standin):
    """The stand-in operations object, with a `config` that is a function of the test's state."""
    config_answer = None
    refusal_note = st.load("refusal_note")      # the bridge reads the notes of a card through the operations module, as it reads `operations`

    def config(self, project):
        with self.lock:
            self.calls.append(("config", project, {}))
        return self.config_answer(project)


@pytest.fixture
def world(tmp_path, monkeypatch):
    root = tmp_path / "bench"
    (root / "providers" / "messenger").mkdir(parents=True)
    shutil.copy(st.REPO / "providers" / "resolve.py", root / "providers" / "resolve.py")
    shutil.copy(FIXTURE, root / "providers" / "messenger" / "standin.py")
    folder = tmp_path / "standin"
    folder.mkdir()
    monkeypatch.setenv("STANDIN_DIR", str(folder))
    monkeypatch.setenv("OPENHORA_STATE_DIR", str(tmp_path / "state"))  # no test reaches the real state folder
    w = World()
    w.tmp, w.root, w.standin = tmp_path, root, folder
    w.items = {}
    w.fake = Fake(tmp_path / "data")
    w.config = {"messaging": {"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None},
                "channels": {"messaging": OPEN_POLICY}}
    w.fake.config_answer = lambda project: {"path": project, "sha256": "a" * 64, "accepted": True,
                                            "data_dir": str(tmp_path / "data"), **w.config}
    w.fake.answers["pending"] = lambda project, pending_id=None, **k: (
        w.items[pending_id] if pending_id is not None else {"pending": [dict(i) for i in w.items.values() if i["status"] == "open"]})
    w.fake.answers["say"] = {"reply": "Noted.", "request_id": 1, "pending_id": None, "ran": True, "queued": False}
    project = tmp_path / "northwind-shop"
    project.mkdir()
    w.projects = [{"id": shell_kit.project_id(str(project)), "name": "northwind-shop", "path": str(project),
                   "data_dir": str(tmp_path / "data")}]
    w.log = []
    w.make = lambda: bridge.Bridge(w.fake, w.projects, providers.Messenger("telegram", root=str(root)),
                                   ledgers.Ledger(str(tmp_path / "data"), "telegram"), "telegram", w.log.append,
                                   clock=lambda: "2026-10-11T10:00:00+00:00")
    w.bridge = w.make()

    def caps(**values):
        (folder / "caps.json").write_text(json.dumps(values))
        w.bridge.messenger._caps = None
    w.caps = caps

    def sent():
        path = folder / "sent.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    w.sent = sent
    w.texts = lambda: [s["message"]["text"] for s in sent()]
    w.cards = lambda: [s for s in sent() if s["message"]["actions"] or "·" in s["message"]["text"]]

    def say(text=None, action=None, **fields):
        update = {"update_id": 1, "sender": SENDER, "chat": SENDER, "private": True, "text": text, "action": action,
                  "action_ref": "ref-1" if action else None, "reply_to": None}
        update.update(fields)
        w.bridge.handle(update)
    w.say = say
    w.calls = lambda name: [c for c in w.fake.calls if c[0] == name]
    yield w
    # A release, a say or an answer runs in a job thread of the bridge and replies from it. A thread a test did not wait
    # for would send its reply after the test, through the provider of whichever test runs next (the provider reads
    # STANDIN_DIR when it is started), and that test would find a stranger's message in its folder.
    w.bridge.stopping.set()
    for thread in list(w.bridge.threads):
        thread.join(WAIT)


def wait_for(condition, seconds=WAIT):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return False


# --- notices: the cards --------------------------------------------------------------------------------------------


def test_a_new_plan_gets_one_card_with_approve_and_reject_and_the_same_plan_gets_none_the_next_tick(world):
    world.items[1] = decision("plan", 1)
    world.bridge.tick()
    [card] = world.sent()
    message = card["message"]
    assert card["chat"] == SENDER and message["text"].count("\n\n") >= 1
    pk.assert_said(message["text"].split("\n\n")[0], "HEADER", None, project="northwind-shop", kind="plan", id=1)
    assert SECRET_TEXT in message["text"]
    assert [a["label"] for a in message["actions"]] == ["Approve", "Reject"]
    assert all(len(a["id"].encode()) <= 64 for a in message["actions"])
    world.bridge.tick()
    assert len(world.sent()) == 1
    world.items[1] = decision("plan", 1, plan_sha256="q" * 64)  # the plan changed: a new card
    world.bridge.tick()
    assert len(world.sent()) == 2


def test_twelve_new_decisions_make_ten_cards_and_the_line_about_the_two_waiting(world):
    for number in range(1, 13):
        world.items[number] = decision("question", number, title=f"Q{number}")
    world.bridge.tick()
    sent = world.sent()
    assert len(sent) == 11 and "\n" not in sent[-1]["message"]["text"]
    pk.assert_said(sent[-1]["message"]["text"], "MORE_LINE", None, n=2)
    assert all(pk.said(s["message"]["text"].splitlines()[0], "HEADER", None, kind="question") for s in sent[:10])
    world.bridge.tick()  # the two left come now, one line is not repeated for the same number
    assert len(world.sent()) == 13


def test_notices_in_count_mode_carry_none_of_the_projects_text(world):
    world.config["messaging"]["notices"] = "count"
    world.items[1] = decision("plan", 1, title="Secret title", body="Secret body")
    world.items[2] = decision("question", 2, title="Another secret", body="Another body")
    world.bridge.tick()
    blob = json.dumps(world.sent())
    assert "Secret" not in blob and "secret" not in blob and "body" not in blob and SECRET_TEXT not in blob
    notices = [s["message"]["text"] for s in world.sent()]
    assert any(pk.said(t, "WAITS_COUNT", None, kind="plan") for t in notices) and any(pk.said(t, "WAITS_COUNT", None, kind="question") for t in notices)


def test_the_closed_default_policy_draws_no_action_and_says_where_to_act(world):
    del world.config["channels"]
    world.config["messaging"]["page_url"] = "https://page.example/open"
    world.items[1] = decision("plan", 1)
    world.items[2] = decision("question", 2)
    world.bridge.tick()
    plan, question = [s["message"] for s in world.sent()]
    assert plan["actions"] == [] and "/approve" not in plan["text"] and pk.said(plan["text"], "PAGE_LINE", None)
    assert plan["link"] == {"label": "Open the page", "url": "https://page.example/open"}
    assert question["actions"] == [] and pk.said(question["text"], "REPLY_LINE", None)
    assert not pk.said(question["text"], "PAGE_LINE", None) and question["link"] is None


def test_without_buttons_the_card_ends_with_the_words_that_decide_it_and_with_one_button_the_second_is_a_line(world):
    """S2 (limit L64): a card with no buttons ends with the words that decide it, not with a command to send (decision 233)."""
    world.caps(buttons=False)
    world.items[1] = decision("plan", 1)
    world.bridge.tick()
    [first] = world.sent()
    assert first["message"]["actions"] == []
    assert first["message"]["text"].endswith('Reply "yes" to approve or "no" to decline.')      # literal: the approval words on the last card are the text itself
    assert "/approve" not in first["message"]["text"] and "/reject" not in first["message"]["text"]
    world.caps(buttons=True, max_buttons=1)
    world.items[2] = decision("plan", 2, plan_sha256="r" * 64)
    world.bridge.tick()
    second = world.sent()[-1]["message"]
    assert [a["label"] for a in second["actions"]] == ["Approve"] and "Send /reject 2" in second["text"]
    assert "Send /approve 2" not in second["text"]


def test_a_long_text_is_cut_with_a_line_about_the_page_or_sent_as_a_document(world):
    world.caps(max_text=300, documents=False)
    world.items[1] = decision("plan", 1, body="x" * 2000)
    world.bridge.tick()
    [cut] = world.sent()
    assert len(cut["message"]["text"]) <= 300 and pk.said(cut["message"]["text"].rstrip().splitlines()[-1], "CUT", None)
    assert cut["message"]["document"] is None
    world.caps(max_text=300, documents=True)
    world.items[2] = decision("plan", 2, body="y" * 2000, plan_sha256="s" * 64)
    world.bridge.tick()
    doc = world.sent()[-1]["message"]
    assert len(doc["text"]) <= 300 and doc["document"]["text"].endswith("y" * 2000) and doc["document"]["name"] == "plan-2.txt"


def test_an_effect_card_has_no_approve_names_the_page_and_carries_no_command_and_the_link(world):
    world.config["messaging"]["page_url"] = "https://page.example/open"
    world.items[7] = decision("effect", 7, title="Pull request", payload_sha256="e" * 64)
    world.bridge.tick()
    [card] = world.sent()
    message = card["message"]
    assert [a["label"] for a in message["actions"]] == ["Reject"]
    assert pk.said(message["text"], "EFFECT_LINE", None)
    assert "cli.py" not in message["text"] and "uv run" not in message["text"] and "--sha256" not in message["text"] and "e" * 64 not in message["text"]      # a phone is never given the command or the hash (LIVE-2)
    assert message["link"]["url"] == "https://page.example/open"
    world.say("/approve 7")  # typed: no operation, and the page is named, with its link
    assert world.calls("approve") == [] and "cli.py" not in world.texts()[-1] and "https://page.example/open" in world.texts()[-1] and "e" * 64 not in world.texts()[-1]


# --- the ledger -----------------------------------------------------------------------------------------------------


def test_the_ledger_is_0600_holds_no_project_text_and_survives_a_restart(world):
    world.items[1] = decision("plan", 1)
    world.items[2] = decision("question", 2)
    world.bridge.tick()
    path = world.tmp / "data" / "messaging-telegram.json"
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    text = path.read_text()
    assert SECRET_TEXT not in text and "Northwind" not in text and PLAN_HASH in text
    again = world.make()
    again.tick()
    assert len(world.sent()) == 2  # no duplicate card after a restart
    world.items[3] = decision("question", 3)
    again.tick()
    assert len(world.sent()) == 3
    assert ledgers.Ledger(str(world.tmp / "data"), "telegram").offset == 0


# --- who may write ---------------------------------------------------------------------------------------------------


def test_an_unlisted_sender_and_a_group_chat_produce_no_operation_and_no_reply(world):
    world.say("hello", sender="999000111")
    world.say("hello", sender=SENDER, chat="-100777", private=False)
    world.say("/approve 1", sender="999000111", chat="999000111")
    world.say(None, action="1:approve", sender="999000111", chat="999000111")
    assert world.sent() == [] and world.fake.calls == [("config", world.projects[0]["path"], {})] * len(world.fake.calls)
    assert world.log and set(world.log) == {"dropped an update from an unlisted sender"}
    assert not any(secret in "".join(world.log) for secret in ("999000111", "100777", "hello", "approve"))


# --- taps and typed commands -----------------------------------------------------------------------------------------


def test_a_tapped_approve_runs_approve_with_the_ledger_hash_as_the_channel_messaging(world):
    world.items[1] = decision("plan", 1)
    world.bridge.tick()
    action = world.sent()[0]["message"]["actions"][0]["id"]
    world.fake.answers["approve"] = {"approved": True}
    world.say(None, action=action)
    [(_, _, kwargs)] = world.calls("approve")
    assert kwargs == {"pending_id": 1, "sha256": PLAN_HASH, "channel": "messaging"}
    assert world.standin.joinpath("acks.jsonl").read_text().strip() == json.dumps({"ref": "ref-1"})
    assert world.texts()[-1] == "Approved #1."


def test_a_stale_button_is_answered_and_a_changed_plan_is_refused_with_a_new_card(world):
    world.say(None, action="99:approve")
    assert len(world.texts()) == 1 and pk.said(world.texts()[0], "STALE", None) and world.calls("approve") == []
    world.items[1] = decision("plan", 1)
    world.bridge.tick()
    action = world.sent()[-1]["message"]["actions"][0]["id"]
    world.items[1] = decision("plan", 1, plan_sha256="q" * 64)  # changed after its card
    world.fake.answers["approve"] = ops.OpsError(f"the plan's hash is {'q' * 64} and you typed {PLAN_HASH}: nothing was approved", 1)
    world.say(None, action=action)
    [(_, _, kwargs)] = world.calls("approve")
    assert kwargs["sha256"] == PLAN_HASH  # what the person saw, never the new hash
    assert "nothing was approved" in world.texts()[-2] or "nothing was approved" in world.texts()[-1]
    newest = world.sent()[-1]["message"]
    assert "plan #1" in newest["text"] and newest["actions"] and newest["actions"][0]["id"] != action


def test_an_acceptance_whose_content_changed_after_its_card_is_not_approved_and_a_new_card_is_sent(world):
    world.items[3] = decision("acceptance", 3, body="Accept 2 deliveries.")
    world.bridge.tick()
    action = world.sent()[0]["message"]["actions"][0]["id"]
    world.items[3] = decision("acceptance", 3, body="Accept 5 deliveries.")
    world.say(None, action=action)
    assert world.calls("approve") == []
    texts = world.texts()
    assert any(pk.said(t, "CHANGED", None) for t in texts) and "Accept 5 deliveries." in texts[-1]
    fresh = world.sent()[-1]["message"]["actions"][0]["id"]
    world.fake.answers["approve"] = {"accepted": True}
    world.say(None, action=fresh)
    [(_, _, kwargs)] = world.calls("approve")
    assert kwargs == {"pending_id": 3, "channel": "messaging"}  # an acceptance has no hash


def test_typed_commands_are_bound_to_the_last_card_and_approve_needs_one(world):
    world.items[1] = decision("plan", 1)
    world.say("/approve 1")
    assert len(world.texts()) == 1 and pk.said(world.texts()[0], "NO_CARD", None) and world.calls("approve") == []
    world.bridge.tick()
    world.fake.answers["approve"] = {"approved": True}
    world.say("/approve 1")
    assert world.calls("approve")[0][2] == {"pending_id": 1, "sha256": PLAN_HASH, "channel": "messaging"}
    world.fake.answers["reject"] = {"rejected": True}
    world.say("/reject 1 not now")
    assert world.calls("reject")[0][2] == {"pending_id": 1, "note": "not now", "channel": "messaging"}
    world.items[2] = decision("review", 2)
    world.bridge.tick()
    world.fake.answers["release"] = {"released": True}
    world.say("/release 2")
    assert wait_for(lambda: world.calls("release")) and world.calls("release")[0][2] == {"pending_id": 2, "channel": "messaging"}
    assert wait_for(lambda: world.texts()[-1] == "Released #2.")
    world.say("/approve")
    pk.assert_said(world.texts()[-1], "USAGE_APPROVE", None)


def test_the_closed_default_refuses_every_acting_command_in_the_bridge_and_calls_nothing(world):
    del world.config["channels"]
    world.items[1] = decision("plan", 1)
    world.items[2] = decision("review", 2)
    world.bridge.tick()
    before = len(world.texts())  # what the tick sent
    for count, line in enumerate(("/approve 1", "/reject 1", "/release 2"), start=1):
        world.say(line)  # a release replies from a job thread: wait for this line's own reply, not the last one's
        assert wait_for(lambda: len(world.texts()) >= before + count), line
        assert world.texts()[-1] == PLAIN_REFUSAL, line      # one plain sentence: no command, no "error:", no key of the configuration
    assert world.calls("approve") == world.calls("reject") == world.calls("release") == []
    world.say("/status")  # a typed command the bridge does not handle goes to say, where the operations layer decides
    assert wait_for(lambda: world.calls("say")) and world.calls("say")[0][2] == {"text": "/status", "channel": "messaging"}


def test_pending_lists_and_sends_the_cards_the_person_lacks(world):
    world.items[1] = decision("plan", 1, title="Plan one")
    world.say("/pending")
    texts = world.texts()
    assert texts[0] == "northwind-shop: #1 plan: Plan one" and "plan #1" in texts[1]
    world.items.clear()
    world.say("/pending")
    assert "\n" not in world.texts()[-1]
    pk.assert_said(world.texts()[-1], "NOTHING_WAITS", None, name="northwind-shop")


# --- answers and free text --------------------------------------------------------------------------------------------


def test_a_reply_to_a_questions_card_answers_that_decision_and_free_text_goes_to_say(world):
    world.items[5] = decision("question", 5, title="Which market first?")
    world.bridge.tick()
    card_id = "101"
    assert pk.said(world.sent()[0]["message"]["text"].splitlines()[-1], "REPLY_LINE", None)
    world.fake.answers["answer_proposing"] = {"answered": True}
    world.say("The home market.", reply_to=card_id)
    assert world.calls("answer_proposing")[0][2] == {"pending_id": 5, "text": "The home market.", "channel": "messaging"}
    world.say("Plan a launch for Northwind shop.")
    assert wait_for(lambda: world.calls("say"))
    assert world.calls("say")[0][2] == {"text": "Plan a launch for Northwind shop.", "channel": "messaging"}
    assert wait_for(lambda: world.texts()[-1] == "Noted.")
    world.say("/answer 5 Another way")
    assert world.calls("answer_proposing")[1][2] == {"pending_id": 5, "text": "Another way", "channel": "messaging"}


def test_a_second_model_call_during_the_first_is_queued_and_a_command_gets_still_working(world):
    """BQ-1: a line that meets a busy project waits (runtime/tests/test_messaging_queue.py has the rest); a command never waits."""
    entered, release = threading.Event(), threading.Event()

    def slow(project, text, channel):
        entered.set()
        release.wait(WAIT)
        return {"reply": "Done thinking.", "request_id": 1, "pending_id": None, "ran": True, "queued": False}
    world.fake.answers["say"] = slow
    world.say("first")
    assert entered.wait(WAIT)
    world.say("second")
    assert world.texts() == [bridge.QUEUED]
    world.say("/progress")
    assert len(world.texts()) == 2 and world.texts()[0] == bridge.QUEUED and pk.said(world.texts()[1], "STILL_WORKING", None)
    release.set()
    assert wait_for(lambda: world.texts()[-2:] == ["Done thinking.", "Done thinking."])
    assert [c[2]["text"] for c in world.calls("say")] == ["first", "second"]


def test_a_run_in_progress_gets_its_sentence_and_every_reply_is_split_to_the_text_limit(world):
    world.fake.answers["say"] = ops.OpsError("the planning agent is answering another request of this project", 1)
    world.say("hello")
    assert wait_for(lambda: world.texts() and world.texts()[-1].startswith("error: the planning agent"))
    assert wait_for(lambda: not world.bridge.exclusive)  # the first job has released the project's model slot
    world.fake.answers["say"] = {"reply": "w" * 9000}
    world.caps(max_text=4000)
    world.say("again")
    assert wait_for(lambda: len(world.sent()) >= 4)
    assert all(len(t) <= 4000 for t in world.texts()) and "".join(world.texts()[-3:]).count("w") == 9000


def test_an_unaccepted_configuration_refuses_every_operation_and_sends_no_notice(world):
    world.fake.config_answer = lambda project: {"path": "x", "sha256": "a" * 64, "accepted": False, "data_dir": str(world.tmp / "data")}
    world.items[1] = decision("plan", 1)
    world.bridge.tick()
    assert world.sent() == []
    world.say("hello")  # not even a listed sender: the senders are read only from an accepted file
    assert world.sent() == [] and world.calls("say") == []


def test_the_intents_of_a_line():
    parse = inbound.parse
    base = {"action": None, "reply_to": None}
    assert parse({**base, "text": "/approve 12"}) == {"kind": "approve", "id": 12}
    assert parse({**base, "text": "/approve@openhora_bot 12"}) == {"kind": "approve", "id": 12}
    assert parse({**base, "text": "/reject 3 too big"}) == {"kind": "reject", "id": 3, "note": "too big"}
    assert parse({**base, "text": "/answer 4"})["kind"] == "usage" and parse({**base, "text": "/release x"})["kind"] == "usage"
    assert parse({**base, "text": "/cancel 2"}) == {"kind": "text", "text": "/cancel 2"}
    assert parse({**base, "text": "/cancel@b 2"}) == {"kind": "text", "text": "/cancel 2"}      # #1435: what follows reads the plain form
    assert parse({**base, "text": "/home/ana@b/notes.txt"}) == {"kind": "text", "text": "/home/ana@b/notes.txt"}
    assert parse({**base, "text": "hello", "reply_to": "9"}) == {"kind": "reply", "reply_to": "9", "text": "hello"}
    assert parse({**base, "text": None, "action": "7:approve"}) == {"kind": "action", "action": "7:approve"}
    assert parse({**base, "text": "  "})["kind"] == "ignore"


def test_the_ledger_is_written_through_a_temporary_file_and_a_stale_one_blocks_nothing(world):
    path = world.tmp / "data" / "messaging-telegram.json"
    world.items[1] = decision("plan", 1)
    (world.tmp / "data").mkdir(exist_ok=True)
    (world.tmp / "data" / f"messaging-telegram.json.{os.getpid()}.tmp").write_text("{")  # a stale leftover
    world.bridge.tick()
    assert json.loads(path.read_text())["cards"][0]["pending_id"] == 1 and len(world.sent()) == 1
    assert [f.name for f in (world.tmp / "data").iterdir() if f.name.endswith(".tmp") and f.name != f"messaging-telegram.json.{os.getpid()}.tmp"] == []
    # a link placed where the ledger will be is not followed: the first write refuses a path that holds anything
    path.unlink()
    (world.tmp / "elsewhere").write_text("keep")
    fresh = ledgers.Ledger(str(world.tmp / "data"), "telegram")
    path.symlink_to(world.tmp / "elsewhere")
    fresh.data["cards"].append({"x": 1})
    fresh._write()  # os.replace puts a regular file over the link; the target keeps its content
    assert (world.tmp / "elsewhere").read_text() == "keep" and not path.is_symlink()


def test_a_ledger_that_cannot_be_written_is_logged_and_the_card_is_not_sent_again(world, monkeypatch):
    world.items[1] = decision("plan", 1)

    def broken(self):
        raise OSError("disk full")
    monkeypatch.setattr(ledgers.Ledger, "_write", broken)
    world.bridge.tick()
    world.bridge.tick()
    assert len(world.sent()) == 1 and any("ledger could not be written (OSError)" in line for line in world.log)


def test_a_button_or_a_reply_of_a_card_is_acted_on_only_by_a_sender_of_that_project(world, tmp_path):
    other = tmp_path / "other-shop"
    other.mkdir()
    world.projects.append({"id": shell_kit.project_id(str(other)), "name": "other-shop", "path": str(other),
                           "data_dir": str(tmp_path / "data")})
    base = world.fake.config_answer

    def per_project(project):
        found = base(project)
        if project == str(other):
            found = {**found, "messaging": {**found["messaging"], "senders": {"telegram": ["777"]}}}
        return found
    world.fake.config_answer = per_project
    world.bridge = world.make()
    world.items[1] = decision("plan", 1)
    world.items[2] = decision("question", 2)
    world.bridge.tick()
    action = world.sent()[0]["message"]["actions"][0]["id"]
    # the same cards, as if they belonged to the other project: sender 777 is listed there only
    for card in world.bridge.ledger.data["cards"]:
        card["project"], card["chat"] = shell_kit.project_id(str(world.projects[0]["path"])), "777"
    world.fake.calls.clear()
    before = len(world.sent())
    world.say(None, action=action, sender="777", chat="777")
    world.say("answer", reply_to="102", sender="777", chat="777")
    assert world.calls("approve") == [] and world.calls("answer") == []
    assert world.log[-1] == "dropped an update from an unlisted sender"
    assert len(world.sent()) == before  # no reply either

