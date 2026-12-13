"""The `{lang3}` placeholder of a fetch file's `subtitles.by_language` (the three-letter codes of ISO 639-2/T) and the check that lets a placeholder stand only
where the provider replaces it. Planted `.example` hosts; nothing is fetched."""
from __future__ import annotations

import copy
import json

import pytest

import fetcher_kit as K
import ytdlp


def fetch_with(by_language, original="aster-orig"):
    data = copy.deepcopy(K.FETCH_FILE)
    data["subtitles"] = {"by_language": by_language, "original": original}
    return data


@pytest.mark.parametrize("tag, code", [("pt", "por"), ("en", "eng"), ("es", "spa"), ("fr", "fra"), ("de", "deu"), ("it", "ita")])
def test_the_table_maps_the_primary_subtag_to_its_three_letter_code(tag, code):
    assert ytdlp.LANG3[tag] == code
    assert ytdlp.subtitle_languages(fetch_with("{lang3}.*"), tag) == [code + ".*", "aster-orig"]


def test_a_three_letter_language_that_is_already_a_code_is_kept():
    assert ytdlp.subtitle_languages(fetch_with("{lang3}.*"), "por") == ["por.*", "aster-orig"]


def test_the_two_placeholders_are_replaced_each_by_its_own_value():
    assert ytdlp.subtitle_languages(fetch_with("{lang3}-{lang}"), "pt") == ["por-pt", "aster-orig"]
    assert ytdlp.subtitle_languages(fetch_with("{lang}.*"), "pt") == ["pt.*", "aster-orig"]


def test_a_language_outside_the_table_gives_no_per_language_pattern_but_keeps_the_original_one():
    assert ytdlp.subtitle_languages(fetch_with("{lang3}.*"), "xx") == ["aster-orig"]
    assert ytdlp.subtitle_languages(fetch_with("{lang3}.*", original=None), "xx") == []
    assert ytdlp.subtitle_languages(fetch_with("{lang3}.*"), "auto") == ["aster-orig"]


@pytest.mark.parametrize("by_language", ["{lang}.*", "{lang3}.*", "{lang3}-{lang}", "x{lang3}", None])
def test_the_fetch_file_check_accepts_each_placeholder_where_it_is_replaced(tmp_path, by_language):
    path = tmp_path / "asterlane.fetch.json"
    path.write_text(json.dumps(fetch_with(by_language)))
    assert ytdlp.load_fetch_file(str(path), "asterlane")["subtitles"]["by_language"] == by_language


@pytest.mark.parametrize("by_language, original", [("{lang3", "aster-orig"), ("{lang}{", "aster-orig"), ("{other}.*", "aster-orig"), ("}{lang}", "aster-orig"),
                                                   ("{lang}.*", "{lang}.*"), ("{lang3}", "{lang3}"), ("{Lang}.*", "aster-orig")])
def test_a_brace_anywhere_else_is_refused(tmp_path, by_language, original):
    path = tmp_path / "asterlane.fetch.json"
    path.write_text(json.dumps(fetch_with(by_language, original)))
    with pytest.raises(ytdlp.Refusal) as caught:
        ytdlp.load_fetch_file(str(path), "asterlane")
    assert caught.value.code == "platform_not_ready"


def test_a_committed_fetch_file_uses_the_three_letter_placeholder_and_loads():
    folder = K.FETCHER.parents[1] / "shared" / "references" / "platforms"
    found = []
    for path in sorted(folder.glob("*.fetch.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if "{lang3}" in (data["subtitles"]["by_language"] or ""):
            loaded = ytdlp.load_fetch_file(str(path), data["platform"])
            found.append(ytdlp.subtitle_languages(loaded, "pt"))
    assert found and all(patterns[0].startswith("por") for patterns in found)
