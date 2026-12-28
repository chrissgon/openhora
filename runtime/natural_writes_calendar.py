#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The calendar family of the natural writes (package NR-5a), pure: a new event, a change to an event and the removal of one, read from a line by closed heads and
markers (the lists of `requests.writes.calendar` and `requests.writes.services` of the language tables). The interface is runtime/natural_writes.py's.

  event-create   a new event (a verb with a calendar word, or "marca" with a time), read with the operation fixed. The head and
                 the account and calendar words are cut, the rest goes to the time engine (`natural.understand`, `how` "write"), whose words are the title. A range
                 ("das 13h as 15h", "from 1pm to 3pm", "13h-15h") gives the end; "dia todo" / "all day" makes an all-day event; a line that repeats ("toda segunda") is
                 refused in words (`recurring`: no recurrence in this version). Slots: title, start, end, calendar (a name as written), account (a service word)
  event-change   a change verb, an event noun and a NUMBER, then "para <time>" (or a rename: "muda o titulo do evento 2 para <title>"). Words left after the time make it no form.
                 Slots: event (an integer), start, end, title, account
  event-cancel   a cancel verb, an event noun and a NUMBER (without a number the line must be nothing more than the verb and the noun: the number is asked). Slot: event, account

Nothing here reads a project: a calendar name is compared with the project's `accounts` by runtime/ops_natural_calendar.py. Standard library only. Runs on Python 3.9:
python3 runtime/natural_writes_calendar.py --help
"""
from __future__ import annotations

import calendar
import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import natural  # noqa: E402
import natural_time as nt  # noqa: E402
import natural_writes as nw  # noqa: E402

REQUIRED = {"event-create": ("title", "start"), "event-change": ("event",), "event-cancel": ("event",)}
NAME = re.compile(r"\s*([a-z0-9][a-z0-9-]{0,31})(?![a-z0-9-])")
SEPARATORS = ("-", "–", "—")      # a hyphen or dash between two hours: "13h-15h"


def _list(tables, key):
    return nw.listed(tables, "calendar", key)


def HEADS(tables):
    return _list(tables, "change_verbs") + _list(tables, "cancel_verbs") + _list(tables, "rename")


# --- the time -----------------------------------------------------------------------------------------------------------------------------------------


def _clock(hit) -> str:
    hour, minute = hit["times"][0]
    return f"{hour:02d}:{minute:02d}"


def _range(text: str, tables: list):
    """(engine_text, end "HH:MM" | None, cut ranges) of a line with two hours joined by a closed range connector; the line unchanged when it has none."""
    found = nt.find(text, tables)
    norm, hits = found["norm"], [h for h in found["hits"] if h["kind"] == "clock"]
    if len(hits) != 2 or not all(len(h["times"]) == 1 and not h.get("bare") for h in hits):
        return text, None, []
    first, second = hits
    between = norm[first["e"]:second["s"]].strip()
    joiners = nw.listed(tables, "calendar", "range_to")
    own = norm[second["s"]:second["e"]]
    ok = between in SEPARATORS or between in joiners or (between == "" and any(own.startswith(j + " ") for j in joiners))
    if not ok:
        return text, None, []
    cuts = [(first["e"], second["e"])]
    lead = re.compile(f"{nt._L}{nt._alt(nw.listed(tables, 'calendar', 'range_from'))}\\s*$").search(norm[:first["s"]]) if nw.listed(tables, "calendar", "range_from") else None
    if lead:
        cuts.append((lead.start(), first["s"]))
    origin = found["origin"]
    spans = [(origin[s], origin[e - 1] + 1) for s, e in cuts if s < e]
    return nt.without(text, spans), _clock(second), cuts


DATE_FORM = re.compile(r"(?<![0-9/])([0-9]{1,2})/([0-9]{1,2})(?:/([0-9]{2,4}))?(?![0-9/])")      # day/month[/year], the order of the engine


def _invalid_date(text: str):
    """(start, end) in `text` of a written date that does not exist (a month above 12, "31/02"), or None."""
    for m in DATE_FORM.finditer(text):
        day, month = int(m.group(1)), int(m.group(2))
        year = int(m.group(3)) if m.group(3) and len(m.group(3)) == 4 else 2028          # a leap year: 29/02 is not judged here
        if not 1 <= month <= 12 or not 1 <= day <= calendar.monthrange(year, month)[1]:
            return m.start(), m.end()
    return None


STRAY = re.compile(r"(?<![\w:])[0-9]{1,2}(?![\w:])")      # a number of one or two digits left among the words of a title: the hour it may have been meant to be


MAX_RANGE_HOURS = 12          # a range of more than this is no range written with bare numbers: the number stays among the words and is checked


def _bare_range(text: str, tables: list):
    """(engine_text, end "HH:MM" | None, doubt) for a range whose first hour is a bare number. Only these shapes are ranges, and each is marked to check:
    (1) a range marker, two bare numbers and a joiner ("de 13 a 15", "das 10 as 11h", "from 13 to 15"): both from 7 to 23 and the first below the second; (2) a bare number,
    a dash and a clock ("13-15h", "9-10am", "1-2pm"): with "am" or "pm" the same half of the day, else both from 7 to 23. Never a range: a bare number that follows a date
    cue ("dia 12", "no dia 5", "on the 5th"), "N as Mh" with no range marker before it ("sala 3 as 10h", "dia 12 as 14h"), a pair below 7 (it could be the afternoon), and
    a range longer than MAX_RANGE_HOURS; the number then stays among the words and the card is preceded by the line that says what to check. The first hour and its marks are
    replaced in the text by one clock for the engine."""
    line = nw.Line(text)
    norm, origin = line.norm, line.origin
    joiners = nt._alt(_list(tables, "range_to"))
    starts = nt._alt(_list(tables, "range_from"))
    cues = {w for t in tables for w in t["date_cues"]}

    def after_cue(at: int) -> bool:
        return bool(cues & set(re.findall(r"[a-z0-9]+", norm[:at])[-2:]))

    if starts and joiners:
        m = re.compile(f"{nt._L}{starts}\\s+([0-9]{{1,2}})\\s*(?:{joiners}|-)\\s*([0-9]{{1,2}})(h|\\s?[ap]m)?(?![a-z0-9:])").search(norm)
        if m:
            first, last, half = int(m.group(1)), int(m.group(2)), (m.group(3) or "").strip()
            if half in ("am", "pm"):          # "from 9 to 10am": the half of the day is said once, for both
                if 1 <= first <= 12 and 1 <= last <= 12:
                    first, last = first % 12 + (12 if half == "pm" else 0), last % 12 + (12 if half == "pm" else 0)
                    if half == "pm" and first >= last:
                        first -= 12
                else:
                    first = last = 0
            if (half in ("am", "pm") or first >= 7) and 0 <= first < last <= 23 and last - first <= MAX_RANGE_HOURS:
                return text[:origin[m.start()]] + f"{first:02d}:00" + text[origin[m.end() - 1] + 1:], f"{last:02d}:00", True
    found = nt.find(text, tables)
    clocks = [h for h in found["hits"] if h["kind"] == "clock" and len(h["times"]) == 1]
    if len(clocks) != 1:
        return text, None, False
    hit = clocks[0]
    before = re.compile(f"{nt._L.replace('a-z0-9', 'a-z0-9:/.')}([0-9]{{1,2}})\\s*[-\u2013\u2014]\\s*$").search(found["norm"][:hit["s"]])
    if not before or after_cue(before.start(1)):
        return text, None, False
    end_hour, end_minute = hit["times"][0]
    first = int(before.group(1))
    suffix = found["norm"][hit["s"]:hit["e"]].strip()[-2:]
    if suffix in ("am", "pm"):
        if not 1 <= first <= 12:
            return text, None, False
        hour = first % 12 + (12 if suffix == "pm" else 0)
        if suffix == "pm" and hour >= end_hour:
            hour -= 12
    else:
        if not 7 <= first <= 23:
            return text, None, False
        hour = first
    if hour >= end_hour or (end_hour - hour) * 60 + end_minute > MAX_RANGE_HOURS * 60:
        return text, None, False
    return text[:found["origin"][before.start(1)]] + f"{hour:02d}:00" + text[found["origin"][hit["e"] - 1] + 1:], f"{end_hour:02d}:{end_minute:02d}", True


def _stamp(reading: dict, clock=None) -> str:
    return f"{reading['date']}T{clock or reading['time']}"


def from_engine(ask: dict, end_clock=None, all_day: bool = False) -> dict:
    """What the time engine's draft says, as the slots of an event: {"slots": {...}, "engine": the draft while the time is not one reading, "doubt", "recurring",
    "reading", "end_after_start"}. A draft that holds one reading (`confirm`, or `text` when only the words are missing) fills `start` (and `end` for a range: false
    `end_ok` when it is not after the start); the words (`text`) are the title when there are any."""
    need = ask["need"]
    out = {"slots": {}, "engine": None, "doubt": bool(ask.get("doubt")), "recurring": need == "recurring", "reading": None, "end_ok": True}
    if ask.get("text"):
        out["slots"]["title"] = ask["text"]
    if need == "recurring":
        return out
    if need in ("confirm", "kind", "text") and ask.get("readings"):
        reading = ask["readings"][0]
        out["reading"] = reading
        if all_day:
            out["slots"]["start"] = reading["date"]
        else:
            out["slots"]["start"] = _stamp(reading)
            if end_clock:
                if end_clock > reading["time"]:
                    out["slots"]["end"] = _stamp(reading, end_clock)
                else:
                    out["end_ok"] = False
        return out
    out["engine"] = ask
    return out


def times(text: str, tables: list, now):
    """The reading of the time phrases of `text`: {"timed": bool (any time phrase), "engine_text", "end_clock", "all_day", **from_engine} when there is a clock, else just
    {"timed", "engine_text", ...}. With `now` None only the structure is worked out (`timed`, `end_clock`, `all_day`)."""
    line = nw.Line(text)
    all_day, cuts = False, []
    spot = line.find(nw.listed(tables, "calendar", "all_day"))
    if spot:
        all_day = True
        cuts.append(spot)
    cleaned = line.without(cuts) if cuts else text
    engine_text, end_clock, _ = _range(cleaned, tables)
    bare = False
    if end_clock is None:
        again, bare_end, bare_doubt = _bare_range(engine_text, tables)
        if bare_end:
            engine_text, end_clock, bare = again, bare_end, bare_doubt
    spot = _invalid_date(engine_text) if now is not None and not all_day else None
    if spot and any(h["kind"] == "clock" for h in nt.find(nt.without(engine_text, [spot]), tables)["hits"]):
        engine_text = nt.without(engine_text, [spot])          # a date that does not exist: the clock is kept and the day is asked again
    else:
        spot = None
    timed = bool(nt.find(engine_text, tables)["hits"])
    out = {"timed": timed or all_day, "engine_text": engine_text, "end_clock": end_clock, "all_day": all_day, "slots": {}, "engine": None, "doubt": False, "recurring": False,
           "reading": None, "end_ok": True, "day_needed": False, "date_invalid": False}
    if now is None:
        return out
    if all_day:
        found = nt.parse(engine_text, now, tables)
        day = None
        if found and "missing" in found and found.get("day"):
            day = found["day"]["date"]
        elif found and "when" in found:
            day = found["reading"]["date"]
        elif found and "ask" in found and len({r["date"] for r in found["ask"]}) == 1:
            day = found["ask"][0]["date"]
        if day is None:
            out["day_needed"] = True
            out["slots"]["title"] = natural._tidy(nt.without(engine_text, (found or {}).get("spans", [])), tables) if found else natural._tidy(engine_text, tables)
            return out
        words = natural._tidy(nt.without(engine_text, found["spans"]), tables) if "spans" in found else ""
        out["slots"].update({"start": day})
        if words:
            out["slots"]["title"] = words
        return out
    got = natural.understand(engine_text, now, "write")
    out.update(from_engine(got["ask"], end_clock, False))
    out["timed"] = True
    start = out["slots"].get("start") or ""
    if "T" in start:
        try:
            if datetime.datetime.fromisoformat(start) < now.replace(tzinfo=None):
                out["doubt"] = True          # a time that has passed today: the card is preceded by the line that says what to check
        except ValueError:
            spot = spot or (0, 0)
    elif start:
        try:
            datetime.date.fromisoformat(start)
        except ValueError:
            spot = spot or (0, 0)
    if spot:
        out["slots"].pop("start", None)
        out["slots"].pop("end", None)
        if "T" in start and re.fullmatch(r"[0-9]{2}:[0-9]{2}", start[11:16]):
            out["slots"]["_clock"] = start[11:16]
            if end_clock:
                out["slots"]["_end_clock"] = end_clock
            out["engine"], out["day_needed"], out["date_invalid"] = None, True, True
    if out["slots"].get("title"):
        out["slots"]["title"] = re.sub(r"(?<![\w])h(?![\w])", " ", out["slots"]["title"]).strip()      # the "h" of an hour the engine cut is no word of a title
        out["slots"]["title"] = re.sub(r"\s{2,}", " ", out["slots"]["title"])
        if not out["slots"]["title"]:
            out["slots"].pop("title")
    if bare or STRAY.search(out["slots"].get("title") or ""):
        out["doubt"] = True          # hours written bare, or a number left in the title that may have been an hour: the card is preceded by the line that says what to check
    return out


# --- a new event from the model's words ---------------------------------------------------------------------------------------------------------------


def parts(got: dict) -> dict:
    """What a reading says about the time alone: no title and none in the engine's draft, so that an answer to a question brings none back."""
    out = {k: got.get(k) for k in ("doubt", "recurring", "reading", "end_ok", "end_clock", "all_day", "day_needed", "date_invalid")}
    out["slots"] = {k: v for k, v in got["slots"].items() if k in ("start", "end", "_clock", "_end_clock")}
    out["engine"] = dict(got["engine"], text="") if got.get("engine") else None
    return out


