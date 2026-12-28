"""The person's own list of contacts (issue 913, part 2; runtime/contacts.py, limits L60 and L63): the file's checks, who a name can mean, and what the terminal prints.
Pure: every name and address is invented (`.example`).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_contacts.py
"""
from __future__ import annotations

import json
import os

import pytest

import standin_tree as st

contacts = st.load("contacts")
turn_gate = st.load("turn_gate")
natural_writes_mail = st.load("natural_writes_mail")

ANA = ("Ana", "ana@clinic.example")
PAULA = ("Ana Paula", "ana.paula@clinic.example")
BRUNO = ("Bruno", "bruno@clinic.example")


def write(folder, text, mode=0o600):
    path = folder / "contacts.json"
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    path.chmod(mode)
    return path


def listed(pairs):
    return json.dumps({"contacts": dict(pairs)}, ensure_ascii=False)


# --- the file -------------------------------------------------------------------------------------------------------------------------------------


def test_no_file_means_no_contacts(tmp_path):
    assert contacts.load(str(tmp_path)) == ([], None)


def test_the_pairs_come_in_file_order_with_the_address_in_its_normal_form(tmp_path):
    write(tmp_path, listed([("Bruno", "bruno@CLINIC.example"), PAULA]))
    assert contacts.load(str(tmp_path)) == ([BRUNO, PAULA], None)


def test_two_hundred_contacts_are_read(tmp_path):
    write(tmp_path, listed([(f"person {n}", f"p{n}@clinic.example") for n in range(200)]))
    pairs, fault = contacts.load(str(tmp_path))
    assert fault is None and len(pairs) == 200


@pytest.mark.parametrize("text,fault", [
    ("not json", "json"),
    ("[" * 20000, "json"),
    (b"\xff\xfe", "json"),
    ("[]", "shape"),
    ('{"contacts": []}', "shape"),
    ('{"contacts": {}, "more": 1}', "shape"),
    ('{"contacts": {"Ana": ["ana@clinic.example"]}}', "shape"),
    ('{"contacts": {"Ana": "a@clinic.example", "Ana": "b@clinic.example"}}', "repeated-key"),
    ('{"contacts": {}, "contacts": {}}', "repeated-key"),
    (listed([(f"person {n}", f"p{n}@clinic.example") for n in range(201)]), "too-many"),
    (listed([("Joana", "a@clinic.example"), ("joana", "b@clinic.example")]), "same-name"),
    (listed([("Antônio", "a@clinic.example"), ("Antonio", "b@clinic.example")]), "same-name"),      # validate: allow english-only -- a Portuguese name is the input under test
    (listed([("Ana", "not an address")]), "address"),
    (listed([("Ana", "Ana <ana@clinic.example>")]), "address"),
    (listed([("", "a@clinic.example")]), "name"),
    (listed([("   ", "a@clinic.example")]), "name"),
    (listed([("a" * 41, "a@clinic.example")]), "name"),
    (listed([("1234", "a@clinic.example")]), "name"),
    (listed([("ana@home", "a@clinic.example")]), "name"),
    (listed([("Ana\nPaula", "a@clinic.example")]), "name"),
    (listed([("Ana\u2028Paula", "a@clinic.example")]), "name"),
    (listed([("Ana\x07", "a@clinic.example")]), "name"),
    (listed([("An\u200ba", "a@clinic.example")]), "name"),
    ('{"contacts": {"Ana\\ud800": "a@clinic.example"}}', "name"),
    (listed([ANA]) + " " * 66000, "too-big"),
])
def test_one_fault_turns_the_whole_list_off(tmp_path, text, fault):
    write(tmp_path, text)
    assert contacts.load(str(tmp_path)) == ([], fault)


@pytest.mark.parametrize("mode", [0o620, 0o602])
def test_a_file_others_can_write_is_not_used(tmp_path, mode):
    write(tmp_path, listed([ANA]), mode)
    assert contacts.load(str(tmp_path)) == ([], "writable")


