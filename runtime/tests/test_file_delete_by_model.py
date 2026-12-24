"""A request to delete a file said in words on a messaging app, read by the conversation's model (conversation package 4, #1380): every state of what a person can get.

No list of words reads the line. The model names `file-trash` with the spans it copies (the stand-in answers that), or says something else, and code does the rest: the rights, the search, the card
approved by its exact content, the trash. The world, the fictional drives and the stand-in model are the ones of runtime/tests/test_file_trash.py. No model, no network, every name fictional.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_file_delete_by_model.py
"""
from __future__ import annotations

import json

import pytest

import phrase_kit as pk
import standin_tree as st
from test_ask import accept
from test_file_trash import (ACCOUNTS, OWNER_KEY, PLAIN_KEY, PROFILES, SENDERS, SUB, WRITER_KEY, desk, effect_doc, open_cards, patches, say, started_of, two_matches)  # noqa: F401  (`desk` is a fixture)
from test_files_write import approve, fdw, world  # noqa: F401  (`world` is the fixture `desk` builds on)

interpreter_route = st.load("interpreter_route")
ops = st.load("ops")
ops_say = st.load("ops_say")
ops_interpret = st.load("ops_interpret")
ops_file_trash = st.load("ops_file_trash")
turn_gate = st.load("turn_gate")
ops_file_read = st.load("ops_file_read")
act_look = st.load("act_look")
interpreter_enable = st.load("interpreter_enable")

DELETE = "apague o arquivo contract.pdf"      # validate: allow english-only -- the Portuguese line under test
ASK_CAN = "can you delete files?"


def op(**slots) -> str:
    return json.dumps({"v": 1, "kind": "op", "op": "file-trash", "slots": slots})


LOOK_NOW = json.dumps({"v": 1, "look": "now"})
LOOK_NO = json.dumps({"v": 1, "look": "no"})


@pytest.fixture
def model(desk, monkeypatch):
    """The stand-in model of this file: it answers `desk["answer"]["text"]` to every line and keeps the prompts it was given."""
    asked = []
    desk["looked"] = []      # the second look's questions (runtime/act_look.py)
    desk["answer"]["look"] = LOOK_NOW

    def complete(route_id, system, user, **kw):
        if system == act_look.prompt_template("delete-file"):
            desk["looked"].append(json.loads(user))
            said = desk["answer"]["look"]
            return {"ok": False, "code": "E_HTTP"} if said is None else {"ok": True, "text": said, "finish": "stop", "usage": {}, "latency_ms": 5}
        asked.append(user)
        return {"ok": True, "text": desk["answer"]["text"], "finish": "stop", "usage": {}, "latency_ms": 5}
    monkeypatch.setattr(interpreter_route, "complete", complete)
    desk["answer"]["text"] = op(file="contract.pdf")
    return asked


@pytest.fixture
def planned(monkeypatch):
    """The planning agent, stood in: the lines it is given."""
    lines = []

    def route(project, ctx, said, *a, **k):
        lines.append(said)
        return "PLANNED", None, None, False, None
    monkeypatch.setattr(ops_say, "_say_route", route)
    return lines


def untouched(desk) -> bool:
    return open_cards(desk) == [] and patches(desk["gd"]) == [] and patches(desk["ms"]) == []


def add(desk, ident, name):
    desk["gd"].add_file(ident, name, b"%PDF-1.4 x", mime="application/pdf", parents=(SUB,))


def language(desk, tag):
    accept(desk["path"], policies=PROFILES, messaging={"senders": SENDERS}, accounts=ACCOUNTS, language=tag)


# --- 1. no right ----------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("tag, line", [("pt-BR", DELETE), ("en", "delete the file contract.pdf")])
def test_a_sender_without_the_right_is_told_about_files_after_the_model_named_the_operation_and_nothing_is_asked_of_a_provider(desk, model, tag, line):
    language(desk, tag)
    for key in (PLAIN_KEY, WRITER_KEY):
        out = say(desk, line, key)
        assert pk.said(out["reply"], "PHONE_NO_FILE_DELETE", {"language": tag}) and "\n" not in out["reply"] and "resend" not in out and out["pending_id"] is None, out["reply"]
    assert len(model) == 2 and desk["search"].calls == [] and desk["gd"].requests == [] and untouched(desk)


