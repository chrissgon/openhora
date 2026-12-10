#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The document of a week's topics, and the pure edits that approving it makes; nothing here reads a file, opens a store or calls a provider, so
the step kind `topics-card` (runtime/step_topics_card.py) imports it and not the effect module, as runtime/deliver_document.py is for `deliver`.
The effect module (runtime/effect_topics.py) is the only code that writes the two files.

What the step reads is the calendar `mkt-content-plan` writes (docs/marketing/calendar.md): a header line `- Status: proposed | topics approved (<date>)`
and, for each week, a table whose rows are `| # | When | Pillar | Language | Topic | Serves | Material and source | Approval | Content | Status |`, the
status being the last cell. What approving writes is what that skill's step 9 writes, in the same formats and no more:

  1. each approved slot's status cell, `proposed` -> `topic-approved`;
  2. the calendar's header, `- Status: topics approved (<date>)`;
  3. the state file's row of the calendar (docs/workbench/state.md, `## Artifacts`): the status cell `approved` and the updated cell the date;
  4. one line in the state file's `## Decisions`: `- <date>: Topics approved for calendar rows <n, n>. (mkt-content-plan, approved by user)`.

The document, every key present: `effect` ("topics"), `version` (1), `task` (the step task that prepared it), `week` (the Monday, `YYYY-MM-DD`, of the
week of the slots offered: only a label for the person), `calendar` (`path`, and `sha256` of the calendar's bytes the topics were read from), `state`
(`path`), `slots` (what the person approves: `n`, `when`, `pillar`, `language`, `topic`, `material`, each one line) and `left_out` (the rows still
`proposed` that have no topic yet: they stay as they are). The date is not in the document: it is the day of the approval, read at that moment.

  parse_calendar(text)                 {"slots": [...], "header": line index or None}; ValueError when a row is not a slot row of ten cells
  approve_calendar(text, rows, date)   the calendar with those rows `topic-approved` and the header set
  calendar_applied(text, doc)          whether the calendar is what approving the document makes it, field by field (a replay after a half write)
  approve_state(text, rows, date)      the state file with its calendar row `approved` and the decision recorded; ValueError without that row
  state_applied(text, rows)            whether the row is `approved` and the decision is recorded already
  build / check / title / body / describe / summary / on_cards / decision_line

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import re
import sys

WORD = "topics"
VERSION = 1
CALENDAR = "docs/marketing/calendar.md"
STATE = "docs/workbench/state.md"
PROPOSED, APPROVED = "proposed", "topic-approved"
KEYS = ("calendar", "effect", "left_out", "slots", "state", "task", "version", "week")
SLOT_KEYS = ("language", "material", "n", "pillar", "topic", "when")
CELLS = 10          # the columns of a slot row (the template of mkt-content-plan)
SLOTS_MAX = 60
FIELD_MAX = 400
WEEK = re.compile(r"\d{4}-\d{2}-\d{2}")
SHA = re.compile(r"[0-9a-f]{64}")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
HEADER = re.compile(r"^(- [^:\n]+:\s*)(proposed|topics approved \([^)\n]*\))(\s*)$")
ROW = re.compile(r"^\s*\|.*\|\s*$")
TITLE = "Approve the week's topics"
CLOSING = ("Approving sets these slots to topic-approved, the calendar header to topics approved with the day of the approval, the state file's row of the "
           "calendar to approved, and records the decision. Nothing is published, and no post is written by this.")


def _cells(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_calendar(text: str) -> dict:
    """The slot rows of a calendar and the line index of its header status. A row that starts with a number and has not exactly ten cells is not
    readable (a topic holding a bar, or a table of another shape): ValueError, so that nothing is approved from a guess."""
    lines = text.splitlines()
    header = None
    for i, line in enumerate(lines):
        if line.startswith("## "):
            break
        if HEADER.match(line):
            header = i
            break
    slots = []
    for i, line in enumerate(lines):
        if not ROW.match(line):
            continue
        cells = _cells(line)
        if not cells or not cells[0].isdigit():
            continue
        if len(cells) != CELLS:
            raise ValueError("a slot row of the calendar has not the ten cells of the plan's template")
        slots.append({"line": i, "n": int(cells[0]), "when": cells[1], "pillar": cells[2], "language": cells[3], "topic": cells[4],
                      "material": cells[6], "status": cells[9]})
    return {"slots": slots, "header": header}


def day_of(when: str):
    """The date (`datetime.date`) a slot's `When` cell starts with (`YYYY-MM-DD`, the rest is the hour), or None."""
    found = WEEK.match(when or "")
    try:
        return datetime.date.fromisoformat(found.group(0)) if found else None
    except ValueError:
        return None


def monday_of_day(day) -> str:
    return (day - datetime.timedelta(days=day.weekday())).isoformat()


def proposed(text: str, today: str) -> tuple:
    """(slots with a topic, rows still proposed that have none, the Monday of their week or None), in the order of the calendar. Only the rows still
    `proposed` and dated `today` (`YYYY-MM-DD`) or later are taken, and of those only the week of the earliest date: a slot of an older week that nobody
    answered stays as it is, and a later week waits for its own run. ValueError for a proposed slot whose date is not one."""
    limit = datetime.date.fromisoformat(today)
    found = []
    for s in parse_calendar(text)["slots"]:
        if s["status"] != PROPOSED:
            continue
        day = day_of(s["when"])
        if day is None:
            raise ValueError("a proposed slot has no date")
        if day >= limit:
            found.append((s, day))
    if not found:
        return [], [], None
    week = monday_of_day(min(day for _, day in found))
    found = [s for s, day in found if monday_of_day(day) == week]
    return [s for s in found if s["topic"]], [s["n"] for s in found if not s["topic"]], week


def approve_calendar(text: str, rows, date: str) -> str:
    """The calendar with the rows approved and the header set. ValueError when a row is missing or not `proposed`, or the header is not there."""
    parsed = parse_calendar(text)
    by_n = {s["n"]: s for s in parsed["slots"]}
    lines = text.splitlines(keepends=True)
    for n in rows:
        slot = by_n.get(n)
        if slot is None or slot["status"] != PROPOSED:
            raise ValueError("a row to approve is not a proposed slot of the calendar")
        lines[slot["line"]] = re.sub(r"\|\s*proposed\s*\|(\s*)$", rf"| {APPROVED} |\1", lines[slot["line"]], count=1)
    if parsed["header"] is None:
        raise ValueError("the calendar has no status line in its header")
    made = HEADER.match(lines[parsed["header"]].rstrip("\r\n"))
    ending = lines[parsed["header"]][len(lines[parsed["header"]].rstrip("\r\n")):]
    lines[parsed["header"]] = f"{made.group(1)}topics approved ({date}){ending}"
    return "".join(lines)


def calendar_applied(text: str, doc: dict) -> bool:
    """Whether the calendar is what approving the document's slots makes it: every slot of the document is in the calendar with the same `when`, pillar,
    language, topic and material, its status `topic-approved`, and the header reads `topics approved`. A replay after a half write is that and nothing
    less: rows someone else approved, or a topic edited since the card, are not."""
    parsed = parse_calendar(text)
    by_n = {s["n"]: s for s in parsed["slots"]}
    if parsed["header"] is None or "topics approved" not in text.splitlines()[parsed["header"]]:
        return False
    for slot in doc["slots"]:
        found = by_n.get(slot["n"])
        if found is None or found["status"] != APPROVED or any(found[k] != slot[k] for k in SLOT_KEYS if k != "n"):
            return False
    return True


def rows_text(rows) -> str:
    return ", ".join(str(n) for n in rows)


def decision_line(rows, date: str) -> str:
    return f"- {date}: Topics approved for calendar rows {rows_text(rows)}. (mkt-content-plan, approved by user)"


def _state_row(lines: list):
    """The index of the Artifacts row of the calendar, or None: a table row whose first cell is the calendar's path."""
    for i, line in enumerate(lines):
        if ROW.match(line):
            cells = _cells(line)
            if len(cells) >= 4 and (cells[0] == CALENDAR or cells[0].startswith(CALENDAR + " ")):
                return i
    return None


def has_state_row(text: str) -> bool:
    return _state_row(text.splitlines()) is not None


def approve_state(text: str, rows, date: str) -> str:
    """The state file with the calendar's row `approved` (and its updated cell the date) and the decision under `## Decisions`. ValueError without the row."""
    lines = text.splitlines(keepends=True)
    at = _state_row([ln.rstrip("\r\n") for ln in lines])
    if at is None:
        raise ValueError("the state file has no row for the calendar")
    cells = _cells(lines[at])
    cells[2], cells[3] = "approved", date
    lines[at] = "| " + " | ".join(cells) + " |" + lines[at][len(lines[at].rstrip("\r\n")):]
    new = decision_line(rows, date) + "\n"
    heading = next((i for i, ln in enumerate(lines) if ln.rstrip() == "## Decisions"), None)
    if heading is None:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines += ["\n", "## Decisions\n", "\n", new]
        return "".join(lines)
    end = next((i for i in range(heading + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    last = heading
    for i in range(heading + 1, end):
        if lines[i].strip():
            last = i
    if not lines[last].endswith("\n"):
        lines[last] += "\n"
    if last == heading:
        lines.insert(last + 1, "\n")
        last += 1
    lines.insert(last + 1, new)
    return "".join(lines)


def state_applied(text: str, rows) -> bool:
    lines = text.splitlines()
    at = _state_row(lines)
    if at is None or _cells(lines[at])[2] != "approved":
        return False
    wanted = f"Topics approved for calendar rows {rows_text(rows)}. (mkt-content-plan, approved by user)"
    return any(ln.startswith("- ") and wanted in ln for ln in lines)


def _line(value, field: str) -> str:
    if not isinstance(value, str) or not value or len(value) > FIELD_MAX or CONTROL.search(value):
        raise ValueError(f"{field} is not one line of text")
    return value


def build(*, task, week: str, calendar_sha256: str, slots, left_out=()) -> dict:
    """The document, checked. `slots` are the parsed slot rows (with their `n`, `when`, `pillar`, `language`, `topic` and `material`)."""
    doc = {"effect": WORD, "version": VERSION, "task": task, "week": week, "calendar": {"path": CALENDAR, "sha256": calendar_sha256},
           "state": {"path": STATE}, "slots": [{k: s[k] for k in SLOT_KEYS} for s in slots], "left_out": list(left_out)}
    return check(doc)


def check(doc) -> dict:
    """The document, or ValueError: a document that is not well formed is never approved."""
    if not isinstance(doc, dict) or set(doc) != set(KEYS) or doc["effect"] != WORD or doc["version"] != VERSION:
        raise ValueError("not a topics document")
    if not isinstance(doc["task"], int) or isinstance(doc["task"], bool) or doc["task"] < 1:
        raise ValueError("task")
    if not isinstance(doc["week"], str) or not WEEK.fullmatch(doc["week"]):
        raise ValueError("week")
    if not isinstance(doc["calendar"], dict) or set(doc["calendar"]) != {"path", "sha256"} or doc["calendar"]["path"] != CALENDAR \
            or not isinstance(doc["calendar"]["sha256"], str) or not SHA.fullmatch(doc["calendar"]["sha256"]):
        raise ValueError("calendar")
    if doc["state"] != {"path": STATE}:
        raise ValueError("state")
    slots = doc["slots"]
    if not isinstance(slots, list) or not 1 <= len(slots) <= SLOTS_MAX:
        raise ValueError("slots")
    seen = set()
    for s in slots:
        if not isinstance(s, dict) or set(s) != set(SLOT_KEYS) or not isinstance(s["n"], int) or isinstance(s["n"], bool) or s["n"] < 1 or s["n"] in seen:
            raise ValueError("slot")
        seen.add(s["n"])
        for key in SLOT_KEYS:
            if key != "n":
                _line(s[key], key)
    left = doc["left_out"]
    if not isinstance(left, list) or len(left) > SLOTS_MAX or any(not isinstance(n, int) or isinstance(n, bool) or n < 1 or n in seen for n in left):
        raise ValueError("left_out")
    return doc


def rows_of(doc: dict) -> list:
    return [s["n"] for s in doc["slots"]]


def on_cards(doc) -> bool:
    """The whole decision fits a messaging card: every topic is text. (A very long week is cut by the card, which then says so and sends the person to the page.)"""
    return True


def title(doc: dict) -> str:
    return TITLE


def describe(doc: dict) -> str:
    return f"approve the topics of calendar rows {rows_text(rows_of(doc))} (week of {doc['week']})"


def summary(doc: dict) -> dict:
    """The closed facts a decision's payload records: words and numbers, never a topic."""
    return {"word": WORD, "week": doc["week"], "slots": len(doc["slots"]), "left_out": len(doc["left_out"]), "calendar_sha256": doc["calendar"]["sha256"]}


def body(doc: dict, digest: str) -> str:
    """What the person reads before approving: one line per topic (slot, pillar, topic, material), what is left out, the hash and what approving does."""
    lines = [f"Topics for the week of {doc['week']}, from {CALENDAR}:"]
    for s in doc["slots"]:
        lines.append(f"{s['n']}. {s['when']} | {s['pillar']} | {s['language']} | {s['topic']} | material: {s['material']}")
    if doc["left_out"]:
        lines.append(f"Not in this approval, they have no topic yet: rows {rows_text(doc['left_out'])}")
    lines.append(f"Topics document sha256 {digest}")
    lines.append(CLOSING)
    return "\n".join(lines)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
