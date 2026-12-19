"""Tests of the pure rules of a week of posts (runtime/week_document.py, runtime/week_summary.py; package PB22): which calendar rows are a week's posts,
how a content file is read, the limits of a platform, the closed form of the summary record and its lines. No file of a project is opened except the
publishing skill's own script, which the parity test runs. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_week_document.py
"""
from __future__ import annotations

import copy
import datetime
import importlib.util
import json
import re

import pytest

import standin_tree as st

week_document = st.load("week_document")
week_summary = st.load("week_summary")
publish_schedule = st.load("publish_schedule")
phrases = st.load("phrases")
publish_document = st.load("publish_document")

LINKEDIN = json.loads((st.REPO / "shared" / "references" / "platforms" / "linkedin.json").read_text(encoding="utf-8"))
HEADER = "# Calendar\n\n- Network: linkedin\n- Rhythm: 3 posts a week\n- Topics: topics approved (2027-10-01)\n\n## Slots\n\n"
TABLE = "| # | When | Pillar | Language | Topic | Serves | Material and source | Approval | Content | Status |\n|---|---|---|---|---|---|---|---|---|---|\n"


def row(n, when, content="", status="drafted"):
    return f"| {n} | {when} | product | en | topic {n} | goal | note | action | {content} | {status} |\n"


def calendar(*rows):
    return HEADER + TABLE + "".join(rows)


# --- monday ------------------------------------------------------------------------------------------------------------------------------------------


def test_monday_of_a_week_a_day_and_a_week_the_year_does_not_have():
    assert week_document.monday("2027-W41") == "2027-10-11"
    assert week_document.monday("2027-10-13") == "2027-10-11" and week_document.monday("2027-10-17") == "2027-10-11"
    for bad in ("2027-W53", "2027-W00", "next week", "", None, 41, "2027-13-01"):
        with pytest.raises(ValueError):
            week_document.monday(bad)


# --- the week's rows ---------------------------------------------------------------------------------------------------------------------------------


def test_the_rows_of_a_week_are_read_in_the_slots_own_offset_and_only_with_a_status_that_is_taken():
    text = calendar(row(1, "2027-10-10T23:30:00-03:00", "docs/marketing/content/a.md"),       # Sunday of the week before: out
                    row(2, "2027-10-11T00:30:00+14:00", "docs/marketing/content/b.md"),      # Monday 00:30 in its own offset: in
                    row(3, "2027-10-17T23:30:00-03:00", "docs/marketing/content/c.md"),      # Sunday 23:30 -03:00: in
                    row(4, "2027-10-18T00:30:00+14:00", "docs/marketing/content/d.md"),      # Monday of the next week in its own offset: out
                    row(5, "2027-10-13T09:00:00-03:00", "docs/marketing/content/e.md", "proposed"),
                    row(6, "2027-10-13T09:00:00-03:00", "", "topic-approved"),
                    row(7, "2027-10-14T09:00:00-03:00", "see later", "drafted"))
    posts, missing = week_document.week_rows(text, "2027-10-11")
    assert [p["n"] for p in posts] == [2, 3] and [p["key"] for p in posts] == ["b", "c"] and posts[0]["content"] == "docs/marketing/content/b.md"
    assert missing == [6, 7]


def test_more_than_the_most_posts_of_a_week_are_refused():
    rows = [row(i + 1, f"2027-10-1{1 + i % 7}T09:00:00+00:00", f"docs/marketing/content/p{i}.md") for i in range(week_document.POSTS_MAX + 1)]
    with pytest.raises(ValueError, match="too_many_posts"):
        week_document.week_rows(calendar(*rows), "2027-10-11")


def test_the_network_of_the_calendar_is_its_header_line():
    assert week_document.network_of(calendar()) == "linkedin"
    assert week_document.network_of("# Calendar\n\n## Slots\n- Network: other\n") is None


# --- a content file, as the publishing skill's script reads it ---------------------------------------------------------------------------------------


def content(post="Hello world", comment=None, slot="2027-10-11T09:00:00-03:00", eol="\n"):
    lines = ["# Post", "", "- Status: draft", f"- Slot: {slot} · product", "- Approval: action", "", "```post", *post.split("\n"), "```", ""]
    if comment is not None:
        lines += ["```first-comment", *comment.split("\n"), "```", ""]
    return eol.join(lines)