@pytest.mark.parametrize("tag", ["pt-BR", "en"])
def test_a_question_whether_files_can_be_deleted_gets_the_same_sentence_from_a_sender_without_the_right(desk, model, tag):
    language(desk, tag)
    desk["answer"]["text"] = json.dumps({"v": 1, "kind": "question", "about": "can", "op": "file-trash"})
    out = say(desk, ASK_CAN, PLAIN_KEY)
    assert pk.said(out["reply"], "PHONE_NO_FILE_DELETE", {"language": tag}) and len(model) == 1 and desk["search"].calls == [] and untouched(desk)


# --- 2. the right is held -------------------------------------------------------------------------------------------------------------------


def test_a_sender_with_the_right_gets_one_card_and_one_request_to_the_trash_after_the_approval_and_none_before(desk, model):
    add(desk, "Contract_ID_01", "contract.pdf")
    out = say(desk, DELETE)
    assert out["ran"] is False and len(open_cards(desk)) == 1 and len(model) == 1
    started = started_of(desk, out)
    assert effect_doc(desk, started)["target"]["id"] == "Contract_ID_01"
    assert patches(desk["gd"]) == [] and desk["gd"].files["Contract_ID_01"]["trashed"] is False, "nothing is moved before the approval"
    approve(desk, started, "messaging", OWNER_KEY)
    assert [(r["method"], json.loads(r["body"])) for r in patches(desk["gd"])] == [("PATCH", {"trashed": True})] and desk["gd"].files["Contract_ID_01"]["trashed"] is True


# --- 3. the right to see names --------------------------------------------------------------------------------------------------------------


def test_a_profile_with_files_trash_and_no_read_files_sees_no_file_name(desk, model, monkeypatch):
    """The configuration refuses this pair when it is accepted; the test forces it, as a file edited by hand would."""
    add(desk, "Contract_ID_01", "contract.pdf")
    operations = st.load("operations")
    real_permitted, real_refusal = operations.permitted, operations.refusal
    monkeypatch.setattr(operations, "permitted", lambda name, *a, **k: False if name == "file-read" else real_permitted(name, *a, **k))
    monkeypatch.setattr(operations, "refusal", lambda name, *a, **k: "error: /file-read is not enabled for this channel" if name == "file-read" else real_refusal(name, *a, **k))
    out = say(desk, DELETE)
    assert "contract.pdf" not in out["reply"] and "resend" not in out and desk["search"].calls == [] and untouched(desk)


# --- 4. each state -------------------------------------------------------------------------------------------------------------------------


STATES = [(turn_gate.WAIT, "CONV_WAIT"), (turn_gate.OFF_PROJECT, "CONV_OFF_PROJECT"), (turn_gate.OFF_PERSON, "CONV_OFF_PERSON"), (turn_gate.NO_KEY, "IX_NO_KEY"), (turn_gate.DOWN, "IX_DOWN"),
          (turn_gate.LIMIT, "IX_LIMIT"), (turn_gate.DAY, "IX_DAY")]


def in_state(monkeypatch, state):
    """The conversation in `state` for every sender: a closed state is what `closed_state` says too."""
    monkeypatch.setattr(turn_gate, "admit", lambda *a, **k: turn_gate.Refusal(state))
    monkeypatch.setattr(turn_gate, "closed_state", lambda ctx, sender: state if state in turn_gate.CLOSED else None)


