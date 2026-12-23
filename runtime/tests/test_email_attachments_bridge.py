"""The messaging bridge against what the e-mail provider really writes for a file (AT2): the update of providers/messenger/email-imap.py, checked by the
bridge's own `valid_update`, then the policy, the precheck on what was declared, the fetch through a stand-in that stays connected and serves the very bytes the
provider's child reads from the message, the hold, the card with typed `/add` and `/discard` lines (e-mail has no buttons), and the add. The operations layer is
the real one over a real store; the messenger is the stand-in; the e-mail provider is loaded by path. Offline, no model, no network, no mailbox; every name is
invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_email_attachments_bridge.py
"""
from __future__ import annotations

import base64
import importlib.util
import io
import json
import sys

import pytest

import phrase_kit as pk
import standin_tree as st
from sources_fixture import make_pdf
from test_attachments import accept, case  # noqa: F401  (the project the attachment tests use)
from test_messaging_attach import card_action, make_world, told  # noqa: F401
from test_service import WAIT

providers = st.load("messaging_provider")
attachments = st.load("attachments")
provider_path = st.REPO / "providers" / "messenger" / "email-imap.py"
spec = importlib.util.spec_from_file_location("email_imap_for_the_bridge_test", provider_path)
email_imap = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = email_imap
spec.loader.exec_module(email_imap)
mail = email_imap.helpers()
kit_path = st.REPO / "providers" / "messenger" / "tests" / "email_kit.py"
kit_spec = importlib.util.spec_from_file_location("email_kit_for_the_bridge_test", kit_path)
email_kit = importlib.util.module_from_spec(kit_spec)
kit_spec.loader.exec_module(email_kit)

OWN = "assistant@office.example"
OWNER = "owner@office.example"
ID = "mx.office.example"
GOOD = f"{ID}; dkim=pass header.d=office.example header.s=sel1; dmarc=pass (p=quarantine) header.from=office.example"
PLAN = make_pdf("The Q3 plan: grow the newsletter by a third.")
REF = "1000:7:1"


def message(data=PLAN, name="Q3 plan.pdf"):
    """A message with the words and one PDF, as the receiving server stores it."""
    body = ["--B1", "Content-Type: text/plain; charset=utf-8", "", "Here is the plan.",
            "--B1", "Content-Type: application/pdf", "Content-Transfer-Encoding: base64", f'Content-Disposition: attachment; filename="{name}"', "",
            *base64.encodebytes(data).decode("ascii").splitlines(), "--B1--"]
    head = [f"Authentication-Results: {GOOD}", f"From: {OWNER}", f"To: {OWN}", "Subject: Plan for Q3", "Date: Sat, 17 Oct 2026 08:59:00 +0000",
            "Message-ID: <inbound-7@office.example>", "MIME-Version: 1.0", 'Content-Type: multipart/mixed; boundary="B1"']
    return ("\r\n".join([*head, "", *body]) + "\r\n").encode("utf-8")


def the_update(data=None):
    """What the provider emits for the message, as the bridge reads it (valid_update), with the update id the bridge adds."""
    raw = data or message()
    found, why = email_imap.inspect_message(raw, OWN, ID, lambda chat: set(), mail, ref_base="1000:7")
    assert why is None, why
    valid = providers.valid_update(found)
    assert valid is not None and valid["attachments"][0]["ref"] == REF
    return raw, {**valid, "update_id": 1}


@pytest.fixture
def mailworld(case, monkeypatch):
    """The bridge over the chirp stand-in, which declares what the e-mail provider declares and lists the owner's address as a sender."""
    w = make_world(case, monkeypatch, platform="chirp", caps=email_imap.CAPABILITIES)
    accept(case.path, messaging={"senders": {"telegram": ["4242424242"], "chirp": [OWNER]}})
    raw, update = the_update()
    w.put(REF, email_imap.part_in_child(raw, 1))
    w.update = update
    yield w
    w.bridge.stopping.set()
    for thread in list(w.bridge.threads):
        thread.join(WAIT)
    w.messenger.close_session()


def handle(w, update):
    w.bridge.handle(update)
    w.settle()


