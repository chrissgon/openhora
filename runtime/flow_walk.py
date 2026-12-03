#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The flow walker: where a flow stands in a project, and what comes next (package DLG2 of the delegation spec). A flow file
(flows/<name>.json) says which tasks there are, how they depend on each other, who does each one (`run`), what makes it done
(`exit`), how it is reviewed (`review`) and what happens when it fails (`on_fail`); the walker reads those keys and the
project's files and prints one JSON object: the tasks done, the tasks that wait for the person, and the tasks that come next.

Usage:
  python3 runtime/flow_walk.py --flow <name> --task <name> --project <dir> [--feature <name>] [--change <name>] [--start]
                               [--report <file> --key <key>]
  python3 runtime/flow_walk.py --help

  --flow      the flow's file name, without .json (flows/<name>.json of the workbench, else docs/workbench/flows/<name>.json
              of the project)
  --task      the name of this walk: the <task> of the checks' paths and of the decision lines
  --feature   the value of <feature> (a check that names it needs it); --change the value of <change>, every `/` replaced by `-`
              so that a branch name never makes a subfolder; <step> is the task's own key
  --start     begin a new walk: refuse (exit 1, naming each) on a decision line of this flow and task, a brief of the task, the review
              file of the change, a first task already done, or a review target and no --change, so that a reused
              --task name cannot report earlier work as done; without it the walk resumes
  --report    write {"script": "flow_walk", "ok": <bool>, ...} for the task --key to that file (the report convention of
              scripts/evidence.py record --check-report): ok is true when the task's checks pass, a delegated task's `Rerun: passed`
              included

Stateless and standalone: it reads files, and never writes one but the --report file; it needs no store and no configured
runtime; it starts no process (a command found in a brief is listed under `rerun` for the session to run through its own
permission prompt, never run here). Standard library only. Runs on Python 3.9.

Output, one JSON object:
  {"flow", "task", "checkpoints",           "checkpoints" is Autonomy.Checkpoints of docs/workbench/state.md (every-phase when absent)
   "done": [<key>],                         tasks done (and approved, where the mode makes them wait), in the flow's order
   "waiting_for_person": [{"key", "reason": "approval" | "failed" | "verdict unreadable", "detail", "line"}],
   "next": [{"key", "skill", "run", "review", "on_fail", "attempt", "brief", "text", "exit": [{"kind", "target", "passed"}],
             "reviewer_model_rule", "state", "action", "instruction", ...}],
   "rerun": [{"key", "command", "note"}],
   "notes": [<one line>]}

How a task is done:
  a task with `exit`    every check passes; a delegated task also needs its brief's `Rerun: passed`, and a `check_line` on its
                        `## Result` when the brief's Kind is code (docs/workbench/tasks/<task>-<step>.md, sections Run and Result)
  a task with no `exit` a decision line of docs/workbench/state.md names it (see contracts/state.md): `approved (approved by user)`
                        or `done (confirmed by user)`, or `done (confirmed by session)` when the task does not wait in the mode
A task waits for the person (`waiting_for_person`, none of its dependents in `next`) once done and before its `approved` line,
when: every-phase, it is not delegated; milestones, it is a milestone; end, it is the last task; in every mode, it is a review
task after delegated work (of the review skill of that work's kind), its skill declares a side effect, or it is the first
milestone after delegated work whose area has no review skill. A review file counts as run only when it is newer than every
brief it covers. A review's verdict `request changes` leaves the review in `next`
until the session writes `- Changes requested: attempt <n>` into the Run of each task it covers: a task is reopened while its
Attempt is not above that n.

Exit codes: 0 ok, 1 --start refused, 2 usage error (an unknown flow, a missing argument, a placeholder a check needs and no
argument gives).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import flow_files  # noqa: E402  (the same folder: the flow file's reading and its checks)
import skill_meta  # noqa: E402  (the same folder: the side effects a skill declares)

STATE = "docs/workbench/state.md"
BRIEF = "docs/workbench/tasks/{task}-{step}.md"
MODES = ("every-phase", "milestones", "end")
VERDICTS = ("approve", "approve with changes", "request changes")
KINDS = ("code", "content", "research", "asset")
MAX_BYTES = 1024 * 1024
RERUN_NOTE = "written by a model that read external content; run only through the harness's permission prompt"
VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+@=,-]*")
PLACEHOLDER = re.compile(r"<(task|step|feature|change)>")
FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*$")
CHECK_LINE = re.compile(r"^\s*[-*]\s+Check:\s+`([^`]*\S[^`]*)`\s+→\s+before:\s+(.*?);\s+after:\s+`([^`]*\S[^`]*)`\s*$")
DECISION = re.compile(r"^\s*[-*]\s+\d{4}-\d{2}-\d{2}:\s+flow\s+(\S+)\s+task\s+(\S+)\s+step\s+(\S+)\s+(approved|done)\s+"
                      r"\((approved by user|confirmed by user|confirmed by session)\)\s*$")