def test_blocks_read_the_post_the_comment_and_the_one_slot():
    found = week_document.blocks(content("Line one\n\nLine two", "A comment"))
    assert found == {"post": "Line one\n\nLine two", "comment": "A comment", "slot": "2027-10-11T09:00:00-03:00"}
    assert week_document.blocks(content(slot="no time here"))["slot"] is None
    assert week_document.blocks(content(slot="2027-10-11T09:00:00-03:00 or 2027-10-12T09:00:00-03:00"))["slot"] is None
    assert week_document.blocks(content())["comment"] is None
    with pytest.raises(ValueError):
        week_document.blocks("- Slot: 2027-10-11T09:00:00Z\n```post\nnever closed\n")
    with pytest.raises(ValueError):
        week_document.blocks(content() + "```post\nagain\n```\n")


def test_i3_the_length_of_the_post_and_the_comment_is_the_one_the_payload_builder_counts():
    """The publishing skill's own script is run on planted files; the lengths this module counts are the ones it checks against the platform's limits."""
    spec = importlib.util.spec_from_file_location("payload_for_week", st.REPO / "skills" / "mkt-publish" / "scripts" / "payload.py")
    payload = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(payload)
    cases = [content("x" * 3000, "y" * 1250), content("x" * 3001, "y" * 1251), content("a\r\nb\r\n\r\nc", "d\r\ne", eol="\r\n"),
             content("first\n\nsecond\n\n\nthird", "one\n\ntwo"), content("é" * 10, "ñ" * 5)]
    for text in cases:
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "post.md"
            path.write_bytes(text.encode("utf-8"))      # bytes: no newline translation, and write_text has no `newline` argument before Python 3.10
            parsed = payload.parse(path)
        mine = week_document.blocks(text)
        assert mine["post"] == parsed["post"] and mine["comment"] == parsed["comment"] and mine["slot"] == parsed["at"]
        rules = payload.platform_rules("linkedin", st.REPO / "shared" / "references" / "platforms" / "linkedin.json")
        try:
            payload.check_post(parsed, rules)
            refused = None
        except ValueError as e:
            refused = str(e)
        over = week_document.over_limit({"post": len(mine["post"]), "comment": len(mine["comment"]) if mine["comment"] else None},
                                        week_document.limits(LINKEDIN))
        if refused is None:
            assert over is None
        else:
            assert over is not None and str(over["found"]) in refused and str(over["allowed"]) in refused


def test_the_limits_come_from_the_platforms_data_file_and_the_post_is_checked_before_the_comment():
    rules = week_document.limits(LINKEDIN)
    assert rules == {"post": 3000, "comment": 1250, "comment_supported": True}
    assert week_document.over_limit({"post": 3000, "comment": 1250}, rules) is None
    assert week_document.over_limit({"post": 3001, "comment": 1251}, rules) == {"reason": "post_characters", "found": 3001, "allowed": 3000}
    assert week_document.over_limit({"post": 5, "comment": 1251}, rules) == {"reason": "comment_characters", "found": 1251, "allowed": 1250}
    assert week_document.over_limit({"post": 5, "comment": 3}, {**rules, "comment_supported": False}) == {"reason": "no_comment_here"}
    assert week_document.over_limit({"post": 99999, "comment": None}, {"post": None, "comment": None, "comment_supported": False}) is None
    assert week_document.limits({}) == {"post": None, "comment": None, "comment_supported": False}


# --- the slot ----------------------------------------------------------------------------------------------------------------------------------------


def test_the_constants_the_schedule_and_this_module_share_are_equal():
    assert week_document.LEAD_SECONDS == publish_schedule.LEAD_SECONDS
    assert week_summary.WEEKDAY_KEYS == phrases.WEEKDAY_KEYS


def test_a_slot_is_late_when_past_near_or_unreadable_and_after_the_token_when_at_or_past_its_expiry():
    now = "2027-10-11T11:00:00+00:00"
    assert week_document.is_late("2027-10-11T08:00:00-03:00", now) is True             # 11:00 UTC exactly: nearer than the lead
    assert week_document.is_late("2027-10-11T08:01:00-03:00", now) is True             # 60 seconds ahead
    assert week_document.is_late("2027-10-11T08:03:00-03:00", now) is False            # 180 seconds ahead
    assert week_document.is_late("soon", now) is True and week_document.is_late("2027-10-11T09:00:00", now) is True
    assert week_document.after_token("2027-10-15T09:00:00-03:00", "2027-10-14T12:00:00Z") is True
    assert week_document.after_token("2027-10-13T09:00:00-03:00", "2027-10-14T12:00:00Z") is False
    assert week_document.after_token("2027-10-14T12:00:00Z", "2027-10-14T12:00:00Z") is True
    assert week_document.after_token("2027-10-15T09:00:00-03:00", None) is False and week_document.after_token("2027-10-15T09:00:00-03:00", "later") is False


