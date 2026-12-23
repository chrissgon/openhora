"""The reader of a FETCH answer and of a BODYSTRUCTURE in providers/messenger/email-imap.py (AT4): a closed grammar over what a server says, never a guess. Every
other form is `Odd`; nesting is bounded by DEPTH_MAX with no recursion; 256 KiB of hostile text costs under 2 s; a seeded mutation fuzz finds no other
exception. The oracle of the property test is the standard library's own reading of the same message (email_kit builds the structure from it).
No network, no credential, `.example` names.

Run: uv run --python 3.9 --with pytest==9.1.1 pytest providers/messenger/tests/test_email_structure.py
"""
from __future__ import annotations

import base64
import random
import re
import time
from email import message_from_bytes, policy

import pytest

from test_messenger_email import email_kit, provider  # noqa: F401

KIB = 1024


def as_imaplib(wire: bytes) -> list:
    """What imaplib gives for one untagged FETCH response (`1 (...)`, `* ` and `FETCH ` taken off): a tuple for each literal."""
    out = []
    while True:
        found = re.search(rb"\{(\d+)\}\r\n", wire)
        if not found:
            out.append(wire)
            return out
        n = int(found.group(1))
        out.append((wire[:found.end() - 2], wire[found.end():found.end() + n]))
        wire = wire[found.end() + n:]


def value_of(structure: bytes):
    return provider.answer(as_imaplib(b"1 (UID 5 BODYSTRUCTURE " + structure + b")"), 5, "BODYSTRUCTURE")


def tree(structure: bytes):
    return provider.structure(value_of(structure))


TEXT = b'("text" "plain" ("charset" "utf-8") NIL NIL "7bit" 5 1 NIL NIL NIL NIL)'
PDF = b'("application" "pdf" ("name" "a.pdf") NIL NIL "base64" 100 NIL ("attachment" ("filename" "a.pdf")) NIL NIL)'


def walk(node):
    yield node
    for child in node["children"]:
        yield from walk(child)


# --- the grammar ---------------------------------------------------------------------------------------------------------------------


def test_a_fetch_answer_gives_the_item_of_the_uid_and_other_responses_are_read_past():
    data = [b'2 (FLAGS (\\Seen $Forwarded) UID 9)', b'1 (UID 5 RFC822.SIZE 12)']
    assert provider.answer(data, 5, "RFC822.SIZE") == b"12" and provider.answer(data, 5, "rfc822.size") == b"12"
    assert provider.answer(data, 7, "RFC822.SIZE") is None and provider.answer([None], 5, "RFC822.SIZE") is None
    assert provider.answer([], 5, "RFC822.SIZE") is None
    assert provider.answer(data, 9, "RFC822.SIZE") is None, "a flag update is not an answer"


def test_literals_quoted_strings_escapes_eight_bit_and_nil_are_kept_apart():
    data = [(b'1 (UID 5 BODY[1]<0> {5}', b'a)b("'), b")"]
    assert provider.answer(data, 5, "BODY[1]<0>") == b'a)b("' and type(provider.answer(data, 5, "BODY[1]<0>")) is bytes
    quoted = provider.answer([b'1 (UID 5 BODY[1]<0> "a \\"b\\" \\\\ \xc3\xa9")'], 5, "BODY[1]<0>")
    assert quoted == b'a "b" \\ \xc3\xa9'
    nil = provider.answer([b'1 (UID 5 BODY[1]<0> NIL)'], 5, "BODY[1]<0>")
    word = provider.answer([b'1 (UID 5 BODY[1]<0> "NIL")'], 5, "BODY[1]<0>")
    assert provider.string_of(nil) == b"" and provider.string_of(word) == b"NIL", "a quoted NIL is a string"
    assert provider.answer(data, 5, "BODY[1]<0>") is not None
    two = [b'1 (UID 5 BODY[HEADER]<0> "x" FLAGS ())']
    assert provider.answer(two, 5, "BODY[HEADER]<0>") == b"x"