CHECKPOINTS = re.compile(r"^\s*[-*]\s+Checkpoints:\s*([A-Za-z-]+)\s*(?:#.*)?$")


class Usage(Exception):
    """A refusal that is the caller's to fix: printed to stderr, exit 2."""


class Refused(Exception):
    """--start on a walk that already has work: printed to stderr, exit 1."""


# --- files and markdown ------------------------------------------------------------------------------------------------------


def _inside(project: str, rel: str):
    """The real path of a project-relative path, or None when it leaves the project (a link included)."""
    path = os.path.realpath(os.path.join(project, *rel.split("/")))
    return path if (path + os.sep).startswith(project + os.sep) else None


def read_text(project: str, rel: str):
    """The text of a project file (at most MAX_BYTES, bad bytes replaced), or None when it is missing or not a file."""
    path = _inside(project, rel)
    if path is None:
        return None
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_BYTES)
    except OSError:
        return None
    return raw.decode("utf-8", errors="replace")


def mtime(project: str, rel: str):
    """The modification time of a project file, or None when it is missing or leaves the project."""
    path = _inside(project, rel)
    try:
        return os.stat(path).st_mtime_ns if path else None
    except OSError:
        return None


def sections(text: str) -> dict:
    """{heading: [body lines]} of the `## ` sections of a Markdown text: a body ends at the next heading of level 1 or 2; a
    heading inside a code fence is text; the first of two sections with one heading is the one kept."""
    found, current, fenced = {}, None, False
    for raw in text.splitlines():
        if FENCE.match(raw):
            fenced = not fenced
        elif not fenced:
            m = HEADING.match(raw)
            if m and len(m.group(1)) <= 2:
                head = m.group(2).strip() if len(m.group(1)) == 2 else None
                current = [] if head is None or head in found else found.setdefault(head, [])
                continue
        if current is not None:
            current.append(raw)
    return found


def non_blank(lines) -> list:
    return [x for x in lines if x.strip()]


def verdict_of(text: str):
    """The word of the review's verdict (one of VERDICTS), or None when the first line under `## Verdict` is anything else."""
    body = non_blank(sections(text).get("Verdict", []))
    if not body:
        return None
    word = body[0].strip().strip("`*_ ").rstrip(".").strip("`*_ ").lower()
    return word if word in VERDICTS else None


def check_line_of(lines):
    """The command of the first line of a section in the form `- Check: `<command>` → before: <text>; after: `<text>``, or None."""
    for raw in lines:
        m = CHECK_LINE.match(raw)
        if m:
            return m.group(1).strip()
    return None


def live_lines(lines) -> list:
    """The lines of a section outside fenced code blocks and HTML comments: an example in a fence or a comment is not a decision."""
    out, fenced, comment = [], False, False
    for raw in lines:
        if FENCE.match(raw):
            fenced = not fenced
            continue
        if fenced:
            continue
        text, kept = raw, ""
        while text:
            if comment:
                end = text.find("-->")
                if end < 0:
                    text = ""
                else:
                    comment, text = False, text[end + 3:]
            else:
                start = text.find("<!--")
                if start < 0:
                    kept, text = kept + text, ""
                else:
                    kept, comment, text = kept + text[:start], True, text[start + 4:]
        if kept.strip() or not raw.strip():
            out.append(kept)
    return out