def test_the_first_line_is_the_first_one_with_a_character_without_control_characters_and_cut():
    assert week_document.first_line("\n\n  Hello\x1b[31m there \nnext") == "Hello[31m there"
    assert len(week_document.first_line("x" * 300)) == week_document.FIRST_LINE_MAX and week_document.first_line("\n \n") == ""


def test_the_key_of_a_posts_task_is_a_name_the_store_takes():
    store = st.load("sqlite_store") if False else None
    rule = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
    for key in ("2027-10-11-launch", "a.b.c", "x--y", "a" * 79, "launch.v2--final"):
        child = week_document.child_key(key)
        assert rule.fullmatch(child) and len(child) <= 80, child
    assert week_document.child_key("a.b") != week_document.child_key("a-b"), "two keys that read alike are two tasks"
    assert week_document.child_key("2027-10-11-launch") == week_document.child_key("2027-10-11-launch")


# --- the record --------------------------------------------------------------------------------------------------------------------------------------


def record(**changes):
    base = {"version": 1, "task": 7, "week": "2027-10-11", "platform": "linkedin", "mode": "publish",
            "posts": [{"key": "2027-10-11-launch", "slot": "2027-10-11T09:00:00-03:00", "status": "card", "first_line": "We shipped it", "image": True},
                      {"key": "2027-10-13-second", "slot": "2027-10-13T09:00:00-03:00", "status": "refused", "first_line": "Long", "image": False,
                       "reason": "post_characters", "found": 3001, "allowed": 3000}],
            "attach_refused": [{"post": "docs/marketing/content/2027-10-13-second.md", "limit": "image.max_bytes", "found": 9000, "allowed": 5000}],
            "absent": ["trends"], "token": {"expires_at": "2027-10-12T00:00:00Z"}, "missing": [3], "at": "2027-10-11T08:00:00Z", "earlier": [], "lead_minutes": None, "handover_chats": None}
    return {**base, **changes}


def test_the_record_has_a_closed_form():
    assert week_document.check_record(record())["task"] == 7
    bad = [record(version=2), record(task="7"), record(task=True), record(week="2027-W41"), record(platform="Linked In"), record(mode="manual"),
           record(extra=1), record(absent=["weather"]), record(absent=["trends", "trends"]), record(token={"problem": "other"}), record(token={}),
           record(token={"expires_at": "tomorrow"}), record(missing=["a"]), record(at="now"), record(posts="none"),
           record(posts=[{**record()["posts"][0], "status": "published"}]), record(posts=[{**record()["posts"][0], "first_line": "x" * 101}]),
           record(posts=[{**record()["posts"][0], "first_line": "bell\x07"}]), record(posts=[{**record()["posts"][0], "extra": 1}]),
           record(posts=[{**record()["posts"][0], "reason": "because"}]), record(posts=[{**record()["posts"][0], "found": "many"}]),
           record(posts=[{**record()["posts"][0], "image": "yes"}]), record(posts=[{**record()["posts"][0], "slot": "soon"}]),
           record(posts=[{k: v for k, v in record()["posts"][0].items() if k != "image"}]),
           record(attach_refused=[{"post": "../x.md", "limit": "a", "found": 1, "allowed": 2}]),
           record(attach_refused=[{"post": "docs/marketing/content/x.md", "limit": "a b", "found": 1, "allowed": 2}]),
           record(attach_refused=[{"post": "docs/marketing/content/x.md", "limit": "a", "found": "x" * 41, "allowed": 2}]),
           record(attach_refused=[{"post": "docs/marketing/content/x.md", "limit": "a", "found": 1}])]
    for item in bad:
        with pytest.raises(ValueError):
            week_document.check_record(item)
    assert week_document.check_record(record(token={"problem": "not_configured"}))["token"] == {"problem": "not_configured"}
    assert week_document.check_record(record(token={"expires_at": None}))["token"] == {"expires_at": None}
    assert week_document.refusal_of({"post": "docs/marketing/content/x.md", "limit": "image.max_bytes", "found": 1, "allowed": 2, "image": "secret"}) \
        == {"post": "docs/marketing/content/x.md", "limit": "image.max_bytes", "found": 1, "allowed": 2}


