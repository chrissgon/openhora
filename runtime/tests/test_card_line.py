"""The one rule for a person's text in a one-line field of a card (decision W0-D8, package W-FRAME, #964): runtime/card_line.py, and what each document of a write to the person's own
accounts does with it (calendar, tasks, send, mailbox, files). Pure: no service, no model, every name fictional.

Held here: the typed text is in its normal form before anything is hashed (accents composed, every space a plain one); three marks in a row, a mark on nothing and a character that draws
nothing are refused in every typed field; honest text of several scripts passes (the vacuity of the refusals); a service's text is never refused and never piles up; a card stored before the
rule is refused at the write for what misleads and not for being decomposed; and an address, an attachment, a list, a calendar and a folder take none of these characters at all.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_card_line.py
"""
from __future__ import annotations

import copy
import unicodedata

import pytest

import standin_tree as st

calendar_document = st.load("calendar_document")
card_line = st.load("card_line")
effects = st.load("effects")
files_document = st.load("files_document")
mail_address = st.load("mail_address")
mail_refs = st.load("mail_refs")
mailbox_document = st.load("mailbox_document")
phrases = st.load("phrases")
send_document = st.load("send_document")
tasks_document = st.load("tasks_document")

SHA = "a" * 64
NFD = "Jose\u0301"
NFC = "Jos\u00e9"
SPACES = ("\u00a0", "\u202f", "\u2007", "\u2003", "\u3000")
FIVE = "e\u0301\u0302\u0303\u0304\u0305x"
BAD = {"five marks": FIVE, "three marks after the accent composes": "a\u0301\u0323\u0330\u0331", "three marks that do not compose": "x\u0330\u0331\u0332", "enclosing marks": "a\u20dd\u20de\u20e3",
       "three signs on a thai letter": "\u0e01\u0e34\u0e49\u0e4c", "thai stack": "\u0e01\u0e47\u0e47\u0e47", "four signs on a khmer letter": "\u1780\u17cc\u17ba\u17cf\u17d0", "a burmese sign said three times": "\u1010\u102d\u102d\u102d",
       "a burmese sign said twice among three": "\u1010\u102d\u102f\u102d", "khmer consonants under each other": "\u1780" + "\u17d2\u1780" * 3, "javanese consonants under each other": "\ua98f" + "\ua9c0\ua98f" * 2, "a khmer stack with signs before and after": "\u1780\u17c9\u17bb\u17d2\u1780\u17c6\u17d0",
       "a long bengali chain": "\u0995" + "\u09cd\u0995" * 5, "three tibetan signs": "\u0f66\u0f92\u0fb2\u0f74", "five signs on a burmese letter": "\u1010\u102d\u102f\u1037\u1032\u103d", "burmese signs on a latin letter": "a\u102d\u102f\u1037",
       "two signs and three accents": "\u1010\u102d\u102f\u0301\u0302\u0303", "three accents on a burmese letter": "\u1010\u0301\u0302\u0303", "three signs and two accents": "\u1010\u102d\u102f\u1037\u0301\u0302",
       "three hebrew accents": "\u05d0\u0591\u0592\u0593", "signs after a spacing mark of another script": "a\u1031\u102d\u102f\u1037", "a mark at the start": "\u0301abc", "a mark after a space": "a \u0301b", "a mark after a no-break space": "a\u00a0\u0301b", "a spacing mark at the start": "\u093fabc",
       "only a selector": "\ufe0f", "a hangul filler": "\u3164", "a filler inside": "a\u3164b", "a blank braille pattern": "a\u2800b", "a grapheme joiner": "a\u034fb", "an ignored code point": "a\u2065b", "a null notehead": "\U0001d159 x"}