@pytest.mark.parametrize("state, key", STATES)
@pytest.mark.parametrize("sender", [OWNER_KEY, PLAIN_KEY])
def test_with_the_model_out_of_reach_a_delete_line_gets_the_sentence_of_the_state_whatever_the_right(desk, model, planned, monkeypatch, state, key, sender):
    add(desk, "Contract_ID_01", "contract.pdf")
    in_state(monkeypatch, state)
    out = say(desk, DELETE, sender)
    assert pk.said(out["reply"], key, {"language": "pt-BR"}), out["reply"]
    assert model == [] and planned == [] and desk["search"].calls == [] and untouched(desk)


@pytest.mark.parametrize("sender", [OWNER_KEY, PLAIN_KEY])
def test_a_sender_not_told_yet_gets_no_reply_and_the_line_is_held_for_the_notice(desk, model, planned, monkeypatch, sender):
    add(desk, "Contract_ID_01", "contract.pdf")
    in_state(monkeypatch, turn_gate.NOT_TOLD)
    out = say(desk, DELETE, sender)
    assert out["reply"] == "" and out["notice"] is True and model == [] and planned == [] and desk["search"].calls == [] and untouched(desk)


@pytest.mark.parametrize("sender", [OWNER_KEY, PLAIN_KEY])
def test_in_a_project_that_is_not_readable_a_delete_line_goes_to_the_planning_agent(desk, model, planned, monkeypatch, sender):
    add(desk, "Contract_ID_01", "contract.pdf")
    in_state(monkeypatch, turn_gate.NOT_READABLE)
    monkeypatch.setattr(turn_gate, "private_line", lambda line: False)
    assert say(desk, DELETE, sender)["reply"] == "PLANNED" and planned == [DELETE] and model == [] and desk["search"].calls == [] and untouched(desk)


# --- 5 and 6. the model decides --------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("line", ["remove the image from the post", "remove the document heading", "apague o arquivo contract.pdf"])      # validate: allow english-only -- the lines under test
@pytest.mark.parametrize("sender", [OWNER_KEY, PLAIN_KEY])
def test_a_line_the_model_says_is_work_opens_no_card_and_touches_no_file(desk, model, planned, line, sender):
    add(desk, "Contract_ID_01", "contract.pdf")
    desk["answer"]["text"] = json.dumps({"v": 1, "kind": "route"})
    out = say(desk, line, sender)
    assert out["reply"] == "PLANNED" and planned == [line] and len(model) == 1, "code took nothing by itself: the model read the line"
    assert desk["search"].calls == [] and untouched(desk)


# --- 7. a delete with no name of a file ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("line, slots", [("apague o arquivo", {}), ("delete everything", {"file": "everything"}), ("delete all the files", {"file": "all the files"})])      # validate: allow english-only -- the lines under test
def test_a_request_with_no_file_that_a_name_holds_opens_no_card_and_touches_no_file(desk, model, line, slots):
    add(desk, "Contract_ID_01", "contract.pdf")
    desk["answer"]["text"] = op(**slots)
    out = say(desk, line)
    assert "resend" not in out and untouched(desk), out["reply"]


def test_the_word_everything_opens_at_most_the_card_of_a_file_whose_name_holds_it_and_nothing_moves_before_the_approval(desk, model):
    add(desk, "Lease_ID_01", "Everything about the lease.pdf")
    add(desk, "Contract_ID_01", "contract.pdf")
    desk["answer"]["text"] = op(file="everything")
    out = say(desk, "delete everything")
    assert len(open_cards(desk)) == 1
    doc = effect_doc(desk, started_of(desk, out))
    assert doc["target"]["id"] == "Lease_ID_01" and doc["base"]["exact"] is False, "the card names that one file and asks whether it is the one"
    assert patches(desk["gd"]) == [] and desk["gd"].files["Lease_ID_01"]["trashed"] is False and desk["gd"].files[fdw.FILE_ID]["trashed"] is False


# --- 8. the number said after a list asks the rights again ---------------------------------------------------------------------------------------


