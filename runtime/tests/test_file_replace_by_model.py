"""The new text of a file said in any words on a messaging app (#1506): the conversation's model names `file-replace`, a second look asks whether the line gives the WHOLE new text to put there now
(runtime/act_look.py), and only then does code search the registered sources and open the card. A card that holds only a part of a text could empty a document, so most of these tests are of what
stays closed.

No list of words reads the line: the fixed wording ("troca o texto do arquivo <name> por: ...") takes this same path. The text on the card is the person's own, cut from the line as typed.
The world, the fictional drives and the stand-in model are those of runtime/tests/test_file_create_seed.py and test_files_write.py. The entry that pins the second look is made in the test, a copy of
the newest committed one with the hash of the prompt of this checkout. No model, no network, every name fictional.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_file_replace_by_model.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import phrase_kit as pk
import standin_tree as st
from test_file_create_seed import OWNER_KEY, PT, card, decision, forget, op, say, setup  # noqa: F401  (`forget` is a fixture)
from test_files_write import GOOGLE, MICROSOFT, register, seed_drive, world  # noqa: F401  (the files world)

# Every pinned hash of the test suite is in scripts/tests/pinned_hashes.json, with what it hashes and why it is pinned.
PINNED_HASHES = json.loads((Path(__file__).resolve().parents[2] / "scripts" / "tests" / "pinned_hashes.json").read_text(encoding="utf-8"))["pins"]

act_look = st.load("act_look")
interpreter_enable = st.load("interpreter_enable")
interpreter_route = st.load("interpreter_route")
ops = st.load("ops")
ops_natural_files = st.load("ops_natural_files")
ops_say = st.load("ops_say")
turn_gate = st.load("turn_gate")

ACCOUNTS = {"google": GOOGLE, "microsoft": MICROSOFT}
TYPED = "Segunda 9h\n\nTer\u00e7a 10h"
COPIED = "Segunda 9h Ter\u00e7a 10h"                    # what the model reads and copies: the line with its line breaks as spaces
FREE = "o arquivo {file} est\u00e1 errado, coloca isto no lugar:\n" + TYPED
FIXED = "troca o texto do arquivo {file} por:\n" + TYPED
SHOWN = "\u2502 Segunda 9h\n\u2502\n\u2502 Ter\u00e7a 10h"
FAILED = object()                                       # the second call fails


def answer(look):
    return json.dumps({"v": 1, "look": look})


def is_look(system):
    """Whether this call is the second look of `file-replace` (False where the prompt has no such part)."""
    return "replace-file" in act_look.ANSWERS and system == act_look.prompt_template("replace-file")


@pytest.fixture
def entry(tmp_path, monkeypatch):
    """A copy of the enabling file whose newest entry pins the prompt of the second look of this checkout."""
    with open(interpreter_enable.ENABLE_FILE, encoding="utf-8") as handle:
        doc = json.load(handle)

    def use(pin=act_look.prompt_sha256()):
        newest = {k: v for k, v in doc["entries"][-1].items() if k != "act_look_prompt_sha256"}
        if pin is not None:
            newest["act_look_prompt_sha256"] = pin
        path = tmp_path / "interpreter_enable.json"
        path.write_text(json.dumps({"v": 1, "entries": doc["entries"][:-1] + [newest]}), encoding="utf-8")
        monkeypatch.setattr(interpreter_enable, "ENABLE_FILE", str(path))
    use()
    return use


@pytest.fixture
def stand_in(world, monkeypatch, entry):  # noqa: F811
    """`stand_in(file, content, look)` answers the first reader with a `file-replace` decision and the second look with `look`; `.first` and `.looked` are the calls made."""
    seed_drive(world)

    def use(file="cv", content=COPIED, look="now", accounts=None):
        first = setup(world, monkeypatch, op({"file": file, "content": content}, "file-replace"), accounts=accounts or ACCOUNTS)
        looked = []
        reader = interpreter_route.complete

        def complete(route_id, system, user, **kw):
            if is_look(system):
                looked.append(json.loads(user))
                if look is FAILED:
                    return {"ok": False, "code": "E_HTTP"}
                text = look if look not in ("now", "part", "no", "unsure", "delete") else answer(look)
                return {"ok": True, "text": text, "finish": "stop", "usage": {}, "latency_ms": 5}
            return reader(route_id, system, user, **kw)
        monkeypatch.setattr(interpreter_route, "complete", complete)
        use.first, use.looked = first, looked
        return use
    return use


@pytest.fixture
def planned(monkeypatch):
    """The planning agent, stood in: the lines it is given."""
    lines = []

    def route(project, ctx, said, *a, **k):
        lines.append(said)
        return "PLANNED", None, None, False, None
    monkeypatch.setattr(ops_say, "_say_route", route)
    return lines


def no_card(world, out):  # noqa: F811
    return not out.get("resend") and not ops.pending(world["path"])["pending"]


# --- the card ---------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("line", [FREE, FIXED])
def test_the_whole_new_text_said_in_any_words_opens_one_card_of_the_source_with_the_text_as_typed(world, stand_in, line):  # noqa: F811
    model = stand_in()
    said = line.format(file="cv")
    out = say(world, said)
    assert out["resend"], out["reply"]
    assert len(ops.pending(world["path"])["pending"]) == 1
    text = card(world, out)
    assert SHOWN in text and "CV 2026.md" in text
    assert len(model.first) == 1 and model.looked == [{"line": said, "thing": {"file": "cv", "content": TYPED}}]
    assert all(r["method"] == "GET" or r["path"].endswith("/token") for r in world["gd"].requests), "nothing is written before the approval"


# --- the look says no card --------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("look", ["part", "no", "unsure", "yes", '{"v":1,"look":"delete"}', '{"v":1,"look":"now","more":1}', "", FAILED])
def test_the_fixed_wording_opens_no_card_unless_the_look_says_now(world, stand_in, planned, look):  # noqa: F811
    model = stand_in(look=look)
    out = say(world, FIXED.format(file="cv"))
    assert no_card(world, out), out["reply"]
    assert len(model.looked) == 1
    assert world["gd"].requests == [], "nothing is searched or read"


@pytest.mark.parametrize("look, key", [("no", "IX_ASK_AGAIN"), ("unsure", "IX_ASK_AGAIN"), ("yes", "IX_ASK_AGAIN"), (FAILED, "IX_DOWN")])
def test_the_person_gets_the_sentence_of_what_the_look_said(world, stand_in, planned, look, key):  # noqa: F811
    stand_in(look=look)
    out = say(world, FREE.format(file="cv"))
    assert pk.said(out["reply"], key, PT) and planned == [], out["reply"]


@pytest.mark.parametrize("pin", [None, "0" * 64])
def test_with_no_pin_for_the_prompt_there_is_no_second_call_and_no_card(world, stand_in, entry, pin):  # noqa: F811
    model = stand_in()
    entry(pin)
    out = say(world, FREE.format(file="cv"))
    assert no_card(world, out) and pk.said(out["reply"], "IX_ASK_AGAIN", PT)
    assert len(model.first) == 1 and model.looked == [] and world["gd"].requests == []


@pytest.mark.parametrize("state, key", [(turn_gate.LIMIT, "IX_LIMIT"), (turn_gate.DAY, "IX_DAY"), (turn_gate.OFF_PERSON, "CONV_OFF_PERSON")])
def test_a_second_call_that_is_refused_gets_the_sentence_of_the_state_and_no_card(world, stand_in, monkeypatch, state, key):  # noqa: F811
    model = stand_in()
    real, calls = turn_gate.admit, []

    def admit(ctx, sender, **kw):
        calls.append(sender)
        return turn_gate.Refusal(state) if len(calls) > 1 else real(ctx, sender, **kw)
    monkeypatch.setattr(turn_gate, "admit", admit)
    out = say(world, FREE.format(file="cv"))
    assert no_card(world, out) and pk.said(out["reply"], key, PT), out["reply"]
    assert model.looked == []


# --- a part: the planning agent ---------------------------------------------------------------------------------------------------------------


PART_LINE = "no card\u00e1pio, o pre\u00e7o do caf\u00e9 agora \u00e9 6"


def test_a_part_of_a_file_goes_to_the_planning_agent_once_and_the_models_are_not_asked_twice(world, stand_in, planned):  # noqa: F811
    model = stand_in(file="card\u00e1pio", content="o pre\u00e7o do caf\u00e9 agora \u00e9 6", look="part")
    assert not turn_gate.private_line(PART_LINE)
    decided = ops.say(world["path"], PART_LINE, channel="messaging", sender=OWNER_KEY, decide=True)
    assert decided["to_agent"] and planned == []
    out = ops.say(world["path"], PART_LINE, channel="messaging", sender=OWNER_KEY, route_pass=decided["to_agent"])
    assert out["reply"] == "PLANNED" and planned == [PART_LINE]
    assert len(model.first) == 1 and len(model.looked) == 1 and no_card(world, out)


def test_a_part_of_a_file_in_one_leg_goes_to_the_planning_agent(world, stand_in, planned):  # noqa: F811
    stand_in(file="card\u00e1pio", content="o pre\u00e7o do caf\u00e9 agora \u00e9 6", look="part")
    out = say(world, PART_LINE)
    assert out["reply"] == "PLANNED" and planned == [PART_LINE] and no_card(world, out)


def test_a_part_said_in_a_private_line_gets_the_ask_again_sentence_and_reaches_no_agent(world, stand_in, planned):  # noqa: F811
    model = stand_in(look="part")
    line = FIXED.format(file="cv")
    assert turn_gate.private_line(line)
    out = say(world, line)
    assert pk.said(out["reply"], "IX_ASK_AGAIN", PT) and planned == [] and len(model.looked) == 1 and no_card(world, out)


# --- the file ---------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("words", ["cv da outra loja", "cv do Norte"])
def test_a_source_that_holds_only_part_of_the_words_is_asked_and_its_number_opens_the_card(world, stand_in, words):  # noqa: F811
    stand_in(file=words)
    asked = say(world, FREE.format(file=words))
    assert no_card(world, asked) and pk.said(asked["reply"], "NW_ASK_FILE", PT) and "1. cv" in asked["reply"], asked["reply"]
    out = say(world, "1")
    assert out["resend"] and SHOWN in card(world, out)


def test_two_sources_are_asked_which(world, stand_in):  # noqa: F811
    register(world, "cv-old", "drive", "Old_File_0001", "1@2026-01-01T00:00:00Z")
    stand_in()
    asked = say(world, FREE.format(file="cv"))
    assert no_card(world, asked) and pk.said(asked["reply"], "NW_ASK_FILE", PT), asked["reply"]


def test_no_source_is_said(world, stand_in):  # noqa: F811
    stand_in(file="contrato")
    out = say(world, FREE.format(file="contrato"))
    assert no_card(world, out) and pk.said(out["reply"], "NAT_NO_SOURCE", PT), out["reply"]


# --- the text ---------------------------------------------------------------------------------------------------------------------------------


def test_a_content_that_stands_twice_in_the_line_with_other_line_breaks_opens_nothing_and_asks_no_second_time(world, stand_in):  # noqa: F811
    model = stand_in(content=COPIED)
    out = say(world, "o arquivo cv est\u00e1 errado: " + TYPED + "\ncoloca isto no lugar: " + COPIED)
    assert no_card(world, out) and pk.said(out["reply"], "IX_CANNOT_WRITE", PT), out["reply"]
    assert model.looked == [] and world["gd"].requests == []


def test_a_sender_without_the_right_to_write_files_costs_no_second_call(world, stand_in, monkeypatch):  # noqa: F811
    model = stand_in()
    operations = st.load("operations")
    real = operations.permitted
    monkeypatch.setattr(operations, "permitted", lambda name, *a, **k: False if name == "file-replace" else real(name, *a, **k))
    out = say(world, FREE.format(file="cv"))
    assert no_card(world, out) and model.looked == [] and world["gd"].requests == []


@pytest.mark.parametrize("line, content, expected", [
    ("cv: a\nb", "a b", "a\nb"),
    ("cv: a \t\u2028 b.", "a b.", "a \t\u2028 b."),
    ("cv: a b, a b", "a b", "a b"),
    ("cv: a b, a\nb", "a b", None),
    ("cv: a a\na", "a a", None),
    ("cv: ab", "a b", None),
    ("cv: A b", "a b", None),
    ("cv: a b", "   ", None),
    ("cv: a b", "", None),
    ("cv: (a.*) b", "(a.*) b", "(a.*) b"),
    ("cv: Segunda 19h", "9h", None),                      # cut inside a number
    ("cv: Segunda 9h30", "Segunda 9h", None),             # cut inside a word
    ("cv: caf\u00e9s", "caf\u00e9", None),
    ("cv: cafe\u0301", "cafe", None),                     # an accent written apart is part of its letter
    ("cv: total 10,50", "50", None),
    ("cv: total 10,50", "total 10", None),
    ("cv: as 10:30", "as 10", None),
    ("cv: 19h e 9h", "9h", "9h"),                         # the one place that cuts nothing
    ("cv: abre 9h.", "abre 9h", "abre 9h"),
])
def test_the_text_of_the_seed_is_cut_from_the_line_as_typed(line, content, expected):
    got = ops_natural_files.replace_seed(decision({"file": "cv", "content": content}, "file-replace"), line)
    if expected is None:
        assert got is None
    else:
        assert dict(got) == {"op": "file-replace", "slots": {"words": "cv", "content": expected}}
        assert got.origins == {"words": "line-span", "content": "line-span"}


@pytest.mark.parametrize("spans", [{"content": "a"}, {"file": "  ", "content": "a"}, {"file": "cv"}])
def test_a_decision_without_a_file_or_a_content_gives_no_seed(spans):
    assert ops_natural_files.replace_seed(decision(spans, "file-replace"), "a") is None


@pytest.mark.parametrize("line, file, content, found", [
    ("coloca isto no arquivo: o cv agora diz oi", "cv", "o cv agora diz oi", False),          # named only inside the new text
    ("troca o cv: novo cv de 2026", "cv", "novo cv de 2026", True),
    ("o arquivo lista a b compras", "lista compras", "a b", False),                           # the words do not join across the text
    ("o arquivo C\u00cd\u0056 fica: oi", "civ", "oi", True),                                     # as the check of the decision compares: case and accents apart
    ("o arquivo cvv fica: oi", "cv", "oi", False),
])
def test_the_words_of_the_file_stand_in_the_line_outside_the_text(line, file, content, found):
    assert (ops_natural_files.replace_seed(decision({"file": file, "content": content}, "file-replace"), line) is not None) is found


def test_a_file_named_only_inside_the_new_text_opens_nothing_and_asks_no_second_time(world, stand_in):  # noqa: F811
    model = stand_in(file="cv", content="o cv agora diz oi")
    out = say(world, "coloca isto no arquivo: o cv agora diz oi")
    assert no_card(world, out) and pk.said(out["reply"], "IX_CANNOT_WRITE", PT), out["reply"]
    assert model.looked == [] and world["gd"].requests == []


@pytest.mark.parametrize("words, name", [("loja 2", "Loja 1.md"), ("turma 7", "Turma 6.md"), ("cv.txt", "CV.md"), ("cv.txt", "CV 2026.md"), ("cv 2025", "CV 2026.md")])
def test_a_number_or_an_extension_that_the_file_does_not_have_is_asked(words, name):
    row = {"id": "arquivo-um", "type": "drive", "version": "1", "catalog": {"name": name}, "description": ""}
    assert not ops_natural_files._holds_every_word(row, words)


@pytest.mark.parametrize("words, name", [("loja 2", "Loja 2.md"), ("cv 2026", "CV 2026.md"), ("cv.md", "CV.md"), ("cv.md", "cv"), ("o cv", "CV 2026.md")])
def test_the_numbers_and_the_extension_the_file_has_are_taken(words, name):
    row = {"id": "arquivo-um", "type": "drive", "version": "1", "catalog": {"name": name}, "description": ""}
    assert ops_natural_files._holds_every_word(row, words)


@pytest.mark.parametrize("words", ["cv 7", "cv 2025"])
def test_the_turn_asks_which_file_for_a_number_that_no_source_has(world, stand_in, words):  # noqa: F811
    stand_in(file=words)
    out = say(world, FREE.format(file=words))
    assert no_card(world, out) and pk.said(out["reply"], "NW_ASK_FILE", PT), out["reply"]


@pytest.mark.parametrize("words, name, held", [("turma B", "Turma A.md", False), ("turma a", "Turma B.md", False), ("turma b.txt", "Turma A.txt", False), ("turma a", "Turma A.md", True),
                                               ("turma B", "Turma B.md", True), ("o cv", "CV.md", True), ("cv da loja e", "CV loja.md", False)])
def test_a_word_of_one_letter_must_stand_in_the_name_unless_it_is_a_stop_word_that_is_not_the_last(words, name, held):
    row = {"id": "arquivo-um", "type": "drive", "version": "1", "catalog": {"name": name}, "description": ""}
    assert ops_natural_files._holds_every_word(row, words) is held


@pytest.mark.parametrize("words", ["cv B", "cv a"])
def test_the_turn_asks_which_file_for_a_letter_that_no_source_has(world, stand_in, words):  # noqa: F811
    stand_in(file=words)
    out = say(world, FREE.format(file=words))
    assert no_card(world, out) and pk.said(out["reply"], "NW_ASK_FILE", PT), out["reply"]


def test_the_stop_word_before_the_name_is_still_taken(world, stand_in):  # noqa: F811
    stand_in(file="o cv")
    assert say(world, FREE.format(file="cv").replace("o arquivo cv", "o cv"))["resend"]


# --- what a `part` leaves behind -------------------------------------------------------------------------------------------------------------


def test_a_private_part_ends_a_waiting_plan_and_the_person_is_told(world, stand_in, monkeypatch, planned):  # noqa: F811
    model = stand_in(look="part")
    reader = interpreter_route.complete
    answer_first = [op({}, "pending")]

    def complete(route_id, system, user, **kw):
        if answer_first and not is_look(system):
            return {"ok": True, "text": answer_first.pop(), "finish": "stop", "usage": {}, "latency_ms": 5}
        return reader(route_id, system, user, **kw)
    monkeypatch.setattr(interpreter_route, "complete", complete)
    asked = say(world, "o que espera a minha resposta?")
    assert asked["plan_confirm"], asked["reply"]
    out = say(world, FIXED.format(file="cv"))
    assert pk.said(out["reply"].split("\n\n")[0], "IX_ASK_AGAIN", PT) and pk.said(out["reply"].split("\n\n")[-1], "PLAN_ENDED", PT), out["reply"]
    assert planned == [] and len(model.looked) == 1


def test_a_part_with_a_bound_question_of_the_router_leaves_the_line_as_a_new_request(world, stand_in):  # noqa: F811
    model = stand_in(file="card\u00e1pio", content="o pre\u00e7o do caf\u00e9 agora \u00e9 6", look="part")
    ctx = st.load("ops_core").context(world["path"])
    extras = {"frame_age": 5}
    assert st.load("ops_interpret").turn(world["path"], ctx, PART_LINE, OWNER_KEY, extras) is None
    assert extras["interpreted"] is False and extras["frame"] == "new" and len(model.looked) == 1


# --- the question -----------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("act, digest", [("delete-file", PINNED_HASHES["act_look_delete_file"]), ("finish-task", PINNED_HASHES["act_look_finish_task"])])
def test_the_bytes_sent_for_the_two_older_acts_are_the_same(act, digest):
    assert hashlib.sha256(act_look.prompt_template(act).encode("utf-8")).hexdigest() == digest


def test_only_the_new_act_reads_part():
    assert act_look.read("replace-file", answer("part")) == "part"
    assert act_look.read("delete-file", answer("part")) == "unsure" and act_look.read("finish-task", answer("part")) == "unsure"
    assert act_look.read("replace-file", answer("delete")) == "unsure"