GOOD = [NFC, "Vi\u1ec7t Nam", "\u2764\ufe0f dinner", "1\ufe0f\u20e3 first", "\u0915\u094d\u0937\u093f", "\u05e9\u05c1\u05b8\u05dc\u05d5\u05b9\u05dd", "\u0e19\u0e49\u0e33 \u0e17\u0e35\u0e48", "\u1000\u103c\u103d\u103e\u1031\u1037",
        "x\u0330\u0331", "\u1019\u103c\u102d\u102f\u1037", "\u1010\u102d\u102f\u1037", "\u101e\u102d\u102f\u1037", "\u101c\u103b\u103e\u102d\u102f\u1037", "\u091c\u093c\u0947\u0902", "\u0a38\u0a3c\u0a41\u0a71\u0a15", "\u1794\u17c9\u17bb\u17c6", "\u05e9\u05b7\u05bc\u05c1\u05d1\u05bc\u05b8\u05ea",
        "\u179f\u17d2\u178f\u17d2\u179a\u17b8", "\u1781\u17d2\u1789\u17bb\u17c6", "\ua98f\ua9c0\ua98f", "\u0915\u093e\u0930\u094d\u0924\u094d\u0938\u094d\u0928\u094d\u092f", "\u0932\u092b\u093c\u094d\u091c\u093c\u094b\u0902", "\u1021\u1004\u103a\u1039\u1002\u101c\u1014\u103a", "\u0e01\u0e33\u0e25\u0e31\u0e07 \u0e19\u0e35\u0e49", "Nguy\u1ec5n Th\u1ecb", "\u6771\u4eac", "R$ 10,00 - caf\u00e9"]


def refused(call, *args, **kw) -> bool:
    try:
        call(*args, **kw)
    except effects.EffectError as e:
        return e.kind == "usage"
    return False


def test_the_normal_form_composes_accents_and_makes_every_space_a_plain_one_and_a_run_one_space():
    assert card_line.typed(NFD) == NFC and card_line.typed("Vie\u0302\u0323t") == "Vi\u1ec7t"
    for space in SPACES:
        assert card_line.typed(f"A{space}B") == "A B" and card_line.typed(f"A {space} B") == "A B"
    assert card_line.typed("A" + " " * 40 + "Where: here") == "A Where: here"
    assert card_line.typed_name(f"{NFD}\u00a0 2.md") == f"{NFC}  2.md", "a run of spaces in a file name stays"
    for text in [*GOOD, *BAD.values(), "a\tb\nc"]:
        assert card_line.typed(card_line.typed(text)) == card_line.typed(text)
    assert card_line.typed("a\t\tb\n") == "a\t\tb\n", "a tab and a line end are for the kind to refuse: they are not turned into a space"


@pytest.mark.parametrize("text", GOOD)
def test_honest_text_of_several_scripts_is_no_problem_and_a_service_text_keeps_it(text):
    assert not card_line.problem(text) and not card_line.stacked(text)
    assert not card_line.problem(unicodedata.normalize("NFD", text)), "only not normalised is never a problem"
    assert card_line.service(unicodedata.normalize("NFD", text), 200) == unicodedata.normalize("NFC", text)


@pytest.mark.parametrize("name", BAD)
def test_what_misleads_is_a_problem_and_a_service_text_is_shown_without_it(name):
    text = BAD[name]
    assert card_line.problem(text)
    shown = card_line.service(f"Before {text} after", 200)
    assert not card_line.problem(shown) and shown.startswith("Before") and shown.endswith("after") and card_line.service(shown, 200) == shown
    assert len(card_line.service(f"a{text}" * 100, 50)) <= 50


# --- each kind: the fields the person types -------------------------------------------------------------------------------------------------------------


def event(title="Haircut", location="Main Street"):
    return calendar_document.event_of(title, location, None, "", calendar_document.times("2026-10-19T13:00", "2026-10-19T14:00"))


def calendar(**kw):
    return calendar_document.document(task_id=7, account="google", address="pat@example.com", calendar="personal", calendar_id="pat@example.com", operation="create", zone="UTC", event=event(**kw),
                                      dry_run_sha256=SHA)


def task(title):
    return tasks_document.document(task_id=7, account="google", address="pat@example.com", list_name="home", list_id="default", operation="add",
                                   title=tasks_document.line(title, "the title", 200, True), dry_run_sha256=SHA)


def mail(subject, own=True):
    return send_document.document(task_id=7, provider="gmail" if own else "smtp", from_addr="pat@example.com", to=["ana@client.example"], cc=[], bcc=[], subject=send_document.check_subject(subject), body="Hi\n",
                                  in_reply_to=None, attachments=[], dry_run_sha256=SHA, **({"account": "google"} if own else {}))


def draft(subject):
    return mailbox_document.document(task_id=7, account="google", address="pat@example.com", action="draft", zone="UTC", read_at="2026-10-18T09:00:00Z", dry_run_sha256=SHA,
                                     draft={"to": ["ana@client.example"], "cc": [], "bcc": [], "subject": send_document.check_subject(subject), "body": "Hi\n", "reply": None})


