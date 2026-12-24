"""The time engine reads a long line in time that grows with the line, not with its square (runtime/natural_time.py, runtime/natural.py; issue #1070, decision 2026-12-23 inbound-text-cap-time-engine-linear).

For every time phrase the engine used to read the whole line again (the word before it, the connector before it, a topic word before a weekday) or every other phrase (does one overlap it, does
one touch it), and it built the reading of every day with every hour before it kept four. It now asks sorted lists built once. And `natural.understand` reads the line again for each "next week": it does so
MAX_WEEKS times at most, and past that asks the day.

What is proven here, each with its vacuity:

  * The same reading: over seeded random lines, `find`, `parse`, `doubts`, `recurring` and `leftover_doubt` answer the same with the helpers of the engine and with the PLAIN ones written here, which
    go over everything as the old code did. Vacuity: a helper that finds nothing (or keeps only the first phrase) changes some answer, for each helper.
  * The work: the lines of the engine's code that run and the characters its expressions read, counted and never timed, grow about four times when the line does. Vacuity: with the plain helpers
    they grow more than eight times, on three of the shapes.

Offline, no model, no network. Invented words only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_natural_time_linear.py
"""
from __future__ import annotations

import datetime
import random
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import natural  # noqa: E402
import natural_time as nt  # noqa: E402

TABLES = nt.languages()
NOW = datetime.datetime(2026, 10, 22, 14, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-3)))


# --- the plain helpers: each goes over the whole line or over every hit
def plain_apart(found, size):
    taken = []
    for hit in found:
        if not any(hit["s"] < t["e"] and t["s"] < hit["e"] for t in taken):
            taken.append(hit)
    return taken


def plain_reaches_back(norm, at, ends, gap=str.isspace):
    return any(e <= at and all(gap(c) for c in norm[e:at]) for e in ends)


def plain_reaches_on(norm, at, starts, gap=str.isspace):
    return any(at <= s and all(gap(c) for c in norm[at:s]) for s in starts)


def plain_covered(tokens, spans):
    return {n for n, (_w, start, end) in enumerate(tokens) if any(a <= start and end <= b for a, b in spans)}


def plain_extend(norm, hits, tables):
    prefixes = nt._alt(sorted({p for t in tables for p in t["prefixes"]}))
    ordered = sorted(hits, key=lambda h: h["s"])
    for n, hit in enumerate(ordered):
        if hit["kind"] == "vague" or hit.get("bare"):
            continue
        floor = max([h["e"] for h in ordered[:n]] or [0])
        m = nt.re.search(f"(?<![a-z0-9])({prefixes})\\s+$", norm[floor:hit["s"]])
        if m:
            hit["s"], hit["cue"] = floor + m.start(1), True


def plain_neighbours(self, hit):
    before, after = nt.re.findall(r"[a-z0-9]+", self.norm[:hit["s0"]]), nt.re.findall(r"[a-z0-9]+", self.norm[hit["e"]:])
    return (before[-1] if before else ""), (after[0] if after else "")


def plain_clock_joined(self, at, joiners):
    return any(self.norm[e:at].strip() in joiners for e in self.clock_ends)


class PlainTopic:
    """The topic words before a weekday, looked for in all the text before it (the engine's expression is given the line written backwards)."""

    def __init__(self, words):
        self.expression = re.compile(f"(?<![a-z0-9]){nt._alt(words)}\\s+$")

    def match(self, back, pos):
        return self.expression.search(back[::-1][:len(back) - pos])


PLAIN = {"_apart": plain_apart, "_reaches_back": plain_reaches_back, "_reaches_on": plain_reaches_on, "_covered": plain_covered, "_extend": plain_extend}
PLAIN_AROUND = {"neighbours": plain_neighbours, "clock_joined": plain_clock_joined}