@pytest.mark.parametrize("data", [
    [b'1 (UID 5 BODY[1]<0> "x"'], [b'1 UID 5 BODY[1]<0> "x")'], [b'1 (UID 5 BODY[1]<0> "x"))'], [b'x (UID 5 BODY[1]<0> "x")'],
    [b'1 (UID 5 BODY[1]<0> "x) '], [b'1 (UID 5 BODY[1]<0> "a\\n")'], [b'1 (UID 5 BODY[1]<0> "a\x00")'], [b'1 (UID 5 BODY[1]<0> "a\r\n")'],
    [b'1 (UID 5 BODY[1]<0> {3}'], [(b'1 (UID 5 BODY[1]<0> {3}', b"ab"), b")"], [(b'1 (UID 5 BODY[1]<0> {x}', b"ab"), b")"],
    [(b'1 (UID 5 BODY[1]<0> {2}', b"ab")], [(b'1 (UID 5 BODY[1]<0> {2}', b"ab"), b" x"], [b'1 (UID 5 BODY[1]<0> %)'],
    [b'1 (UID 5 BODY[1]<0>)'], [b'1 (UID 5 BODY[1]<0> a"b")'], [b'1 (UID 5 BODY[1]<0> a(b))'], [b'1(UID 5)'],
    [b'1 (UID 5 X "a") 2 (UID 6 X "b")'], [b'1'], [b'(UID 5 BODY[1]<0> "x")'], [b'1 (UID 5 (BODY) "x")'], [b'1 (UID 5 "BODY[1]<0>" "x")'],
    [b'1 (UID 5 BODY[1]<0> "x")', b'2 (UID 5 BODY[1]<0> "y")'], [b'1 (UID 5 BODY[1]<0> "x" BODY[1]<0> "y")'],
    [b'1 (UID 5 BODY[1] "x")'], [b'1 (UID 5 BODY[1]<7> "x")'], [b'1 (UID 5 BODY[2]<0> "x")'], [b'1 (UID 5 BODY[] "x")'],
    [7], [(b'1 (UID 5 BODY[1]<0> {2}', b"ab", b"c")], [b'1 (UID 5 BODY[1]<0> "x\\a")'], [b'1 (UID 5 BODY[1]<0> "x")\r\n'],
])
def test_every_other_form_is_odd_and_never_a_guess(data):
    with pytest.raises(provider.Odd):
        provider.answer(data, 5, "BODY[1]<0>")


def test_an_answer_of_the_wrong_section_or_origin_is_odd_not_a_missing_message():
    for wire in (b'1 (UID 5 BODY[2]<0> "x")', b'1 (UID 5 BODY[1]<8> "x")', b'1 (UID 5 BODY[1] "x")'):
        with pytest.raises(provider.Odd):
            provider.answer([wire], 5, "BODY[1]<0>")


def test_depth_100_is_read_and_101_is_refused():
    def nested(n):
        return b"1 (UID 5 X " + b"(" * (n - 1) + b")" * (n - 1) + b")"
    assert provider.DEPTH_MAX == 100
    assert provider.answer([nested(100)], 5, "X") is not None
    with pytest.raises(provider.Odd):
        provider.answer([nested(101)], 5, "X")


HOSTILE = {
    "open": b"(" * (256 * KIB), "close": b")" * (256 * KIB), "pairs": b"() " * (90 * KIB), "atoms": b"a " * (128 * KIB), "atom": b"a" * (256 * KIB),
    "spaces": b" " * (256 * KIB), "quotes": b'"" ' * (90 * KIB), "escapes": b'"' + b"\\\\" * (128 * KIB) + b'"', "open quote": b'"' + b"x" * (256 * KIB),
    "open escapes": b'"' + b'\\"' * (128 * KIB), "braces": b"{1" * (128 * KIB), "digits": b"1" * (256 * KIB),
}


@pytest.mark.parametrize("name", sorted(HOSTILE))
def test_256_kib_of_hostile_text_of_each_shape_costs_under_two_seconds(name):
    for wire in (b"1 (UID 5 X " + HOSTILE[name] + b")", HOSTILE[name]):
        for data in ([wire], [(wire + b" {1}", b"x"), b")"]):
            started = time.monotonic()
            try:
                provider.answer(data, 5, "X")
            except provider.Odd:
                pass
            assert time.monotonic() - started < 2, name


def test_a_huge_structure_of_many_parts_is_walked_in_time_and_only_the_first_parts_are_listed():
    wire = b"(" + PDF * 1500 + b' "mixed")'
    started = time.monotonic()
    root = tree(wire)
    files = provider.structure_files(root)
    assert time.monotonic() - started < 2 and len(files) == provider.FILES_MAX
    wire = b"(" + TEXT * 250 + PDF + b' "mixed")'
    assert provider.structure_files(tree(wire)) == []
    wire = b"(" + TEXT * 100 + PDF + b' "mixed")'
    assert [f["part"] for f, _ in provider.structure_files(tree(wire))] == [1]