TYPED = {"calendar title": (lambda v: calendar(title=v), lambda d: d["event"]["title"], calendar_document), "calendar place": (lambda v: calendar(location=v), lambda d: d["event"]["location"], calendar_document),
         "task title": (task, lambda d: d["title"], tasks_document), "subject, own account": (mail, lambda d: d["subject"], send_document),
         "subject, outbox": (lambda v: mail(v, own=False), lambda d: d["subject"], send_document), "draft subject": (draft, lambda d: d["draft"]["subject"], mailbox_document)}


@pytest.mark.parametrize("field", TYPED)
def test_a_typed_field_holds_the_normal_form_in_the_document_and_on_the_card(field):
    make, value, module = TYPED[field]
    for raw, normal in ((NFD, NFC), *((f"A{s}B", "A B") for s in SPACES), ("A" + " " * 40 + "B", "A B")):
        doc = make(raw)
        assert value(doc) == normal and doc == make(normal), "the key and the hash are the normal form's"
        assert normal in module.body(doc, SHA)
        if raw != normal:
            assert raw not in module.body(doc, SHA)


@pytest.mark.parametrize("name", BAD)
@pytest.mark.parametrize("field", TYPED)
def test_a_typed_field_refuses_what_misleads(field, name):
    assert refused(TYPED[field][0], BAD[name]) and refused(TYPED[field][0], "Lunch " + BAD[name])


@pytest.mark.parametrize("field", TYPED)
def test_a_typed_field_takes_honest_text_of_several_scripts(field):
    make, value, _ = TYPED[field]
    for text in GOOD:
        if "\ufe0f" in text and field in ("subject, own account", "draft subject"):
            assert refused(make, text), "refused before this rule too: the card of an own account's e-mail takes no selector"
        else:
            assert value(make(text)) == unicodedata.normalize("NFC", text)


def test_the_outbox_subject_refuses_a_direction_override_and_keeps_the_joiner_of_an_emoji():
    assert refused(mail, "Invoice \u202etxt.exe", own=False) and refused(mail, "a\u200bb", own=False)
    assert mail("Hi \U0001f469\u200d\U0001f4bb", own=False)["subject"] == "Hi \U0001f469\u200d\U0001f4bb"


# --- a file name ---------------------------------------------------------------------------------------------------------------------------------------


def test_a_new_file_name_is_composed_first_and_then_held_to_every_refusal_it_had():
    ok = lambda name: files_document.name_problem(files_document.typed_name(name), ("md",)) == ""  # noqa: E731
    assert files_document.typed_name(f"{NFD}.md") == f"{NFC}.md" and ok(f"{NFD}.md") and ok("A\u00a0B.md") and files_document.typed_name("A\u00a0 B.md") == "A  B.md"
    for name in BAD.values():
        assert not ok(f"Notes {name}.md")
    assert not ok("\u3164.md") and not ok("a/b.md") and not ok("\u00a0a.md") and not ok("a..b.md") and files_document.typed_name(None) is None


def test_the_name_a_senders_file_came_with_is_always_one_the_platform_writes():
    for name in [*BAD.values(), NFD, "A\u00a0B"]:
        safe = files_document.safe_name(f"{name}.pdf")
        assert files_document.name_problem(safe, ("pdf",)) == "", ascii(name)
    assert files_document.safe_name(f"{NFD}.pdf") == f"{NFC}.pdf" and files_document.safe_name("\u3164.pdf") == "file.pdf"


# --- a service's text ------------------------------------------------------------------------------------------------------------------------------------

READERS = {"calendar": lambda v: calendar_document.line_or_blank(v, 200), "tasks": tasks_document.line_or_blank, "mailbox": lambda v: mailbox_document.clean_line(v, 200), "files": files_document.clean_display}


@pytest.mark.parametrize("kind", READERS)
def test_a_service_text_is_never_refused_and_is_shown_in_the_normal_form(kind):
    read = READERS[kind]
    assert read(NFD) == NFC and read("A\u00a0\u2003B") == "A B" and read("\u3164") == ("?" if kind == "files" else "") and read(None) == ""
    for text in BAD.values():
        assert not card_line.problem(read(f"Lunch {text}")) and read(f"Lunch {text}").startswith("Lunch")
    assert read(FIVE) == "\u00e9\u0302\u0303x", "the marks after the second are dropped"
    assert len(read("word " * 90)) <= 200 and read("x" * 199 + " y").strip() == read("x" * 199 + " y")