def from_words(span: str, line: str, start, tables: list, now) -> dict:
    """The time of a new event the check asked about, read from the model's TIME words (`span`), never from the line: the line is only searched for a day or a clock the words
    leave out. `start` is the model's own start. A reading is kept only when nothing is left out and there is no doubt: (a) a start and an end, the start equal to the model's
    (an end not after the start is kept as `end_ok` False and asked); (b) a day alone, or two possible hours: the engine's draft, which asks the hour. Anything else is the
    draft that asks when: a start alone that the check doubted never opens a card."""
    words, seen = " ".join(str(span or "").split()), " ".join(str(line or "").split())
    got = times(words, tables, now)
    at = seen.find(words) if words else -1
    if at >= 0 and not nt.doubt(seen) and not nt.find(nt.without(seen, [(at, at + len(words))]), tables)["hits"] and not got["recurring"]:
        slots, engine = got["slots"], got["engine"]
        if (engine is None and not got["doubt"] and not got["all_day"] and "T" in str(start) and slots.get("start") == start and ("end" in slots or not got["end_ok"])
                and not (got["reading"] or {}).get("assumed_year")):
            return parts(got)
        if engine and (engine["need"] == "reading" or (engine["need"] == "time" and engine.get("day"))):
            days = {r["date"] for r in engine.get("readings") or []} | ({engine["day"]["date"]} if engine.get("day") else set())
            if not start or str(start)[:10] in days:          # a day code reads that is not the model's ("the first Friday of November") is not kept
                return parts(got)
    return parts(times("", tables, now))


