"""The phrase part of the runtime-reads delivery (T-rr-24, REQ-26, AC-28, EDGE-13): runtime/phrases_parts/rr.en.json and rr.pt-BR.json hold the shown
words of the setup states (rr.setup.<state>), of the empty places (rr.place.<place>) and the labels of the ready commands (rr.label.<command>), every key in
both languages. The check reads the two files from disk, before runtime/phrases.py is imported, so it names the key and the language that lacks it even
where phrases.load_parts would refuse the pair at import ("the two files have different keys") and every test that imports the table would stop. A text that
is empty or only spaces lacks its language too, which load_parts does not refuse. Offline; every planted pair is a copy of the real one with one text changed.

Run: uv run --with pytest==9.1.1 pytest -q runtime/tests/test_phrases_rr.py
"""
from __future__ import annotations

import json
import shutil

import pytest

import standin_tree as st

PARTS = st.RUNTIME / "phrases_parts"
LANGUAGES = ("en", "pt-BR")

# The closed code words of runtime-reads decision 25, in its order (onboarding REQ-27 for the states, REQ-15 for the places), and the ready commands whose
# label this pair holds (the design's `accept`, `end`, `service_start`, `start`, `mend`, `refresh`).
STATES = ("done", "to-do", "not-available-yet", "could-not-be-read")
PLACES = ("no-project", "no-agent", "area-room", "reception", "archive", "agent-list", "feed", "agent-chat", "team-channel", "costs",
          "imported-skills", "reminders", "devices", "audit")
LABELS = ("accept", "end", "service-start", "start", "mend", "refresh")
REQUIRED = (tuple("rr.setup." + word for word in STATES) + tuple("rr.place." + word for word in PLACES)
            + tuple("rr.label." + word for word in LABELS))


def read_pair(folder) -> dict:
    """{"en": table, "pt-BR": table} of the rr pair in `folder`, read with json.load (never through runtime/phrases.py)."""
    tables = {}
    for tag in LANGUAGES:
        with open(folder / f"rr.{tag}.json", encoding="utf-8") as handle:
            tables[tag] = json.load(handle)["table"]
    return tables


def lacking(tables: dict) -> list:
    """(key, language) for each key of the pair that one language lacks: no entry, or a text that is not a string or is empty or only spaces. Sorted."""
    keys = set(tables["en"]) | set(tables["pt-BR"])
    return sorted((key, tag) for key in keys for tag in LANGUAGES
                  if not isinstance(tables[tag].get(key), str) or not tables[tag][key].strip())


def assert_both_languages(tables: dict) -> None:
    found = lacking(tables)
    assert found == [], "keys of the rr pair without a language: " + ", ".join(f"{key} lacks {tag}" for key, tag in found)


def planted(tmp_path, change) -> dict:
    """A copy of the real rr pair in tmp_path, `change(tables)` applied to its two tables, written back; returns the changed tables."""
    for tag in LANGUAGES:
        shutil.copy(PARTS / f"rr.{tag}.json", tmp_path / f"rr.{tag}.json")
    tables = read_pair(tmp_path)
    change(tables)
    for tag in LANGUAGES:
        path = tmp_path / f"rr.{tag}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["table"] = tables[tag]
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return tables


def test_every_key_of_the_rr_pair_has_both_languages():
    assert_both_languages(read_pair(PARTS))


def test_the_pair_holds_every_required_key_and_only_rr_keys():
    tables = read_pair(PARTS)
    for tag in LANGUAGES:
        assert set(REQUIRED) <= set(tables[tag]), (tag, sorted(set(REQUIRED) - set(tables[tag])))
        assert all(key.startswith("rr.") for key in tables[tag]), (tag, sorted(k for k in tables[tag] if not k.startswith("rr.")))
        assert json.loads((PARTS / f"rr.{tag}.json").read_text(encoding="utf-8"))["package"] == "rr"
    assert len(REQUIRED) == len(set(REQUIRED)) == 24


def test_each_required_key_is_said_in_the_projects_language_and_english_is_the_fallback():
    phrases = st.load("phrases")
    tables = read_pair(PARTS)
    for key in REQUIRED:
        assert phrases.TABLE["en"][key] == tables["en"][key] and phrases.TABLE["pt-BR"][key] == tables["pt-BR"][key], key
        assert phrases.text(key, {"language": "pt-BR"}) == tables["pt-BR"][key], key
        assert phrases.text(key, {"language": "en"}) == phrases.text(key, None) == tables["en"][key], key
        assert phrases.text(key, {"language": "fr"}) == tables["en"][key], key      # EDGE-13: a tag with no table is given the English text
        assert tables["pt-BR"][key] != tables["en"][key] and key not in phrases.SAME_AS_ENGLISH, key


def test_the_real_pair_loads_through_load_parts_with_no_key_of_another_part():
    phrases = st.load("phrases")
    tables = read_pair(PARTS)
    en, pt, _same = phrases.load_parts(str(PARTS))
    assert {k: v for k, v in en.items() if k.startswith("rr.")} == tables["en"]
    assert {k: v for k, v in pt.items() if k.startswith("rr.")} == tables["pt-BR"]


def test_a_planted_pair_that_drops_a_pt_br_text_fails_naming_the_key(tmp_path):
    # AC-28: a setup word's key removed from the Portuguese file
    tables = planted(tmp_path, lambda t: t["pt-BR"].pop("rr.setup.to-do"))
    assert lacking(tables) == [("rr.setup.to-do", "pt-BR")]
    with pytest.raises(AssertionError, match=r"rr\.setup\.to-do lacks pt-BR"):
        assert_both_languages(read_pair(tmp_path))
    phrases = st.load("phrases")
    with pytest.raises(ValueError, match=r"rr\.en\.json and rr\.pt-BR\.json: the two files have different keys: \['rr\.setup\.to-do'\]"):
        phrases.load_parts(str(tmp_path))      # the same pair in the real folder would stop runtime/phrases.py at import


def test_a_planted_blank_pt_br_text_is_named_although_load_parts_accepts_it(tmp_path):
    def blank(t):
        t["pt-BR"]["rr.place.feed"] = "   "
    planted(tmp_path, blank)
    with pytest.raises(AssertionError, match=r"rr\.place\.feed lacks pt-BR"):
        assert_both_languages(read_pair(tmp_path))
    phrases = st.load("phrases")
    en, pt, _same = phrases.load_parts(str(tmp_path))
    assert pt["rr.place.feed"] == "   " and en["rr.place.feed"], "load_parts checks the keys, not the texts: this test is the one that checks the texts"


def test_a_planted_pair_that_drops_an_english_text_fails_naming_the_key(tmp_path):
    planted(tmp_path, lambda t: t["en"].pop("rr.label.mend"))
    assert lacking(read_pair(tmp_path)) == [("rr.label.mend", "en")]
    with pytest.raises(AssertionError, match=r"rr\.label\.mend lacks en"):
        assert_both_languages(read_pair(tmp_path))