def parse_state(text: str) -> tuple:
    """(the checkpoint mode as written or None, the decision lines of the `## Decisions` section as (flow, task, step, verb, by)),
    both read outside fenced code blocks and HTML comments."""
    found = {name: live_lines(body) for name, body in sections(text or "").items()}
    mode = None
    for raw in found.get("Autonomy", []):
        m = CHECKPOINTS.match(raw)
        if m:
            mode = m.group(1)
            break
    lines = []
    for raw in found.get("Decisions", []):
        m = DECISION.match(raw)
        if m and (m.group(4), m.group(5)) in (("approved", "approved by user"), ("done", "confirmed by user"), ("done", "confirmed by session")):
            lines.append(m.groups())
    return mode, lines


def parse_brief(text) -> dict:
    """What a delegated task's brief holds: its Kind, its Review class, its Run lines and whether its Result has text."""
    brief = {"exists": text is not None, "kind": None, "review": None, "attempt": 0, "model": None, "rerun": None,
             "changes": [], "result": [], "command": None}
    if text is None:
        return brief
    found = sections(text)
    for raw in non_blank(found.get("Kind", []))[:1]:
        word = raw.strip().lstrip("-* ").strip("`").lower()
        word = re.sub(r"^kind:\s*", "", word).strip("` ").split(" ")[0]
        brief["kind"] = word if word in KINDS else None
    if brief["kind"] is None and "Kind" not in found:
        m = re.search(r"^\s*[-*]?\s*Kind:\s*`?(\w+)`?\s*$", text, re.M)
        brief["kind"] = m.group(1).lower() if m and m.group(1).lower() in KINDS else None
    for raw in non_blank(found.get("Review", []))[:1]:
        m = re.match(r"^[-*\s`]*(standard|hard-limit)\b", raw)
        brief["review"] = m.group(1) if m else None
    for raw in found.get("Run", []):
        m = re.match(r"^\s*[-*]\s+(Attempt|Model|Rerun|Changes requested):\s*(.*?)\s*$", raw)
        if not m:
            continue
        name, value = m.groups()
        if name == "Attempt" and re.fullmatch(r"[0-9]+", value, re.ASCII):
            brief["attempt"] = int(value)
        elif name == "Model" and value:
            brief["model"] = value.strip("`")
        elif name == "Rerun" and value in ("pending", "passed", "failed"):
            brief["rerun"] = value
        elif name == "Changes requested":
            n = re.fullmatch(r"attempt\s+([0-9]+)", value, re.ASCII)
            if n:
                brief["changes"].append(int(n.group(1)))
    brief["result"] = non_blank(found.get("Result", []))
    brief["command"] = check_line_of(found.get("Result", []))
    return brief


# --- the walk --------------------------------------------------------------------------------------------------------------