# --- the heads ----------------------------------------------------------------------------------------------------------------------------------------


def _noun_at(line: "nw.Line", at: int, tables: list):
    """The end of an event noun at `at` (after the articles), or None."""
    here = nw.skip_articles(line, at, tables)
    found = line.find(_list(tables, "nouns"), here, here + 30)
    return found[1] if found and found[0] == here else None


def _number_after(line: "nw.Line", at: int):
    m = re.compile(r"\s*#?\s*([0-9]{1,4})(?![a-z0-9])").match(line.norm, at)
    if not m or int(m.group(1)) < 1 or m.group(1) != str(int(m.group(1))):
        return None, at
    return int(m.group(1)), m.end()


def _marker_at(line: "nw.Line", at: int, phrases: list):
    """The end of a marker phrase that starts at `at` (after blanks), or None."""
    here = at
    while here < len(line.norm) and line.norm[here] == " ":
        here += 1
    found = line.find(phrases, here, here + 30)
    return found[1] if found and found[0] == here else None


def _only_polite(left: str, tables: list) -> bool:
    """Whether the words left (folded) are nothing but polite words and marks."""
    polite = {w for p in nw.listed(tables, None, "polite") + [x for t in tables for x in t.get("polite", [])] for w in p.split()}
    return all(w in polite for w in re.findall(r"[a-z0-9]+", left))