def test_a_link_and_a_folder_are_not_used(tmp_path):
    real = tmp_path / "real.json"
    real.write_text(listed([ANA]), encoding="utf-8")
    (tmp_path / "contacts.json").symlink_to(real)
    assert contacts.load(str(tmp_path)) == ([], "link")
    (tmp_path / "contacts.json").unlink()
    (tmp_path / "contacts.json").mkdir()
    assert contacts.load(str(tmp_path)) == ([], "not-a-file")


def test_a_pipe_is_not_waited_on(tmp_path):
    os.mkfifo(tmp_path / "contacts.json")
    assert contacts.load(str(tmp_path)) == ([], "not-a-file")


def test_a_file_of_another_user_is_not_used(tmp_path, monkeypatch):
    write(tmp_path, listed([ANA]))
    mine = os.getuid()
    monkeypatch.setattr(contacts.os, "getuid", lambda: mine + 1)
    assert contacts.load(str(tmp_path)) == ([], "owner")


def test_the_file_is_read_at_each_use(tmp_path):
    write(tmp_path, listed([ANA]))
    assert contacts.load(str(tmp_path)) == ([ANA], None)
    write(tmp_path, listed([BRUNO]))
    assert contacts.load(str(tmp_path)) == ([BRUNO], None)


# --- who a name can mean --------------------------------------------------------------------------------------------------------------------------


def found(pairs, to, rest):
    return contacts.candidates(pairs, to, rest)


def test_every_contact_with_the_word_is_listed_and_one_alone_is_too():
    assert found([ANA, PAULA, BRUNO], "Ana", "mail to Ana Paula saying hello") == [ANA, PAULA]
    assert found([ANA, BRUNO], "Ana", "mail to Ana Paula saying hello") == [ANA]


@pytest.mark.parametrize("name", ["Mariane", "Marina", "Maiana", "Mariaan"])
def test_one_letter_away_fits_when_both_words_have_four_letters(name):
    pairs = [("Mariana", "m1@clinic.example")]
    assert found(pairs, name, f"mail to {name} saying hello") == pairs
    both = [("Mariana", "m1@clinic.example"), ("Mariane", "m2@clinic.example")]
    assert found(both, "Mariana", "mail to Mariana saying hello") == both


def test_a_short_word_must_be_equal():
    assert found([ANA], "Ane", "mail to Ane") == []
    assert found([("Joana", "j@clinic.example")], "Joan", "mail to Joan") == [("Joana", "j@clinic.example")]
    assert found([("Joan", "j@clinic.example")], "Joa", "mail to Joa") == []


def test_accents_and_capitals_do_not_count():
    pairs = [("Antônio", "a@clinic.example")]      # validate: allow english-only -- a Portuguese name is the input under test
    assert found(pairs, "antonio", "mail to ANTONIO") == pairs


def test_a_name_the_person_did_not_write_finds_nobody():
    assert found([ANA, BRUNO], "Bruno", "mail to Ana") == []
    assert found([ANA], "Ana", "mail to Mariana") == []


def test_when_somebody_fits_the_whole_names_of_the_line_are_listed_too():
    assert found([ANA, BRUNO, PAULA], "Ana", "mail to Ana and Bruno") == [ANA, BRUNO, PAULA]
    assert found([BRUNO], "Zeca", "mail to Zeca and Bruno") == []


def test_with_no_recipient_the_whole_names_of_the_line_are_listed():
    assert found([PAULA, BRUNO], None, "mail for ana paula, saying hello") == [PAULA]
    assert found([ANA, PAULA, BRUNO], None, "mail for ana paula, saying hello") == [ANA, PAULA], "the whole name Ana stands there too"
    assert found([PAULA], None, "mail for Ana saying hello") == []


