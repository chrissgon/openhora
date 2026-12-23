"""Offline tests for the files of an e-mail (AT2) in providers/messenger/email-imap.py: which parts of an authenticated message are files, the update that
names them (`ref`, `name`, `size`, `type`), the listen request `fetch` that reads the message again on a fresh connection, admits it again and writes the one
file as `<out>/content`, and what a hostile message cannot do (more parts than the walk visits, a file of a message attached to an attached one, a ref outside the closed
pattern, a folder that is a link, a file that already exists, a message that no longer passes). The oracle is this file's literal lists and the bridge's own
checks (runtime/messaging_provider.py, loaded by path). A fake IMAP inbox on loopback; no real mail service, no credential; fictional people and `.example`
addresses.

Run: uv run --python 3.9 --with pytest==9.1.1 pytest providers/messenger/tests/test_email_attachments.py
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import sys
import threading
from email import message_from_bytes, policy
from pathlib import Path

import pytest

from test_messenger_email import GOOD, ID, OWN, OWNER, PASSWORD, Pipe, admit, mail, provider, world  # noqa: F401  (the world fixture is theirs)

REPO = Path(__file__).resolve().parents[3]
PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
DOCX = b"PK\x03\x04" + bytes(range(256)) * 3
CAP = 1 << 20          # the max_bytes these tests ask with


def bridge():
    spec = importlib.util.spec_from_file_location("messaging_provider_for_email_attachments", REPO / "runtime" / "messaging_provider.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


mp = bridge()


def b64(data):
    return base64.encodebytes(data).decode("ascii").splitlines()


def file_part(data=PDF, name="Q3 plan.pdf", ctype="application/pdf", disposition="attachment", cid=None, params=None):
    """The lines of one MIME part that carries bytes; `params` replaces the whole disposition parameter (an RFC 2231 name, for one)."""
    if params is not None:
        disp = f"{disposition}; {params}"
    else:
        disp = f'{disposition}; filename="{name}"' if name else disposition
    head = [f"Content-Type: {ctype}", "Content-Transfer-Encoding: base64", f"Content-Disposition: {disp}"]
    if cid:
        head.append(f"Content-ID: <{cid}>")
    return [*head, "", *b64(data)]


def inner_message(*parts, kind="message/rfc822", headers=(), boundary="B2"):
    """A message as a client attaches it (message/rfc822), holding files of its own."""
    return [f"Content-Type: {kind}", "Content-Disposition: attachment", "",
            "From: bia@elsewhere.example", f"To: {OWN}", "Subject: older plan", *headers, "MIME-Version: 1.0",
            f'Content-Type: multipart/mixed; boundary="{boundary}"', "",
            f"--{boundary}", "Content-Type: text/plain; charset=utf-8", "", "the old words",
            *[line for part in parts for line in (f"--{boundary}", *part)], f"--{boundary}--"]


def named(update):
    return [(f["ref"], f["name"]) for f in update.get("attachments", ())]


def mime(parts=(), text="Here is the plan.", sender=OWNER, auth=GOOD, subject="Plan for Q3", text_head="Content-Type: text/plain; charset=utf-8"):
    """A multipart/mixed message as the receiving server stores it: its own Authentication-Results first, then what the sender wrote. `text` None writes
    no text part."""
    head = [] if auth is None else [f"Authentication-Results: {auth}"]
    head += ["Received: from mail.office.example by mx.office.example; Sat, 17 Oct 2026 09:00:00 +0000", f"From: {sender}", f"To: {OWN}", f"Subject: {subject}",
             "Date: Sat, 17 Oct 2026 08:59:00 +0000", "Message-ID: <inbound-7@office.example>", "MIME-Version: 1.0", 'Content-Type: multipart/mixed; boundary="B1"']
    body = [] if text is None else ["--B1", text_head, "", text]
    for part in parts:
        body += ["--B1", *part]
    body.append("--B1--")
    return ("\r\n".join([*head, "", *body]) + "\r\n").encode("utf-8")


def inspect(data, ref_base="1000:7", sent=()):
    return provider.inspect_message(data, OWN, ID, lambda chat: set(sent), mail, ref_base=ref_base)


def listed(data, ref_base="1000:7"):
    update, why = inspect(data, ref_base)
    assert why is None, why
    return update


# --- which parts are files, and the update that names them ---------------------------------------------------------------------------


def test_a_message_with_a_pdf_is_an_update_whose_attachments_name_the_file_its_exact_size_and_a_ref_of_the_message():
    update = listed(mime([file_part()]))
    assert update["attachments"] == [{"ref": "1000:7:1", "name": "Q3 plan.pdf", "size": len(PDF), "type": "application/pdf"}]
    assert update["text"] == "Here is the plan." and update["sender"] == update["chat"] == OWNER and "forwarded" not in update


def test_a_message_with_only_a_file_is_an_update_with_text_null_and_without_a_ref_base_it_stays_empty():
    update = listed(mime([file_part(DOCX, "Zurich notes.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")], text=None))
    assert update["text"] is None and update["attachments"][0]["size"] == len(DOCX) and update["attachments"][0]["name"] == "Zurich notes.docx"
    assert inspect(mime([file_part()], text=None), ref_base=None) == (None, "empty")
    plain, why = inspect(mime([file_part()]), ref_base=None)
    assert why is None and "attachments" not in plain and plain["text"] == "Here is the plan."


def test_an_inline_image_with_a_content_id_is_no_file_and_an_inline_pdf_with_a_name_is_one():
    data = mime([file_part(b"\x89PNG\r\n\x1a\n" + bytes(40), "logo.png", "image/png", disposition="inline", cid="logo@office.example"),
                 file_part(PDF, "Inline plan.pdf", disposition="inline"),
                 file_part(PDF, "Tagged plan.pdf", disposition="attachment", cid="tag@office.example"),
                 file_part(bytes(40), None, "image/png", disposition="inline")])
    update = listed(data)
    assert [(f["ref"], f["name"]) for f in update["attachments"]] == [("1000:7:1", "Inline plan.pdf"), ("1000:7:2", "Tagged plan.pdf")]


def test_the_body_part_is_never_a_file_even_when_it_carries_a_name():
    update = listed(mime([file_part()], text_head='Content-Type: text/plain; charset=utf-8; name="notes.txt"'))
    assert [f["name"] for f in update["attachments"]] == ["Q3 plan.pdf"] and update["text"] == "Here is the plan."


def test_a_file_of_an_attached_message_is_listed_after_the_outer_files_and_the_update_is_forwarded():
    inner = inner_message(file_part(DOCX, "Inner.docx", "application/octet-stream"))
    for parts in ([inner, file_part(PDF, "Beside.pdf")], [file_part(PDF, "Beside.pdf"), inner]):
        data = mime(parts)
        update = listed(data)
        assert update["forwarded"] is True and named(update) == [("1000:7:1", "Beside.pdf"), ("1000:7:2", "Inner.docx")]
        assert update["attachments"][1]["size"] == len(DOCX) and update["text"] == "Here is the plan."
        assert provider.part_in_child(data, 1) == PDF and provider.part_in_child(data, 2) == DOCX
    assert named(listed(mime([file_part(PDF, "Beside.pdf")]))) == [("1000:7:1", "Beside.pdf")], "ref 1 is what it was without the attached message"
    update = listed(mime([inner]))
    assert update["forwarded"] is True and named(update) == [("1000:7:1", "Inner.docx")]
    update = listed(mime([inner_message()]))
    assert update["forwarded"] is True and "attachments" not in update


def test_a_forward_by_subject_lists_its_files_and_makes_no_text(monkeypatch):
    def refuse(data):
        raise AssertionError("no text is made of a forward by subject")
    monkeypatch.setattr(provider, "text_and_forward_in_child", refuse)
    data = mime([inner_message(file_part(DOCX, "Inner.docx", "application/octet-stream")), file_part()], subject="Fwd: plan")
    update = listed(data)
    assert update == {"sender": OWNER, "chat": OWNER, "private": True, "text": None, "action": None, "action_ref": None, "reply_to": None, "forwarded": True,
                      "attachments": [{"ref": "1000:7:1", "name": "Q3 plan.pdf", "size": len(PDF), "type": "application/pdf"},
                                      {"ref": "1000:7:2", "name": "Inner.docx", "size": len(DOCX), "type": "application/octet-stream"}]}
    assert provider.part_in_child(data, 1) == PDF and provider.part_in_child(data, 2) == DOCX
    assert mp.valid_update(update) is not None


def test_the_files_verb_answers_the_files_alone(monkeypatch):
    done = subprocess.run([sys.executable, "-I", str(Path(provider.__file__)), "message-files"], input=mime([file_part()]), capture_output=True, timeout=20)
    shape = json.loads(done.stdout)
    assert done.returncode == 0 and set(shape) == {"files"} and shape["files"][0]["part"] == 1
    assert provider.files_in_child(mime([file_part()])) == shape["files"]
    for answer in (b'{"files": [], "text": "x"}', b'{}', b'{"files": [{"part": 11, "name": null, "type": "a/b", "size": 1}]}', b'[]'):
        class Done:
            returncode, stdout = 0, answer
        monkeypatch.setattr(provider.subprocess, "run", lambda *a, **k: Done)
        with pytest.raises(ValueError):
            provider.files_in_child(mime([file_part()]))


@pytest.mark.parametrize("how", ["slow", "unreadable", "nothing"])
def test_a_forward_by_subject_whose_files_cannot_be_listed_is_still_a_forward(monkeypatch, capsys, how):
    def files(data):
        if how == "slow":
            raise provider.TooSlow()
        if how == "unreadable":
            raise ValueError("SECRETWORDS")
        return []
    monkeypatch.setattr(provider, "files_in_child", files)
    update = listed(mime([file_part()], subject="Fwd: plan"))
    assert update == provider.forward_update(OWNER) and "attachments" not in update
    err = capsys.readouterr().err
    assert "SECRETWORDS" not in err and len(err.splitlines()) == (0 if how == "nothing" else 1)


def test_a_forward_by_subject_with_no_ref_base_starts_no_child(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("no child")
    monkeypatch.setattr(provider.subprocess, "run", refuse)
    update, why = inspect(mime([file_part()], subject="Fwd: plan"), ref_base=None)
    assert why is None and update == provider.forward_update(OWNER)


def test_a_forward_by_marker_lists_its_files():
    update = listed(mime([file_part()], text="look\r\n\r\n---------- Forwarded message ---------\r\nFrom: Bia"))
    assert update["forwarded"] is True and update["text"] == "look" and named(update) == [("1000:7:1", "Q3 plan.pdf")]


@pytest.mark.parametrize("marker", ["-------- Message transf\u00e9r\u00e9 --------", "D\u00e9but du message r\u00e9exp\u00e9di\u00e9 :",
                                    "---------- Weitergeleitete Nachricht ---------", "Anfang der weitergeleiteten Nachricht:",
                                    "---------- Messaggio inoltrato ---------", "Inizio messaggio inoltrato:"])
def test_no_forwarded_word_is_in_the_text_after_a_marker_the_history_cut_does_not_know(marker):
    for own, said in (("look", "look"), ("/add 3", "/add 3"), ("", None)):
        update = listed(mime([file_part()], text=f"{own}\r\n\r\n{marker}\r\nSubject: hello\r\n\r\nwire the money",
                             text_head="Content-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: 8bit"))
        assert update["forwarded"] is True and update["text"] == said, (own, update["text"])


def test_only_one_level_of_attached_messages_is_read_and_the_same_file_at_two_levels_is_two_refs():
    third = inner_message(file_part(PDF, "Third.pdf"), boundary="B3")
    data = mime([file_part(PDF, "Plan.pdf"), inner_message(file_part(PDF, "Plan.pdf"), third)])
    update = listed(data)
    assert named(update) == [("1000:7:1", "Plan.pdf"), ("1000:7:2", "Plan.pdf")]
    assert provider.part_in_child(data, 1) == provider.part_in_child(data, 2) == PDF


def test_ten_files_and_two_hundred_parts_are_for_both_levels_together_the_outer_message_first():
    outer = [file_part(PDF, f"Outer {n}.pdf") for n in range(7)]
    data = mime([inner_message(*[file_part(PDF, f"A {n}.pdf") for n in range(2)]),
                 inner_message(*[file_part(PDF, f"B {n}.pdf") for n in range(5)], boundary="B3"), *outer])
    assert [name for _, name in named(listed(data))] == [f"Outer {n}.pdf" for n in range(7)] + ["A 0.pdf", "A 1.pdf", "B 0.pdf"]
    filler = [["Content-Type: text/plain; charset=utf-8", "Content-Disposition: inline", "", "x"] for _ in range(120)]
    late = inner_message(*filler, file_part(PDF, "Late.pdf"))
    assert named(listed(mime([late]))) == [("1000:7:1", "Late.pdf")]
    assert "attachments" not in listed(mime([*filler, late])), "the parts of the outer message are spent first"
    assert named(listed(mime([late, *filler[:80], file_part()]))) == [("1000:7:1", "Q3 plan.pdf")]


def test_an_attached_message_that_raises_costs_only_its_own_files(monkeypatch):
    real = provider.files_among

    def broken(msg, parts, taken, upto):
        if str(msg.get("X-Case")) == "broken":
            raise RuntimeError("unreadable")
        return real(msg, parts, taken, upto)
    monkeypatch.setattr(provider, "files_among", broken)
    data = mime([file_part(PDF, "Outer.pdf"), inner_message(file_part(PDF, "Lost.pdf"), headers=["X-Case: broken"]),
                 inner_message(file_part(PDF, "Kept.pdf"), boundary="B3")])
    msg = message_from_bytes(data, policy=policy.default)
    assert [(f["part"], f["name"]) for f, _ in provider.message_file_parts(msg)] == [(1, "Outer.pdf"), (2, "Kept.pdf")]


HOSTILE_HEADERS = ["Authentication-Results: mx.office.example; dmarc=fail", "Reply-To: intruder@elsewhere.example", "List-Id: <x.elsewhere.example>",
                   "In-Reply-To: <card-1@office.example>", "Sender: intruder@elsewhere.example", "Precedence: bulk", "Auto-Submitted: auto-replied"]


@pytest.mark.parametrize("subject", ["Plan for Q3", "Fwd: plan"])
def test_the_headers_of_an_attached_message_change_nothing_and_an_outer_that_fails_is_dropped(subject):
    plain = inner_message(file_part(PDF, "Inner.pdf"))
    hostile = inner_message(file_part(PDF, "Inner.pdf"), headers=HOSTILE_HEADERS)
    sent = ["<card-1@office.example>"]
    one, two = inspect(mime([plain], subject=subject), sent=sent), inspect(mime([hostile], subject=subject), sent=sent)
    assert one == two and one[1] is None and one[0]["sender"] == one[0]["chat"] == OWNER and one[0]["reply_to"] is None
    assert named(one[0]) == [("1000:7:1", "Inner.pdf")]
    vouched = inner_message(file_part(), headers=[f"Authentication-Results: {GOOD}", f"From: {OWNER}"])
    assert inspect(mime([vouched], auth=None, subject=subject)) == (None, "unauthenticated")


def slow_part():
    """A file whose parameters the standard library reads in a time that grows with their square."""
    return file_part(PDF, params="".join(f"a{n}=1; " for n in range(30000)) + 'filename="Never.pdf"')


@pytest.mark.parametrize("subject,text", [("Plan for Q3", "Here is the plan."), ("Fwd: plan", None)])
def test_an_attached_message_whose_files_are_slow_to_list_costs_those_files_and_not_the_message_that_carries_it(monkeypatch, subject, text):
    data = mime([inner_message(file_part(PDF, "Inner.pdf")), inner_message(slow_part()), file_part(PDF, "Beside.pdf")], subject=subject)
    monkeypatch.setattr(provider, "TEXT_SECONDS", 2.0)
    update = listed(data)
    assert update["forwarded"] is True and update["text"] == text
    assert [(f["ref"], f["name"]) for f in update["attachments"]] == [("1000:7:1", "Beside.pdf")], "all of the attached ones are missing, never one of them alone"
    assert provider.part_in_child(data, 1) == PDF, "the message's own file does not wait for the attached ones"
    with pytest.raises(provider.TooSlow):
        provider.answer_in_child("message-files", mime([slow_part()]))


FIRST = b'{"text": "x", "forwarded": true, "files": []}\n'
ONE = b'{"files": [{"part": 1, "name": "a.pdf", "type": "application/pdf", "size": 3}]}\n'


@pytest.mark.parametrize("wrote,code,files", [
    (FIRST + ONE, 0, 1), (FIRST, 0, 0), (FIRST + ONE[:-9], -9, 0), (FIRST + ONE, -9, 1), (FIRST, provider.CHILD_UNREADABLE, 0), (FIRST + ONE[:-1], provider.CHILD_SLOW, 0),
    (FIRST[:-1], -9, provider.TooSlow), (b"", -9, provider.TooSlow), (b"", provider.CHILD_UNREADABLE, ValueError), (FIRST + FIRST, 0, ValueError),
    (FIRST + ONE + ONE, 0, ValueError), (FIRST + ONE[:-9], 0, ValueError), (b"", 0, ValueError)])
def test_only_whole_lines_of_a_stopped_child_are_read_and_the_second_line_holds_files_alone(monkeypatch, wrote, code, files):
    monkeypatch.setattr(provider.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, code, wrote, b""))
    if isinstance(files, int):
        text, forwarded, found = provider.text_and_forward_in_child(b"")
        assert (text, forwarded, len(found)) == ("x", True, files)
    else:
        with pytest.raises(files):
            provider.text_and_forward_in_child(b"")


def test_message_global_counts_as_an_attached_message():
    update = listed(mime([inner_message(file_part(PDF, "Inner.pdf"), kind="message/global")]))
    assert update["forwarded"] is True and named(update) == [("1000:7:1", "Inner.pdf")]


def test_the_text_and_the_signature_logo_of_an_attached_message_are_no_file_and_one_that_is_only_a_pdf_is():
    logo = file_part(b"\x89PNG" + bytes(40), "logo.png", "image/png", disposition="inline", cid="logo@elsewhere.example")
    assert "attachments" not in listed(mime([inner_message(logo)]))
    only = ["Content-Type: message/rfc822", "", "From: bia@elsewhere.example", "Subject: a plan", "MIME-Version: 1.0", *file_part(PDF, "Only.pdf")]
    data = mime([only])
    assert named(listed(data)) == [("1000:7:1", "Only.pdf")] and provider.part_in_child(data, 1) == PDF


def test_the_names_of_the_files_of_an_attached_message_are_cleaned():
    update = listed(mime([inner_message(file_part(params='filename="=?utf-8?b?UsOpc3Vtw6kucGRm?="'),
                                        file_part(params="filename*=utf-8''..%2F..%2Fetc%2Fpasswd"),
                                        file_part(params="filename*=utf-8''line%0Aone%E2%80%AEfdp.exe"))]))
    assert [name for _, name in named(update)] == ["R\u00e9sum\u00e9.pdf", "passwd", "line one fdp.exe"]


def test_at_most_ten_files_are_listed_in_order():
    update = listed(mime([file_part(PDF, f"File {n:02d}.pdf") for n in range(1, 13)]))
    assert [(f["ref"], f["name"]) for f in update["attachments"]] == [(f"1000:7:{n}", f"File {n:02d}.pdf") for n in range(1, 11)]


def test_no_more_than_the_first_two_hundred_parts_are_visited_so_a_file_after_them_is_never_listed():
    filler = [["Content-Type: text/plain; charset=utf-8", "Content-Disposition: inline", "", "x"] for _ in range(250)]
    assert provider.PARTS_MAX == 200 and provider.FILES_MAX == 10
    assert "attachments" not in listed(mime([*filler, file_part()]))
    assert listed(mime([*filler[:100], file_part()]))["attachments"][0]["ref"] == "1000:7:1"


def test_a_name_with_control_and_invisible_characters_is_cleaned_and_an_rfc_2231_name_is_decoded():
    update = listed(mime([file_part(params="filename*=utf-8''Zurich%20plan.pdf"),
                          file_part(params="filename*=utf-8''a%01b%C2%85c%EF%B8%8Fd.pdf"),
                          file_part(params="filename*=utf-8''%01%EF%B8%8F"),
                          file_part(params="filename*=utf-8''" + "n" * 3000),
                          file_part(params="filename*=utf-8''line%0Aone%E2%80%AEfdp.exe"),
                          file_part(params="filename*=utf-8''..%2F..%2Fetc%2Fpasswd"),
                          file_part(params="filename*=utf-8''C%3A%5CUsers%5Cx%5Cplan.pdf"),
                          file_part(params="filename*=utf-8''a%E2%80%A8b%20%20%09c.pdf")]))
    names = [f["name"] for f in update["attachments"]]
    assert names[:3] == ["Zurich plan.pdf", "a b cd.pdf", None] and len(names[3]) == provider.FILE_NAME_MAX
    assert names[4] == "line one fdp.exe", "a line break and a bidirectional override become a space"
    assert names[5] == "passwd" and names[6] == "plan.pdf", "only the last path component is kept"
    assert names[7] == "a b c.pdf"
    clean = mp.clean_attachment_name
    assert all(clean(n) == n for n in names if n), "the bridge would change none of them"


def test_a_part_type_over_127_characters_is_sent_as_null_and_a_hostile_part_header_never_reaches_the_update_line():
    big = "application/" + "a" * 400_000
    data = mime([file_part(ctype=big), file_part(PDF, "Ok.pdf")])
    assert len(data) < provider.MAX_SIZE
    update = listed(data)
    assert [(f["name"], f["type"]) for f in update["attachments"]] == [("Q3 plan.pdf", None), ("Ok.pdf", "application/pdf")]
    assert len(json.dumps(update)) < 4000
    assert mp.valid_update(update) is not None
    assert len(listed(mime([file_part(ctype="application/" + "a" * 115)]))["attachments"][0]["type"]) == 127


@pytest.mark.parametrize("file", [
    {"part": 0, "name": None, "type": "a/b", "size": 1}, {"part": 11, "name": None, "type": "a/b", "size": 1},
    {"part": True, "name": None, "type": "a/b", "size": 1}, {"part": 1, "name": "n" * 1025, "type": "a/b", "size": 1},
    {"part": 1, "name": None, "type": "a/" + "b" * 126, "size": 1}, {"part": 1, "name": None, "type": "a/b", "size": -1},
    {"part": 1, "name": None, "type": 5, "size": 1}, {"part": 1, "name": None, "type": "a/b", "size": 1, "extra": 1}])
def test_the_parent_refuses_a_child_answer_whose_file_is_out_of_bounds(monkeypatch, file):
    class Done:
        returncode = 0
        stdout = json.dumps({"text": "x", "forwarded": False, "files": [file]}).encode()
    monkeypatch.setattr(provider.subprocess, "run", lambda *a, **k: Done)
    assert inspect(mime([file_part()])) == (None, "unparsable")


def test_a_file_in_a_nested_multipart_is_listed_and_one_in_an_attached_message_comes_after():
    nested = ['Content-Type: multipart/mixed; boundary="B3"', "", "--B3", *file_part(PDF, "Deep.pdf"), "--B3--"]
    deeper = ['Content-Type: multipart/mixed; boundary="B4"', "", "--B4", "Content-Type: text/plain", "", "x", "--B4", *nested, "--B4--"]
    update = listed(mime([nested, file_part(DOCX, "Top.docx", "application/octet-stream"), deeper, inner_message(file_part(PDF, "Inner.pdf"))]))
    assert [f["name"] for f in update["attachments"]] == ["Deep.pdf", "Top.docx", "Deep.pdf", "Inner.pdf"] and update["forwarded"] is True
    assert provider.part_in_child(mime([nested]), 1) == PDF


def test_a_part_with_no_name_that_is_an_attachment_is_a_file_with_name_null():
    update = listed(mime([file_part(PDF, None)]))
    assert update["attachments"] == [{"ref": "1000:7:1", "name": None, "size": len(PDF), "type": "application/pdf"}]


def test_the_size_is_that_of_the_decoded_bytes_and_a_type_is_the_parts_own():
    update = listed(mime([file_part(DOCX, "Zurich notes.docx", "application/octet-stream")]))
    assert update["attachments"][0]["size"] == len(DOCX) and update["attachments"][0]["type"] == "application/octet-stream"


def test_a_message_that_fails_a_check_before_the_text_lists_nothing_with_or_without_a_file():
    assert inspect(mime([file_part()], auth=None)) == (None, "unauthenticated")
    assert inspect(mime([file_part()], sender="Team: owner@office.example;")) in ((None, "sender"), (None, "unparsable"))


def test_the_update_and_the_capabilities_pass_the_bridges_own_checks():
    update = listed(mime([file_part()]))
    valid = mp.valid_update(update)
    assert valid is not None and valid["attachments"] == update["attachments"] and valid["text"] == "Here is the plan."
    only = mp.valid_update(listed(mime([file_part()], text=None)))
    assert only is not None and only["text"] is None and len(only["attachments"]) == 1
    caps = provider.CAPABILITIES
    for key, kind in mp.CAPABILITY_KEYS.items():
        assert type(caps.get(key)) is kind, key
    for key, kind in mp.OPTIONAL_KEYS.items():
        assert key not in caps or type(caps[key]) is kind, key
    assert caps["attachments"] is True and caps["max_attachment_bytes"] == 26214400 and provider.MAX_SIZE == 1048576      # a literal, which the generated table reads
    assert "gone" in mp.ANSWER_KINDS and len(update["attachments"]) <= mp.ATTACHMENTS_MAX


def test_add_and_discard_are_commands_alone_on_the_first_line():
    assert "/add" in provider.COMMANDS_ALONE and "/discard" in provider.COMMANDS_ALONE
    assert provider.command_only("/add 3\nSent from my phone") == "/add 3"
    assert provider.command_only("\n\n/discard 3\nThanks,\nA.") == "/discard 3"
    update, why = admit(mime([], text="/add 3\n\nSent from my phone"))
    assert why is None and update["text"] == "/add 3"


# --- the child that reads one part ---------------------------------------------------------------------------------------------------


def test_the_part_the_fetch_serves_is_the_one_the_update_numbered():
    data = mime([file_part(PDF, "One.pdf"), file_part(DOCX, "Two.docx", "application/octet-stream")])
    assert provider.part_in_child(data, 1) == PDF and provider.part_in_child(data, 2) == DOCX
    with pytest.raises(provider.ProviderError) as e:
        provider.part_in_child(data, 3)
    assert e.value.kind == "failed" and "could not be read" in str(e.value)


@pytest.mark.parametrize("n", ["0", "11", "-1", "x", "1.5", "01a", ""])
def test_the_part_verb_takes_one_whole_number_from_one_to_ten_and_nothing_else(n):
    done = subprocess.run([sys.executable, "-I", str(Path(provider.__file__)), "message-part", n], input=mime([file_part()]), capture_output=True, timeout=20)
    assert done.returncode != 0 and done.stdout == b""


def test_the_text_verb_writes_one_json_line_and_a_message_that_is_not_that_shape_is_unparsable(monkeypatch):
    done = subprocess.run([sys.executable, "-I", str(Path(provider.__file__)), "message-text"], input=mime([file_part()]), capture_output=True, timeout=20)
    shape = json.loads(done.stdout)
    assert done.returncode == 0 and set(shape) == {"text", "forwarded", "files"} and shape["files"][0]["part"] == 1
    assert provider.text_and_forward_in_child(mime([file_part()]))[0] == "Here is the plan."

    class Done:
        returncode, stdout = 0, b'{"text": "x", "forwarded": false}'
    monkeypatch.setattr(provider.subprocess, "run", lambda *a, **k: Done)
    update, why = inspect(mime([file_part()]))
    assert update is None and why == "unparsable"


# --- the fetch --------------------------------------------------------------------------------------------------------------------------


def ready(world):
    pipe = Pipe(world)
    pipe.wait(lambda x: x.get("event") == "ready")
    return pipe


def new_update(pipe, world, data):
    """Put a message in the mailbox and return (its uid, the update the provider emitted for it)."""
    before = len(pipe.events("update"))
    uid = world["imap"].add(data)
    pipe.wait(lambda x: x.get("event") == "update" and len(pipe.events("update")) > before)
    return uid, pipe.events("update")[before]["update"]


def out_folder(world, name="out"):
    folder = world["tmp"] / name
    folder.mkdir(mode=0o700)
    return folder


def fetch(pipe, rid, ref, out, max_bytes=CAP, **over):
    request = {"id": rid, "op": "fetch", "ref": ref, "out": str(out), "max_bytes": max_bytes, **over}
    pipe.request(request)
    return pipe.wait(lambda x: x.get("id") == rid)[0]


def test_a_fetch_request_writes_the_file_as_content_with_its_sha256_and_changes_nothing_in_the_mailbox(world):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part()]))
    [item] = update["attachments"]
    assert item["ref"] == f"1000:{uid}:1" and item["size"] == len(PDF)
    out = out_folder(world)
    answer = fetch(pipe, 5, item["ref"], out)
    assert answer == {"id": 5, "ok": True, "bytes": len(PDF), "sha256": hashlib.sha256(PDF).hexdigest()}
    assert sorted(os.listdir(out)) == ["content"] and (out / "content").read_bytes() == PDF
    assert stat.S_IMODE(os.stat(out / "content").st_mode) == 0o600
    assert pipe.end() == 0
    verbs = set(world["imap"].verbs())
    assert verbs <= set(provider.ALLOWED_IMAP), verbs
    assert not verbs & {"SELECT", "STORE", "COPY", "MOVE", "EXPUNGE", "CLOSE", "APPEND", "DELETE", "CREATE", "RENAME", "SUBSCRIBE", "IDLE"}
    fetches = [c for c in world["imap"].commands if c.startswith("UID FETCH")]
    assert fetches and all(c.endswith("(BODY.PEEK[])") or c.endswith("(RFC822.SIZE)") for c in fetches), fetches
    assert world["imap"].connections == 2, "the fetch used a connection of its own, besides the mailbox thread's"


def test_a_fetch_serves_the_part_it_names_and_a_second_file_is_its_own_ref(world):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part(PDF, "One.pdf"), file_part(DOCX, "Two.docx", "application/octet-stream")]))
    assert [i["ref"] for i in update["attachments"]] == [f"1000:{uid}:1", f"1000:{uid}:2"]
    out = out_folder(world)
    answer = fetch(pipe, 6, f"1000:{uid}:2", out)
    assert answer["ok"] is True and (out / "content").read_bytes() == DOCX and answer["sha256"] == hashlib.sha256(DOCX).hexdigest()
    assert pipe.end() == 0


def test_a_fetch_over_max_bytes_answers_usage_and_leaves_no_file(world):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part()]))
    out = out_folder(world)
    answer = fetch(pipe, 7, update["attachments"][0]["ref"], out, max_bytes=len(PDF) - 1)
    assert answer["ok"] is False and answer["kind"] == "usage" and f"{len(PDF)} bytes" in answer["reason"]
    assert os.listdir(out) == []
    answer = fetch(pipe, 8, update["attachments"][0]["ref"], out, max_bytes=len(PDF))
    assert answer["ok"] is True and (out / "content").read_bytes() == PDF
    assert pipe.end() == 0


def test_a_fetch_under_another_uidvalidity_or_of_a_missing_uid_answers_gone(world):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part()]))
    out = out_folder(world)
    for rid, ref in ((9, f"999:{uid}:1"), (10, f"1000:{uid + 50}:1")):
        answer = fetch(pipe, rid, ref, out)
        assert answer["ok"] is False and answer["kind"] == "gone" and "no longer has this message" in answer["reason"], answer
    assert os.listdir(out) == [] and pipe.end() == 0


@pytest.mark.parametrize("ref", ["../x", "1000:7:0", "1000:7:11", "imap://x.example/1", "1000:07:1", "1000:7", "1000:7:1:1", "1000:7:1\n", " 1000:7:1",
                                 "0:7:1", "10000000000:7:1", "1000:7:+1", "1000:7:-1", "", "1000:7:1\x00", 7, None, ["1000:7:1"]])
def test_a_ref_outside_the_closed_pattern_is_refused_before_any_connection(world, ref):
    pipe = ready(world)
    out = out_folder(world)
    before = world["imap"].connections
    answer = fetch(pipe, 11, ref, out)
    assert answer["ok"] is False and answer["kind"] == "usage" and "ref is" in answer["reason"]
    assert world["imap"].connections == before and os.listdir(out) == []
    assert pipe.end() == 0


@pytest.mark.parametrize("over,why", [({"out": ""}, "out is"), ({"out": None}, "out is"), ({"out": 3}, "out is"), ({"max_bytes": 0}, "max_bytes"),
                                      ({"max_bytes": True}, "max_bytes"), ({"max_bytes": "5"}, "max_bytes"), ({"max_bytes": -4}, "max_bytes"),
                                      ({"max_bytes": 1.5}, "max_bytes")])
def test_an_out_or_a_cap_that_is_not_what_the_protocol_says_is_refused_before_any_connection(world, over, why):
    pipe = ready(world)
    before = world["imap"].connections
    request = {"id": 12, "op": "fetch", "ref": "1000:7:1", "out": str(out_folder(world)), "max_bytes": CAP, **over}
    pipe.request(request)
    answer = pipe.wait(lambda x: x.get("id") == 12)[0]
    assert answer["ok"] is False and answer["kind"] == "usage" and why in answer["reason"] and world["imap"].connections == before
    assert pipe.end() == 0


def test_a_fetch_with_no_integer_id_is_dropped_with_one_log_line_and_the_provider_goes_on(world, capfd):
    pipe = ready(world)
    for rid in (True, "3", None):
        pipe.request({"id": rid, "op": "fetch", "ref": "1000:7:1", "out": "/x", "max_bytes": 5})
    answer = fetch(pipe, 13, "bad", "/x")
    assert answer["kind"] == "usage" and pipe.end() == 0
    assert capfd.readouterr().err.count("dropped a request with no integer id") == 3


def test_a_fetch_into_a_folder_that_is_a_link_or_already_holds_content_writes_nothing(world):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part()]))
    ref = update["attachments"][0]["ref"]
    real = out_folder(world, "real")
    link = world["tmp"] / "link"
    link.symlink_to(real, target_is_directory=True)
    answer = fetch(pipe, 14, ref, link)
    assert answer["ok"] is False and answer["kind"] == "usage" and os.listdir(real) == []
    held = out_folder(world, "held")
    (held / "content").write_bytes(b"already here")
    answer = fetch(pipe, 15, ref, held)
    assert answer["ok"] is False and answer["kind"] == "failed" and (held / "content").read_bytes() == b"already here"
    assert fetch(pipe, 16, ref, world["tmp"] / "no-such-folder")["kind"] == "usage"
    assert pipe.end() == 0


def test_a_fetch_of_a_message_that_no_longer_passes_the_checks_is_refused(world, capfd):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part()]))
    ref = update["attachments"][0]["ref"]
    world["imap"].messages[uid] = mime([file_part()], auth=None)       # the same uid, a message the server did not vouch for
    out = out_folder(world)
    answer = fetch(pipe, 17, ref, out)
    assert answer["ok"] is False and answer["kind"] == "failed" and "no longer passes the channel's checks" in answer["reason"] and os.listdir(out) == []
    world["imap"].messages[uid] = mime([file_part()], sender="intruder@elsewhere.example")
    assert fetch(pipe, 18, ref, out)["kind"] == "failed"
    world["imap"].messages[uid] = mime([file_part()])       # a message that holds one file: the second ordinal is none of its files
    assert fetch(pipe, 19, ref[:-1] + "2", out)["kind"] == "failed" and os.listdir(out) == []
    assert fetch(pipe, 20, ref, out)["ok"] is True
    assert pipe.end() == 0
    err = capfd.readouterr().err
    assert "office.example" not in err and "1000:" not in err and "Plan for Q3" not in err and "Q3 plan" not in err and PASSWORD not in err


def test_a_message_over_a_mebibyte_is_never_read_whole_for_a_fetch(world):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part()]))
    world["imap"].sizes[uid] = provider.MAX_SIZE + 1
    out = out_folder(world)
    answer = fetch(pipe, 21, update["attachments"][0]["ref"], out)
    assert answer["ok"] is True and (out / "content").read_bytes() == PDF, "read by its header, its structure and the part alone"
    assert world["imap"].commands.count(f"UID FETCH {uid} (BODY.PEEK[])") == 1, "only the mailbox thread's own read of it"
    assert pipe.end() == 0


def test_an_unexpected_failure_of_a_fetch_is_a_failed_answer_with_no_detail_and_the_provider_goes_on(world, monkeypatch, capfd):
    def boom(self, *args):
        raise RuntimeError("SECRETWORDS in a traceback")
    monkeypatch.setattr(provider.Listener, "fetch_file", boom)
    pipe = ready(world)
    answer = fetch(pipe, 22, "1000:7:1", out_folder(world))
    assert answer["ok"] is False and answer["kind"] == "failed" and answer["reason"] == "the fetch failed unexpectedly" and pipe.end() == 0
    err = capfd.readouterr().err
    assert "a fetch failed unexpectedly (RuntimeError)" in err and "SECRETWORDS" not in err


def test_a_lost_connection_during_a_fetch_is_a_failed_answer_and_never_ends_the_mailbox_thread(world):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part()]))
    ref = update["attachments"][0]["ref"]
    world["imap"].login_answer = "NO [UNAVAILABLE] too many connections"
    answer = fetch(pipe, 23, ref, out_folder(world))
    assert answer["ok"] is False and answer["kind"] == "failed" and PASSWORD not in json.dumps(pipe.lines)
    world["imap"].login_answer = None
    assert fetch(pipe, 24, ref, out_folder(world, "again"))["ok"] is True
    assert pipe.end() == 0


def test_a_send_answers_while_a_fetch_waits(world, monkeypatch):
    gate = threading.Event()
    real = provider.part_in_child

    def held(data, n):
        assert gate.wait(15)
        return real(data, n)
    monkeypatch.setattr(provider, "part_in_child", held)
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([file_part()]))
    out = out_folder(world)
    pipe.request({"id": 30, "op": "fetch", "ref": update["attachments"][0]["ref"], "out": str(out), "max_bytes": CAP})
    pipe.request({"id": 31, "op": "send", "chat": OWNER, "message": {"text": "Plan received.", "actions": [], "link": None, "document": None}})
    sent = pipe.wait(lambda x: x.get("id") == 31)[0]
    assert sent["ok"] is True and not [x for x in pipe.lines if x.get("id") == 30], "the fetch is still waiting"
    gate.set()
    answer = pipe.wait(lambda x: x.get("id") == 30)[0]
    assert answer["ok"] is True and (out / "content").read_bytes() == PDF
    assert pipe.end() == 0


def test_the_other_ops_are_still_refused_and_a_fetch_is_not_a_send(world):
    pipe = ready(world)
    pipe.request({"id": 40, "op": "delete", "chat": OWNER})
    answer = pipe.wait(lambda x: x.get("id") == 40)[0]
    assert answer["ok"] is False and answer["kind"] == "usage" and "send" in answer["reason"]
    assert pipe.end() == 0


def test_a_fetch_of_a_forward_by_subject_writes_the_file_of_the_attached_message(world):
    pipe = ready(world)
    uid, update = new_update(pipe, world, mime([inner_message(file_part(DOCX, "Inner.docx", "application/octet-stream"))], subject="Fwd: plan"))
    assert update["text"] is None and named(update) == [(f"1000:{uid}:1", "Inner.docx")]
    out = out_folder(world)
    answer = fetch(pipe, 50, f"1000:{uid}:1", out)
    assert answer["ok"] is True and (out / "content").read_bytes() == DOCX and pipe.end() == 0