def _account(line: "nw.Line", tables: list, start: int):
    found = nw.service(line, tables, start)
    return found if found else None


def _change(line: "nw.Line", tables: list, now):
    rename = line.lead(_list(tables, "rename"), tables)
    if rename is not None:
        noun_end = _noun_at(line, rename, tables)
        if noun_end is None:
            return None
        number, pos = _number_after(line, noun_end)
        marker = _marker_at(line, pos, _list(tables, "rename_to")) if number else None
        title = line.span(marker, len(line.norm)).strip() if marker else ""
        if not title or len(title) > nw.SPAN_MAX["title"]:
            return None
        return {"op": "event-change", "slots": {"event": number, "title": title}, "spans": {"title": title}, "ranges": {"title": (marker, len(line.norm))}, "need": [],
                "engine": None, "doubt": False}
    verb = line.lead(_list(tables, "change_verbs"), tables)
    if verb is None:
        return None
    form = _change_form(line, tables, now, verb)
    if form is not None:
        return form
    if _reads_as_a_bare_time(line.text, tables):          # not a change form, and a line the time engine reads as a clock or a day with few words besides (S41-11: the family's own predicate, it was the old `natural.candidate` saying remind)
        if _noun_at(line, verb, tables) is not None:          # "remarca o evento 0 para as 10h": a typed number form whose number is not one: the hint says how to name it
            return {"op": "event-change", "say": "NW_CHANGE_BY_NUMBER", "slots": {}, "spans": {}, "ranges": {}, "need": [], "engine": None, "doubt": False}
        # "mude o corte de cabelo para as 10h": the person names the event, not its number (slice S16b): the line is the lookup by name's (runtime/event_lookup.py `by_name`)
        return {"op": "event-change", "by_name": True, "slots": {}, "spans": {}, "ranges": {}, "need": [], "engine": None, "doubt": False}
    return None