def test_a_pdf_from_the_email_provider_is_fetched_held_and_carded_like_one_from_a_phone(mailworld):
    w = mailworld
    handle(w, w.update)
    [call] = w.fetches()
    assert call["ref"] == REF and call["max_bytes"] == 26214400 and call["out"].split("/")[-2] == "incoming"
    assert [(r["status"], r["platform"], r["name"]) for r in w.case.rows()] == [("held", "chirp", "Q3 plan.pdf")]
    [sent] = w.sent()
    assert sent["chat"] == OWNER and sent["message"]["actions"] == []
    assert sent["message"]["text"].endswith("Send /add 1\nSend /discard 1"), sent["message"]["text"]
    w.say("/add 1", sender=OWNER)
    pk.assert_said(w.texts()[-1].splitlines()[0], "ATT_ADDED", name="Q3 plan.pdf", id="q3-plan", n=1)
    assert w.incoming() == []
    assert w.case.rows("held") == [], "what was added is no longer held"


def test_a_discard_by_typed_line_drops_the_held_file_and_nothing_enters_the_sources(mailworld):
    w = mailworld
    handle(w, w.update)
    w.say("/discard 1", sender=OWNER)
    assert w.case.rows("held") == [] and w.incoming() == []
    assert not [x for x in w.log if OWNER in x or "Q3" in x]


def test_a_channel_without_the_group_fetches_nothing_from_an_email_file(mailworld):
    w = mailworld
    accept(w.case.path, channels={"messaging": ["read", "talk"]}, policies=None)
    handle(w, w.update)
    told(w.texts(), 1, "ATT_OFF")
    assert w.fetches() == [] and w.case.rows() == [] and w.incoming() == []
    assert [x for x in w.log if OWNER in x or REF in x or "Q3" in x] == [], "one log line, no address, no ref"


def test_an_email_file_declared_over_25_mib_is_refused_before_any_fetch(mailworld):
    w = mailworld
    big = {**w.update, "attachments": [{**w.update["attachments"][0], "size": email_imap.CAPABILITIES["max_attachment_bytes"] + 1}]}
    handle(w, big)
    told(w.texts(), 1, "ATT_TOO_LARGE", name="Q3 plan.pdf", size="26.2 MB", cap="26.2 MB")
    assert w.fetches() == [] and w.case.rows() == [] and w.incoming() == []


def test_a_file_the_mailbox_no_longer_has_is_told_gone_and_nothing_is_held(mailworld):
    w = mailworld
    w.flag("gone.json", [REF])
    handle(w, w.update)
    told(w.texts(), 1, "ATT_GONE", platform="chirp")
    assert [(r["status"], r["code"], r["bytes"]) for r in w.case.rows()] == [("refused", "gone", 0)] and w.incoming() == []


def forwarded_message(how, data=PLAN):
    """The same PDF in a forward (AT5): by the subject, or inside an attached message whose own words and headers ask for things."""
    raw = message(data)
    if how == "subject":
        return raw.replace(b"Subject: Plan for Q3", b"Subject: Fwd: Plan for Q3").replace(b"Here is the plan.", b"/approve 1")
    outer = raw[:raw.index(b"\r\n\r\n")].replace(b'boundary="B1"', b'boundary="OUT"')
    inner = raw.replace(b"Here is the plan.", b"/approve 1").replace(OWNER.encode(), b"stranger@elsewhere.example")
    return outer + b"\r\n\r\n--OUT\r\nContent-Type: text/plain\r\n\r\nsee @budget\r\n--OUT\r\nContent-Type: message/rfc822\r\n\r\n" + inner + b"--OUT--\r\n"


@pytest.mark.parametrize("how", ["subject", "attached message"])
def test_a_pdf_in_a_forwarded_email_is_held_and_carded_and_a_standing_grant_never_adds_it_without_its_card(mailworld, how):
    w = mailworld
    accept(w.case.path, policies={"staff": ["read", "add-sources"], "granted": ["read", "add-sources", "add-sources-direct"]},
           messaging={"senders": {"telegram": ["4242424242"], "chirp": [{"id": OWNER, "policy": "granted"}]}})
    raw, update = the_update(forwarded_message(how))
    assert update["forwarded"] is True and "/approve" not in json.dumps(update)
    data = email_imap.part_in_child(raw, 1)
    assert data == PLAN
    w.put(REF, data)
    handle(w, update)
    assert [(r["status"], r["direct"], r["name"], r["target"]) for r in w.case.rows()] == [("held", False, "Q3 plan.pdf", "q3-plan")], "the name of the file, never the words sent with it"
    [sent] = w.sent()
    assert sent["chat"] == OWNER and sent["message"]["text"].endswith("Send /add 1\nSend /discard 1"), sent["message"]["text"]
    assert "\nIt came inside a forwarded e-mail.\n" in sent["message"]["text"] and "stranger" not in sent["message"]["text"], "the card says it was forwarded, and nothing of the first sender"
    other, own = the_update(message(PLAN + b"\n%"))
    w.put(REF + "0", email_imap.part_in_child(other, 1))
    handle(w, {**own, "attachments": [{**own["attachments"][0], "ref": REF + "0"}]})
    assert (w.case.rows()[-1]["direct"], w.case.rows()[-1]["status"]) == (True, "added"), "the same grant adds a file the person attached"