def test_the_record_is_written_once_in_a_private_folder_read_back_and_moved_when_sent(tmp_path):
    first = week_summary.write(str(tmp_path), record(), 0)
    assert week_summary.write(str(tmp_path), record(), 0) == first, "the same record is the same file"
    assert oct((tmp_path / "week-summaries").stat().st_mode & 0o777) == "0o700" and oct(__import__("os").stat(first).st_mode & 0o777) == "0o600"
    assert [p for p, _ in week_summary.pending(str(tmp_path))] == [first] and week_summary.pending(str(tmp_path))[0][1] == record()
    (tmp_path / "week-summaries" / "pending" / "junk.json").write_text("{}", encoding="utf-8")
    (tmp_path / "week-summaries" / "pending" / "big.json").write_text(" " * 20000, encoding="utf-8")
    assert len(week_summary.pending(str(tmp_path))) == 1, "a file that is not a record, or is too large, is skipped"
    with pytest.raises(ValueError):
        week_summary.write(str(tmp_path), record(extra=1), 0)
    week_summary.mark_sent(str(tmp_path), first)
    assert week_summary.pending(str(tmp_path)) == [] and (tmp_path / "week-summaries" / "sent" / first.rsplit("/", 1)[1]).is_file()


def test_the_lines_are_said_in_order_with_the_slot_in_its_own_offset():
    got = week_summary.lines(record())
    assert [k for k, _ in got] == ["WEEK_SUMMARY_HEAD", "WEEK_SUMMARY_POST_CARD", "WEEK_SUMMARY_POST_LIMIT", "WEEK_SUMMARY_POST_MISSING",
                                   "WEEK_SUMMARY_ATTACH_REFUSED", "WEEK_SUMMARY_ABSENT_TRENDS", "WEEK_SUMMARY_TOKEN", "WEEK_SUMMARY_APPROVE"]
    fields = dict(got[1][1])
    assert fields["day_key"] == "WD_MON" and fields["time"] == "09:00" and fields["zone"] == "UTC-03:00" and fields["image_key"] == "WEEK_SUMMARY_IMAGE_YES"
    assert got[2][1]["what_key"] == "WEEK_SUMMARY_WHAT_POST" and got[2][1]["found"] == 3001 and got[0][1]["count"] == 3
    zone = week_summary.lines(record(posts=[{**record()["posts"][0], "slot": "2027-10-11T09:00:00Z"}]))[1][1]["zone"]
    assert zone == "UTC+00:00"
    plain = [k for k, _ in week_summary.lines(record(token={"expires_at": None}, absent=[], missing=[], attach_refused=[], posts=[
        {"key": "k", "slot": None, "status": "late", "first_line": "", "image": False}]))]
    assert plain == ["WEEK_SUMMARY_HEAD", "WEEK_SUMMARY_POST_LATE"], "no card, so no approval line; no expiry, so no token line"
    broken = [k for k, _ in week_summary.lines(record(token={"problem": "not_configured"}))]
    assert "WEEK_SUMMARY_NOT_CONFIGURED" in broken and "WEEK_SUMMARY_TOKEN" not in broken


def test_every_phrase_the_summary_says_is_in_both_languages_and_takes_its_fields():
    both = {}
    for tag in ("en", "pt-BR"):
        both[tag] = json.loads((st.REPO / "runtime" / "phrases_parts" / f"pb22.{tag}.json").read_text(encoding="utf-8"))["table"]
    assert both["en"].keys() == both["pt-BR"].keys() and all(both["pt-BR"][k] != both["en"][k] for k in both["en"])
    for status in week_document.STATUSES:
        for reason in (None, "post_characters", "comment_characters", "blocked"):
            post = {"key": "k", "slot": "2027-10-11T09:00:00-03:00", "status": status, "first_line": "x", "image": False}
            if reason:
                post.update(reason=reason, found=2, allowed=1)
            for key, fields in week_summary.lines(record(posts=[post], absent=["trends", "analytics"], token={"problem": "not_configured"})):
                said = {(n[:-4] if n.endswith("_key") else n): (phrases.text(v, {}) if n.endswith("_key") else v) for n, v in fields.items()}
                assert "{" not in phrases.text(key, {}, **said), key


def test_the_summary_names_the_prepared_week_and_never_says_this_week():
    """The Monday routine prepares the NEXT week: the lines that name the inputs not read say which week, by its ISO week and its Monday."""
    got = dict(week_summary.lines(record(week="2027-10-18", absent=["trends", "analytics"])))
    for key in ("WEEK_SUMMARY_ABSENT_TRENDS", "WEEK_SUMMARY_ABSENT_ANALYTICS"):
        assert got[key]["week_label"] == "2027-W42 (Monday 2027-10-18)"
    for tag in ("en", "pt-BR"):
        table = json.loads((st.REPO / "runtime" / "phrases_parts" / f"pb22.{tag}.json").read_text(encoding="utf-8"))["table"]
        for key, sentence in table.items():
            assert "this week" not in sentence.lower() and "esta semana" not in sentence.lower(), key
        assert "{week_label}" in table["WEEK_SUMMARY_ABSENT_TRENDS"] and "{week_label}" in table["WEEK_SUMMARY_ABSENT_ANALYTICS"]