def test_a_change_of_an_event_whose_other_parts_are_odd_is_not_blocked_and_writes_only_what_was_asked():
    before = calendar_document.from_service({"all_day": True, "start": "2026-10-19", "end": "2026-10-20", "title": FIVE, "location": "\u3164\u0301 Room", "notes": "", "reminder_minutes": None})
    after = calendar_document.apply(before, start="2026-10-21")
    doc = calendar_document.document(task_id=7, account="google", address="pat@example.com", calendar="personal", calendar_id="pat@example.com", operation="change", event_id="ev1", base_etag='"1"',
                                     read_at="2026-10-18T09:00:00Z", zone="UTC", event=after, before=before, changed=calendar_document.changed_fields(before, after), dry_run_sha256=SHA)
    assert doc["changed"] == ["when"] and set(calendar_document.spec_of(doc)) == {"all_day", "start_at", "end_at"}, "the service's title and place are never written back"
    args = calendar_document.provider_args(doc, "/spec")
    assert args[args.index("--event") + 1] == "ev1" and phrases.card_valid(calendar_document.card_lines(doc, SHA))


def test_a_reply_shows_and_sends_the_subject_of_the_message_in_the_normal_form():
    found = {"entry": {"from_address": "ana@clinic.example", "message_id": "<a1@clinic.example>", "id": "g1", "thread_id": "t1", "subject": f"{NFD}: {FIVE}"}, "source": "inbox", "n": 1, "implementation": "gmail",
             "read_at": "2026-10-18T09:00:00Z"}
    facts = mail_refs.reply_facts(found, "google")
    assert facts["subject"] == f"{NFC}: \u00e9\u0302\u0303x" and facts["provider_id"] == "g1"
    assert not card_line.problem(mail_refs.reply_subject(facts["subject"])) and mailbox_document.reply_subject(NFD) == f"Re: {NFC}"


# --- a card stored before the rule ---------------------------------------------------------------------------------------------------------------------------


def stored(module, doc, **changes):
    """The document as it could have been stored before the rule: a value put in place and the key it derives."""
    out = copy.deepcopy(doc)
    for path, value in changes.items():
        target, (*head, last) = out, path.split("__")
        for part in head:
            target = target[part]
        target[last] = value
    out["idempotency_key"] = module.key_of(out)
    return out


def done(title):
    return tasks_document.document(task_id=8, account="google", address="pat@example.com", list_name="home", list_id="default", operation="complete", title=title, remote_id="t2", base_etag='"1"',
                                   read_at="2026-10-27T12:00:00Z", dry_run_sha256=SHA)


def reply_draft(subject):
    return {"to": ["ana@clinic.example"], "cc": [], "bcc": [], "subject": f"Re: {subject}", "body": "Hi\n",
            "reply": {"ref": "inbox#1", "id": "m1", "thread_id": "t1", "message_id": "<a1@clinic.example>", "sender": "ana@clinic.example", "reply_to": None, "subject": subject, "date": "2026-10-17 06:00",
                      "snapshot_at": "2026-10-18T09:00:00Z"}}


STORED = {"calendar title": lambda v: (calendar_document, stored(calendar_document, calendar(), event__title=v)), "calendar place": lambda v: (calendar_document, stored(calendar_document, calendar(), event__location=v)),
          "task title": lambda v: (tasks_document, stored(tasks_document, task("x"), title=v)), "completed task": lambda v: (tasks_document, stored(tasks_document, done("x"), title=v)),
          "draft subject": lambda v: (mailbox_document, stored(mailbox_document, draft("x"), draft__subject=v)),
          "draft of a reply": lambda v: (mailbox_document, stored(mailbox_document, draft("x"), draft=reply_draft(v)))}


@pytest.mark.parametrize("field", STORED)
def test_a_waiting_card_is_not_refused_for_being_decomposed_and_is_refused_for_three_marks(field):
    module, doc = STORED[field](NFD)
    before = copy.deepcopy(doc)
    assert module.check(doc) == before, "accepted, and not changed"
    module, doc = STORED[field](FIVE)
    assert refused(module.check, doc)


@pytest.mark.parametrize("field", ["calendar title", "calendar place", "task title", "draft subject"])
def test_a_waiting_card_with_a_no_break_space_the_person_typed_still_works(field):
    module, doc = STORED[field]("A\u00a0B")
    assert module.check(doc) is doc