def test_hostile_names_cost_little_and_never_raise():
    for value in (b"=?punycode?q?" + b"a-" * 4000 + b"?=", b"=?utf-8?b?!!!?=", b"=?nope?q?x?=", b"=?utf-8?q?" * 900):
        wire = b'("application" "pdf" NIL NIL NIL "base64" 10 NIL ("attachment" ("filename" "' + value + b'")) NIL NIL)'
        started = time.monotonic()
        provider.structure_files(tree(b"(" + wire * 200 + b' "mixed")'))
        assert time.monotonic() - started < 2, value[:20]
    for value in (b"rot13''abc", b"punycode''" + b"a" * 8000, b"nope''%ff%fe", b"''%", b"utf-8'", b"hex''zz", b"a\x01''x"):
        wire = b'("application" "pdf" NIL NIL NIL "base64" 10 NIL ("attachment" ("filename*" "' + value + b'")) NIL NIL)'
        [(found, _)] = provider.structure_files(tree(b"(" + wire + b' "mixed")'))
        assert found["name"] is None or len(found["name"]) <= provider.FILE_NAME_MAX


# --- the body structure ---------------------------------------------------------------------------------------------------------------


def test_sections_are_numbered_as_rfc_3501_says_and_an_attached_message_is_not_descended():
    assert tree(TEXT)["section"] == "1" and tree(TEXT)["type"] == "text" and tree(TEXT)["encoding"] == "7bit" and tree(TEXT)["octets"] == 5
    rfc = (b'("message" "rfc822" NIL NIL NIL "7bit" 50 (NIL "s" NIL NIL NIL NIL NIL NIL NIL NIL) ' + PDF + b' 3 NIL ("attachment" NIL) NIL NIL)')
    wire = b'((' + TEXT + PDF + b' "mixed") ' + rfc + PDF + b' "mixed" ("boundary" "b") NIL NIL)'
    root = tree(wire)
    assert [n["section"] for n in walk(root)] == ["", "1", "1.1", "1.2", "2", "3"]
    attached = root["children"][1]
    assert attached["type"] == "message" and attached["disposition"] == "attachment" and attached["children"] == []
    assert provider.attached(root) is True and provider.attached(tree(TEXT)) is False
    assert provider.attached(tree(b'("message" "global" NIL NIL NIL NIL 5 NIL NIL NIL NIL)')) is True
    assert [(f["name"], n["section"]) for f, n in provider.structure_files(root)] == [("a.pdf", "1.2"), ("a.pdf", "3"), ("a.pdf", "2.1")]


def message_of(body, subtype=b"rfc822"):
    return b'("message" "' + subtype + b'" NIL NIL NIL "7bit" 50 (NIL NIL NIL NIL NIL NIL NIL NIL NIL NIL) ' + body + b" 3)"


def sections_of(structure):
    return [(f["part"], n["section"]) for f, n in provider.structure_files(tree(structure))]


def test_the_sections_of_the_files_of_an_attached_message_are_those_of_rfc_3501():
    both = b"(" + TEXT + PDF + b' "mixed")'
    assert sections_of(b"(" + TEXT + message_of(PDF) + b' "mixed")') == [(1, "2.1")]
    assert sections_of(b"(" + message_of(both, b"global") + PDF + b' "mixed")') == [(1, "2"), (2, "1.2")]
    assert sections_of(b"((" + TEXT + message_of(both) + b' "mixed") ' + TEXT + b' "mixed")') == [(1, "1.2.2")]
    assert sections_of(message_of(both)) == [(1, "1.2")] and sections_of(message_of(PDF)) == [(1, "1.1")]
    assert sections_of(message_of(b"(" + both + PDF + b' "mixed")')) == [(1, "1.1.2"), (2, "1.2")]
    assert sections_of(message_of(message_of(PDF))) == [], "one level only"


def test_an_attached_message_with_an_odd_body_gives_no_files_and_the_outer_ones_stay():
    for bad in (b'("text")', b"NIL", b"()", b'(("text") "mixed")', b'("application" "pdf" NIL NIL NIL "7bit" x)'):
        assert sections_of(b"(" + PDF + message_of(bad) + message_of(PDF) + b' "mixed")') == [(1, "1"), (2, "3.1")], bad
    short = b'("message" "rfc822" NIL NIL NIL "7bit" 50 (NIL NIL) )'
    assert sections_of(b"(" + PDF + short + b' "mixed")') == [(1, "1")]