def listed(desk):
    """The model names the file, two fit, and the sender has the numbered list."""
    two_matches(desk)
    desk["answer"]["text"] = op(file="openhora-mark.png")
    say(desk, "delete the file openhora-mark.png")
    assert len(ops_file_read._LISTS) == 1 and open_cards(desk) == []


def refused_pick(desk):
    out = say(desk, "o 2")      # validate: allow english-only -- the pick under test
    assert "resend" not in out and untouched(desk), out["reply"]


def test_the_right_to_the_trash_taken_between_the_list_and_the_number_opens_no_card(desk, model):
    listed(desk)
    accept(desk["path"], policies={**PROFILES, "owner": [g for g in PROFILES["owner"] if g != "files-trash"]}, messaging={"senders": SENDERS}, accounts=ACCOUNTS)
    refused_pick(desk)


def test_the_right_to_see_names_taken_between_the_list_and_the_number_opens_no_card(desk, model, monkeypatch):
    """Only `pick` asks this one: the card's own admission reads the right to the trash and the right to have cards."""
    listed(desk)
    operations = st.load("operations")
    real = operations.refusal
    monkeypatch.setattr(operations, "refusal", lambda name, *a, **k: "error: /file-read is not enabled for this channel" if name == "file-read" else real(name, *a, **k))
    refused_pick(desk)


def test_a_sender_who_may_not_see_cards_gets_no_card_for_the_number(desk, model):
    """Only the card's admission asks this one: `pick` reads the rights to the trash and to see names, not the right to have cards."""
    listed(desk)
    accept(desk["path"], policies={**PROFILES, "owner": [g for g in PROFILES["owner"] if g != "read"]}, messaging={"senders": SENDERS}, accounts=ACCOUNTS)
    refused_pick(desk)


# --- 9. the second look: only a clear "delete it now" goes on to the search ----------------------------------------------------------------------


KEPT = "do not delete the file contract.pdf"


@pytest.mark.parametrize("answer, key", [(LOOK_NO, "IX_ASK_AGAIN"), (json.dumps({"v": 1, "look": "unsure"}), "IX_ASK_AGAIN"), ("yes, delete it", "IX_ASK_AGAIN"),
                                         (json.dumps({"v": 1, "look": "now", "why": "x"}), "IX_ASK_AGAIN"), (None, "IX_DOWN")], ids=["no", "unsure", "prose", "extra-key", "failed"])
def test_a_second_look_that_does_not_say_now_searches_nothing_and_opens_no_card(desk, model, answer, key):
    add(desk, "Contract_ID_01", "contract.pdf")
    desk["answer"]["look"] = answer
    out = say(desk, KEPT)
    pk.assert_said(out["reply"], key, {"language": "pt-BR"})
    assert desk["looked"] == [{"line": KEPT, "thing": "contract.pdf"}] and desk["search"].calls == [] and "resend" not in out and untouched(desk)


def test_a_second_look_that_says_now_opens_one_card_and_moves_nothing_before_the_yes_and_is_a_call_of_its_own(desk, model, monkeypatch):
    add(desk, "Contract_ID_01", "contract.pdf")
    real, admitted = turn_gate.admit, []

    def admit(*a, **k):
        got = real(*a, **k)
        admitted.append(got)
        return got
    monkeypatch.setattr(turn_gate, "admit", admit)
    before = sum(turn_gate._days.values())
    out = say(desk, DELETE)
    assert sum(turn_gate._days.values()) - before == 2, "both calls count in the day's limit"
    assert len(open_cards(desk)) == 1 and patches(desk["gd"]) == [] and desk["gd"].files["Contract_ID_01"]["trashed"] is False
    assert len(model) == 1 and len(desk["looked"]) == 1 and len(admitted) == 2 and admitted[0] is not admitted[1], "each call takes an admission of its own, so each is counted"
    assert effect_doc(desk, started_of(desk, out))["target"]["id"] == "Contract_ID_01"