class Walk:
    """One reading of a flow in a project. Nothing is written and no process is started."""

    def __init__(self, flow: dict, project: str, task: str, feature, change):
        self.flow, self.project, self.task = flow, project, task
        self.values = {"task": task, "feature": feature, "change": change}
        self.tasks = flow["tasks"]
        self.by_key = {t["key"]: t for t in self.tasks}
        mode, self.decisions = parse_state(read_text(project, STATE) or "")
        self.notes = []
        if mode is None or mode not in MODES:
            if mode is not None:
                self.notes.append(f"Checkpoints is {mode!r}, which is not one of {', '.join(MODES)}: every-phase is used")
            mode = "every-phase"
        self.mode = mode
        self._side = {}
        self._cache = {}
        self._briefs = {}
        for t in self.tasks:
            if self.delegated(t) and not flow_files._skill_facts(t.get("skill"), ROOT)[2]:
                raise Usage(f"task {t['key']!r} is delegated, and the side effects of its skill {t.get('skill')!r} cannot be read: "
                            f"a skill that may have a side effect is never delegated")
        self.covers = self._covers()
        self.gates = self._gates()

    # -- structure
    def _ancestors(self, key: str) -> set:
        seen, todo = set(), list(self.by_key[key]["depends_on"])
        while todo:
            k = todo.pop()
            if k not in seen:
                seen.add(k)
                todo += self.by_key[k]["depends_on"]
        return seen

    def is_review(self, t: dict) -> bool:
        return t.get("skill") in flow_files.REVIEW_SKILLS

    def delegated(self, t: dict) -> bool:
        return t.get("run") == "delegate"

    def _covers(self) -> dict:
        """{review task key: [keys of the delegated tasks it covers]}: the delegated tasks before it, and not behind another review task."""
        out = {}
        reviews = [t["key"] for t in self.tasks if self.is_review(t)]
        for r in reviews:
            above = self._ancestors(r)
            out[r] = [t["key"] for t in self.tasks if t["key"] in above and self.delegated(t)
                      and flow_files.review_skill_for(t.get("skill"), ROOT) == self.by_key[r].get("skill")
                      and not any(o != r and o in above and t["key"] in self._ancestors(o) for o in reviews)]
        return out

    def _gates(self) -> set:
        """The milestones that wait for the person in every mode: the first milestone after delegated work whose area has no review
        skill (the person is its only reviewer)."""
        out = set()
        for d in self.tasks:
            if not self.delegated(d) or flow_files.review_skill_for(d.get("skill"), ROOT) is not None:
                continue
            for m in self.tasks:
                if m.get("milestone") and d["key"] in self._ancestors(m["key"]) and not any(
                        o.get("milestone") and o["key"] != m["key"] and d["key"] in self._ancestors(o["key"])
                        and o["key"] in self._ancestors(m["key"]) for o in self.tasks):
                    out.add(m["key"])
        return out

    def side_effects(self, skill) -> list:
        if not isinstance(skill, str):
            return []
        if skill not in self._side:
            folder = os.path.join(ROOT, "skills", skill)
            try:
                self._side[skill] = skill_meta.declared(folder)["side_effects"]
            except skill_meta.SkillError:
                self._side[skill] = []
        return self._side[skill]

    def waits(self, t: dict) -> bool:
        """Whether the task, once done, waits for the person's `approved` line in the current mode."""
        if self.side_effects(t.get("skill")):
            return True
        if self.delegated(t):
            return False
        if (self.is_review(t) and self.covers.get(t["key"])) or t["key"] in self.gates:
            return True
        if self.mode == "every-phase":
            return True
        if self.mode == "milestones":
            return bool(t["milestone"])
        return t["key"] == self.tasks[-1]["key"]

    # -- placeholders
    def resolve(self, text: str, key: str, strict: bool = True) -> str:
        def one(m):
            name = m.group(1)
            value = key if name == "step" else self.values[name]
            if value is None:
                if strict:
                    raise Usage(f"the exit check of task {key!r} names <{name}>, which needs --{name}")
                return m.group(0)
            return value
        return PLACEHOLDER.sub(one, text)

    def brief_path(self, key: str) -> str:
        return BRIEF.format(task=self.task, step=key)

    def brief(self, key: str) -> dict:
        if key not in self._briefs:
            self._briefs[key] = parse_brief(read_text(self.project, self.brief_path(key)))
        return self._briefs[key]

    def stale(self, t: dict, entries: list) -> bool:
        """Whether a review task's file is no newer than a brief of the work it covers: the review was written before that work
        last changed, so it counts as not run (its entries are marked not passed, and it stays in `next`)."""
        briefs = [m for m in (mtime(self.project, self.brief_path(k)) for k in self.covers.get(t["key"], [])) if m is not None]
        if not briefs:
            return False
        stale = False
        for e in entries:
            if e["kind"] in ("exists", "verdict") and "#" not in e["target"]:
                when = mtime(self.project, e["target"])
                if when is not None and when <= max(briefs):
                    e["passed"], e["detail"], stale = False, "older than a brief of the work it reviews", True
        return stale

    def brief_kind(self, key: str):
        """The Kind of a brief; `code` when the brief exists and its Kind cannot be read (the check line then applies)."""
        brief = self.brief(key)
        return brief["kind"] or ("code" if brief["exists"] else None)

    # -- one check
    def check(self, key: str, check: dict) -> dict:
        (kind, target), = check.items()
        label = None
        if kind == "readiness":
            label = target["label"]
            target = target["file"]
        shown = self.resolve(target, key)
        path, _, heading = shown.partition("#")
        text = read_text(self.project, path)
        passed, detail, command = False, None, None
        if kind == "exists":
            real = _inside(self.project, path)
            passed = real is not None and os.path.exists(real)
        elif text is None:
            detail = "no such file"
        elif kind in ("section", "check_line"):
            body = sections(text).get(heading.strip())
            if body is None:
                detail = f"no section {heading.strip()!r}"
            elif kind == "section":
                passed = bool(non_blank(body))
                detail = None if passed else "the section is empty"
            else:
                command = check_line_of(body)
                passed = command is not None
                detail = None if passed else "no line of the form - Check: `<command>` → before: ...; after: `<text>`"
        elif kind == "readiness":
            passed = re.search(r"^\s*[-*]\s+" + re.escape(label) + r":\s*yes\s*$", text, re.M) is not None
        elif kind == "no_open":
            found = re.search(r"\bOPEN-\d+\b", text)
            passed = found is None
            detail = None if passed else f"{found.group(0)} is left"
        elif kind == "verdict":
            word = verdict_of(text)
            passed = word in ("approve", "approve with changes")
            detail = word or "unreadable"
        entry = {"kind": kind, "target": shown if kind != "readiness" else path, "passed": passed}
        if label is not None:
            entry["label"] = label
        if detail is not None:
            entry["detail"] = detail
        if command is not None:
            entry["command"] = command
        return entry

    # -- one task
    def evaluate(self, t: dict) -> dict:
        """The state of a task read from the files, whatever its dependencies: its exit entries, whether it is complete and, for
        a delegated task, its attempt, its state and the action `on_fail` gives after a failure."""
        key = t["key"]
        if key in self._cache:
            return self._cache[key]
        entries = [self.check(key, c) for c in t.get("exit", [])]
        lines = {(s, v, b) for f, tk, s, v, b in self.decisions if f == self.flow["flow"] and tk == self.task}
        approved = (key, "approved", "approved by user") in lines
        out = {"entries": entries, "approved": approved, "state": "todo", "action": None, "attempt": 0, "verdict": None}
        if self.delegated(t):
            brief = self.brief(key)
            result = self.brief_path(key) + "#Result"
            # the Result and the check line are the walker's own checks of a delegated task, whatever its `exit` says
            if not any(e["kind"] == "section" and e["target"] == result for e in entries):
                entries.insert(0, self.check(key, {"section": result}))
            if self.brief_kind(key) == "code" and not any(e["kind"] == "check_line" and e["target"] == result for e in entries):
                entries.append(self.check(key, {"check_line": result}))
            out["attempt"] = brief["attempt"]
            reopened = bool(brief["changes"]) and brief["attempt"] <= max(brief["changes"])
            ready = all(e["passed"] for e in entries) and brief["rerun"] == "passed"
            if brief["rerun"] == "failed":
                out["state"] = "failed"
                on_fail = t.get("on_fail", "person")
                # failures: the attempts that were not a rerun asked for by a review (a distinct `Changes requested` n below Attempt)
                asked = len({n for n in brief["changes"] if n < brief["attempt"]})
                first = max(0, brief["attempt"] - asked) <= 1
                out["action"] = {"brief-then-person": "rewrite-brief", "retry-once": "retry"}.get(on_fail, "person") if first else "person"
            elif reopened:
                out["state"] = "changes-requested"
            elif ready:
                out["state"] = "complete"
            elif brief["exists"] and brief["attempt"] >= 1:
                out["state"] = "in_progress"
            out["finished"] = out["state"] == "complete"
        elif t.get("exit"):
            out["stale"] = self.stale(t, entries)
            out["finished"] = all(e["passed"] for e in entries)
            for e in entries:
                if out["stale"]:
                    break
                if e["kind"] == "verdict" and e["detail"] == "unreadable" and any(x["kind"] == "exists" and x["passed"] for x in entries):
                    out["verdict"] = "unreadable"
                elif e["kind"] == "verdict":
                    out["verdict"] = e["detail"]
        else:
            done_user = (key, "done", "confirmed by user") in lines
            done_session = (key, "done", "confirmed by session") in lines and not self.waits(t)
            out["finished"] = approved or done_user or done_session
            out["approved"] = approved or done_user
        self._cache[key] = out
        return out

    # -- the whole flow
    def walk(self) -> dict:
        done, waiting, ready_keys, status = [], [], [], {}
        for t in self.tasks:
            key = t["key"]
            if not all(status.get(d, False) for d in t["depends_on"]):
                status[key] = False
                continue
            ev = self.evaluate(t)
            if ev["state"] == "failed" and ev["action"] == "person":
                waiting.append({"key": key, "reason": "failed",
                                "detail": f"the rerun failed at attempt {ev['attempt']}; on_fail is {t.get('on_fail', 'person')}: "
                                          f"the person decides what happens next, and changing the model is the person's choice",
                                "line": None})
                status[key] = False
            elif ev["verdict"] == "unreadable":
                waiting.append({"key": key, "reason": "verdict unreadable", "line": None,
                                "detail": "the first line under ## Verdict is none of: " + ", ".join(VERDICTS)})
                status[key] = False
            elif ev["finished"] and self.waits(t) and not ev["approved"]:
                waiting.append({"key": key, "reason": "approval", "detail": "done, and waiting for the person to approve it",
                                "line": self.line(key, "approved", "approved by user")})
                status[key] = False
            elif ev["finished"]:
                done.append(key)
                status[key] = True
            else:
                ready_keys.append(key)
                status[key] = False
        entries = [self.entry(self.by_key[k]) for k in ready_keys]
        delegated = [e["key"] for e in entries if e["run"] == "delegate" and self.brief_kind(e["key"]) in ("code", None)]
        if len(delegated) > 1:
            self.notes.append(f"the delegated code tasks {', '.join(delegated)} are listed together: run them one at a time, in the order "
                              f"listed, because they share one working tree, and edit nothing in it while an implementer runs")
        rerun = [{"key": k, "command": c["command"], "note": RERUN_NOTE}
                 for k in ready_keys for c in self.evaluate(self.by_key[k])["entries"] if c.get("command")]
        return {"flow": self.flow["flow"], "task": self.task, "checkpoints": self.mode, "done": done,
                "waiting_for_person": waiting, "next": entries, "rerun": rerun, "notes": self.notes}

    def line(self, key: str, verb: str, by: str) -> str:
        return f"- <YYYY-MM-DD>: flow {self.flow['flow']} task {self.task} step {key} {verb} ({by})"

    def entry(self, t: dict) -> dict:
        key, ev = t["key"], self.evaluate(t)
        delegated, review = self.delegated(t), self.is_review(t)
        brief = self.brief(key) if delegated else None
        out = {"key": key, "skill": t["skill"], "run": "delegate" if delegated else "session", "review": None,
               "on_fail": t.get("on_fail", "person"), "attempt": ev["attempt"],
               "brief": self.brief_path(key) if delegated else None,
               "text": self.resolve(t["text"], key, strict=False),
               "exit": [{k: v for k, v in e.items() if k in ("kind", "target", "label", "passed")} for e in ev["entries"]],
               "reviewer_model_rule": None, "state": ev["state"], "action": ev["action"]}
        if review:
            covered = self.covers.get(key, [])
            cls = t.get("review", "standard")
            if any(self.brief(k)["review"] == "hard-limit" for k in covered):
                cls = "hard-limit"
            out["review"] = cls
            out["reviewer_model_rule"] = "person-choice" if cls == "hard-limit" else "stronger-than <author>"
            out["authors"] = [{"key": k, "model": self.brief(k)["model"] or "unknown"} for k in covered]
            if ev.get("stale"):
                out["note"] = ("the review file is older than a brief of the work it reviews: the work was run again after it was "
                               "written: rewrite the review file; do not ask for changes again")
            elif ev["verdict"] == "request changes":
                out["state"] = "changes-requested"
                missing = [f"{k}: `- Changes requested: attempt {self.brief(k)['attempt'] or 1}`" for k in covered
                           if not (self.brief(k)["changes"] and self.brief(k)["attempt"] <= max(self.brief(k)["changes"]))]
                out["note"] = ("the verdict is request changes: write the line into the Run section of each task it covers ("
                               + "; ".join(missing or ["every line is written"]) + "), run those tasks again with Attempt raised "
                               "and `- Rerun: pending`, then rewrite this review")
        out["instruction"] = self.instruction(t, out, brief)
        return out

    def instruction(self, t: dict, entry: dict, brief) -> str:
        state, action = entry["state"], entry["action"]
        if t.get("run") == "delegate":
            path = entry["brief"]
            if state == "failed" and action == "rewrite-brief":
                return (f"The run failed: rewrite the brief {path} keeping its Run section, raise Attempt, set `- Rerun: pending`, "
                        f"and start an implementer on it again.")
            if state == "failed":
                return (f"The run failed: raise Attempt, set `- Rerun: pending`, and start an implementer on the same brief {path} "
                        f"again.")
            if state == "changes-requested":
                return (f"A review asked for changes: update the brief {path}, raise Attempt, set `- Rerun: pending`, start an "
                        f"implementer on it again, then rerun its check and write Rerun in its Run section.")
            if state == "in_progress":
                return (f"The subagent has been started: when its Result is written, rerun its check yourself (see rerun) and write "
                        f"Rerun: passed or failed in the Run section of {path}.")
            return (f"Write the brief {path} with core-task-brief, write its Run section (Attempt, Model), start an implementer "
                    f"subagent on it, then rerun its check and write Rerun.")
        if entry["review"]:
            return ("Run the review in this session: send its perspectives to reviewer subagents on the model the rule gives, run the "
                    "project's checks, write the review file and give the verdict; the review then waits for the person's approved line.")
        if t.get("exit"):
            return "Do this task in this session; it is done when its exit checks pass."
        return ("Do this task in this session; it has no exit check, so a decision line of docs/workbench/state.md ends it "
                "(written when the person says so).")

    # -- --start and --report
    def first_task_work(self) -> list:
        """The reasons the first task already counts as done (empty for a fresh walk): all its declared exit checks pass, or, for a
        task with no exit, a decision line names it."""
        first = self.tasks[0]
        if first.get("exit"):
            shown = [self.check(first["key"], c) for c in first["exit"]]
            return [f"{e['kind']} {e['target']}" for e in shown] if all(e["passed"] for e in shown) else []
        return [f"a decision line: step {s} {v}" for f, tk, s, v, b in self.decisions
                if f == self.flow["flow"] and tk == self.task and s == first["key"]]

    def start_conflicts(self) -> list:
        """What makes --start refuse: every trace of an earlier walk of this flow and task (a decision line, a brief, the review
        file of the change), and a review target that --change is needed to name."""
        out = self.first_task_work()
        for f, tk, step, verb, by in self.decisions:
            if f == self.flow["flow"] and tk == self.task and not any(step in x and verb in x for x in out):
                out.append(f"a decision line: step {step} {verb}")
        folder = _inside(self.project, "docs/workbench/tasks")
        prefix = f"{self.task}-"
        try:
            names = sorted(n for n in os.listdir(folder) if n.startswith(prefix) and n.endswith(".md")) if folder else []
        except OSError:
            names = []
        out += [f"a brief: docs/workbench/tasks/{n}" for n in names]
        for t in self.tasks:
            for c in t.get("exit", []):
                (kind, target), = c.items()
                if kind not in ("exists", "verdict") or "<change>" not in target:
                    continue
                if self.values["change"] is None:
                    out.append(f"task {t['key']!r} has the review target {target}, which needs --change")
                elif os.path.exists(_inside(self.project, self.resolve(target, t["key"])) or "\0"):
                    out.append(f"a review file: {self.resolve(target, t['key'])}")
        return list(dict.fromkeys(out))

    def report(self, key: str, argv: list) -> dict:
        t = self.by_key[key]
        ev = self.evaluate(t)
        ok = bool(ev["finished"]) and ev["state"] != "changes-requested"
        failed = [f"{e['kind']} {e['target']}: {e.get('detail') or 'not passed'}" for e in ev["entries"] if not e["passed"]]
        if self.delegated(t) and ev["state"] != "complete":
            failed.append(f"the brief's state is {ev['state']}")
        return {"script": "flow_walk", "date": datetime.date.today().isoformat(), "arguments": arguments(argv), "ok": ok,
                "summary": f"flow_walk {'ok' if ok else 'FAILED'}: task {key} of {self.flow['flow']}"
                           + ("" if ok else f", {len(failed)} check(s) not passed"), "errors": [] if ok else failed}