def test_two_names_of_one_address_are_one_row_and_more_than_five_rows_are_none():
    assert found([ANA, ("Ana Lima", "ANA@clinic.example")], "Ana", "mail to Ana") == [ANA]
    five = [(f"Ana {w}", f"a{n}@clinic.example") for n, w in enumerate("bcdef")]
    assert found(five, "Ana", "mail to Ana") == five
    assert found(five + [ANA], "Ana", "mail to Ana") == []


# --- the origin ------------------------------------------------------------------------------------------------------------------------------------


def test_the_origin_contact_is_allowed_for_the_recipient_alone():
    args = {"account": "google", "to": "ana@clinic.example", "subject": "s", "text": "t"}
    origins = {"account": "config", "to": "contact", "subject": "line-span", "text": "line-span"}
    assert turn_gate.provenance("mail-send", args, origins) == []
    assert [k for k, allowed in turn_gate.ALLOWED.items() if "contact" in allowed] == ["to"]
    for key in ("cc", "bcc"):
        assert "contact" not in turn_gate.ALLOWED[key]
    reply = {"account": "google", "message": "mail#1", "to": "ana@clinic.example", "text": "t"}
    assert turn_gate.provenance("mail-reply", reply, {**origins, "message": "picked"}) == ["to: not an argument of mail-reply"]


def test_the_answer_of_a_contact_question():
    options = [{"value": [p[0], p[1]], "label": f"{p[0]} ({p[1]})"} for p in (ANA, PAULA)]

    def answer(line, shown=options):
        return natural_writes_mail.answer("to", line, {}, natural_writes_mail.nt.languages(), options=shown)

    picked = {"slots": {"to": [PAULA[1]], "_contact": list(PAULA)}, "origin": "contact"}
    assert answer("2") == answer("ana paula") == picked
    assert answer("other@clinic.example") == {"slots": {"to": ["other@clinic.example"], "to_names": None}}
    for line in ("yes", "sim", "0", "3", "Paula", "the second one please"):
        assert answer(line) is None, line
    assert answer("1", []) is None


# --- the terminal ----------------------------------------------------------------------------------------------------------------------------------


def run_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(contacts.project_config, "load", lambda project: {"data_dir": str(tmp_path)})
    code = contacts.main(["--project", str(tmp_path / "project")])
    seen = capsys.readouterr()
    return code, seen.out, seen.err


def test_the_terminal_prints_the_path_and_the_list(tmp_path, monkeypatch, capsys):
    path = write(tmp_path, listed([ANA, PAULA]))
    code, out, err = run_cli(tmp_path, monkeypatch, capsys)
    assert code == 0 and out.splitlines() == [str(path), "Ana <ana@clinic.example>", "Ana Paula <ana.paula@clinic.example>"] and err == ""


def test_the_terminal_warns_when_others_can_read_the_file(tmp_path, monkeypatch, capsys):
    write(tmp_path, listed([ANA]), 0o644)
    code, out, err = run_cli(tmp_path, monkeypatch, capsys)
    assert code == 0 and "chmod 600" in err and "clinic.example" not in err


def test_the_terminal_prints_the_fault_word_and_nothing_of_the_file(tmp_path, monkeypatch, capsys):
    write(tmp_path, listed([ANA, ("ana", "x@clinic.example")]))
    code, out, err = run_cli(tmp_path, monkeypatch, capsys)
    assert code == 1 and out.splitlines()[1:] == ["fault: same-name"] and "clinic.example" not in out + err


def test_a_recipient_of_several_words_is_the_contact_whose_whole_name_it_is():
    assert found([ANA, PAULA, BRUNO], "Ana Paula", "draft to Ana Paula saying hello") == [ANA, PAULA]
    assert found([PAULA, BRUNO], "Ana Paula", "draft to Ana Paula saying hello") == [PAULA]
    assert found([ANA, BRUNO], "Ana and Bruno", "draft to Ana and Bruno saying hello") == []