def plain(monkeypatch, but=()):
    """Put the plain helpers in the place of the engine's, except the names in `but`."""
    for name, helper in PLAIN.items():
        if name not in but:
            monkeypatch.setattr(nt, name, helper)
    for name, helper in PLAIN_AROUND.items():
        if name not in but:
            monkeypatch.setattr(nt._Around, name, helper)
    if "topic" not in but:
        for table in TABLES:
            monkeypatch.setattr(nt._comp(table), "topic", PlainTopic(table["topic_words"]))


PHRASES = ["9am", "9 pm", "13h", "13h30", "9:15", "13.30", "9.15", "as 9", "at 9", "10/12", "3/4", "1/1/2027", "2026-12-25", "25", "15th", "1o", "dia 15", "on the 15th", "in 2 hours",
           "in 3 days", "midnight", "meia noite", "tomorrow", "amanh\u00e3", "sexta", "Sex", "sex", "Fri", "fri", "friday", "next friday", "30 minutes before", "25 de outubro", "may 5",
           "tomorow", "Amnha", "8 em 8", "9h de 10/12 de", "this morning", "de tarde", "daily", "every", "toda", "next week"]
WORDS = ["of", "about", "de", "da", "do", "on", "at", "no", "para", "the", "remind", "me", "lembra", "Shop", "shop", "call", "$", "item", "expires", "vence", "and", "e", "to", "x9"]
BETWEEN = [" "] * 12 + ["  ", ", ", ". ", "-", "", "\n", "\u00a0", "/", "'s "]


