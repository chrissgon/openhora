"""clean_text: third-party text kept as data, with HTML entities decoded exactly once, before the printable filter and the white space collapse."""
from __future__ import annotations

import stock_kit  # noqa: F401  (puts the class on the path)

import _stock  # noqa: E402


def test_an_entity_is_decoded():
    assert _stock.clean_text("Key, Kida &amp; Eddie (feat. ICD)", 200) == "Key, Kida & Eddie (feat. ICD)"


def test_a_doubled_entity_is_decoded_once_only():
    assert _stock.clean_text("a &amp;amp; b", 200) == "a &amp; b"


def test_an_entity_that_decodes_to_a_line_break_becomes_one_space():
    assert _stock.clean_text("one&#10;two", 200) == "one two"


def test_an_entity_that_decodes_to_a_format_character_is_removed():
    assert _stock.clean_text("ab&#x202e;cd", 200) == "ab cd"
    assert "\u202e" not in _stock.clean_text("&#x202e;gpj.exe", 200)
    assert "\x00" not in _stock.clean_text("a&#0;b", 200)      # html.unescape maps &#0; to U+FFFD, a printable character, never to NUL


def test_the_cap_applies_to_the_decoded_text():
    assert _stock.clean_text("&lt;" * 10, 5) == "<<<<<"


def test_decoded_markup_stays_text():
    assert _stock.clean_text("&lt;b&gt;x&lt;/b&gt;", 200) == "<b>x</b>"


def test_a_non_string_gives_an_empty_text():
    assert _stock.clean_text(None, 10) == "" and _stock.clean_text(5, 10) == ""