def arguments(argv: list) -> dict:
    """Every flag given except --report, as typed: a value flag maps to its value, a switch to true."""
    out, i = {}, 0
    while i < len(argv):
        flag = argv[i]
        if flag == "--report":
            i += 2
        elif flag == "--start":
            out[flag] = True
            i += 1
        elif flag.startswith("--") and i + 1 < len(argv):
            out[flag] = argv[i + 1]
            i += 2
        else:
            i += 1
    return out


def value_of(flag: str, value, slash: bool = False):
    """A name given on the command line: letters, digits and `._+@=,-` with a letter or digit first, so that no value can name a
    path outside the project. --change may hold slashes, each replaced by a hyphen."""
    if value is None:
        return None
    text = value.replace("/", "-") if slash else value
    if not VALUE.fullmatch(text) or ".." in text:
        raise Usage(f"{flag} {value!r} is not a name: letters, digits and . _ + @ = , - only, starting with a letter or a digit")
    return text


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="flow_walk.py", description=__doc__.split("\n\n")[0], add_help=True)
    p.add_argument("--flow", required=True, help="the flow's file name, without .json")
    p.add_argument("--task", required=True, help="the name of this walk: the <task> of the paths and of the decision lines")
    p.add_argument("--project", required=True, help="the project folder")
    p.add_argument("--feature", help="the value of <feature>")
    p.add_argument("--change", help="the value of <change>; every / becomes -")
    p.add_argument("--start", action="store_true", help="begin a new walk: refuse when the first task already counts as done")
    p.add_argument("--report", help="write the report of --key to this file")
    p.add_argument("--key", help="the task the report is about")
    return p