def lines(seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        few = [rng.choice(PHRASES + WORDS) for _ in range(rng.randint(2, 5))] if rng.random() < 0.3 else None
        yield "".join(rng.choice(few or rng.choice((PHRASES, WORDS))) + rng.choice(BETWEEN) for _ in range(rng.randint(2, 12)))


def answers(line):
    found = nt.find(line)
    return ({k: v for k, v in found.items() if k != "tables"}, nt.parse(line, NOW), nt.doubts(line), nt.recurring(line), nt.leftover_doubt(found, None, TABLES, True))


def test_seeded_lines_read_the_same_with_the_plain_helpers(monkeypatch):
    said = list(lines(1070, 300))
    got = [answers(line) for line in said]
    plain(monkeypatch)
    for line, answer in zip(said, got):
        assert answers(line) == answer, line
    kinds = {h["kind"] for a in got for h in a[0]["hits"]}
    assert {"clock", "date", "slash", "relative", "vague", "offset"} <= kinds
    assert all(any(pick(a) for a in got) for pick in (lambda a: a[1] and "when" in a[1], lambda a: a[1] and "ask" in a[1], lambda a: a[2][0], lambda a: a[3], lambda a: a[4]))


@pytest.mark.parametrize("name", list(PLAIN) + list(PLAIN_AROUND) + ["topic"])
def test_vacuity_a_helper_that_finds_nothing_changes_a_reading(name, monkeypatch):
    nothing = {"_apart": lambda found, size: found[:1], "_covered": lambda tokens, spans: set(), "_extend": lambda *a: None, "neighbours": lambda *a: ("", "")}
    said = list(lines(1070, 300))
    got = [answers(line) for line in said]
    if name == "topic":
        for table in TABLES:
            monkeypatch.setattr(nt._comp(table), "topic", None)
    else:
        monkeypatch.setattr(nt._Around if name in PLAIN_AROUND else nt, name, nothing.get(name, lambda *a: False))
    assert any(answers(line) != answer for line, answer in zip(said, got))


def test_the_readings_offered_are_the_first_of_every_day_with_every_hour(monkeypatch):
    said = [line for line in lines(7, 300) if "ask" in (nt.parse(line, NOW) or {})]
    said += ["1/11/2026 2/11/2026 3/11/2026 9:15 10:20 11:25 midnight", "9:15 10:20 on 1/11/2026 2/11/2026 the meeting of friday"]
    got = [nt.parse(line, NOW) for line in said]
    most = nt.MAX_READINGS
    monkeypatch.setattr(nt, "MAX_READINGS", 10 ** 6)          # nothing is left out
    whole = [nt.parse(line, NOW) for line in said]
    assert [{**w, "ask": w["ask"][:most]} for w in whole] == got
    assert max(len(w["ask"]) for w in whole) > most


def test_a_day_that_cannot_be_computed_after_the_four_readings_is_not_reached():
    """The one difference with the engine before: it built every reading first, so it raised on this line. The day that comes first still raises, as it did."""
    days = "13/11/2026 14/11/2026 15/11/2026 16/11/2026"
    assert [r["when"] for r in nt.parse(f"midnight {days} 9999-12-31", NOW)["ask"]] == ["2026-11-13 00:00", "2026-11-14 00:00", "2026-11-15 00:00", "2026-11-16 00:00"]
    with pytest.raises(OverflowError):
        nt.parse("midnight 9999-12-31", NOW)
    days = "13/11/2026 14/11/2026 15/11/2026 16/11/2026"
    assert len(nt.parse(f"30 minutes before {days} 2026-02-30 9am", NOW)["ask"]) == 4
    with pytest.raises(ValueError):
        nt.parse("30 minutes before 2026-02-30 9am", NOW)


# --- the weeks of a line: `natural.understand` takes each one out and reads the line that is left again, at most MAX_WEEKS times (decision 2026-12-23 inbound-text-cap-week-phrases-bound)
WEEKS = ["next week", "of next week", "Next Week", "next-week", "semana que vem", "na proxima semana", "semana seguinte"]
MOST = natural.MAX_WEEKS
MANY = {"a day beside each": "tomorrow at 9am " + "".join(f"next week friday {i} " for i in range(1, 31)),
        "two phrases in turn": "tomorrow at 9am " + "next week semana que vem " * 15,
        "in Portuguese": "ligar para Ana amanh\u00e3 as 9h " + "semana que vem sexta " * 30,
        "formed on the way": "call Ana tomorrow at 9am " + "next " * 30 + "week " * 30,
        "no day": "call Ana at 9am " + "next week " * 30,
        "no day, in Portuguese": "ligar para Ana as 9h " + "na proxima semana " * 30,
        "no day, formed on the way": "call Ana at 9am " + "next " * 30 + "week " * 30,
        "formed where the hour was": "call Ana tomorrow " + "next week " * 30 + "next 9am week " * 30}


def asked(line):
    return natural.understand(line, NOW)["ask"]


@pytest.mark.parametrize("line", list(MANY.values()), ids=list(MANY))
@pytest.mark.parametrize("said", ["friday at 9am", "sexta as 9h"])
def test_past_the_bound_the_day_is_asked_once_and_the_answer_ends_it(line, said):
    draft = asked(line)
    assert (draft["need"], draft["readings"]) == ("weekday", [])
    after = natural.complete(draft, said, NOW)["ask"]
    assert after["need"] in ("confirm", "text")
    assert [r["when"] for r in after["readings"]] == ["2026-10-30 09:00"]          # friday of next week


@pytest.mark.parametrize("line", list(MANY.values()), ids=list(MANY))
@pytest.mark.parametrize("said, day", [("monday", "2026-10-26"), ("segunda", "2026-10-26"), ("30/10", "2026-10-30")])
def test_a_day_with_no_hour_is_the_only_day_left(line, said, day):
    """The hour of an answer takes the days of the line out with the old hour; without one they would stand beside the day answered."""
    after = natural.complete(asked(line), said, NOW)["ask"]
    assert after["need"] in ("confirm", "text", "time")
    assert {r["date"] for r in after["readings"]} <= {day}
    assert after["readings"] or after["day"]["date"] == day


@pytest.mark.parametrize("line", ["call Ana at 9am tomorrow, expires friday " + "next week " * 25, "ligar para Ana amanh\u00e3 as 9h, vence sexta " + "semana que vem " * 21])
def test_a_deadline_does_not_take_the_place_of_the_day_answered(line):
    assert [r["when"] for r in natural.complete(asked(line), "monday", NOW)["ask"]["readings"]] == ["2026-10-26 09:00"]


@pytest.mark.parametrize("line, first", [("call Ana " + "next tomorrow week " * 25, []), ("call Ana next week " + "next later week " * 25, ["friday"])])
def test_a_day_that_answers_the_hour_question_is_not_asked_again(line, first):
    """The phrases form where the day of the line was."""
    draft = asked(line)
    for said in first:
        draft = natural.complete(draft, said, NOW)["ask"]
    assert draft["need"] == "time"
    after = natural.complete(draft, "monday", NOW)["ask"]
    assert (after["need"], after["day"]["date"]) == ("time", "2026-10-26")


def test_the_bound_is_the_last_line_read():
    for week in ("next week ", "semana que vem "):
        assert asked("call Ana tomorrow at 9am " + week * MOST)["need"] == "confirm"
        assert asked("call Ana tomorrow at 9am " + week * (MOST + 1))["need"] == "weekday"
    assert asked("call Ana tomorrow at 9am " + "next " * MOST + "week " * MOST)["need"] == "confirm"
    assert asked("call Ana tomorrow at 9am " + "next " * (MOST + 1) + "week " * (MOST + 1))["need"] == "weekday"
    two = asked("tomorrow at 9am next week next week")
    assert (two["need"], two["line"], [r["when"] for r in two["readings"]]) == ("text", "tomorrow at 9am", ["2026-10-23 09:00"])


def test_a_line_with_no_day_keeps_its_words_up_to_the_bound():
    assert asked("call Ana at 9am " + "next week " * MOST)["line"] == ("call Ana at 9am " + "next week " * (MOST - 1)).strip()
    assert "week" not in asked("call Ana at 9am " + "next week " * (MOST + 1))["line"]


def week_lines(seed, count, least, most):
    rng = random.Random(seed)

    def some(n):
        return " ".join(rng.choice(rng.choice((PHRASES, WORDS, WEEKS + ["next", "week", "semana"]))) for _ in range(rng.randint(0, n)))
    for _ in range(count):
        weeks = " ".join(f"{rng.choice(WEEKS)}{rng.choice(['', ',', ' ' + some(1), ' ' + some(2)])}" for _ in range(rng.randint(least, most)))
        yield f"{some(2)} {rng.choice(['tomorrow at 9am', 'friday 9h', 'sexta as 9h', '10/12', ''])} {weeks} {some(3)}"


def test_a_line_below_the_bound_reads_as_with_no_bound(monkeypatch):
    said = [line for line in week_lines(1070, 400, 1, MOST) if len(re.findall("week|semana", line.lower())) <= MOST]
    assert len(said) > 100
    got = [natural.understand(line, NOW) for line in said]
    assert {"confirm", "reading", "weekday", "recurring"} <= {a["ask"]["need"] for a in got}
    monkeypatch.setattr(natural, "MAX_WEEKS", 10 ** 6)
    for line, answer in zip(said, got):
        assert natural.understand(line, NOW) == answer, line
    monkeypatch.setattr(natural, "MAX_WEEKS", 2)          # vacuity: a bound these lines pass changes some
    assert any(natural.understand(line, NOW) != answer for line, answer in zip(said, got))


def test_no_seeded_line_past_the_bound_is_read_or_asked_the_day_twice():
    needs = set()
    for line in week_lines(7, 60, MOST + 1, MOST + 15):
        draft = asked(line)
        needs.add(draft["need"])
        assert draft["need"] in ("weekday", "recurring"), line
        if draft["need"] == "weekday":
            for said in ("friday at 3pm", "sexta"):
                assert natural.complete(draft, said, NOW)["ask"]["need"] != "weekday", line
    assert "weekday" in needs


@pytest.mark.parametrize("line", ["tomorrow at 9am " + "".join(f"next week friday {i} " for i in range(400)), "tomorrow at 9am " + "next week semana que vem " * 320,
                                  "tomorrow at 9am " + "next " * 800 + "week " * 800], ids=["a day beside each", "two phrases in turn", "formed on the way"])
def test_the_times_a_line_is_read_do_not_grow_with_its_weeks(line, monkeypatch):
    turns = []
    recurring = nt.recurring
    monkeypatch.setattr(nt, "recurring", lambda *a: turns.append(1) or recurring(*a))
    assert asked(line)["need"] == "weekday"
    assert len(turns) <= MOST + 1


# --- the work, counted
class Counted:
    """An expression that adds the characters it reads to `count[0]`: the text it is given up to where its match ends, or all of it when it looks for one and finds none."""

    def __init__(self, expression, count):
        self.expression, self.count = expression, count

    def finditer(self, text):
        self.count[0] += len(text)
        return self.expression.finditer(text)

    def findall(self, text, *place):
        self.count[0] += (place[1] if len(place) > 1 else len(text)) - (place[0] if place else 0)
        return self.expression.findall(text, *place)

    def search(self, text, pos=0, *end):
        m = self.expression.search(text, pos, *end)
        self.count[0] += (m.end() if m else end[0] if end else len(text)) - pos
        return m

    def match(self, text, pos=0, *end):          # it reads only what stands at the place
        m = self.expression.match(text, pos, *end)
        self.count[0] += m.end() - pos if m else 1
        return m


class CountedRe:
    """The module `re` as the engine uses it, with every expression counted."""

    def __init__(self, count):
        self.count = count

    def compile(self, expression):
        return Counted(re.compile(expression), self.count)

    def search(self, expression, text):
        return self.compile(expression).search(text)

    def findall(self, expression, text):
        return self.compile(expression).findall(text)

    def finditer(self, expression, text):
        return self.compile(expression).finditer(text)

    def __getattr__(self, name):          # escape, match, fullmatch, sub: once for the line, or on one word
        return getattr(re, name)


def work(line, monkeypatch, with_plain=False):
    """The lines of runtime/natural_time.py that run, and the characters its expressions read, to answer everything about `line`."""
    count = [0]

    def trace(frame, event, _arg):
        if frame.f_code.co_filename not in (nt.__file__, __file__):
            return None
        count[0] += event == "line"
        return trace
    with monkeypatch.context() as m:
        m.setattr(nt, "re", CountedRe(count))
        m.setattr(nt, "_TOKEN", Counted(nt._TOKEN, count))
        m.setattr(nt, "_compiled", {})          # the tables' expressions are built again, counted
        for table in TABLES:
            nt._comp(table)
        if with_plain:
            plain(m)
        count[0] = 0
        before = sys.gettrace()
        sys.settrace(trace)
        try:
            answers(line)
        finally:
            sys.settrace(before)
    return count[0]


SHAPES = {"words": "call the plumber and buy bread ", "digits": "7", "spaces": " ", "almost dates": "10 of 10 de ", "clocks": "at 9am or as 13h30 ", "dotted": "13.30 ",
          "slashes": "10/12 ", "dates": "on friday 25 october ", "weak days": "sex, about fri ", "lengths": "in 2 hours and ", "typos": "tomorow Amnha ", "daily": "daily x "}


def repeated(shape, size):
    return ("tomorrow at 9am " + SHAPES[shape] * size)[:size - 1] + "x"


@pytest.mark.parametrize("shape", list(SHAPES))
def test_four_times_the_line_is_about_four_times_the_work(shape, monkeypatch):
    short, long = (work(repeated(shape, size), monkeypatch) for size in (1000, 4000))
    assert short > 1000          # the count is alive
    assert long < 5 * short, f"{short} steps, then {long}"


def test_many_days_with_many_hours_are_not_multiplied(monkeypatch):
    def line(n):
        return " ".join(f"{1 + i % 28}/{1 + i // 28}/2027 {i % 24}:{i % 60:02d}" for i in range(n))
    short, long = (work(line(n), monkeypatch) for n in (60, 240))
    assert long < 5 * short, f"{short} steps, then {long}"


@pytest.mark.parametrize("shape", ["clocks", "dotted", "weak days"])
def test_vacuity_the_plain_helpers_do_more_than_eight_times_the_work(shape, monkeypatch):
    short, long = (work(repeated(shape, size), monkeypatch, with_plain=True) for size in (1000, 4000))
    assert long > 8 * short, f"{short} steps, then {long}"