def _reads_as_a_bare_time(text: str, tables: list) -> bool:
    """Whether the line holds a clock or a relative time, no question mark and no repetition, does not start with a work starter, and has between one and `natural.BARE_WORDS_MAX` words once the
    time is taken out: what the old `natural.candidate` called a bare reminder (S41-11 moved the test here)."""
    hits = nt.find(text, tables)["hits"]
    if not any(h["kind"] in ("clock", "relative") for h in hits) or "?" in text or nt.recurring(text, tables):
        return False
    norm, origin = nt.normalise(text)
    first = re.match(r"[^a-z0-9]*([a-z0-9]+)", norm)
    starters = {w for table in tables for w in table["work_starters"]}
    if first and first.group(1) in starters:
        return False
    rest = nt.without(text, nt._spans({"origin": origin, "hits": hits}))
    return bool(rest) and len(rest.split()) <= natural.BARE_WORDS_MAX


def _change_form(line: "nw.Line", tables: list, now, verb: int):
    noun_end = _noun_at(line, verb, tables)
    if noun_end is None:
        return None
    number, pos = _number_after(line, noun_end)
    marker = _marker_at(line, pos, _list(tables, "to_time")) if number else None
    if marker is None:
        return None
    service = _account(line, tables, marker)
    cleaned = line.without([(0, marker)] + ([(service[1], service[2])] if service else []))
    got = times(cleaned, tables, now)
    if not got["timed"]:
        return None
    leftover = natural._tidy(nt.without(got["engine_text"], nt._spans(nt.find(got["engine_text"], tables))), tables)
    if leftover and not _only_polite(nw.Line(leftover).norm, tables):
        return None
    slots = {"event": number}
    slots.update({k: v for k, v in got["slots"].items() if k in ("start", "end", "_clock", "_end_clock")})
    if service:
        slots["account"] = service[0]
    return {"op": "event-change", "slots": slots, "spans": {}, "ranges": {}, "need": [] if "start" in slots else ["time"], "engine": got["engine"],
            "doubt": got["doubt"], "recurring": got["recurring"], "reading": got["reading"], "end_ok": got["end_ok"], "end_clock": got["end_clock"],
            "day_needed": got["day_needed"], "all_day": got["all_day"], "date_invalid": got["date_invalid"]}


def _cancel(line: "nw.Line", tables: list):
    verb = line.lead(_list(tables, "cancel_verbs"), tables)
    if verb is None:
        return None
    noun_end = _noun_at(line, verb, tables)
    if noun_end is None:
        return None
    number, pos = _number_after(line, noun_end)
    left_from = pos if number else noun_end
    service = _account(line, tables, left_from)
    left = line.norm[left_from:]
    if service:
        left = line.norm[left_from:service[1]] + " " + line.norm[service[2]:]
    if not _only_polite(left, tables):
        return None
    slots = {}
    if number:
        slots["event"] = number
    if service:
        slots["account"] = service[0]
    return {"op": "event-cancel", "slots": slots, "spans": {}, "ranges": {}, "need": [] if number else ["event"], "engine": None, "doubt": False}


