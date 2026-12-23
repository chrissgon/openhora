"""Tests of the limit of a person's text (INBOUND-TEXT-CAP, #1070): runtime/person_text.py, the key `text_limit` of runtime/project_config.py and its widening
(runtime/policy_widening.py, `accept-config`), the bound of the week phrases, and the update of a provider that says only the length. Offline, no clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_person_text.py
"""
from __future__ import annotations

import datetime
import json
import sys
import unicodedata
from pathlib import Path

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
person_text = st.load("person_text")
policy_widening = st.load("policy_widening")
project_config = st.load("project_config")
provider = st.load("messaging_provider")
natural = st.load("natural")
nt = st.load("natural_time")

PT = {"language": "pt-BR"}
NOW = datetime.datetime(2026, 10, 21, 10, 0)          # a Wednesday


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("WB_LOCAL_EVIDENCE_DIR", str(tmp_path / "evidence"))
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    return str(built["project"])


def write(project, **keys):
    path = Path(project_config.path(project))
    raw = {k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if k != "text_limit"}
    path.write_text(json.dumps({**raw, **keys}), encoding="utf-8")
    return project


# --- too long, or not


def test_a_text_at_the_limit_passes_and_one_character_more_does_not():
    assert person_text.problem("x" * 8000, 8000) is None
    assert person_text.problem("x" * 8001, 8000) == {"why": "long", "n": 8001, "max": 8000}
    assert person_text.problem("x" * 8001, 8001) is None


def test_the_blanks_at_the_ends_and_the_two_characters_of_a_line_end_are_not_counted():
    assert person_text.problem("\n " + "x" * 8000 + " \n", 8000) is None
    assert person_text.problem("a\r\n" * 4000, 8000) is None
    assert person_text.problem("a\n" * 4000 + "ab", 8000)["n"] == 8002


@pytest.mark.parametrize("text", [None, 12, "", "   "])
def test_what_is_no_text_is_not_too_long(text):
    assert person_text.problem(text, 8000) is None


def test_the_folded_length_is_the_length_of_what_the_time_engine_reads():
    every = [chr(n) for n in range(sys.maxunicode + 1) if not 0xD800 <= n <= 0xDFFF and unicodedata.normalize("NFKD", chr(n)) != chr(n)]
    for char in every + ["\u00ad", "\u200b", "\u0301", "\u00b0", "\uac01", "\u0130", "n\u00b0 3", "well-known", "a\u0301\u0327" * 5]:
        assert person_text.folded_length(char) == len(nt.normalise(char)[0]), hex(ord(char[0]))
    assert len(every) > 10000


def test_a_plain_text_of_any_script_at_the_limit_passes_and_one_that_grows_when_folded_does_not():
    for plain in ("\uac01", "\u00e3", "\u3042", "\u0915", "\U0001f600", "\u1ec7"):          # Korean (three letters a syllable), Portuguese, Japanese, Hindi, an emoji, Vietnamese
        assert person_text.problem(plain * 8000, 8000) is None, plain
    assert person_text.problem("\ufdfa" * 1333, 8000) is None
    found = person_text.problem("\ufdfa" * 1334, 8000)
    assert found == {"why": "folded", "n": 8004, "max": 8000}
    assert person_text.problem("\ufdfa" * 8000, 8000)["n"] == 48000


def test_a_text_over_the_limit_is_never_folded(monkeypatch):
    monkeypatch.setattr(person_text, "folded_length", lambda _text: pytest.fail("folded"))
    assert person_text.problem("\ufdfa" * 1000000, 8000)["why"] == "long"


# --- the sentence


def test_the_sentence_names_the_size_the_limit_that_nothing_was_done_and_the_way_out():
    long = person_text.problem("x" * 12345, 8000)
    assert person_text.sentence(long, None, "files") == ("Your message is too long: it has 12,345 characters and the limit is 8,000. Nothing was done. "
                                                         "Send it in shorter parts, or as a file.")
    assert person_text.sentence(long, PT, "parts").endswith("tem 12.345 caracteres e o limite \u00e9 8.000. Nada foi feito. Envie em partes menores.")
    folded = person_text.problem("\ufdfa" * 8000, 8000)
    assert "it counts as 48,000 and the limit is 8,000. Nothing was done." in person_text.sentence(folded)
    assert "conta como 48.000 e o limite \u00e9 8.000. Nada foi feito." in person_text.sentence(folded, PT)
    assert "text_limit" in person_text.sentence(long) and "text_limit" not in person_text.sentence(long, None, "files")