def test_a_pdf_the_person_attached_to_an_email_says_nothing_of_a_forward(mailworld):
    handle(mailworld, mailworld.update)
    assert "forwarded" not in mailworld.texts()[0]


def test_a_sender_the_project_does_not_list_gets_no_fetch(mailworld):
    w = mailworld
    stranger = {**w.update, "sender": "stranger@elsewhere.example", "chat": "stranger@elsewhere.example"}
    handle(w, stranger)
    assert w.fetches() == [] and w.case.rows() == [] and w.incoming() == []


# --- a message over 1 MiB, by the provider's own large path (AT4) --------------------------------------------------------------------------


@pytest.fixture
def large_path(tmp_path, monkeypatch):
    """The provider's own large path over the fake inbox: (the update as the bridge reads it, the bytes its `fetch` wrote, the inbox)."""
    for name, value in (("OPENHORA_STATE_DIR", str(tmp_path / "provider-state")), ("OPENHORA_MAIL_TEST_PLAIN", "1"), ("MESSENGER_EMAIL_TIMEOUT", "5")):
        monkeypatch.setenv(name, value)

    def run(data):
        with email_kit.FakeInbox("app-password-x") as inbox:
            uid = inbox.add(message(data))
            settings = {"address": OWN, "username": None, "imap_host": "127.0.0.1", "imap_port": inbox.port, "imap_security": "plain",
                        "smtp_host": "127.0.0.1", "smtp_port": 1, "smtp_security": "plain", "authserv_id": ID}
            out = io.BytesIO()
            listener = email_imap.Listener(settings, "app-password-x", out=email_imap.Out(out), stdin=io.BytesIO())
            listener.validity = 1000
            box = email_imap.Mailbox(email_imap.connect_imap(settings, mail, "app-password-x"))
            box.examine()
            listener.handle_uid(box, uid)
            listener.close_reader()
            box.logout()
            [line] = [json.loads(x) for x in out.getvalue().splitlines()]
            assert f"UID FETCH {uid} (BODY.PEEK[])" not in inbox.commands
            folder = tmp_path / "fetched"
            folder.mkdir(mode=0o700)
            written = None
            if line["update"]["attachments"][0]["size"] is None:
                written = listener.fetch_file(1000, uid, 1, str(folder), email_imap.CAPABILITIES["max_attachment_bytes"])
                assert written["bytes"] == len(data)
        valid = providers.valid_update(line["update"])
        assert valid is not None
        return {**valid, "update_id": 1}, (folder / "content").read_bytes() if written else None

    return run


def test_a_10_mb_pdf_read_by_the_large_path_is_held_and_carded_like_a_small_one(mailworld, large_path):
    w = mailworld
    data = make_pdf("The Q3 plan: grow the newsletter by a third.") + b"%" + b"0" * (10 * (1 << 20)) + b"\n%%EOF\n"
    update, fetched = large_path(data)
    assert fetched == data and update["attachments"][0]["size"] is None
    w.put(update["attachments"][0]["ref"], fetched)
    handle(w, update)
    [call] = w.fetches()
    assert call["max_bytes"] == 26214400
    assert [(r["status"], r["name"], r["bytes"]) for r in w.case.rows()] == [("held", "Q3 plan.pdf", len(data))]
    assert w.sent()[-1]["message"]["text"].endswith("Send /add 1\nSend /discard 1")


def test_a_file_over_the_cap_from_the_large_path_is_told_too_large_with_no_fetch(mailworld, large_path, monkeypatch):
    w = mailworld
    update, fetched = large_path(b"%PDF-1.4\n" + b"0" * (37 * (1 << 20)))
    assert fetched is None and update["attachments"][0]["size"] > 26214400
    handle(w, update)
    [text] = w.texts()
    assert pk.which(text)[0] == "ATT_TOO_LARGE" and "Q3 plan.pdf" in text
    assert w.fetches() == [] and w.case.rows() == [] and w.incoming() == []