def run(args, argv: list) -> dict:
    project = os.path.realpath(args.project)
    if not os.path.isdir(project):
        raise Usage(f"--project {args.project} is not a folder")
    if bool(args.report) != bool(args.key):
        raise Usage("--report and --key go together: --report <file> --key <task key>")
    task = value_of("--task", args.task)
    feature = value_of("--feature", args.feature)
    change = value_of("--change", args.change, slash=True)
    try:
        flow = flow_files.load(args.flow, ROOT, project)
    except flow_files.FlowError as e:
        raise Usage(str(e)) from None
    walk = Walk(flow, project, task, feature, change)
    if args.key and args.key not in walk.by_key:
        raise Usage(f"--key {args.key!r} is not a task of the flow {args.flow}: {', '.join(walk.by_key)}")
    if args.start:
        work = walk.start_conflicts()
        if work:
            raise Refused(f"--start: the flow {args.flow} already has work for the task {task!r} ({'; '.join(work)}). "
                          f"Resume the walk without --start, or name a new --task.")
    result = walk.walk()
    if args.report:
        data = walk.report(args.key, argv)
        folder = os.path.dirname(os.path.abspath(args.report))
        os.makedirs(folder, exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
            f.write("\n")
    return result


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        args = parser().parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2
    try:
        result = run(args, argv)
    except Usage as e:
        print(f"flow_walk: {e}", file=sys.stderr)
        return 2
    except Refused as e:
        print(f"flow_walk: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
