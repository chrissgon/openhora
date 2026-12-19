#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The step kind `design-decision`: once every image post of the week is approved, it records the week's image direction as decided in the week's design results (package PB23).

Two forms.
- The flow form `{"week": "YYYY-Www"}` defers: through the service `design_decision` it adds, to its own request, one task of this kind in the record form
  `{"week", "record": true}`. That task depends on the `week-post` task of every post the week's attach step attached. Then it ends `done`.
- The record form runs only when the store has made it ready, which is when every one of those tasks is `done`, each done only on the approval of its post's exact hash.
  It asks the service again that every task it depends on is a done `week-post`. It reads the direction from the brief's `- Direction: chosen: <name>` line
  (docs/design/briefs/social-<week>.md). It replaces the results document's (docs/design/results/social-<week>.md) one `- Decision: pending` line with
  `- Decision: <name> (approved per post, <YYYY-MM-DD>)`. The date is the machine's local date of the engine's clock, which is what `date +%F` prints.
  It writes nothing else.

What ends without a write.
- No image post attached: result `no_image_posts`.
- An attached post that has no `week-post` task (`prepare-week` refused it): `not_offered`. The decision stays pending, for the person.

The one writer of the `Decision:` line that follows several approvals: each `week-post` task is done only on the approval of its post's hash, and this task is ready only
when all of them are. It has no gate of its own. The kind is `unattended`.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import steps  # noqa: E402

NAME = "design-decision"
STEP = "decide"
WEEK = re.compile(r"\d{4}-W(0[1-9]|[1-4]\d|5[0-3])")
BRIEF = "docs/design/briefs/social-{week}.md"
RESULTS = "docs/design/results/social-{week}.md"
DOC_MAX = 256 * 1024
DIRECTION = re.compile(r"^- Direction: chosen: ([^,\n|]{1,80}?)(?:, round \d+)?[ \t]*$", re.M)
PENDING = re.compile(r"^- Decision: pending[ \t]*$", re.M)
ANY_DECISION = re.compile(r"^- Decision:", re.M)
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def check(args) -> dict:
    """The arguments of a design-decision, checked: `{"week"}` or `{"week", "record": true}`."""
    if not isinstance(args, dict) or set(args) not in ({"week"}, {"week", "record"}):
        raise steps.StepFailure("bad_args", "args", "", "give the week, and nothing else")
    if "record" in args and args["record"] is not True:
        raise steps.StepFailure("bad_args", "args", "", "give the week, and nothing else")
    if not isinstance(args["week"], str) or not WEEK.fullmatch(args["week"]):
        raise steps.StepFailure("bad_args", "week", "", "give the week as YYYY-Www")
    out = {"week": args["week"]}
    if args.get("record"):
        out["record"] = True
    return out


def direction_of(brief_text: str) -> str:
    """The direction the brief records as chosen: exactly one `- Direction: chosen: <name>` line, the name stripped, not empty, no control character; else ValueError."""
    found = DIRECTION.findall(brief_text)
    if len(found) != 1:
        raise ValueError("direction")
    name = found[0].strip()
    if not name or CONTROL.search(name):
        raise ValueError("direction")
    return name


def with_decision(results_text: str, name: str, date: str) -> str:
    """The results text with its one `- Decision: pending` line replaced by the decided line. ValueError `decided` when another Decision line is there,
    `missing` when none is; the text unchanged when the decided line is already there."""
    line = f"- Decision: {name} (approved per post, {date})"
    pending = PENDING.findall(results_text)
    if len(pending) == 1:
        return PENDING.sub(lambda _m: line, results_text, count=1)
    if len(pending) > 1:
        raise ValueError("decided")
    if not ANY_DECISION.search(results_text):
        raise ValueError("missing")
    if any(l.rstrip() == line for l in results_text.split("\n") if ANY_DECISION.match(l)):
        return results_text
    raise ValueError("decided")


def _service(ctx: steps.Context):
    found = ctx.services.get("design_decision")
    if found is None:
        raise steps.StepFailure("service_missing", "design_decision")
    return found


def _text(ctx: steps.Context, rel: str, what: str) -> str:
    try:
        raw = steps.read_file(ctx, rel, DOC_MAX)
    except steps.StepFailure as e:
        if e.code == "missing":
            raise steps.StepFailure(f"{what}_missing", what, "", "") from None
        raise
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise steps.StepFailure(f"{what}_not_text", what, "", "") from None


def _decide(ctx: steps.Context, state: dict) -> dict:
    service = _service(ctx)
    if not ctx.args.get("record"):
        return service.add_record(ctx.task_id)
    if not service.approved(ctx.task_id):
        raise steps.StepFailure("not_approved", "depends_on")
    week = ctx.args["week"]
    brief = _text(ctx, BRIEF.format(week=week), "brief")
    results = _text(ctx, RESULTS.format(week=week), "results")
    try:
        name = direction_of(brief)
    except ValueError:
        raise steps.StepFailure("direction_unreadable", "brief") from None
    date = datetime.datetime.fromisoformat(ctx.now().replace("Z", "+00:00")).astimezone().date().isoformat()
    try:
        changed = with_decision(results, name, date)
    except ValueError as e:
        if str(e) == "decided":
            return {"written": False, "why": "already_decided"}
        raise steps.StepFailure("decision_line_missing", "results") from None
    if changed != results:
        steps.write_file(ctx, RESULTS.format(week=week), changed.encode("utf-8"))
    return {"written": changed != results, "why": "recorded" if changed != results else "unchanged", "date": date}


KIND = steps.register(steps.Kind(
    name=NAME,
    order=(STEP,),
    executors={STEP: _decide},
    footprint=lambda args: (RESULTS.format(week=args["week"]),) if args.get("record") else (),
    check=check,
    unattended=True,
))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