def test_many_attached_messages_are_walked_in_time_and_share_the_limits():
    started = time.monotonic()
    root = tree(b"(" + message_of(b"(" + TEXT * 3 + b' "mixed")') * 600 + PDF + b' "mixed")')
    assert provider.structure_files(root) == []
    assert provider.structure_files(tree(b"(" + message_of(PDF) * 1500 + b' "mixed")')) == [], "the outer parts are spent first"
    found = provider.structure_files(tree(b"(" + message_of(PDF) * 150 + b' "mixed")'))
    assert [f["part"] for f, _ in found] == list(range(1, 11)) and time.monotonic() - started < 2
    deep = message_of(b"(" + TEXT * 100 + PDF + b' "mixed")')
    assert sections_of(b"(" + TEXT * 90 + deep + b' "mixed")') == [(1, "91.101")]
    assert sections_of(b"(" + TEXT * 100 + deep + b' "mixed")') == []


def test_missing_extension_data_means_no_disposition_and_a_missing_encoding_is_7bit():
    short = tree(b'("application" "pdf" NIL NIL NIL NIL 100)')
    assert short["disposition"] is None and short["encoding"] == "7bit" and short["params"] == {} and short["cid"] is None
    assert tree(b'("text" "plain" NIL NIL NIL "BASE64" 100 2)')["encoding"] == "base64"
    multi = tree(b'(' + TEXT + b' "MIXED")')
    assert multi["type"] == "multipart" and multi["subtype"] == "mixed" and multi["disposition"] is None
    first = tree(b'("application" "pdf" ("NAME" "one" "name" "two") NIL NIL "7bit" 1)')
    assert first["params"] == {"name": b"one"}, "keys are lower case and the first wins"


def test_a_literal_inside_the_structure_is_a_string():
    wire = b'("application" "pdf" NIL NIL NIL "base64" 10 NIL ("attachment" ("filename" {8}\r\na".pdf b)) NIL NIL)'
    [(found, _)] = provider.structure_files(tree(wire))
    assert found["name"] == 'a".pdf b'


@pytest.mark.parametrize("wire", [
    b'"text"', b"NIL", b"()", b'("text")', b'("text" "plain" NIL NIL NIL "7bit")', b'("text" "plain" NIL NIL NIL "7bit" x 1)',
    b'("text" "plain" NIL NIL NIL "7bit" "5" 1)', b'("text" "plain" NIL NIL NIL "7bit" 1234567890123 1)',
    b'("text" "plain" ("a") NIL NIL "7bit" 5 1)', b'("text" "plain" "a" NIL NIL "7bit" 5 1)', b'("text" "plain" ("a" NIL) NIL NIL "7bit" 5 1)',
    b'("te xt" "plain" NIL NIL NIL "7bit" 5 1)', b'("text" "pl ain" NIL NIL NIL "7bit" 5 1)', b'(NIL "plain" NIL NIL NIL "7bit" 5 1)',
    b'("text" "plain" NIL NIL NIL ("x") 5 1)', b'("text" "plain" NIL (x) NIL "7bit" 5 1)',
    b'("application" "pdf" NIL NIL NIL "7bit" 5 NIL "attachment")', b'("application" "pdf" NIL NIL NIL "7bit" 5 NIL ("attachment"))',
    b'("application" "pdf" NIL NIL NIL "7bit" 5 NIL ("attachment" ("a")))', b"(" + TEXT + b")", b"(" + TEXT + b" NIL)",
    b'(' + TEXT + b' "mixed" "boundary")', b'(("text") "mixed")',
    b'("' + b"t" * 128 + b'" "plain" NIL NIL NIL "7bit" 5 1)',
    b'("multipart" "related" NIL NIL NIL NIL 0)', b'(("MULTIPART" "mixed" NIL NIL NIL NIL 0) "mixed")',
])
def test_a_structure_of_any_other_form_is_odd(wire):
    with pytest.raises(provider.Odd):
        tree(wire)


def test_a_type_over_127_characters_in_all_is_reported_as_null_and_is_not_odd():
    for subtype, reported in (("a" * 115, True), ("a" * 116, False), ("a" * 4000, False)):
        wire = b'("application" "' + subtype.encode() + b'" NIL NIL NIL "base64" 10 NIL ("attachment" NIL))'
        [(found, _)] = provider.structure_files(tree(wire))
        assert (found["type"] == "application/" + subtype) if reported else found["type"] is None