@pytest.mark.parametrize("state, key, closed", [("DAY", "IX_DAY", False), ("OFF_PROJECT", "CONV_OFF_PROJECT", True), ("OFF_PERSON", "CONV_OFF_PERSON", True), ("WAIT", "CONV_WAIT", True)])
def test_a_limit_reached_between_the_two_calls_gets_the_sentence_of_the_limit(desk, model, monkeypatch, state, key, closed):
    add(desk, "Contract_ID_01", "contract.pdf")
    real, count = turn_gate.admit, []

    def admit(*a, **k):
        count.append(1)
        return real(*a, **k) if len(count) == 1 else turn_gate.Refusal(getattr(turn_gate, state))
    monkeypatch.setattr(turn_gate, "admit", admit)
    held, flags = act_look.held, []

    def spy(ctx, sender, entry, act, line, thing, extras):
        said = held(ctx, sender, entry, act, line, thing, extras)
        flags.append(extras.get("closed", False))
        return said
    monkeypatch.setattr(act_look, "held", spy)
    out = say(desk, DELETE)
    pk.assert_said(out["reply"], key, {"language": "pt-BR"})
    assert flags == [closed] and desk["looked"] == [] and desk["search"].calls == [] and untouched(desk)


def test_without_the_pin_in_the_enabling_entry_no_line_opens_a_card(desk, model, monkeypatch):
    add(desk, "Contract_ID_01", "contract.pdf")
    monkeypatch.setattr(interpreter_enable, "act_look_active", lambda *a, **k: None)
    out = say(desk, DELETE)
    pk.assert_said(out["reply"], "IX_ASK_AGAIN", {"language": "pt-BR"})
    assert desk["looked"] == [] and desk["search"].calls == [] and untouched(desk)


def test_an_entry_that_pins_another_text_or_none_turns_the_second_look_off(tmp_path):
    assert interpreter_enable.act_look_active("pt-BR")["entry"]["act_look_prompt_sha256"] == act_look.prompt_sha256()
    doc = json.loads((st.REPO / "runtime" / "interpreter_enable.json").read_text(encoding="utf-8"))
    for pin in ("0" * 64, None):
        entry = {k: v for k, v in doc["entries"][-1].items() if k != "act_look_prompt_sha256"}
        path = tmp_path / "enable.json"
        path.write_text(json.dumps({"v": 1, "entries": doc["entries"][:-1] + [dict(entry, **({"act_look_prompt_sha256": pin} if pin else {}))]}), encoding="utf-8")
        assert interpreter_enable.active("pt-BR", path=str(path)) is not None and interpreter_enable.act_look_active("pt-BR", path=str(path)) is None, pin


@pytest.mark.parametrize("why", ["no-file", "no-trash-right", "no-read-files", "no-cards"])
def test_a_line_that_can_end_in_no_card_costs_no_second_call(desk, model, monkeypatch, why):
    add(desk, "Contract_ID_01", "contract.pdf")
    if why == "no-file":
        desk["answer"]["text"] = op()
    if why == "no-read-files":
        operations = st.load("operations")
        real = operations.refusal
        monkeypatch.setattr(operations, "refusal", lambda name, *a, **k: "error: /file-read is not enabled for this channel" if name == "file-read" else real(name, *a, **k))
    if why == "no-cards":
        accept(desk["path"], policies={**PROFILES, "owner": [g for g in PROFILES["owner"] if g != "read"]}, messaging={"senders": SENDERS}, accounts=ACCOUNTS)
    say(desk, DELETE, PLAIN_KEY if why == "no-trash-right" else OWNER_KEY)
    assert len(model) == 1 and desk["looked"] == [] and untouched(desk)


def test_the_interpreters_prompt_and_catalog_are_the_ones_measured_before_the_second_look():
    pins = json.loads((st.REPO / "scripts" / "tests" / "pinned_hashes.json").read_text(encoding="utf-8"))["pins"]
    interpreter = st.load("interpreter")
    assert interpreter.prompt_sha256() == pins["interpreter_prompt"] and interpreter.SERVED_SHA256 == pins["interpreter_catalog_v4"]