def test_a_waiting_e_mail_is_not_refused_for_being_decomposed_and_is_refused_for_three_marks():
    for own in (True, False):
        more = {"account": "google"} if own else {}
        kw = dict(task_id=7, provider="gmail" if own else "smtp", from_addr="pat@example.com", to=["ana@client.example"], cc=[], bcc=[], body="Hi\n", in_reply_to=None, attachments=[], dry_run_sha256=SHA, **more)
        assert send_document.document(subject=NFD, **kw)["subject"] == NFD
        assert refused(send_document.document, subject=FIVE, **kw)


def test_a_character_taken_out_of_a_service_text_never_leaves_three_marks_together():
    for text in ("a\u302e\u0327\u0327\u034f\u0327", "a\u3164\u302e\u0327\u034f\u0327\u0327"):
        shown = card_line.service(text, 200)
        assert not card_line.problem(shown) and card_line.service(shown, 200) == shown


def test_a_file_whose_whole_name_shows_nothing_still_has_a_name_on_the_card():
    assert [files_document.clean_display(v) for v in ("\u3164", "\u0301", "\u2800", "", None)] == ["?", "?", "?", "", ""]


@pytest.mark.parametrize("title", ["\u3164 Room", "a \u0301b", "\u0301abc", "\u0958" * 150])
def test_a_waiting_change_of_the_time_is_not_refused_for_a_title_the_person_did_not_type(title):
    before = dict(event(title="x"), title=title)
    after = dict(before, **{k: v for k, v in calendar_document.times("2026-10-20T13:00", "2026-10-20T14:00").items() if k in before})
    calendar_document._check_event(before, "before", "change", ["when"])
    calendar_document._check_event(after, "event", "change", ["when"])
    assert refused(calendar_document._check_event, after, "event", "change", ["title"]), "typed, it is refused"
    assert refused(calendar_document._check_event, dict(after, title=FIVE), "event", "change", ["when"])
    assert refused(calendar_document._check_event, dict(after, title="a\u202eb"), "event", "change", ["when"])


def own_reply(subject):
    doc = copy.deepcopy(mail("x"))
    doc.update(subject="Re: " + subject, in_reply_to="<a1@client.example>", references=["<a1@client.example>"], thread_id="t1",
               reply={"ref": "inbox#1", "address": "ana@client.example", "reply_to": None, "subject": subject, "read_at": "2026-10-18T09:00:00Z", "provider_id": "m1", "message_id": "<a1@client.example>"})
    return doc


@pytest.mark.parametrize("subject", ["Lunch", "a \u0301b", "\u0301abc", "\u093fabc", "a\u180fb", "\u0958" * 110])
def test_a_waiting_reply_is_not_refused_for_a_subject_the_person_did_not_type(subject):
    send_document._check_own(own_reply(subject))
    assert send_document.check_subject("Re: " + subject, read=True) == "Re: " + subject
    mailbox_document._check_draft("google", reply_draft(subject))


def test_a_waiting_reply_is_refused_for_three_marks_and_for_a_hidden_character():
    for subject in (FIVE, "a\u202eb"):
        assert refused(send_document._check_own, own_reply(subject))
        assert refused(mailbox_document._check_draft, "google", reply_draft(subject))


@pytest.mark.parametrize("subject", ["a\u0301\u0302\u200d\u0303\u0304\u200d\u0305", "\u200d", "\u200d\u0301", "x \u200d\u0301"])
def test_a_joiner_neither_ends_a_run_of_marks_nor_carries_one(subject):
    assert refused(send_document.check_subject, subject)


MARKS_SUBJECT = "Re\u0301\u0302\u0303\u0304 lunch"
MARKS_CLEAN = card_line.service(MARKS_SUBJECT, 200)


def test_a_text_says_whether_anything_was_taken_out_of_it():
    assert all(card_line.dropped(v) for v in (MARKS_SUBJECT, "a\u3164b", "\u0301abc"))
    assert not any(card_line.dropped(v) for v in (*GOOD, NFD, " a\u00a0 b ", ""))


