"""Offline tests of the `direction` field in skills/mkt-social-copy/scripts/check_script.py (mkt-social-copy 6.0.0): a beat's note for
the director, never spoken and never shown. It is allowed in a beat with or without a preset and in the header, at most 300 characters,
hardened like every text field, never a repeat of the beat's own line; the output says only whether a beat has one. Every name, line
and figure is fictional."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
SCRIPT = REPO / "skills/mkt-social-copy/scripts/check_script.py"
PRESETS = REPO / "shared/references/video-presets.json"

spec = importlib.util.spec_from_file_location("check_script_direction_under_test", SCRIPT)
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)
VOCAB = cs.load_vocabulary(str(PRESETS))

HEADER = """hook_type: number
title: Habits cut my spending
cta_kind: send
send_to: a friend who wants to save
"""

BEATS = """beat: 1
role: hook
line: 3 habits cut my spending by 340 euros in one month.
on-screen: Habits cut spending
preset: keyword

beat: 2
role: setup
line: I tracked every euro I spent for thirty days in a plain notebook.

beat: 3
role: point
line: First, name every euro on the first of the month so each one has a job.

beat: 4
role: payoff
line: Small habits cut my spending because each one removes a decision I used to avoid.

beat: 5
role: cta
line: Send this to a friend who wants to spend with intention.
"""

GOOD = HEADER + "\n" + BEATS
MATERIAL = {"3", "340"}


def run(block=GOOD, fmt="reel", beat_only=False):
    beats, slots, problems, warnings, extra = cs.check(block, VOCAB, fmt, None, "neutral", "en", MATERIAL, beat_only)
    return {"ok": not problems, "beats": beats, "problems": problems, "warnings": warnings, **extra}


def codes(out, key="problems"):
    return {(p["beat"], p["field"], p["code"]) for p in out[key]}


def edit(old, new, block=GOOD):
    assert old in block, old
    return block.replace(old, new, 1)


def test_a_beat_with_a_preset_and_a_beat_without_one_may_each_hold_a_direction():
    block = edit("preset: keyword\n", "preset: keyword\ndirection: quick push in on the first word\n")
    block = edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: slow and calm here\n", block)
    out = run(block)
    assert out["ok"], out["problems"]
    assert [b["direction"] for b in out["beats"]] == [True, True, False, False, False]


def test_the_output_says_whether_a_beat_has_a_direction_and_never_its_text():
    block = edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: secret words for the director\n")
    text = json.dumps(run(block), ensure_ascii=False)
    assert "secret words" not in text and '"direction": true' in text


def test_the_header_may_hold_a_direction_for_the_whole_video_and_it_does_not_make_a_legacy_script_version_2():
    out = run(edit("hook_type: number\n", "hook_type: number\ndirection: calm, no fuss, soft colours\n"))
    assert out["ok"], out["problems"] and out["header_direction"] is True and "direction" not in out["header"]
    assert run()["header_direction"] is False
    legacy = "\n".join(l for l in BEATS.splitlines() if not l.startswith("role:"))
    out = run("direction: a calm video\n\n" + legacy)
    assert out["mode"] == "legacy" and out["header_direction"] is True and not [p for p in out["problems"] if p["field"] == "direction"]


def test_a_direction_twice_in_a_beat_or_in_the_header_is_a_duplicate():
    block = edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: one\ndirection: two\n")
    assert (2, "direction", "duplicate_field") in codes(run(block))
    out = run(edit("hook_type: number\n", "direction: one\ndirection: two\nhook_type: number\n"))
    assert (None, "direction", "duplicate_field") in codes(out)


@pytest.mark.parametrize("text,code", [("x" * 301, "text_too_long"), ("", "empty_text"), ("zoom in at 0:08", "time_value"),
                                       ("café look", "not_nfc")])
def test_a_direction_is_hardened_like_every_text_field(text, code):
    block = edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: " + text + "\n")
    assert (2, "direction", code) in codes(run(block))
    out = run(edit("hook_type: number\n", "direction: " + text + "\nhook_type: number\n"))
    assert (None, "direction", code) in codes(out)


def test_a_direction_with_a_hidden_character_is_refused_by_the_line_parser():
    block = edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: a hidden\u200bmark\n")
    assert any(c == "forbidden_character" for _, _, c in codes(run(block)))


def test_a_direction_of_300_characters_passes():
    assert run(edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: " + "x" * 300 + "\n"))["ok"]


def test_a_direction_that_repeats_the_beats_line_is_refused_whole_or_in_part():
    line = "I tracked every euro I spent for thirty days in a plain notebook."
    for text in (line, line.upper(), "say this: " + line + " then pause", "I tracked every euro I spent"):
        out = run(edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: " + text + "\n"))
        assert (2, "direction", "direction_repeats_line") in codes(out), text
    ok = run(edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: a slow push in, then a pause on the notebook\n"))
    assert ok["ok"], ok["problems"]


def test_a_direction_on_a_beat_with_an_empty_line_is_still_refused_for_the_line():
    out = run(edit("beat: 2\nrole: setup\nline: I tracked every euro I spent for thirty days in a plain notebook.\n",
                   "beat: 2\nrole: setup\ndirection: calm\nline:\n"))
    assert (2, "line", "empty_text") in codes(out)


def test_a_direction_is_not_read_by_any_other_rule():
    """A figure or a long text in a direction is no spoken figure and no line: rule 10 and the word counts read the line only."""
    block = edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: show 7777 euros big and then " + "word " * 40 + "\n")
    out = run(block)
    assert out["ok"], out["problems"]
    assert not [w for w in out["warnings"] if w["code"] in ("length_long", "length_over_max")]


def test_an_image_format_refuses_a_direction_in_a_beat_and_in_the_header():
    out = run("beat: 1\nline: A plain caption.\ndirection: soft\n", fmt="static")
    assert (1, "direction", "not_in_image_format") in codes(out)
    out = run("direction: soft\n\nbeat: 1\nline: A plain caption.\n", fmt="static")
    assert (None, "header", "header_in_image_format") in codes(out)


def test_beat_only_accepts_a_direction():
    out = run("beat: 1\nline: Habits cut my spending.\ndirection: a quick push in\n", beat_only=True)
    assert out["ok"], out["problems"]
    assert out["beats"][0]["direction"] is True


def test_the_command_line_prints_direction_as_a_boolean(tmp_path):
    post = tmp_path / "post.md"
    post.write_text("```script\n" + edit("beat: 2\nrole: setup\n", "beat: 2\nrole: setup\ndirection: slow\n") + "```\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(SCRIPT), "--content", str(post), "--presets", str(PRESETS), "--format", "reel",
                           "--language", "en", "--figure", "340", "--figure", "3"], capture_output=True, text=True)
    out = json.loads(done.stdout)
    assert out["beats"][1]["direction"] is True and out["header_direction"] is False
    assert "slow" not in done.stdout


def test_the_removed_caps_are_gone_from_the_checker_and_the_data_file():
    source = SCRIPT.read_text(encoding="utf-8")
    for name in ("punch_too_dense", "punch_too_close", "preset_overused", "effect_repeated", "effect_with_punch"):
        assert '"' + name + '"' not in source, name
    limits = json.loads(PRESETS.read_text(encoding="utf-8"))["script"]["limits"]
    assert not {"punch_gap_seconds", "punch_gap_beats", "preset_share_max"} & set(limits)
    assert '"effect_with_layout"' in source      # validity: the speaker must be on screen, and a beat holds one preset
