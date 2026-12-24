"""A message over 1 MiB (AT4) in providers/messenger/email-imap.py: the header first and its checks, then the structure and the text alone, on a connection of its
own; the file read only by `fetch`, in partial pieces, into memory that does not grow with it. What it must never do: read the body of a message that fails a
check, hold a file in memory, leave a cut file, or let one message break the mailbox connection. Every large message that is dropped for good writes one
`too-large` event (Amendment 1). A fake IMAP inbox on loopback; no real mail service, no credential; fictional people and `.example` addresses.

Run: uv run --python 3.9 --with pytest==9.1.1 pytest providers/messenger/tests/test_email_large.py
"""
from __future__ import annotations

import base64
import hashlib
import io
import itertools
import json
import os
import re
import socketserver
import threading
import time
import tracemalloc

import pytest

from test_messenger_email import GOOD, ID, OWN, OWNER, PASSWORD, Pipe, email_kit, private, provider, raw, settings_for, settle, too_large_events, updates, world  # noqa: F401

CAP = 26214400
MIB = 1 << 20


def pdf(size):
    """A PDF of exactly `size` bytes: one stream of bytes that do not compress."""
    head, tail = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n2 0 obj<<>>stream\n", b"\nendstream\nendobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
    need = size - len(head) - len(tail)
    block = hashlib.sha512(b"seed").digest() * 1024
    return head + (block * (need // len(block) + 1))[:need] + tail


BIG = pdf(MIB + 5000)


def b64(data):
    return base64.encodebytes(data).replace(b"\n", b"\r\n").rstrip(b"\r\n")


def part(data=BIG, name="Q3 plan.pdf", ctype="application/pdf", disposition="attachment", encoding="base64", cid=None, params=None, body=None):
    disp = f"{disposition}; {params}" if params is not None else (f'{disposition}; filename="{name}"' if name else disposition)
    head = [f"Content-Type: {ctype}", f"Content-Transfer-Encoding: {encoding}"] + ([f"Content-Disposition: {disp}"] if disposition else [])
    head += [f"Content-ID: <{cid}>"] if cid else []
    encoded = body if body is not None else b64(data) if encoding == "base64" else data
    return "\r\n".join(head).encode() + b"\r\n\r\n" + encoded


def text(words="Here is the plan.", subtype="plain"):
    return f"Content-Type: text/{subtype}; charset=utf-8\r\nContent-Transfer-Encoding: 8bit\r\n\r\n{words}".encode()


def multi(*parts, subtype="mixed", boundary="B1", params=""):
    lines = [f'Content-Type: multipart/{subtype}; boundary="{boundary}"{params}'.encode(), b""]
    for one in parts:
        lines += [f"--{boundary}".encode(), one]
    return b"\r\n".join([*lines, f"--{boundary}--".encode()])


def message(body, sender=OWNER, to=OWN, auth=GOOD, subject="Plan for Q3", extra=()):
    head = [f"Authentication-Results: {auth}"] if auth else []
    head += [f"From: {sender}", f"To: {to}", f"Subject: {subject}", "Date: Sat, 17 Oct 2026 08:59:00 +0000",
             "Message-ID: <inbound-9@office.example>", "MIME-Version: 1.0", *extra]
    return "\r\n".join(head).encode() + b"\r\n" + body + b"\r\n"


def large(*files, words="Here is the plan.", **over):
    return message(multi(text(words), *(files or (part(),))), **over)


SENTINEL = raw(text="the next one")


def ready(world, **options):
    pipe = Pipe(world, **options)
    pipe.wait(lambda x: x.get("event") == "ready")
    return pipe


def deliver(pipe, world, *datas):
    """Put messages in the mailbox, then a small one; return their uids when the small one has been told (so the others are done with)."""
    seen = sum(1 for u in updates(pipe) if u["text"] == "the next one")
    uids = [world["imap"].add(data) for data in datas]
    world["imap"].add(SENTINEL)
    pipe.wait(lambda x: sum(1 for u in updates(pipe) if u["text"] == "the next one") > seen)
    return uids


def mine(pipe):
    return [u for u in updates(pipe) if u["text"] != "the next one"]


def asked(world, uid):
    """The FETCH items asked of a uid, in order."""
    return [c.split(" ", 3)[3][1:-1] for c in world["imap"].commands if c.startswith(f"UID FETCH {uid} ")]


def request(pipe, rid, ref, out, max_bytes=CAP):
    pipe.request({"id": rid, "op": "fetch", "ref": ref, "out": str(out), "max_bytes": max_bytes})
    return pipe.wait(lambda x: x.get("id") == rid, 30.0)[0]


def out_folder(world, name="out"):
    folder = world["tmp"] / name
    folder.mkdir(mode=0o700)
    return folder


HEADER_ASK = "BODY.PEEK[HEADER]<0.65541>"


# --- end to end ----------------------------------------------------------------------------------------------------------------------


def test_a_10_mb_pdf_is_told_by_its_header_structure_and_text_and_fetched_in_pieces_with_its_sha256(world):
    data = pdf(10 * MIB)
    pipe = ready(world)
    [uid] = deliver(pipe, world, large(part(data)))
    [update] = mine(pipe)
    assert update == {"sender": OWNER, "chat": OWNER, "private": True, "text": "Here is the plan.", "action": None, "action_ref": None, "reply_to": None,
                      "attachments": [{"ref": f"1000:{uid}:1", "name": "Q3 plan.pdf", "size": None, "type": "application/pdf"}]}
    listening = asked(world, uid)
    assert listening[:3] == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"] and len(listening) == 4 and re.fullmatch(r"BODY\.PEEK\[1\]<0\.\d+>", listening[3])
    assert world["imap"].served[uid] < 8000, "the file is never read while listening"
    out = out_folder(world)
    answer = request(pipe, 5, f"1000:{uid}:1", out)
    assert answer == {"id": 5, "ok": True, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    assert (out / "content").read_bytes() == data and os.listdir(out) == ["content"]
    fetched = asked(world, uid)[4:]
    assert fetched[:3] == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"] and all(re.fullmatch(r"BODY\.PEEK\[2\]<\d+\.\d+>", c) for c in fetched[3:])
    assert [int(c.split("<")[1].split(".")[0]) for c in fetched[3:]] == [n * MIB for n in range(len(fetched) - 3)] and len(fetched) > 13
    assert pipe.end() == 0
    verbs = set(world["imap"].verbs())
    assert verbs <= set(provider.ALLOWED_IMAP), verbs
    assert "BODY.PEEK[]" not in asked(world, uid)


def test_the_fetch_of_a_25_mib_file_holds_a_few_chunks_and_never_the_file(world, monkeypatch, capsys):
    data = pdf(CAP)
    uid = world["imap"].add(large(part(data)))
    listener = provider.Listener(world["settings"], PASSWORD, out=provider.Out(io.BytesIO()), stdin=io.BytesIO())
    out = out_folder(world)
    tracemalloc.start()
    try:
        started = time.monotonic()
        written = listener.fetch_file(1000, uid, 1, str(out), CAP)
        took = time.monotonic() - started
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert written == {"bytes": CAP, "sha256": hashlib.sha256(data).hexdigest()} and (out / "content").stat().st_size == CAP
    assert peak < 16 * MIB, peak
    with capsys.disabled():
        print(f"\n25 MiB fetch (with tracemalloc on, the fake server in this process): {took:.2f} s, peak {peak / MIB:.1f} MiB")


def test_small_messages_use_exactly_todays_commands_on_one_connection(world):
    pipe = ready(world)
    uid = world["imap"].add(raw(text="small"))
    pipe.wait(lambda x: x.get("event") == "update")
    settle(pipe)
    assert asked(world, uid) == ["RFC822.SIZE", "BODY.PEEK[]"] and world["imap"].connections == 1 and pipe.end() == 0


def test_answers_as_quoted_strings_are_read_like_literals(world):
    world["imap"].quote_short = 10_000
    pipe = ready(world)
    [uid] = deliver(pipe, world, large(part(), words="short words"))
    assert [u["text"] for u in mine(pipe)] == ["short words"] and pipe.end() == 0


# --- a message that fails a check costs a header ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("over,why", [
    ({"auth": None}, "unauthenticated"), ({"sender": "intruder@elsewhere.example"}, "unauthenticated"), ({"sender": OWN}, "self"),
    ({"to": f"{OWN}, other@office.example"}, "not-private"), ({"extra": ["Precedence: bulk"]}, "automatic"),
    ({"extra": ["X-Long: " + "a" * 70_000]}, "size"), ({}, "rate"),
])
def test_a_large_message_that_fails_a_check_costs_a_header_at_most_and_is_told_once(world, monkeypatch, capfd, over, why):
    if why == "rate":
        monkeypatch.setattr(provider.Listener, "permit", lambda self, sender, domain: False)
    pipe = ready(world)
    data = large(subject="Quarterly SECRETSUBJECT", words="SECRETWORDS", **over)
    if why == "rate":
        uid = world["imap"].add(data)
        pipe.wait(lambda x: x.get("kind") == "too-large")
        settle(pipe)
    else:
        [uid] = deliver(pipe, world, data)
    assert mine(pipe) == [] and len(too_large_events(pipe)) == 1
    assert asked(world, uid) == ["RFC822.SIZE", HEADER_ASK]
    assert world["imap"].served[uid] <= provider.HEADER_BLOCK_MAX + 5 < len(data)
    assert world["smtp"].messages == [] and pipe.end() == 0
    err = capfd.readouterr().err
    assert f"dropped a message: {why}" in err
    for planted in ("SECRETSUBJECT", "SECRETWORDS", "office.example", "elsewhere.example", "Q3 plan"):
        assert planted not in err and planted not in too_large_events(pipe)[0]["reason"], planted


def test_a_forward_by_subject_is_told_from_the_header_and_the_structure_with_its_files(world):
    pipe = ready(world)
    [uid] = deliver(pipe, world, large(subject="Fwd: plan"))
    assert mine(pipe) == [{"sender": OWNER, "chat": OWNER, "private": True, "text": None, "action": None, "action_ref": None, "reply_to": None,
                           "forwarded": True, "attachments": [{"ref": f"1000:{uid}:1", "name": "Q3 plan.pdf", "size": None, "type": "application/pdf"}]}]
    assert asked(world, uid) == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"] and too_large_events(pipe) == [] and pipe.end() == 0


def reply(body, tag_line=b"TAG OK done"):
    return body + tag_line + b"\r\n"


def header_reply(rest, name=b"BODY[HEADER]<0>"):
    return reply(b"* 1 FETCH (UID 1 " + name + b" " + rest)


BAD_HEADERS = {
    "no-origin": header_reply(b"{4}\r\nabcd)\r\n", b"BODY[HEADER]"),
    "other-origin": header_reply(b"{4}\r\nabcd)\r\n", b"BODY[HEADER]<5>"),
    "bad": b"TAG BAD no\r\n",
    "literal-over-budget": b"* 1 FETCH (UID 1 BODY[HEADER]<0> {2000000}\r\n",
    "literal-of-5000-digits": b"* 1 FETCH (UID 1 BODY[HEADER]<0> {" + b"9" * 5000 + b"}\r\n",
    "short-literal": header_reply(b"{2}\r\nabcd)\r\n"),
    "endless": b"* OK blah blah\r\n" * 100_000,
}


@pytest.mark.parametrize("name", sorted(BAD_HEADERS))
def test_a_large_message_whose_header_answer_is_refused_for_good_is_told_once(world, capfd, name):
    pipe = ready(world)
    world["imap"].answers[(1, "BODY.PEEK[HEADER]")] = BAD_HEADERS[name]
    [uid] = deliver(pipe, world, large())
    assert uid == 1 and mine(pipe) == [] and len(too_large_events(pipe)) == 1
    assert capfd.readouterr().err.count("dropped a message: ") == 1 and pipe.end() == 0


def test_a_message_that_is_gone_before_its_header_is_read_is_not_told(world):
    pipe = ready(world)
    imap = world["imap"]

    class Gone(dict):
        """The message leaves the mailbox as its header is asked for."""

        def items(self):
            if imap.commands[-1].startswith("UID FETCH 1 (BODY.PEEK[HEADER]"):
                del imap.messages[1]
                return [((1, "BODY.PEEK[HEADER]"), b"TAG OK done\r\n")]
            return []
    imap.answers = Gone()
    [uid] = deliver(pipe, world, large())
    assert asked(world, uid) == ["RFC822.SIZE", HEADER_ASK, "RFC822.SIZE"] and mine(pipe) == [] and too_large_events(pipe) == []
    assert pipe.end() == 0


def test_a_message_whose_size_the_server_does_not_give_is_not_told(world):
    pipe = ready(world)
    world["imap"].sizes[1] = None
    [uid] = deliver(pipe, world, large())
    assert asked(world, uid) == ["RFC822.SIZE"] and mine(pipe) == [] and too_large_events(pipe) == [] and pipe.end() == 0


@pytest.mark.parametrize("rest", [b"{3}\r\nHer)\r\n", b"NIL)\r\n", b'"")\r\n'])
def test_a_text_answered_shorter_than_the_structure_says_is_not_read_as_the_text(world, capfd, rest):
    pipe = ready(world)
    world["imap"].answers[(1, "BODY.PEEK[1]")] = header_reply(rest, b"BODY[1]<0>")
    deliver(pipe, world, large(words="Here is the plan, but only if the total is under 100."))
    assert mine(pipe) == [] and len(too_large_events(pipe)) == 1 and "dropped a message: unreadable" in capfd.readouterr().err
    assert pipe.end() == 0


def test_a_text_answered_longer_than_the_structure_says_is_whole_and_read(world):
    world["imap"].octets_off = -3
    pipe = ready(world)
    deliver(pipe, world, large(words="Here is the whole plan."))
    assert [u["text"] for u in mine(pipe)] == ["Here is the whole plan."] and pipe.end() == 0


def test_a_leaf_that_calls_itself_a_multipart_is_told(world, capfd):
    pipe = ready(world)
    world["imap"].structures[1] = b'("multipart" "related" NIL NIL NIL NIL 0)'
    deliver(pipe, world, large())
    assert mine(pipe) == [] and len(too_large_events(pipe)) == 1 and "dropped a message: unparsable" in capfd.readouterr().err
    assert pipe.end() == 0


def test_reply_to_is_built_in_the_large_path_as_in_the_small_one(world):
    pipe = ready(world)
    pipe.request({"id": 1, "op": "send", "chat": OWNER, "message": {"text": "card", "actions": [], "link": None, "document": None}})
    sent = pipe.wait(lambda x: x.get("id") == 1)[0]["message_id"]
    deliver(pipe, world, large(extra=[f"In-Reply-To: {sent}"]), large(extra=["In-Reply-To: <guess@office.example>"]))
    assert [u["reply_to"] for u in mine(pipe)] == [sent, None] and pipe.end() == 0


# --- the structure and the text ----------------------------------------------------------------------------------------------------------


def told(pipe, world, data, capfd, why):
    """The message is not served: one log line of its class and one event; the next small message is served."""
    before = len(too_large_events(pipe))
    [uid] = deliver(pipe, world, data)
    assert mine(pipe) == [] and len(too_large_events(pipe)) == before + 1
    assert capfd.readouterr().err.count(f"dropped a message: {why}") == 1
    return uid


def test_a_text_over_the_budget_is_not_read(world, capfd):
    pipe = ready(world)
    uid = told(pipe, world, large(words="words " * 200_000), capfd, "size")
    assert asked(world, uid) == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"] and world["imap"].served[uid] < 5000 and pipe.end() == 0


def test_a_text_that_fills_what_was_asked_for_is_refused_whatever_the_structure_said(world, capfd):
    world["imap"].octets_off = -2_000_000
    pipe = ready(world)
    uid = told(pipe, world, large(words="words " * 200_000), capfd, "size")
    assert len(asked(world, uid)) == 4 and world["imap"].served[uid] < provider.MAX_SIZE and pipe.end() == 0


def test_a_structure_over_256_kib_is_refused_and_the_next_message_is_served(world, capfd):
    pipe = ready(world)
    uid = world["imap"].add(large())
    world["imap"].structures[uid] = b'("text" "plain" ("x" "' + b"a" * (provider.STRUCTURE_MAX + 100) + b'") NIL NIL "7bit" 5 1)'
    pipe.wait(lambda x: x.get("kind") == "too-large")
    deliver(pipe, world)
    assert mine(pipe) == [] and asked(world, uid) == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"]
    assert "dropped a message: size" in capfd.readouterr().err and pipe.end() == 0


@pytest.mark.parametrize("how,why", [("odd", "unparsable"), ("bad", "unreadable")])
def test_an_odd_structure_or_a_bad_answer_is_told_once(world, capfd, how, why):
    pipe = ready(world)
    data = large()
    uid = max(world["imap"].messages, default=0) + 1
    if how == "odd":
        world["imap"].structures[uid] = b'("text" "plain" %)'
    else:
        world["imap"].bad_structure.add(uid)
    assert told(pipe, world, data, capfd, why) == uid
    assert asked(world, uid) == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"] and pipe.end() == 0


def test_a_message_with_no_text_and_no_file_is_told(world, capfd):
    pipe = ready(world)
    body = multi(part(BIG, None, "application/pgp-encrypted", disposition=None), part(BIG, None, "application/octet-stream", disposition=None),
                 subtype="encrypted")
    told(pipe, world, message(body), capfd, "empty")
    assert pipe.end() == 0


def test_a_slow_child_is_told(world, monkeypatch, capfd):
    def slow(data):
        raise provider.TooSlow()
    monkeypatch.setattr(provider, "part_text_in_child", slow)
    pipe = ready(world)
    world["imap"].add(large())
    pipe.wait(lambda x: x.get("kind") == "too-large")
    assert len(too_large_events(pipe)) == 1 and mine(pipe) == [] and pipe.end() == 0
    assert "dropped a message: slow" in capfd.readouterr().err


def test_a_blank_plain_text_falls_back_to_the_html_and_a_quoted_one_does_not(world):
    pipe = ready(world)
    alternative = multi(text("  \r\n "), text("<p>the <b>html</b> words</p><blockquote>old</blockquote>", "html"), subtype="alternative", boundary="B2")
    [uid] = deliver(pipe, world, message(multi(alternative, part())))
    assert [u["text"] for u in mine(pipe)] == ["the html words"]
    assert [c.split("<")[0] for c in asked(world, uid)[3:]] == ["BODY.PEEK[1.1]", "BODY.PEEK[1.2]"]
    quoted = multi(text("> old words"), text("<p>html words</p>", "html"), subtype="alternative", boundary="B2")
    [uid] = deliver(pipe, world, message(multi(quoted, part())))
    assert mine(pipe)[-1]["text"] is None and [c.split("<")[0] for c in asked(world, uid)[3:]] == ["BODY.PEEK[1.1]"]
    assert pipe.end() == 0


def test_an_html_only_message_is_read_and_a_forward_marker_in_the_text_flags_it(world):
    pipe = ready(world)
    deliver(pipe, world, message(multi(text("<p>only html</p>", "html"), part())),
            large(words="see this\r\n---------- Forwarded message ---------\r\nFrom: x"))
    first, second = mine(pipe)
    assert first["text"] == "only html" and "forwarded" not in first
    assert second["forwarded"] is True and second["text"] == "see this" and pipe.end() == 0


def test_a_charset_or_an_encoding_of_the_text_is_taken_only_from_the_closed_forms(world, capfd):
    pipe = ready(world)
    odd_charset = b'Content-Type: text/plain; charset="x y\\"z"\r\nContent-Transfer-Encoding: 8bit\r\n\r\nplain words'
    qp = b"Content-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: quoted-printable\r\n\r\ncaf=C3=A9 ok"
    deliver(pipe, world, message(multi(odd_charset, part())), message(multi(qp, part())))
    assert [u["text"] for u in mine(pipe)] == ["plain words", "caf\u00e9 ok"]
    uue = b"Content-Type: text/plain\r\nContent-Transfer-Encoding: x-uuencode\r\n\r\nbegin 644 x"
    [uid] = deliver(pipe, world, message(multi(uue, part())))
    assert len(too_large_events(pipe)) == 1 and pipe.end() == 0


def test_signed_inline_and_several_files_with_their_names_as_the_library_reads_them(world):
    pipe = ready(world)
    small = b"tiny"
    signed = multi(multi(text("signed words"), part(), boundary="B2"), part(small, "smime.p7s", "application/pkcs7-signature"), subtype="signed")
    deliver(pipe, world, message(signed))
    files = [part(), part(small, "logo.png", "image/png", disposition="inline", cid="logo@office.example"), part(small, None),
             part(small, params="filename*=utf-8''Zurich%20plan.pdf"),
             part(small, params="filename*0*=utf-8''long%20; filename*1=name.pdf"),
             part(small, params='filename="=?utf-8?b?UsOpc3Vtw6kucGRm?="'),
             part(small, params="filename*=utf-8''..%2F..%2Fetc%2Fpasswd"),
             part(small, params="filename*=utf-8''a%E2%80%AEfdp%0Ab.exe"),
             part(small, None, 'application/pdf; name="by type.pdf"', disposition="inline")]
    deliver(pipe, world, large(*files))
    first, second = mine(pipe)
    assert first["text"] == "signed words" and [f["name"] for f in first["attachments"]] == ["Q3 plan.pdf", "smime.p7s"]
    assert [f["name"] for f in second["attachments"]] == ["Q3 plan.pdf", None, "Zurich plan.pdf", "long name.pdf", "R\u00e9sum\u00e9.pdf", "passwd",
                                                          "a fdp b.exe", "by type.pdf"]
    assert [f["ref"].split(":")[2] for f in second["attachments"]] == [str(n) for n in range(1, 9)]
    assert pipe.end() == 0


def attached(body):
    return b"Content-Type: message/rfc822\r\nContent-Disposition: attachment\r\n\r\n" + message(body)


INNER = pdf(MIB + 777)


@pytest.mark.parametrize("subject", ["Plan for Q3", "Fwd: plan"])
@pytest.mark.parametrize("body,section", [(multi(text("old"), part(INNER, "Inner.pdf"), boundary="B2"), "2.2"), (part(INNER, "Inner.pdf"), "2.1")],
                         ids=["multipart", "one-part"])
def test_a_file_of_an_attached_message_is_listed_after_the_outer_one_and_fetched_byte_for_byte(world, subject, body, section):
    pipe = ready(world)
    [uid] = deliver(pipe, world, large(attached(body), part(b"x", "Beside.pdf"), subject=subject))
    [update] = mine(pipe)
    forward = subject.startswith("Fwd")
    assert update["forwarded"] is True and update["text"] == (None if forward else "Here is the plan.")
    assert [(f["ref"], f["name"]) for f in update["attachments"]] == [(f"1000:{uid}:1", "Beside.pdf"), (f"1000:{uid}:2", "Inner.pdf")]
    listening = asked(world, uid)
    assert listening[:3] == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"]
    assert listening[3:] == [] if forward else len(listening) == 4 and listening[3].startswith("BODY.PEEK[1]<0.")
    out = out_folder(world)
    answer = request(pipe, 5, f"1000:{uid}:2", out)
    assert answer["ok"] is True and (out / "content").read_bytes() == INNER, answer
    fetched = asked(world, uid)[len(listening):]
    assert fetched[:3] == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"]
    rest = len(email_kit.parts_of(world["imap"].messages[uid])[1][section]) - MIB + 1      # what the structure says is left, and a byte to find the end
    assert fetched[3:] == [f"BODY.PEEK[{section}]<0.{MIB}>", f"BODY.PEEK[{section}]<{MIB}.{rest}>"]
    assert pipe.end() == 0


@pytest.mark.parametrize("subject", ["Plan for Q3", "Fwd: plan"])
def test_the_same_forward_has_the_same_files_numbers_and_bytes_on_the_small_and_the_large_path(world, subject):
    deeper = b"Content-Type: message/rfc822\r\n\r\n" + message(multi(text("older"), part(b"third", "Third.pdf"), boundary="B3"))
    data = message(multi(text(), part(b"one", "One.pdf"),
                         attached(multi(text("old"), part(b"in one", "In one.pdf"), deeper, part(b"in two", "=?utf-8?q?In_t=C3=A9_two.pdf?="), boundary="B2")),
                         part(b"two", "Two.pdf"), attached(part(b"alone", "Alone.pdf"))), subject=subject)
    want = [("One.pdf", b"one"), ("Two.pdf", b"two"), ("In one.pdf", b"in one"), ("In t\u00e9 two.pdf", b"in two"), ("Alone.pdf", b"alone")]
    pipe, uid = ready(world), 7
    for path, stated in (("small", len(data)), ("large", 2 * MIB)):          # the size the server states chooses the path
        world["imap"].sizes[uid] = stated
        assert deliver_at(pipe, world, uid, data) == uid
        update = mine(pipe)[-1]
        assert update["forwarded"] is True and update["text"] == (None if subject.startswith("Fwd") else "Here is the plan."), path
        assert [(f["ref"], f["name"]) for f in update["attachments"]] == [(f"1000:{uid}:{n}", name) for n, (name, _) in enumerate(want, 1)], path
        for n, (_, content) in enumerate(want, 1):
            out = out_folder(world, f"{path}-{n}")
            answer = request(pipe, uid * 10 + n, f"1000:{uid}:{n}", out)
            assert answer["ok"] is True and (out / "content").read_bytes() == content, (path, n, answer)
        assert ("BODY.PEEK[]" in asked(world, uid)) is (path == "small")
        uid += 2
    assert pipe.end() == 0


def deliver_at(pipe, world, uid, data):
    seen = sum(1 for u in updates(pipe) if u["text"] == "the next one")
    world["imap"].add(data, uid)
    world["imap"].add(SENTINEL, uid + 1)
    pipe.wait(lambda x: sum(1 for u in updates(pipe) if u["text"] == "the next one") > seen)
    return uid


@pytest.mark.parametrize("how", ["odd", "bad", "over the limit"])
def test_a_forward_by_subject_whose_structure_cannot_be_used_is_still_told_as_a_forward_and_the_next_one_is_read(world, how):
    pipe, imap, uid = ready(world), world["imap"], 7
    if how == "odd":
        imap.structures[uid] = b"(" * 120 + b")" * 120
    elif how == "bad":
        imap.bad_structure.add(uid)
    else:
        imap.structures[uid] = b'("text" "plain" ("a" "' + b"x" * (300 * 1024) + b'") NIL NIL "7bit" 5 1)'
    deliver_at(pipe, world, uid, large(subject="Fwd: plan"))
    [update] = mine(pipe)
    assert update["forwarded"] is True and update["text"] is None and "attachments" not in update
    assert too_large_events(pipe) == [] and asked(world, uid) == ["RFC822.SIZE", HEADER_ASK, "BODYSTRUCTURE"]
    deliver_at(pipe, world, uid + 2, large(subject="Fwd: plan"))
    assert [f["name"] for f in mine(pipe)[-1]["attachments"]] == ["Q3 plan.pdf"] and pipe.end() == 0


# --- the fetch ----------------------------------------------------------------------------------------------------------------------------


def told_file(pipe, world, data, n=1):
    [uid] = deliver(pipe, world, data)
    return uid, f"1000:{uid}:{n}"


def parts_asked(world, uid):
    return [c for c in asked(world, uid) if c.startswith("BODY.PEEK[2]")]


def test_a_file_over_the_cap_is_listed_with_a_size_over_it_and_one_whose_encoded_size_is_over_the_bound_is_refused_before_a_read(world, monkeypatch):
    pipe = ready(world)
    uid, ref = told_file(pipe, world, large())
    answer = request(pipe, 5, ref, out_folder(world), max_bytes=100_000)
    assert answer["ok"] is False and answer["kind"] == "usage" and "at most 100000 are taken" in answer["reason"]
    assert parts_asked(world, uid) == []
    answer = request(pipe, 6, ref, out_folder(world, "two"), max_bytes=len(BIG) - 1)
    assert answer["ok"] is False and answer["kind"] == "usage" and f"at most {len(BIG) - 1} are taken" in answer["reason"]
    assert parts_asked(world, uid) and os.listdir(world["tmp"] / "two") == []
    monkeypatch.setitem(provider.CAPABILITIES, "max_attachment_bytes", 100_000)
    uid, ref = told_file(pipe, world, large())
    assert mine(pipe)[-1]["attachments"][0]["size"] > 100_000 and parts_asked(world, uid) == []
    assert pipe.end() == 0


@pytest.mark.parametrize("encoding,data", [("7bit", b"line\r\n" * 200_000), ("binary", BIG), ("quoted-printable", b"caf=C3=A9 =\r\nmore\r\n" * 150_000)],
                         ids=["7bit", "binary", "quoted-printable"])
def test_each_encoding_is_decoded_as_the_library_decodes_it(world, encoding, data):
    from email import message_from_bytes, policy
    pipe = ready(world)
    one = part(body=data, name="a.txt", ctype="application/octet-stream", encoding=encoding)
    uid, ref = told_file(pipe, world, large(one))
    out = out_folder(world)
    answer = request(pipe, 5, ref, out)
    assert answer["ok"] is True, answer
    theirs = list(message_from_bytes(world["imap"].messages[uid], policy=policy.default).iter_attachments())[0].get_payload(decode=True)
    assert (out / "content").read_bytes() == theirs and answer["bytes"] == len(theirs)
    assert pipe.end() == 0


def test_an_empty_file_is_written_empty_and_an_exact_multiple_of_a_chunk_is_probed_to_its_end(world):
    pipe = ready(world)
    empty = part(body=b"", name="empty.txt", ctype="application/octet-stream", encoding="7bit")
    exact = part(body=b"y" * (2 * MIB), name="exact.bin", ctype="application/octet-stream", encoding="binary")
    uid, _ = told_file(pipe, world, large(empty, exact))
    assert request(pipe, 5, f"1000:{uid}:1", out_folder(world, "e"))["bytes"] == 0
    assert request(pipe, 6, f"1000:{uid}:2", out_folder(world, "x"))["bytes"] == 2 * MIB
    assert [c.split("<")[1] for c in asked(world, uid) if c.startswith("BODY.PEEK[3]")] == [f"0.{MIB}>", f"{MIB}.{MIB}>", f"{2 * MIB}.1>"]
    assert pipe.end() == 0


@pytest.mark.parametrize("off,asks", [(5, 2), (-5, 2), (MIB, 2), (-MIB, 1)])
def test_a_wrong_count_of_the_server_gives_no_file_rather_than_a_cut_one_and_stops_at_the_first_wrong_answer(world, off, asks):
    pipe = ready(world)
    uid, ref = told_file(pipe, world, large())
    world["imap"].octets_off = off
    out = out_folder(world)
    answer = request(pipe, 5, ref, out)
    assert answer["ok"] is False and answer["kind"] == "failed" and os.listdir(out) == []
    assert len(parts_asked(world, uid)) == asks
    assert pipe.end() == 0


@pytest.mark.parametrize("body", [b"QUJD!!!!" + b"QUJD" * 300_000, b"QUJD" * 300_000 + b"QQ==QUJD", b"QUJD" * 300_000 + b"QQ", b"QUJD" * 300_000 + b"Q===",
                                  b"QUJD" * 300_000 + b"====", b"QQ==" + b"QUJD" * 300_000],
                         ids=["outside-the-alphabet", "data-after-padding", "short", "three-pads", "only-pads", "padding-first"])
def test_base64_that_is_not_base64_gives_no_file(world, body):
    pipe = ready(world)
    uid, ref = told_file(pipe, world, large(part(body=body)))
    out = out_folder(world)
    answer = request(pipe, 5, ref, out)
    assert answer["ok"] is False and answer["kind"] == "failed" and os.listdir(out) == []
    assert pipe.end() == 0


def test_a_quoted_printable_line_over_a_mebibyte_and_an_unknown_encoding_give_no_file(world):
    pipe = ready(world)
    qp = part(body=b"a" * (MIB + 100), name="a.txt", ctype="application/octet-stream", encoding="quoted-printable")
    uue = part(body=b"x" * (MIB + 100), name="b.txt", ctype="application/octet-stream", encoding="x-uuencode")
    uid, _ = told_file(pipe, world, large(qp, uue))
    for n, rid in ((1, 5), (2, 6)):
        out = out_folder(world, f"o{n}")
        answer = request(pipe, rid, f"1000:{uid}:{n}", out)
        assert answer["ok"] is False and answer["kind"] == "failed" and os.listdir(out) == []
    assert pipe.end() == 0


def test_a_message_that_is_gone_or_no_longer_passes_gives_no_file(world, capfd):
    pipe = ready(world)
    uid, ref = told_file(pipe, world, large())
    out = out_folder(world)
    good = world["imap"].messages[uid]
    for rid, data in enumerate((large(auth=None), large(extra=["Precedence: bulk"]), large(words="x" * MIB, sender="intruder@elsewhere.example")), 5):
        world["imap"].messages[uid] = data
        answer = request(pipe, rid, ref, out)
        assert answer["ok"] is False and answer["kind"] == "failed" and "no longer passes the channel's checks" in answer["reason"]
    world["imap"].messages[uid] = good
    assert "no longer passes" in request(pipe, 10, f"1000:{uid}:2", out)["reason"]
    world["imap"].structures[uid] = b"(x"
    assert "no longer passes" in request(pipe, 11, ref, out)["reason"]
    del world["imap"].structures[uid]
    del world["imap"].messages[uid]
    answer = request(pipe, 12, ref, out)
    assert answer["ok"] is False and answer["kind"] == "gone" and os.listdir(out) == [] and pipe.end() == 0
    err = capfd.readouterr().err
    assert "office.example" not in err and "1000:" not in err and "Q3 plan" not in err and PASSWORD not in err


@pytest.mark.parametrize("switch", ["cut_literal", "ignore_partial", "fail_fetch"])
def test_a_broken_answer_during_a_fetch_is_a_failed_answer_with_no_file(world, switch):
    pipe = ready(world)
    uid, ref = told_file(pipe, world, large())
    if switch == "cut_literal":
        world["imap"].cut_literal.add(uid)
    else:
        setattr(world["imap"], switch, True)
    out = out_folder(world)
    answer = request(pipe, 5, ref, out)
    assert answer["ok"] is False and answer["kind"] == "failed" and os.listdir(out) == []
    assert pipe.end() == 0


def test_the_whole_fetch_has_a_time_limit(world, monkeypatch):
    pipe = ready(world)
    uid, ref = told_file(pipe, world, large())
    monkeypatch.setattr(provider, "FETCH_TOTAL_SECONDS", 0)
    out = out_folder(world)
    answer = request(pipe, 5, ref, out)
    assert answer["ok"] is False and answer["kind"] == "failed" and os.listdir(out) == [] and pipe.end() == 0


class Lines:
    """An imaplib connection as Bounded sees one, the server's bytes given."""

    def __init__(self, data):
        self.file, self.sock = io.BytesIO(data), self

    def settimeout(self, seconds):
        pass


def bounded(data, budget=1000, seconds=5.0):
    found = provider.Bounded(Lines(data))
    found.arm(budget, time.monotonic() + seconds)
    return found


def test_the_bounded_reader_refuses_a_literal_on_its_size_a_long_line_and_a_late_server():
    reader = bounded(b"abc\r\ndefgh", budget=100)
    assert reader.readline() == b"abc\r\n" and reader.read(5) == b"defgh" and reader.left == 90 and reader.readline() == b""
    with pytest.raises(provider.OverBudget):
        bounded(b"x" * 10, budget=5).read(6)
    with pytest.raises(provider.OverBudget):
        bounded(b"x" * 5000, budget=100).readline()
    for digits in (13, 500, 900):
        with pytest.raises(provider.OverBudget):
            bounded(b"1 (BODY {" + b"9" * digits + b"}\r\n").readline()
    assert bounded(b"1 (BODY {999999999999}\r\n").readline()
    with pytest.raises(TimeoutError):
        bounded(b"abc\r\n", seconds=-1).readline()


# --- one message never breaks the mailbox -----------------------------------------------------------------------------------------------


class Wall:
    """A wall clock the test moves."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def preload(world, retry=None, last=0):
    """The cursor as a run before left it, so that the messages already in the mailbox are read."""
    folder = private(world["state"])
    (folder / "cursor.json").write_text(json.dumps({"uidvalidity": 1000, "last_uid": last, **({"retry": retry} if retry else {})}))
    return folder / "cursor.json"


def until(test, seconds=30.0):
    deadline = time.monotonic() + seconds
    while not test():
        assert time.monotonic() < deadline, "not in time"
        time.sleep(0.02)


def stored(cursor):
    return json.loads(cursor.read_text()).get("retry", {})


@pytest.mark.parametrize("how", ["cut_literal", "garbage"])
def test_a_connection_broken_by_one_message_leaves_the_main_one_and_the_message_is_tried_again_then_told_too_large(world, monkeypatch, capfd, how):
    counted = []
    monkeypatch.setattr(provider.Listener, "permit", lambda self, sender, domain: counted.append(sender) or True)
    wall = Wall()
    pipe = ready(world, wall=wall)
    uid = max(world["imap"].messages, default=0) + 1
    getattr(world["imap"], how).add(uid)
    deliver(pipe, world, large())

    def tries():
        return sum(1 for c in asked(world, uid) if c == HEADER_ASK)
    for n in (2, 3, 4, 5):
        if too_large_events(pipe):
            break
        settle(pipe, 0.3)
        assert tries() == n - 1, "not before 300 s have passed since the last try"
        wall.now += 1801
        until(lambda: tries() == n or too_large_events(pipe))
    pipe.wait(lambda x: x.get("kind") == "too-large")
    settle(pipe)
    assert mine(pipe) == [] and len(too_large_events(pipe)) == 1 and not [x for x in pipe.lines if x.get("kind") == "skipped"]
    assert tries() == provider.ATTEMPTS and counted.count(OWNER) == 2, "once for the large message over all its tries, once for the small one"
    deliver(pipe, world)
    assert world["imap"].commands.count("EXAMINE INBOX") == 1 + tries(), "the mailbox connection was opened once and never again"
    assert pipe.end() == 0


def test_three_messages_that_break_the_connection_do_not_starve_a_good_one_and_connections_stay_bounded(world):
    for _ in range(4):
        world["imap"].add(large())
    world["imap"].garbage.update((1, 2, 3))
    cursor = preload(world)
    wall = Wall()
    pipe = ready(world, wall=wall)
    pipe.wait(lambda x: x.get("event") == "update")
    settle(pipe)        # many polls
    assert [c for c in asked(world, 4)].count(HEADER_ASK) == 1 and world["imap"].connections == 5, "the mailbox's, three broken, one for the good one"
    assert {k: v["n"] for k, v in stored(cursor).items()} == {"1": 1, "2": 1, "3": 1}
    wall.now += provider.RETRY_LARGE + 1
    until(lambda: world["imap"].connections >= 8)
    settle(pipe)
    assert world["imap"].connections == 8, "one more try each, and no more until 300 s more"
    assert {k: (v["n"], v["large"], v["next"]) for k, v in stored(cursor).items()} == {k: (2, True, wall.now + 300) for k in ("1", "2", "3")}
    assert too_large_events(pipe) == [] and pipe.end() == 0


def test_the_retries_of_a_pass_leave_one_connection_for_a_new_message(world):
    for _ in range(4):
        world["imap"].add(large())
    world["imap"].garbage.update((1, 2, 3))
    entry = {"n": 1, "first": 1000.0, "large": True}
    cursor = preload(world, {str(k): dict(entry) for k in (1, 2, 3)}, last=3)
    pipe = ready(world, wall=Wall(), poll_seconds=30)
    pipe.wait(lambda x: x.get("event") == "update")
    settle(pipe)
    assert [HEADER_ASK in asked(world, uid) for uid in (1, 2, 3, 4)] == [True, True, True, True]
    order = [int(c.split()[2]) for c in world["imap"].commands if c.endswith(f"({HEADER_ASK})")]
    assert order[:3] == [1, 2, 4], "two connections for the retries, the third kept for what is new"
    assert stored(cursor)["3"]["n"] == 2 and pipe.end() == 0


@pytest.mark.parametrize("after", ["soon", None, True, float("nan"), float("inf"), 10 ** 12, 1000.0 + 301])
def test_a_stored_next_try_that_is_no_time_or_too_far_ahead_means_now(world, after):
    world["imap"].add(large())
    preload(world, {"1": {"n": 1, "first": 1000.0, "large": True, "next": after}}, last=1)
    pipe = ready(world, wall=Wall())
    pipe.wait(lambda x: x.get("event") == "update")
    assert pipe.end() == 0


def test_a_stored_next_try_within_300_seconds_is_waited_for(world):
    world["imap"].add(large())
    preload(world, {"1": {"n": 1, "first": 1000.0, "large": True, "next": 1300.0}}, last=1)
    wall = Wall()
    pipe = ready(world, wall=wall)
    settle(pipe)
    assert asked(world, 1) == []
    wall.now = 1300.0
    pipe.wait(lambda x: x.get("event") == "update")
    assert pipe.end() == 0


def test_210_large_messages_with_three_that_break_the_connection_lose_none_of_the_others(world, monkeypatch):
    monkeypatch.setattr(provider.Listener, "permit", lambda self, sender, domain: True)
    monkeypatch.setattr(provider, "part_text_in_child", lambda data: ("Here is the plan.", False, False))
    data = large(part(b"x", "a.pdf"))
    for uid in range(1, 211):
        world["imap"].add(data)
        world["imap"].sizes[uid] = provider.MAX_SIZE + 1
    world["imap"].garbage.update((1, 2, 3))
    cursor = preload(world)
    assert provider.RETRY_MAX == 200
    pipe = ready(world, wall=Wall())
    until(lambda: len(updates(pipe)) >= 207, 60.0)
    settle(pipe)
    told_uids = sorted(int(u["attachments"][0]["ref"].split(":")[1]) for u in updates(pipe))
    assert told_uids == list(range(4, 211))
    assert set(stored(cursor)) == {"1", "2", "3"} and json.loads(cursor.read_text())["last_uid"] == 210
    assert not [x for x in pipe.lines if x.get("event") == "error"] and pipe.end() == 0


def test_a_full_list_gives_up_what_was_tried_first_and_a_large_one_is_told_as_too_large(world, monkeypatch, capfd):
    monkeypatch.setattr(provider, "RETRY_MAX", 2)
    listener = provider.Listener(world["settings"], PASSWORD, out=provider.Out(io.BytesIO()), stdin=io.BytesIO())
    listener.retry = {"1": {"n": 0, "first": 1, "large": True}, "2": {"n": 2, "first": 7, "large": True}, "3": {"n": 1, "first": 5}}
    events = []
    listener.error_event = lambda kind, reason: events.append(kind)
    listener.evict()
    assert set(listener.retry) == {"1", "2"} and events == ["skipped"], "a small one as before"
    listener.retry["4"] = {"n": 1, "first": 9, "large": True}
    listener.evict()
    assert set(listener.retry) == {"1", "4"} and events == ["skipped", "too-large"], "one never tried is the last to go"
    assert "dropped a message: unreadable" in capfd.readouterr().err


def test_a_login_refused_for_the_second_connection_does_not_end_the_process(world):
    world["imap"].refuse_login_after = 1
    pipe = ready(world)
    [uid] = deliver(pipe, world, large())
    settle(pipe)
    assert mine(pipe) == [] and pipe.code is None and not [x for x in pipe.lines if x.get("event") == "error"]
    assert pipe.end() == 0


def test_a_side_connection_that_drips_its_examine_is_given_up_at_the_time_limit(world, monkeypatch):
    monkeypatch.setattr(provider, "LARGE_SECONDS", 1.0)
    world["imap"].drip_examine_after = 1
    pipe = ready(world)
    started = time.monotonic()
    deliver(pipe, world, large())
    assert time.monotonic() - started < 8 and mine(pipe) == [] and pipe.end() == 0


def test_another_uidvalidity_on_the_side_connection_is_tried_again_not_read(world):
    pipe = ready(world)
    world["imap"].uidvalidity = 2000
    uid = world["imap"].add(large())
    for _ in range(100):
        if "RFC822.SIZE" in asked(world, uid):
            break
        time.sleep(0.02)
    settle(pipe)
    assert set(asked(world, uid)) == {"RFC822.SIZE"} and mine(pipe) == [] and too_large_events(pipe) == []
    assert pipe.end() == 0


NOTHING = {"nothing": b"TAG OK done\r\n", "another-uid": b"* 1 FETCH (UID 2 BODY[HEADER]<0> {4}\r\nabcd)\r\nTAG OK done\r\n"}


@pytest.mark.parametrize("item,how", [("BODY.PEEK[HEADER]", "nothing"), ("BODY.PEEK[HEADER]", "another-uid"), ("BODYSTRUCTURE", "nothing"),
                                      ("BODY.PEEK[1]", "nothing")])
def test_what_the_side_connection_does_not_have_while_the_mailbox_has_it_is_tried_again_and_told_once(world, item, how):
    wall = Wall()
    pipe = ready(world, wall=wall)
    world["imap"].answers[(1, item)] = NOTHING[how]
    [uid] = deliver(pipe, world, large())

    def tries():
        return sum(1 for c in asked(world, uid) if c == HEADER_ASK)
    assert uid == 1 and too_large_events(pipe) == [], "not dropped for good at once"
    for n in (2, 3):
        until(lambda: stored(world["state"] / "cursor.json").get("1", {}).get("n") == n - 1)         # the try before is over and saved
        wall.now += 1801
        until(lambda: tries() == n)
    pipe.wait(lambda x: x.get("kind") == "too-large")
    settle(pipe)
    assert len(too_large_events(pipe)) == 1 and tries() == provider.ATTEMPTS and mine(pipe) == [] and pipe.end() == 0


def refs(*pipes):
    return sorted(int(u["attachments"][0]["ref"].split(":")[1]) for pipe in pipes for u in updates(pipe))


def four_pending(world, **over):
    for _ in range(4):
        world["imap"].add(large(**over))
    return preload(world, {str(k): {"n": 0, "first": 1000.0, "large": True} for k in range(1, 5)}, last=4)


@pytest.mark.parametrize("over", [{}, {"auth": None}], ids=["updates", "events"])
def test_a_stop_in_the_middle_of_a_retry_pass_repeats_nothing(world, monkeypatch, over):
    cursor = four_pending(world, **over)
    real = provider.Listener.handle_uid

    def stopping(self, box, uid):
        real(self, box, uid)
        if uid == 2:
            self.finish(0)
    monkeypatch.setattr(provider.Listener, "handle_uid", stopping)
    first = ready(world, wall=Wall())
    until(lambda: first.code is not None)
    assert set(stored(cursor)) == {"3", "4"}
    monkeypatch.setattr(provider.Listener, "handle_uid", real)
    second = ready(world, wall=Wall())
    until(lambda: not stored(cursor))
    settle(second)
    if over:
        assert len(too_large_events(first)) == 2 and len(too_large_events(second)) == 2
    else:
        assert refs(first, second) == [1, 2, 3, 4]
    assert second.end() == 0


def test_the_mailbox_connection_lost_in_the_middle_of_a_retry_pass_repeats_nothing(world):
    cursor = four_pending(world)
    world["imap"].answers[(4, "RFC822.SIZE")] = b"this is not IMAP at all\r\n"
    first = ready(world, wall=Wall())
    until(lambda: first.code is not None)
    assert set(stored(cursor)) == {"4"}
    world["imap"].answers.clear()
    second = ready(world, wall=Wall())
    until(lambda: not stored(cursor))
    settle(second)
    assert refs(first, second) == [1, 2, 3, 4] and second.end() == 0


def test_a_message_that_arrives_while_the_retries_have_a_connection_is_read_on_a_fresh_one(world):
    world["imap"].fixed_view = True
    world["imap"].add(large())
    cursor = preload(world, {"1": {"n": 0, "first": 1000.0, "large": True}}, last=1)

    def arrive(uid, item):
        if uid == 1 and item.startswith("BODY.PEEK[1]") and 2 not in world["imap"].messages:
            world["imap"].add(large())
    world["imap"].before = arrive
    pipe = ready(world, wall=Wall(), poll_seconds=30)
    until(lambda: len(updates(pipe)) == 2, 10.0)
    settle(pipe)
    assert refs(pipe) == [1, 2] and asked(world, 2).count(HEADER_ASK) == 1 and stored(cursor) == {} and pipe.end() == 0


def test_a_uidvalidity_change_tells_every_pending_large_message_and_no_small_one(world):
    folder = private(world["state"])
    retry = {"1": {"n": 1, "first": 1000.0, "large": True}, "2": {"n": 1, "first": 1000.0}, "3": {"n": 0, "first": 1000.0, "large": True}}
    (folder / "cursor.json").write_text(json.dumps({"uidvalidity": 999, "last_uid": 3, "retry": retry}))
    pipe = ready(world)
    deliver(pipe, world)
    assert len(too_large_events(pipe)) == 2 and len([x for x in pipe.lines if x.get("event") == "error"]) == 2
    assert stored(folder / "cursor.json") == {} and pipe.end() == 0


def test_the_retries_try_the_small_ones_first_by_uid_and_then_the_least_tried_large_ones(world):
    for data in (large(), SENTINEL, large(), SENTINEL):
        world["imap"].add(data)
    old = {"first": 1000.0}
    cursor = preload(world, {"1": {"n": 2, "large": True, **old}, "2": {"n": 2, **old}, "3": {"n": 0, "large": True, **old}, "4": {"n": 1, **old}},
                     last=4)
    pipe = ready(world, wall=Wall())
    until(lambda: not stored(cursor))
    order = [int(c.split()[2]) for c in world["imap"].commands if c.endswith("(RFC822.SIZE)")]
    assert order == [2, 4, 3, 1] and pipe.end() == 0


def searches(world):
    return sum(1 for c in world["imap"].commands if c.startswith("UID SEARCH"))


def test_a_full_list_waits_for_the_poll_and_does_not_spin(world, monkeypatch):
    monkeypatch.setattr(provider, "RETRY_MAX", 3)
    for _ in range(4):
        world["imap"].add(large())
    world["imap"].garbage.update((1, 2, 3))
    cursor = preload(world)
    pipe = ready(world, wall=Wall(), poll_seconds=30)
    until(lambda: len(stored(cursor)) == 3)
    settle(pipe, 0.3)
    before = searches(world)
    settle(pipe, 0.5)
    assert searches(world) == before and asked(world, 4) == ["RFC822.SIZE"]
    assert json.loads(cursor.read_text())["last_uid"] == 3 and pipe.end() == 0


def test_a_message_that_got_no_connection_is_on_the_list_with_no_try_counted(world):
    for _ in range(5):
        world["imap"].add(large())
    world["imap"].garbage.update((1, 2, 3))
    cursor = preload(world)
    seen = []

    def look(uid, item):
        if uid == 4 and item.startswith("BODY.PEEK[HEADER]") and not seen:
            seen.append({k: v["n"] for k, v in stored(cursor).items()})         # as the list stood when its turn came
    world["imap"].before = look
    pipe = ready(world, wall=Wall(), poll_seconds=30)
    until(lambda: len(updates(pipe)) == 2)
    assert seen == [{"1": 1, "2": 1, "3": 1, "4": 0, "5": 0}] and pipe.end() == 0


def test_a_connection_dropped_for_a_permanent_refusal_is_not_counted_and_all_are_told_in_one_pass(world, capfd):
    for uid in range(1, 6):
        world["imap"].add(large())
        world["imap"].structures[uid] = b'("text" "plain" ("x" "' + b"a" * (provider.STRUCTURE_MAX + 100) + b'") NIL NIL "7bit" 5 1)'
    cursor = preload(world)
    pipe = ready(world, poll_seconds=30)
    until(lambda: len(too_large_events(pipe)) == 5, 10.0)
    until(lambda: stored(cursor) == {})         # saved after the last one is told
    assert world["imap"].connections == 6 and pipe.end() == 0
    assert "tried again" not in capfd.readouterr().err, "none had to wait for a later pass"


@pytest.mark.parametrize("extra", [b'* 1 FETCH (UID 1 FLAGS (\\Seen))\r\n', b'* 1 FETCH (UID 1 BODY[HEADER]<0> "x")\r\n'], ids=["flags", "body"])
def test_what_an_earlier_command_left_untagged_is_not_read_as_the_answer(world, extra):
    world["imap"].examine_extra = extra
    pipe = ready(world)
    deliver(pipe, world, large())
    assert [u["text"] for u in mine(pipe)] == ["Here is the plan."] and too_large_events(pipe) == [] and pipe.end() == 0


def test_the_socket_of_a_large_fetch_is_closed_when_its_logout_gets_no_answer(world, monkeypatch):
    pipe = ready(world)
    uid, ref = told_file(pipe, world, large())
    held, connect = [], provider.connect_imap
    monkeypatch.setattr(provider, "connect_imap", lambda *a: held.append(connect(*a)) or held[-1])      # so that no collector closes it
    monkeypatch.setattr(provider, "timeout_seconds", lambda: 1.0)
    until(lambda: world["imap"].closed == world["imap"].connections - 1)
    world["imap"].mute_logout = True
    before = world["imap"].closed
    assert request(pipe, 5, ref, out_folder(world))["ok"] is True
    until(lambda: world["imap"].closed == before + 1, 5.0)
    world["imap"].mute_logout = False
    assert pipe.end() == 0


@pytest.mark.parametrize("how", ["slow-pieces", "silent-server"])
def test_a_stop_during_a_streamed_fetch_leaves_no_file(world, monkeypatch, how):
    monkeypatch.setattr(provider, "CHUNK", 65536)
    if how == "slow-pieces":        # the piece loop alone ends it: no help from the socket
        monkeypatch.setattr(provider.Listener, "interrupt_fetch", lambda self: None)
    pipe = ready(world)
    uid, ref = told_file(pipe, world, large())
    pieces, release = [], threading.Event()

    def slow(uid, item):
        if item.startswith("BODY.PEEK[2]"):
            pieces.append(item)
            if how == "slow-pieces":
                time.sleep(0.2)
            elif len(pieces) > 2:
                release.wait(30.0)
    world["imap"].before = slow
    out = out_folder(world)
    pipe.request({"id": 5, "op": "fetch", "ref": ref, "out": str(out), "max_bytes": CAP})
    until(lambda: len(pieces) > 2)
    started = time.monotonic()
    try:
        assert pipe.end() == 0 and time.monotonic() - started < 4.0 and os.listdir(out) == []
    finally:
        release.set()


def test_a_first_try_dated_in_the_future_counts_from_now(world):
    world["imap"].add(large())
    world["imap"].garbage.add(1)
    wall = Wall()
    cursor = preload(world, {"1": {"n": 5, "first": wall.now + 3e7, "large": True}}, last=1)
    pipe = ready(world, wall=wall)
    until(lambda: stored(cursor).get("1", {}).get("n") == 6)
    for n in range(12):
        if too_large_events(pipe):
            break
        wall.now += 400
        until(lambda: too_large_events(pipe) or stored(cursor).get("1", {}).get("n") == 7 + n)
    until(lambda: stored(cursor) == {})         # told first, saved after: a stop between the two tells it again, never not at all
    assert len(too_large_events(pipe)) == 1 and pipe.end() == 0


@pytest.mark.parametrize("retry", [
    {"x": {"n": 1, "first": 1}}, {" 1": {"n": 1, "first": 1}}, {"-1": {"n": 1, "first": 1}}, {"0": {"n": 1, "first": 1}},
    {"01": {"n": 1, "first": 1}}, {"1" * 11: {"n": 1, "first": 1}}, {"1": {"n": True, "first": 1}}, {"1": {"n": -1, "first": 1}},
    {"1": {"n": 1, "first": float("inf"), "large": True}}, {"1": {"n": 9, "first": float("-inf"), "large": True}},
    {"1": {"n": 1, "first": float("nan")}}, {"1": {"n": 1, "first": 10 ** 400}}, {"1": {"n": 1, "first": True}}, {"1": [1]}])
def test_a_stored_entry_of_another_shape_is_not_kept(world, retry):
    world["imap"].add(large())
    cursor = preload(world, retry, last=1)
    pipe = ready(world)
    deliver(pipe, world)
    settle(pipe)
    assert stored(cursor) == {} and asked(world, 1) == [] and pipe.code is None and pipe.end() == 0


def test_each_entry_that_told_something_or_counted_a_try_is_saved_at_once(world, monkeypatch):
    listener = provider.Listener(world["settings"], PASSWORD, out=provider.Out(io.BytesIO()), stdin=io.BytesIO())
    listener.retry = {str(n): {"n": 0, "first": 1.0} for n in range(1, 5)}
    saves = []
    monkeypatch.setattr(listener, "save", lambda validity, last: saves.append(sorted(listener.retry)))

    class Box:
        def noop(self):
            pass

    def handle(box, uid):
        if uid == 1:
            listener.error_event("too-large", "x")
        elif uid == 3:
            raise provider.FetchRefused("not now")
    monkeypatch.setattr(listener, "handle_uid", handle)
    listener.retry_pending(Box(), 1000, 4)
    assert saves == [["2", "3", "4"], ["3", "4"], ["3"]], "after the event, after the counted try, and once at the end"


# --- a stop, and a server whose word on a size is false (the third review) --------------------------------------------------------------


KINDS = {"small": lambda: raw(text="Here is the plan."), "large": lambda: large(), "large, dropped": lambda: large(auth=None)}


def said(pipe):
    """What was told of the messages: updates and the events of a dropped one."""
    return len(updates(pipe)) + len(too_large_events(pipe))


@pytest.mark.parametrize("pending", [False, True], ids=["new", "waiting"])
@pytest.mark.parametrize("kind", sorted(KINDS))
def test_a_message_being_read_when_the_stop_comes_is_served_by_the_next_start(world, kind, pending):
    cursor = preload(world, {"1": {"n": 0, "first": 1000.0, "large": kind != "small"}} if pending else {}, last=1 if pending else 0)
    world["imap"].add(KINDS[kind]())
    first = Pipe(world, wall=Wall())

    def stop(uid, item):
        if item.startswith("BODY.PEEK["):
            first.listener.finish(0)
    world["imap"].before = stop
    until(lambda: first.code is not None)
    first.end()
    assert said(first) == 0, "nobody reads it after a stop"
    assert json.loads(cursor.read_text())["last_uid"] == int(pending) and set(stored(cursor)) == ({"1"} if pending else set())
    world["imap"].before = None
    second = ready(world, wall=Wall())
    until(lambda: said(second) == 1)
    settle(second)
    assert said(second) == 1 and len(too_large_events(second)) == (kind == "large, dropped") and second.end() == 0
    assert json.loads(cursor.read_text()) == {"uidvalidity": 1000, "last_uid": 1}


def test_an_update_the_closed_pipe_does_not_take_is_not_saved_as_done_and_ends_the_process(world, monkeypatch):
    cursor = preload(world)
    world["imap"].add(raw(text="Here is the plan."))
    write = provider.Out.write
    monkeypatch.setattr(provider.Out, "write", lambda self, line: write(self, line) if line.get("event") != "update" else False)
    pipe = Pipe(world)
    until(lambda: pipe.code is not None)
    pipe.end()
    assert pipe.code == provider.EXIT_SERVICE and json.loads(cursor.read_text())["last_uid"] == 0


def test_a_line_for_a_closed_pipe_is_said_not_to_have_gone():
    stream = io.BytesIO()
    out = provider.Out(stream)
    assert out.write({"event": "ready"}) is True
    stream.close()
    assert out.write({"event": "ready"}) is False


def test_a_stop_while_a_renumbered_mailbox_is_told_keeps_what_was_not_told_and_the_new_place(world):
    entry = {"n": 1, "first": 1000.0, "large": True}
    cursor = preload(world, {"1": dict(entry), "2": dict(entry), "3": {"n": 1, "first": 1000.0}}, last=3)
    listener = provider.Listener(world["settings"], PASSWORD, out=provider.Out(io.BytesIO()), stdin=io.BytesIO())
    told = []

    def tell(line):
        if told:
            raise provider.Stopping()
        told.append(line["kind"])
    listener.tell = tell
    with pytest.raises(provider.Stopping):
        listener.cursor(2000, 9)
    assert told == ["too-large"] and json.loads(cursor.read_text()) == {"uidvalidity": 2000, "last_uid": 9, "retry": {}, "untold": 1}
    told.clear()
    assert listener.cursor(2000, 12) == 9, "what arrived while the provider was down is still to be read"
    assert told == ["too-large"] and json.loads(cursor.read_text()) == {"uidvalidity": 2000, "last_uid": 9}


@pytest.mark.parametrize("untold", [True, -1, 0, 201, 10 ** 400, 1.5, "1", None, [1]])
def test_a_stored_count_of_another_shape_tells_nothing(world, untold):
    cursor = preload(world, last=3)
    cursor.write_text(json.dumps({"uidvalidity": 1000, "last_uid": 3, "untold": untold}))
    listener = provider.Listener(world["settings"], PASSWORD, out=provider.Out(io.BytesIO()), stdin=io.BytesIO())
    told = []
    listener.tell = told.append
    assert listener.cursor(1000, 9) == 3 and told == [] and json.loads(cursor.read_text()) == {"uidvalidity": 1000, "last_uid": 3}


def test_a_full_list_keeps_the_oldest_when_a_stop_leaves_it_untold(world, monkeypatch):
    monkeypatch.setattr(provider, "RETRY_MAX", 1)
    listener = provider.Listener(world["settings"], PASSWORD, out=provider.Out(io.BytesIO()), stdin=io.BytesIO())
    listener.retry = {"1": {"n": 2, "first": 1, "large": True}, "2": {"n": 1, "first": 7}}
    listener.finish(0)
    with pytest.raises(provider.Stopping):
        listener.evict()
    assert set(listener.retry) == {"1", "2"}


@pytest.mark.parametrize("pending", [False, True], ids=["new", "waiting"])
@pytest.mark.parametrize("how", ["literal", "lines"])
def test_a_message_far_larger_than_the_server_said_is_not_held_told_once_and_not_met_again(world, how, pending):
    cursor = preload(world, {"1": {"n": 1, "first": 1000.0}} if pending else {}, last=1 if pending else 0)
    for _ in range(2):
        world["imap"].add(raw(text="Here is the plan."))
    flood = b"* 1 FETCH (UID 1 BODY[] {314572800}\r\n" if how == "literal" else (b"* OK " + b"x" * 9000 + b"\r\n") * 400
    world["imap"].answers[(1, "BODY.PEEK[]")] = flood
    tracemalloc.start()
    try:
        first = Pipe(world, wall=Wall())
        until(lambda: first.code is not None)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    first.end()
    assert len(too_large_events(first)) == 1 and updates(first) == [] and first.code == provider.EXIT_SERVICE
    assert peak < 24 << 20, f"{peak} bytes held"
    assert stored(cursor) == {} and json.loads(cursor.read_text())["last_uid"] == 1
    second = ready(world, wall=Wall())
    until(lambda: len(updates(second)) == 1)
    settle(second)
    assert len(updates(second)) == 1 and too_large_events(second) == [] and second.end() == 0


def test_a_message_a_little_over_the_size_the_server_said_is_read_as_before(world):
    pipe = ready(world)
    uid = max(world["imap"].messages, default=0) + 1
    world["imap"].sizes[uid] = 200
    deliver(pipe, world, raw(text="Here is the plan."))
    pipe.wait(lambda x: x.get("event") == "update")
    assert pipe.end() == 0


@pytest.mark.parametrize("over", [0, 1, 400000])
def test_a_message_over_the_limit_that_the_server_called_smaller_is_told(world, over):
    pipe = ready(world)
    data = raw(text="Here is the plan.")
    data = data.replace(b"\r\n\r\n", b"\r\n\r\nHere is the plan.\r\n-- \r\n", 1)
    data += (b"x" * 70 + b"\r\n") * ((MIB + over - len(data)) // 72)
    data += b"y" * (MIB + over - len(data))
    world["imap"].sizes[max(world["imap"].messages, default=0) + 1] = MIB - 500
    deliver(pipe, world, data)
    assert len(data) == MIB + over
    assert (len(mine(pipe)), len(too_large_events(pipe))) == ((1, 0) if not over else (0, 1)) and pipe.end() == 0


@pytest.mark.parametrize("where", [b"greeting", b"CAPABILITY", b"LOGIN", b"EXAMINE"])
def test_a_server_that_floods_before_any_message_is_not_held(world, where):
    size = 64 << 20
    sent = []

    class Handler(socketserver.StreamRequestHandler):
        def flood(self):
            self.wfile.write(b"* OK {%d}\r\n" % size)
            for _ in range(size >> 20):
                self.wfile.write(b"a" * (1 << 20))
                sent.append(1)
            self.wfile.write(b"\r\n")

        def handle(self):
            try:
                if where == b"greeting":
                    self.flood()
                self.wfile.write(b"* OK hello\r\n")
                for line in self.rfile:
                    tag, rest = line.rstrip().split(b" ", 1)
                    if rest.upper().startswith(where):
                        self.flood()
                    if rest.upper() == b"CAPABILITY":
                        self.wfile.write(b"* CAPABILITY IMAP4rev1\r\n")
                    self.wfile.write(tag + b" OK done\r\n")
            except OSError:
                pass

    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler) as server:
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        world["settings"]["imap_port"] = server.server_address[1]
        tracemalloc.start()
        try:
            pipe = Pipe(world)
            until(lambda: pipe.code is not None)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
            server.shutdown()
    pipe.end()
    assert pipe.code == provider.EXIT_SERVICE and peak < 16 << 20 and len(sent) < size >> 20, f"{peak} bytes held"