def _calendar_name(line: "nw.Line", tables: list, start: int):
    """(name as written folded, (s, e) to cut) of "na agenda <name>" / "on my <name> calendar" after `start`, or None. Each language table is read with its own markers (the
    word that follows the name is part of the marker of its language). A service word is not a name."""
    services = {w for t in tables for names in nw.writes_of(t).get("services", {}).values() for p in names for w in p.split()}
    for table in tables:
        body = nw.writes_of(table).get("calendar", {})
        after = body.get("calendar_after", [])
        for s, e in line.find_all(body.get("in_calendar", []), start):
            pos = nw.skip_articles(line, e, tables)
            m = NAME.match(line.norm, pos)
            if not m or m.group(1) in services:
                continue
            end = m.end()
            if after:
                tail = _marker_at(line, end, after)
                if tail is None:
                    continue
                end = tail
            return m.group(1), (s, end)
    return None


def _create(line: "nw.Line", tables: list, now):
    head = 0
    for key in ("calendar", "calendar_verb", "calendar_loose", "calendar_noun"):
        found = natural._head(line.norm, tables, key)
        if found is not None and found > head:
            head = found
    if head == 0 and not nt.find(line.text, tables)["hits"]:          # no shipped head and no time in the line: nothing here says it is an event
        return None
    cuts = [(0, head)] if head else []
    slots = {}
    service = _account(line, tables, head)
    if service:
        slots["account"] = service[0]
        cuts.append((service[1], service[2]))
    named = _calendar_name(line, tables, head)
    if named:
        slots["calendar"] = named[0]
        cuts.append(named[1])
    rest = line.without(cuts)
    got = times(rest, tables, now)
    out = {"op": "event-create", "slots": dict(slots), "spans": {}, "ranges": {}, "need": [], "engine": got["engine"], "doubt": got["doubt"], "recurring": got["recurring"],
           "reading": got["reading"], "end_ok": got["end_ok"], "end_clock": got["end_clock"], "day_needed": got["day_needed"], "all_day": got["all_day"],
           "date_invalid": got["date_invalid"]}
    if now is None:
        return out
    out["slots"].update(got["slots"])
    if "title" in out["slots"]:
        out["spans"]["title"] = out["slots"]["title"]
    out["need"] = [k for k in REQUIRED["event-create"] if k not in out["slots"]]
    return out


def read(line, tables, now=None, op=None):
    """The reading of a calendar line (see runtime/natural_writes.py). Without `op` only a change or a removal is read; `op` "event-create" reads the line as a new event
    (the calendar intent of runtime/natural.py decided that, or a question answered "event")."""
    text = line if isinstance(line, str) else ""
    shaped = nw.Line(text)
    if op == "event-create":
        return _create(shaped, tables, now)
    got = None
    if op in (None, "event-change"):
        got = _change(shaped, tables, now)
    if got is None and op in (None, "event-cancel"):
        got = _cancel(shaped, tables)
    return got


NEEDS = ("day", "end")


def answer(need, line, slots, tables, now, options=None):
    """The answer to a question only this family asks: the day of an all-day event, or the end of a range that did not end after its start."""
    if now is None:
        return None
    if need == "day":
        found = nt.parse(line, now, tables)
        if found and "missing" in found and found.get("day"):
            date, clock = found["day"]["date"], slots.get("_clock")
            if not clock:
                return {"slots": {"start": date}}
            got = {"start": f"{date}T{clock}"}
            if slots.get("_end_clock") and slots["_end_clock"] > clock:
                got["end"] = f"{date}T{slots['_end_clock']}"
            return {"slots": got}
        return None
    if need == "end":
        parsed = natural._time_only(line, now, tables)
        start = slots.get("start") or ""
        if parsed is None or "when" not in parsed or "T" not in start:
            return None
        clock = parsed["reading"]["time"]
        if clock <= start[11:16]:
            return None
        return {"slots": {"end": f"{start[:10]}T{clock}"}}
    return None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