# --- the setting


def test_the_setting_is_a_whole_number_between_the_floor_and_the_ceiling(world):
    assert project_config.load(write(world))["text_limit"] == 8000
    for good in (1000, 8000, 20000):
        assert project_config.load(write(world, text_limit=good))["text_limit"] == person_text.limit_of({"text_limit": good}) == good
    for bad in (999, 20001, 0, -1, 8000.0, "8000", True, None):
        with pytest.raises(project_config.ConfigError, match="runtime.json text_limit must be an integer from 1000 to 20000"):
            project_config.load(write(world, text_limit=bad))
    assert person_text.limit_of({}) == person_text.limit_of(None) == 8000


def items(project):
    return [f"{i['place']}:{i['group']}" for i in ops.config(project)["widening"]]


def accept(project):
    shown = ops.config(project)
    return ops.accept_config(project, shown["sha256"], widen=shown["widening_sha256"])


def test_a_higher_limit_is_accepted_only_with_the_hash_of_what_it_widens(world):
    accept(world)
    write(world, text_limit=12000)
    assert items(world) == ["settings:text_limit=12000"]
    with pytest.raises(ops.OpsError) as why:
        ops.accept_config(world, ops.config(world)["sha256"])
    assert "settings:text_limit=12000: a text a person sends may have up to 12000 characters" in str(why.value)
    assert ops.config(world)["accepted"] is False
    accept(world)
    assert ops.config(world)["accepted"] is True and items(world) == []


def test_a_limit_goes_down_with_no_ceremony_and_back_up_with_it(world):
    accept(world)
    write(world, text_limit=12000)
    accept(world)
    for lower in (9000, 1000):
        write(world, text_limit=lower)
        assert items(world) == []
        ops.accept_config(world, ops.config(world)["sha256"])
    write(world)          # the default is above the 1,000 that was accepted
    assert items(world) == ["settings:text_limit=8000"]


def test_the_record_holds_the_limit_and_one_from_before_the_key_is_the_default():
    snap = lambda **keys: policy_widening.snapshot({"channels": {}, "messaging": {}, **keys})          # noqa: E731
    assert "text_limit" not in policy_widening.dump(snap(text_limit=8000))
    assert policy_widening.parse(policy_widening.dump(snap(text_limit=15000)))["text_limit"] == 15000
    for wrong in ("20000", 20001, True, None, 12000.0):
        text = json.dumps({**json.loads(policy_widening.dump(snap())), "text_limit": wrong})
        assert "text_limit" not in policy_widening.parse(text), wrong
    for before in (policy_widening.baseline(None, None), policy_widening.baseline(None, None, True)):
        assert "settings" in {i["place"] for i in policy_widening.widening(before, snap(text_limit=8001))}
        assert "settings" not in {i["place"] for i in policy_widening.widening(before, snap(text_limit=8000))}


# --- the week phrases a line may name


@pytest.mark.parametrize("line", ["next week monday 9am, next week tuesday 9am, next week wednesday 9am, next week thursday 9am, next week friday 9am call Ana",
                                  "segunda da semana que vem as 9h, terca da semana que vem as 9h, quarta da semana que vem as 9h, quinta da semana que vem as 9h, "
                                  "sexta da semana que vem as 9h ligar para Ana"])
def test_the_five_days_of_next_week_in_one_line_read_as_with_no_bound(line, monkeypatch):
    got = natural.understand(line, NOW)
    monkeypatch.setattr(natural, "MAX_WEEKS", 1000)
    assert got == natural.understand(line, NOW)
    assert got["ask"]["need"] != "weekday" and got["ask"]["readings"]


# --- a provider that says only the length


def test_an_update_may_say_the_length_of_a_text_that_did_not_come():
    base = {"sender": "a", "chat": "a", "private": True, "text": None, "action": None, "reply_to": None}
    assert "text_length" not in provider.valid_update(base)
    assert provider.valid_update({**base, "text_length": 25000})["text_length"] == 25000
    for bad in ({"text_length": 0}, {"text_length": person_text.CEILING}, {"text_length": "25000"}, {"text_length": True}, {"text_length": 25000, "text": "the first words"}, {"text_length": 25000, "action": "x"}):
        assert provider.valid_update({**base, **bad}) is None, bad


def test_the_sixth_week_phrase_asks_the_day():
    assert natural.MAX_WEEKS == 5
    assert natural.understand("next week monday " * 6 + "at 9am call", NOW, "command")["ask"]["need"] == "weekday"