def reply_mail(subject):
    entry = {"from_address": "ana@client.example", "message_id": "<a1@client.example>", "id": "m1", "thread_id": "t1", "reply_to_address": None, "subject": subject, "received": None}
    facts = mail_refs.reply_facts({"entry": entry, "source": "inbox", "n": 1, "implementation": "gmail", "read_at": "2026-10-18T09:00:00Z"}, "google")
    return send_document.document(task_id=7, provider="gmail", from_addr="pat@example.com", to=["ana@client.example"], cc=[], bcc=[], subject=mail_refs.reply_subject(facts["subject"]), body="Hi\n",
                                  in_reply_to="<a1@client.example>", references=["<a1@client.example>"], thread_id="t1", attachments=[], dry_run_sha256=SHA, account="google", reply=send_document.reply_of(facts))


def reply_box(subject):
    clean = mailbox_document.clean_line(subject, 200)
    said = reply_draft(clean)
    said["subject"] = mailbox_document.reply_subject(clean)
    said["reply"].update(mailbox_document.marks_note(subject, 200))
    return mailbox_document.document(task_id=7, account="google", address="pat@example.com", action="draft", zone="UTC", read_at="2026-10-18T09:00:00Z", dry_run_sha256=SHA, draft=said)


def box_list(subject):
    live = {"found": True, "id": "18c0f1a2b3c4d5e6", "subject": subject, "from_address": "ana@client.example", "date": None, "labels": ["INBOX"]}
    item = mailbox_document.message_item("google", 1, "inbox#1", "2026-10-18T09:00:00Z", live)
    return mailbox_document.document(task_id=7, account="google", address="pat@example.com", action="archive", messages=[item], zone="UTC", read_at="2026-10-18T09:00:00Z", dry_run_sha256=SHA)


@pytest.mark.parametrize("make, module, key", [(reply_mail, send_document, "CARD_MAIL_REPLY_MARKS"), (reply_box, mailbox_document, "CARD_BOX_REPLY_MARKS"), (box_list, mailbox_document, "CARD_BOX_MARKS")])
def test_a_card_says_that_marks_were_taken_out_of_a_subject_and_only_then(make, module, key):
    odd, plain = make(MARKS_SUBJECT), make(MARKS_CLEAN)
    lines = module.card_lines(odd, SHA)
    assert phrases.card_valid(lines) and key in [k for k, _ in lines]
    assert key not in [k for k, _ in module.card_lines(plain, SHA)] and "marks_dropped" not in str(plain), "the document of a plain subject is what it always was"
    assert odd["idempotency_key"] != plain["idempotency_key"], "the note is a part of what is approved"
    shown = [f["subject"] for _, f in lines if "subject" in f]
    assert shown and all(MARKS_CLEAN in v for v in shown)
    if "draft" in odd or "subject" in odd:
        sent = odd["subject"] if "subject" in odd else (odd["draft"] or {}).get("subject")
        assert sent is None or sent == shown[-1], "what is shown is what is sent"


def test_the_note_is_about_the_part_of_the_subject_that_is_shown():
    note = lambda v: "marks_dropped" in box_list(v)["messages"][0]      # noqa: E731
    assert not note("Plain subject " * 7 + "x\u0301\u0302\u0303\u0304"), "the marks were in the part cut off"
    assert not note("Plain subject " * 7) and note("x\u0301\u0302\u0303\u0304" + " Plain subject" * 7) and note("\u3164") and note("\u0301")


@pytest.mark.parametrize("make, key", [(reply_mail, "CARD_MAIL_REPLY_MARKS"), (reply_box, "CARD_BOX_REPLY_MARKS"), (box_list, "CARD_BOX_MARKS")])
def test_the_note_is_as_private_as_the_subject_it_is_about(make, key):
    assert key in phrases.private_hidden() and key not in phrases.private_hidden(("ask-mail",))


def test_a_text_of_joiners_alone_shows_nothing():
    assert card_line.service("\u200d \u200c", 9) == ""


# --- the fields that take none of it ----------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", [NFD, NFC, FIVE, "a\u00a0b", "a\u202fb", "a\u2007b", "\u3164", "\u0430na"])
def test_an_address_an_attachment_a_list_a_calendar_and_a_folder_take_plain_letters_alone(text):
    with pytest.raises(mail_address.AddressError):
        mail_address.normalize_address(f"{text}@client.example")
    with pytest.raises(mail_address.AddressError):
        mail_address.normalize_address(f"ana@{text}.example")
    assert refused(send_document.attachment_name, f"{text}.pdf")
    assert not tasks_document.NAME.fullmatch(text) and not calendar_document.NAME.fullmatch(text) and not mailbox_document.NAME.fullmatch(text) and not files_document.LABEL.fullmatch(text)