def test_the_size_is_exact_for_an_identity_encoding_and_null_for_base64_under_the_cap():
    cap = provider.CAPABILITIES["max_attachment_bytes"]
    over = ((cap + 1) * 62) // 45 + 1
    for encoding, octets, size in (("7bit", 100, 100), ("8BIT", 100, 100), ("binary", cap + 5, cap + 5), ("quoted-printable", 100, None),
                                   ("base64", 100, None), ("base64", over, over * 45 // 62), ("x-uue", 100, None)):
        wire = f'("application" "pdf" NIL NIL NIL "{encoding}" {octets} NIL ("attachment" NIL))'.encode()
        [(found, _)] = provider.structure_files(tree(wire))
        assert found["size"] == size, encoding
    assert over * 45 // 62 > cap


def test_the_text_is_chosen_as_get_body_chooses_it_with_related_start_and_attachments_skipped():
    html = b'("text" "html" NIL NIL NIL "7bit" 5 1)'
    attached_text = b'("text" "plain" NIL NIL NIL "7bit" 5 1 NIL ("attachment" NIL))'
    start = b'("text" "html" NIL "<start@x>" NIL "7bit" 5 1)'
    other = b'("text" "plain" NIL "<other@x>" NIL "7bit" 5 1)'
    related = b'(' + other + start + b' "related" ("start" "<start@x>"))'
    assert provider.body_part(tree(related), "plain") is None and provider.body_part(tree(related), "html")["section"] == "2"
    first = b'(' + other + start + b' "related")'
    assert provider.body_part(tree(first), "plain")["section"] == "1" and provider.body_part(tree(first), "html") is None
    mixed = b'(' + attached_text + b"(" + html + TEXT + b' "alternative") "mixed")'
    assert provider.body_part(tree(mixed), "plain")["section"] == "2.2" and provider.body_part(tree(mixed), "html")["section"] == "2.1"
    rfc = b'("message" "rfc822" NIL NIL NIL NIL 5 (NIL NIL NIL NIL NIL NIL NIL NIL NIL NIL) ' + TEXT + b" 1)"
    assert provider.body_part(tree(rfc), "plain") is None


# --- against the standard library ------------------------------------------------------------------------------------------------------


NAMES = ["plan.pdf", "Q3 plan.pdf", "na\u00efve r\u00e9sum\u00e9.docx", 'say "x".pdf', "a;b=c.pdf", "..\\up/dir.pdf", "", "   ", "x" * 200]


def disposition_line(rng, word):
    name = rng.choice(NAMES + [None, None])
    if name is None:
        return f"Content-Disposition: {word}"
    form = rng.choice(["plain", "2231", "split", "word"])
    if form == "plain" and name.isascii():
        quoted = name.replace("\\", "\\\\").replace('"', '\\"')
        return f'Content-Disposition: {word}; filename="{quoted}"'
    pct = "".join(f"%{b:02X}" for b in name.encode("utf-8"))
    if form == "split" and len(name) > 2:
        cut = (len(name) // 2)
        head = "".join(f"%{b:02X}" for b in name[:cut].encode("utf-8"))
        tail = "".join(f"%{b:02X}" for b in name[cut:].encode("utf-8"))
        return f"Content-Disposition: {word}; filename*0*=utf-8''{head}; filename*1*={tail}"
    if form == "word" and name.strip():
        return f'Content-Disposition: {word}; filename="=?utf-8?b?{base64.b64encode(name.encode()).decode()}?="'
    return f"Content-Disposition: {word}; filename*=utf-8''{pct}"


def random_part(rng, depth, counter):
    counter[0] += 1
    kinds = ["text/plain", "text/html", "text/plain", "text/html", "application/pdf", "image/png", "application/octet-stream"]
    if depth < 3:
        kinds += ["multipart/mixed", "multipart/alternative", "multipart/related", "multipart/mixed", "message/rfc822"]
    kind = rng.choice(kinds)
    head = []
    if rng.random() < 0.4:
        head.append(disposition_line(rng, rng.choice(["attachment", "inline", "attachment"])))
    cid = f"<c{counter[0]}@x.example>" if rng.random() < 0.3 else None
    if cid:
        head.append(f"Content-ID: {cid}")
    if kind.startswith("multipart/"):
        boundary = f"b{counter[0]}"
        children = [random_part(rng, depth + 1, counter) for _ in range(rng.randint(1, 4))]
        params = f'; boundary="{boundary}"'
        if kind == "multipart/related" and rng.random() < 0.6:
            # never a multipart child: a BODYSTRUCTURE gives a multipart no Content-ID, so no reader of one can follow a `start` that names it
            ids = [cid_ for child, cid_ in children if cid_ and not child[0].startswith("Content-Type: multipart/")] + ["<nowhere@x.example>"]
            params += f'; start="{rng.choice(ids)}"'
        lines = [f"Content-Type: {kind}{params}", *head, ""]
        for child, _ in children:
            lines += [f"--{boundary}", *child]
        return lines + [f"--{boundary}--"], cid
    if kind == "message/rfc822":
        inner, _ = random_part(rng, depth + 1, counter)
        return ["Content-Type: message/rfc822", *head, "", "Subject: older", *inner], cid
    named = rng.random() < 0.25
    name = rng.choice(["n.bin", "other name.txt"]) if named else None
    return [f"Content-Type: {kind}" + (f'; name="{name}"' if named else ""), "Content-Transfer-Encoding: base64", *head, "",
            base64.b64encode(f"part {counter[0]}".encode()).decode()], cid


def library_sections(msg):
    found = {}

    def visit(part, section, within=""):
        multipart = part.get_content_maintype() == "multipart"
        found[id(part)] = section if multipart else f"{within}.1" if within else section or "1"
        if multipart:
            for n, child in enumerate(part.iter_parts(), 1):
                visit(child, f"{section}.{n}" if section else str(n))
        elif part.get_content_type() == "message/rfc822":
            inner, here = part.get_payload()[0], found[id(part)]
            visit(inner, here, "" if inner.get_content_maintype() == "multipart" else here)
    visit(msg, "")
    return found


def test_300_random_trees_give_the_same_text_parts_files_numbers_and_names_as_the_standard_library():
    rng = random.Random(1025)
    seen_files = seen_text = seen_inner = 0
    for case in range(300):
        lines, _ = random_part(rng, 0, [0])
        raw = ("MIME-Version: 1.0\r\n" + "\r\n".join(lines) + "\r\n").encode("utf-8")
        structure, _ = email_kit.parts_of(raw)
        root = tree(structure)
        msg = message_from_bytes(raw, policy=policy.default)
        sections = library_sections(msg)
        for subtype in ("plain", "html"):
            theirs = msg.get_body(preferencelist=(subtype,))
            ours = provider.body_part(root, subtype)
            assert (ours and ours["section"]) == (theirs and sections[id(theirs)]), (case, subtype, raw)
            seen_text += ours is not None
        theirs = [(f["part"], f["name"], f["type"], sections[id(p)]) for f, p in provider.message_file_parts(msg)]
        ours = [(f["part"], f["name"], f["type"], p["section"]) for f, p in provider.structure_files(root)]
        assert ours == theirs, (case, raw)
        seen_files += len(ours)
        inside = {sections[id(p)] for a in msg.walk() if a.get_content_type() == "message/rfc822" for p in a.get_payload()[0].walk()}
        seen_inner += sum(1 for f in ours if f[3] in inside)
        assert provider.attached(root) == any(p.get_content_type() == "message/rfc822" for p in msg.walk()), case
    assert seen_files > 100 and seen_text > 100 and seen_inner > 20, "the trees hold what the test is about"


def test_seeded_mutations_of_real_answers_only_ever_give_odd_or_a_result():
    rng = random.Random(4)
    bases = []
    for _ in range(40):
        lines, _cid = random_part(rng, 0, [0])
        bases.append(b"1 (UID 5 BODYSTRUCTURE " + email_kit.parts_of(("\r\n".join(lines) + "\r\n").encode())[0] + b")")
    alphabet = [b"(", b")", b'"', b"\\", b" ", b"{", b"}", b"NIL", b"0", b"9999999999999", b"\x00", b"\xff", b"\r\n", b"{3}\r\nabc", b"=?", b"*"]
    for n in range(4000):
        wire = bytearray(rng.choice(bases))
        for _ in range(rng.randint(1, 6)):
            at = rng.randrange(len(wire) + 1)
            what = rng.random()
            if what < 0.4:
                wire[at:at] = rng.choice(alphabet)
            elif what < 0.7:
                del wire[at:at + rng.randint(1, 20)]
            else:
                wire[at:at] = wire[at:at + rng.randint(1, 60)]
        started = time.monotonic()
        try:
            value = provider.answer(as_imaplib(bytes(wire)), 5, "BODYSTRUCTURE")
            if value is not None:
                root = provider.structure(value)
                provider.structure_files(root), provider.body_part(root, "plain"), provider.body_part(root, "html"), provider.attached(root)
        except provider.Odd:
            pass
        assert time.monotonic() - started < 1, (n, bytes(wire)[:200])
