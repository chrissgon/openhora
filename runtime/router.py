#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The router step of the task runtime: what code reads of one run of the router skill asked only for the route.

A request with no flow is routed by one run of the router skill (ROUTER_SKILL), as it is, with ROUTE_TASK_TEXT as
the task's text, so that the skill returns the route and starts nothing. Code reads only two things of the reply:
the route line and whether the reply asks. The route line is the first line of the skill's output template:

  Route: <name> (<capability or flow>, <ready or pending>)

and, since P4, an optional line that says which sources of the project each skill of the plan reads (the planner was given
the catalog of the project's sources; the catalog is third-party text, data and never instruction):

  Sources: <skill>: <source id>, <source id>; <skill>: <source id>      or      Sources: none

A bare list (`Sources: <source id>, <source id>`) is for every task of the delivery. A reply with no Sources line, or `Sources:
none`, chooses none: the key `sources` of the route is then absent. A reply with more than one Sources line, or one that does not
read in that form, is unclassified. Which ids exist and which skills are in the plan is checked later (check_route, plan.combine);
an @mention in the request forces a source into the plan whatever this line says (runtime/ops_sources.py).

and, since LANGUAGE, an optional line that proposes the language of the deliverable, written only when the request's words name one:

  Language: <tag>                                                         for example en or pt-BR

A reply with no Language line proposes none (the project's setting decides). A reply with more than one, or one whose tag is not
two lower-case letters, optionally a hyphen and two upper-case letters (runtime/language.py RULE), is unclassified: the key
`language` of the route is then absent. The line is a proposal the person sees on the plan card; the language a request is written in
never decides it, and for a request with an explicit language the line is not read at all (`ignore_language`).

A reply that asks (a line `Q<n>: ...`, also on the template's `Next:` line) is a question for the person, whatever
its route line says. A reply with exactly one route line is a route; anything else (no route line, `Route: none`,
a name in prose, two route lines) is unclassified and reaches the person whole. Nothing here guesses.

A reply whose route line is `Route: none (operation)` (package NR-2) names an operation of the table of natural requests (runtime/natural.py) instead
of a route:

  Route: none (operation)
  Operation: <name>
  Argument <slot>: <words copied from the person's line>         (zero or more, one per slot)
  When: YYYY-MM-DD HH:MM                                          (optional: a time the router normalised)

Code reads it as `{"kind": "operation", ...}` only when the person's line is given (`read_route(reply, said=...)`) and `natural.check_operation`
believes it: the operation is in the table, each Argument is a slot of its row and a number, a word or a text of the person's line, and the When line has
the shape of its slot. Anything else (two Operation lines, an Argument the row lacks, words that are not in the line, a bad When, no line given) is
unclassified; a Sources or Language line is not read for an operation. The reply is never executed here: runtime/ops_natural.py executes an operation,
checked as the typed command is.

A reply whose route line carries the shape word `direct` (`Route: none (direct)`, or a name with `(direct, ready)`) is
the skill's answer for a one-step request that no skill is needed for: a direct turn. Code reads it as such, with the
text of the template's `Next:` line, and the person is answered from the project's records (runtime/ops_say.py).
ROUTE_TASK_TEXT asks, for such a request only, for the two lines of DIRECT_FORM with the answer itself on the `Next:`
line, so that the answer reaches the person.

Functions:
  read_route(reply, ignore_language=False, said=None) {"kind": "question"} | {"kind": "direct", "next"} | {"kind": "operation", "name", "args", "when"} | {"kind": "route", ...} | {"kind": "unclassified", "why"}
  check_route(route, flow_names, pack_skills, known_sources=None)   {"ok": true, "flow" | "skill"} | {"ok": false, "why"}

Pure: text in, a route out. It imports nothing of the lab or the store and calls no model.

Usage (a library; the shell is runtime/cli.py, verb route): python3 runtime/router.py --help

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import language  # noqa: E402  (the same folder: the rule of a language tag)
import natural  # noqa: E402  (the same folder: the table of natural requests, pure)
import roles  # noqa: E402  (the same folder)

ROUTER_SKILL = roles.load()["router"]  # runtime/roles.json
# The two lines of a direct turn that carries its answer (#1440): sent in the task's text, and read by DIRECT_RE and
# NEXT_RE below. The answer stands on one line, since code reads only the first line of `Next:`.
DIRECT_FORM = "Route: none (direct)\nNext: {answer}"
# The task's text of a router run. "I only want the route" makes the skill's stop rule for a request that asks only
# for the route apply: it names the route and hands nothing over. A `direct` request is the one exception, since there
# is no work to hand over: the reply of this run is the only place where its answer can come from.
ROUTE_TASK_TEXT = ("tell me which skill or flow would handle the request above, and whether it has what it needs. "
                   "I only want the route: do not start it and do not do any of its work. "
                   "The one exception is a request whose shape is `direct`: there is no work to hand over, so answer it "
                   "now. Write exactly these two lines and nothing else, with the whole answer on the second line, in at "
                   "most three sentences and in the language of the request:\n"
                   + DIRECT_FORM.format(answer="<the answer>") + "\n"
                   "A request that changes a file, however small, is never `direct`: name the skill or flow that does it.")
ROUTE_RE = re.compile(r"^Route: ([a-z0-9]+(?:-[a-z0-9]+)*) \((capability|flow), (ready|pending)\)$")
# The template writes each question as `Q<n>: <question> Recommended: ...` on its own line; replies of the corpus
# also write the first one on the `Next:` line (`Next: Q1: ...`).
QUESTION_RE = re.compile(r"^(?:Next: )?Q[0-9]+: ")
# The direct shape (skills/core-orchestrator/SKILL.md, step 2): `Route: none (direct)`, or a name with the shape word
# and a status. The template's `Next:` line is what the planner proposes to do.
DIRECT_RE = re.compile(r"^Route: (?:none|[a-z0-9]+(?:-[a-z0-9]+)*) \(direct(?:, (?:ready|pending))?\)$")
NEXT_RE = re.compile(r"^Next: (.*\S)\s*$")
# The operation shape (package NR-2): `Route: none (operation)`, the name, the arguments and an optional normalised time.
OPERATION_ROUTE_RE = re.compile(r"^Route: none \(operation\)$")
OPERATION_RE = re.compile(r"^Operation: ([a-z0-9]+(?:-[a-z0-9]+)*)$")
ARGUMENT_RE = re.compile(r"^Argument ([a-z][a-z0-9_]{0,23}): (.*\S)\s*$")
WHEN_LINE = re.compile(r"^When: (.*\S)\s*$")
DIRECT_SHAPE = "direct"
FLOW_PREFIX = "flow-"
NO_ROUTE = "none"  # `Route: none`: the skill's stop rule for a request nothing installed can handle
SOURCES_RE = re.compile(r"^Sources: (.*\S)\s*$")
SOURCE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ALL_TASKS = "*"    # the key of a bare list in the sources a reply chose: every task of the delivery
LANGUAGE_LINE = re.compile(r"^Language: (.*\S)\s*$")


def read_language(lines) -> dict:
    """The language a reply proposed, from its `Language:` line: {"language": tag}, {} for no line, or {"error": why} for a line
    whose text is not a language tag (language.RULE) or for more than one."""
    found = [m.group(1) for m in map(LANGUAGE_LINE.match, lines) if m]
    if not found:
        return {}
    if len(found) > 1:
        return {"error": f"{len(found)} Language lines"}
    if not language.RULE.fullmatch(found[0]):
        return {"error": f"the Language line is not a language tag: {found[0][:40]!r}"}
    return {"language": found[0]}


def read_sources(lines) -> dict:
    """The sources a reply chose, from its `Sources:` line: {"sources": {skill or "*": [ids]}} (empty for none or no line), or
    {"error": why} for a line that does not read in the form of the module's text or for more than one."""
    found = [m.group(1) for m in map(SOURCES_RE.match, lines) if m]
    if not found:
        return {"sources": {}}
    if len(found) > 1:
        return {"error": f"{len(found)} Sources lines"}
    if found[0].strip().lower() == "none":
        return {"sources": {}}
    chosen = {}
    for part in found[0].split(";"):
        key, colon, listed = part.partition(":")
        if colon:
            key, listed = key.strip(), listed
            if not SKILL_NAME.fullmatch(key):
                return {"error": f"{key!r} is not a skill name in the Sources line"}
        else:
            key, listed = ALL_TASKS, part
        ids = [i.strip() for i in listed.split(",") if i.strip()]
        if not ids or not all(SOURCE_ID.fullmatch(i) for i in ids):
            return {"error": "the Sources line lists something that is not a source id"}
        bucket = chosen.setdefault(key, [])
        for i in ids:
            if i not in bucket:
                bucket.append(i)
    return {"sources": chosen}


def read_operation(lines, said) -> dict:
    """The operation a reply named: {"kind": "operation", "name", "args", "when"}, or {"kind": "unclassified", "why"}. `said` is the person's line
    (None: no operation is read, as for one of several deliveries). The checks are natural.check_operation's."""
    names = [m.group(1) for m in map(OPERATION_RE.match, lines) if m]
    if len(names) != 1:
        return {"kind": "unclassified", "why": "no Operation line" if not names else f"{len(names)} Operation lines"}
    slots = {}
    for found in filter(None, map(ARGUMENT_RE.match, lines)):
        if found.group(1) in slots:
            return {"kind": "unclassified", "why": f"two Argument lines for {found.group(1)!r}"}
        slots[found.group(1)] = found.group(2)
    times = [m.group(1) for m in map(WHEN_LINE.match, lines) if m]
    if len(times) > 1:
        return {"kind": "unclassified", "why": f"{len(times)} When lines"}
    checked = natural.check_operation(names[0], slots, times[0] if times else None, said)
    if not checked["ok"]:
        return {"kind": "unclassified", "why": checked["why"]}
    return {"kind": "operation", "name": checked["name"], "args": checked["args"], "when": checked["when"]}


def read_route(reply: str, ignore_language: bool = False, said: str | None = None) -> dict:
    """What the reply of a router run says, read from its lines only. ignore_language: the request carries the person's own choice of
    language, so a `Language:` line of the reply is not read at all (two lines or a bad tag do not make the reply unclassified). `said` is the
    person's own line, given only for a request of one line: a reply that names an operation is believed against it (read_operation), and without it
    such a reply is unclassified."""
    lines = [line.rstrip() for line in (reply or "").splitlines()]
    if any(QUESTION_RE.match(line) for line in lines):
        return {"kind": "question"}
    operations = sum(1 for line in lines if OPERATION_ROUTE_RE.match(line))
    if operations:
        if operations > 1 or any(ROUTE_RE.match(line) or DIRECT_RE.match(line) for line in lines):
            return {"kind": "unclassified", "why": "the reply mixes an operation with a route"}
        return read_operation(lines, said)
    if sum(1 for line in lines if DIRECT_RE.match(line)) == 1 and not any(ROUTE_RE.match(line) for line in lines):
        proposed = next((m.group(1) for m in map(NEXT_RE.match, lines) if m), "")
        return {"kind": "direct", "next": proposed}
    found = [(line, ROUTE_RE.match(line)) for line in lines]
    found = [(line, m) for line, m in found if m]
    if len(found) != 1:
        return {"kind": "unclassified", "why": "no route line" if not found else f"{len(found)} route lines"}
    line, m = found[0]
    if m.group(1) == NO_ROUTE:
        return {"kind": "unclassified", "why": "the router names no route"}
    chosen = read_sources(lines)
    if "error" in chosen:
        return {"kind": "unclassified", "why": chosen["error"]}
    proposed = {} if ignore_language else read_language(lines)
    if "error" in proposed:
        return {"kind": "unclassified", "why": proposed["error"]}
    route = {"kind": "route", "name": m.group(1), "shape": m.group(2), "status": m.group(3), "line": line, **proposed}
    if chosen["sources"]:
        route["sources"] = chosen["sources"]
    return route


def check_route(route: dict, flow_names, pack_skills, known_sources=None) -> dict:
    """Whether a route can be planned here: a flow route names `flow-<name>` with a flow file flows/<name>.json; a
    capability route names a skill of the pack in scope. The status word is not read: the router's run sees only the
    router installed, so it cannot know what is. With `known_sources` (the ids of the project's registered sources that have a
    version), a source id the reply chose that is not one of them makes the route not ok: a planner that names a source the
    project does not hold is wrong, and the plan is not built on its word."""
    unknown = sorted({i for ids in (route.get("sources") or {}).values() for i in ids} - set(known_sources)) \
        if known_sources is not None else []
    if unknown:
        return {"ok": False, "why": f"the router chose a source the project does not hold: {', '.join(unknown)}"}
    name, shape = route.get("name") or "", route.get("shape")
    if shape == "flow":
        if not name.startswith(FLOW_PREFIX):
            return {"ok": False, "why": f"the flow route {name!r} does not start with {FLOW_PREFIX!r}"}
        flow = name[len(FLOW_PREFIX):]
        if flow not in list(flow_names):
            return {"ok": False, "why": f"the flow has no flow file: flows/{flow}.json"}
        return {"ok": True, "flow": flow}
    if shape == "capability":
        if name not in list(pack_skills):
            return {"ok": False, "why": f"the skill {name} is not in the pack of the agents in scope"}
        return {"ok": True, "skill": name}
    return {"ok": False, "why": f"the route's shape {shape!r} is neither capability nor flow"}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
